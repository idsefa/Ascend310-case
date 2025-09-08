#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI服务模块
整合人脸识别、物体检测和场景分类功能
支持昇腾310B硬件加速
"""

import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import json
import time
from loguru import logger
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

# 导入AI模型
import sys
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from ai_models.face_recognition_model import FaceRecognitionModel
from ai_models.object_detection_model import ObjectDetectionModel
from ai_models.scene_classification_model import SceneClassificationModel
from backend.utils.ascend_accelerator import get_accelerator, initialize_accelerator
from backend.utils.performance_monitor import get_monitor, initialize_monitor
from backend.utils.model_optimizer import get_optimizer, initialize_optimizer

class AIService:
    """
    AI服务类
    提供统一的AI功能接口
    """
    
    def __init__(self, config: Dict):
        """
        初始化AI服务
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.performance_config = config.get('performance', {})
        self.batch_size = self.performance_config.get('batch_size', 32)
        self.num_workers = self.performance_config.get('num_workers', 4)
        self.ascend_config = config.get('ascend', {})
        
        # 初始化AI模型
        self.face_model = None
        self.object_model = None
        self.scene_model = None
        
        # 昇腾加速器和监控器
        self.accelerator = None
        self.monitor = None
        self.optimizer = None
        self.use_ascend = self.ascend_config.get('enabled', True)
        
        # 线程池
        self.executor = ThreadPoolExecutor(max_workers=self.num_workers)
        
        # 性能统计
        self.stats = {
            'total_processed': 0,
            'face_detections': 0,
            'object_detections': 0,
            'scene_classifications': 0,
            'processing_times': [],
            'errors': 0,
            'ascend_accelerated': 0
        }
        
        # 初始化昇腾组件
        self._initialize_ascend_components()
        
        # 初始化模型
        self._initialize_models()
        
        logger.info(f"AI服务初始化完成，昇腾加速: {'启用' if self.use_ascend else '禁用'}")
    
    def _initialize_ascend_components(self):
        """
        初始化昇腾相关组件
        """
        try:
            if self.use_ascend:
                # 初始化加速器
                if initialize_accelerator(self.config):
                    self.accelerator = get_accelerator()
                    logger.info("昇腾加速器初始化成功")
                else:
                    logger.warning("昇腾加速器初始化失败，将使用CPU模式")
                    self.use_ascend = False
                
                # 初始化性能监控器
                if initialize_monitor(self.config):
                    self.monitor = get_monitor()
                    self.monitor.start_monitoring()
                    logger.info("性能监控器启动成功")
                
                # 初始化模型优化器
                if initialize_optimizer(self.config):
                    self.optimizer = get_optimizer()
                    logger.info("模型优化器初始化成功")
                    
        except Exception as e:
            logger.error(f"昇腾组件初始化失败: {e}")
            self.use_ascend = False
    
    def _initialize_models(self):
        """
        初始化AI模型
        """
        try:
            # 初始化人脸识别模型
            logger.info("初始化人脸识别模型...")
            self.face_model = FaceRecognitionModel(self.config)
            if self.use_ascend and self.accelerator:
                self._load_optimized_model('face_recognition', self.config.get('ai_models', {}).get('face_recognition', {}))
            
            # 初始化物体检测模型
            logger.info("初始化物体检测模型...")
            self.object_model = ObjectDetectionModel(self.config)
            if self.use_ascend and self.accelerator:
                self._load_optimized_model('object_detection', self.config.get('ai_models', {}).get('object_detection', {}))
            
            # 初始化场景分类模型
            logger.info("初始化场景分类模型...")
            self.scene_model = SceneClassificationModel(self.config)
            if self.use_ascend and self.accelerator:
                self._load_optimized_model('scene_classification', self.config.get('ai_models', {}).get('scene_classification', {}))
            
            logger.info("所有AI模型初始化完成")
            
        except Exception as e:
            logger.error(f"AI模型初始化失败: {e}")
            raise
    
    def _load_optimized_model(self, model_name: str, model_config: Dict):
        """
        加载优化后的昇腾模型
        
        Args:
            model_name: 模型名称
            model_config: 模型配置
        """
        try:
            optimized_path = model_config.get('optimized_model_path')
            if optimized_path and Path(optimized_path).exists():
                success = self.accelerator.load_model(model_name, optimized_path)
                if success:
                    logger.info(f"昇腾优化模型加载成功: {model_name}")
                else:
                    logger.warning(f"昇腾优化模型加载失败: {model_name}")
            else:
                logger.info(f"未找到优化模型，使用原始模型: {model_name}")
                
        except Exception as e:
            logger.error(f"加载优化模型失败 {model_name}: {e}")
    
    def process_image_comprehensive(self, image: np.ndarray, 
                                  enable_face: bool = True,
                                  enable_object: bool = True,
                                  enable_scene: bool = True) -> Dict:
        """
        综合处理图像，提取所有AI特征
        
        Args:
            image: 输入图像 (BGR格式)
            enable_face: 是否启用人脸识别
            enable_object: 是否启用物体检测
            enable_scene: 是否启用场景分类
        
        Returns:
            综合分析结果
        """
        start_time = time.time()
        
        result = {
            'image_info': {
                'height': image.shape[0],
                'width': image.shape[1],
                'channels': image.shape[2] if len(image.shape) > 2 else 1
            },
            'face_analysis': {},
            'object_analysis': {},
            'scene_analysis': {},
            'processing_time': 0,
            'timestamp': time.time()
        }
        
        try:
            # 并行处理不同的AI任务
            futures = []
            
            if enable_face and self.face_model:
                future_face = self.executor.submit(self.face_model.process_image, image)
                futures.append(('face', future_face))
            
            if enable_object and self.object_model:
                future_object = self.executor.submit(self.object_model.process_image, image)
                futures.append(('object', future_object))
            
            if enable_scene and self.scene_model:
                future_scene = self.executor.submit(self.scene_model.process_image, image)
                futures.append(('scene', future_scene))
            
            # 收集结果
            for task_type, future in futures:
                try:
                    task_result = future.result(timeout=30)  # 30秒超时
                    
                    if task_type == 'face':
                        result['face_analysis'] = task_result
                        self.stats['face_detections'] += task_result.get('face_count', 0)
                    elif task_type == 'object':
                        result['object_analysis'] = task_result
                        self.stats['object_detections'] += task_result.get('object_count', 0)
                    elif task_type == 'scene':
                        result['scene_analysis'] = task_result
                        self.stats['scene_classifications'] += 1
                        
                except Exception as e:
                    logger.error(f"{task_type}分析失败: {e}")
                    self.stats['errors'] += 1
            
            # 生成综合标签
            result['tags'] = self._generate_comprehensive_tags(result)
            
            # 计算处理时间
            processing_time = time.time() - start_time
            result['processing_time'] = processing_time
            
            # 更新统计
            self.stats['total_processed'] += 1
            self.stats['processing_times'].append(processing_time)
            
            # 保持最近1000次的处理时间记录
            if len(self.stats['processing_times']) > 1000:
                self.stats['processing_times'] = self.stats['processing_times'][-1000:]
            
            logger.info(f"图像综合分析完成，耗时: {processing_time:.2f}秒")
            return result
            
        except Exception as e:
            logger.error(f"图像综合分析失败: {e}")
            self.stats['errors'] += 1
            result['error'] = str(e)
            return result
    
    def _generate_comprehensive_tags(self, analysis_result: Dict) -> List[str]:
        """
        基于分析结果生成综合标签
        
        Args:
            analysis_result: 分析结果
        
        Returns:
            标签列表
        """
        tags = []
        
        try:
            # 人脸标签
            face_analysis = analysis_result.get('face_analysis', {})
            if face_analysis.get('face_count', 0) > 0:
                face_count = face_analysis['face_count']
                if face_count == 1:
                    tags.append('单人')
                elif face_count <= 3:
                    tags.append('小群体')
                else:
                    tags.append('大群体')
                
                # 已识别的人脸
                recognized_faces = face_analysis.get('recognized_faces', [])
                for face in recognized_faces:
                    if face.get('person_name') != 'unknown':
                        tags.append(f"人物:{face['person_name']}")
            
            # 物体标签
            object_analysis = analysis_result.get('object_analysis', {})
            categories = object_analysis.get('categories', {})
            for obj_class, count in categories.items():
                if count > 0:
                    tags.append(f"物体:{obj_class}")
            
            # 主要物体
            dominant_objects = object_analysis.get('dominant_objects', [])
            for obj in dominant_objects[:3]:  # 取前3个主要物体
                tags.append(f"主要物体:{obj['class_name']}")
            
            # 场景标签
            scene_analysis = analysis_result.get('scene_analysis', {})
            primary_scene = scene_analysis.get('primary_scene')
            if primary_scene:
                tags.append(f"场景:{primary_scene}")
            
            scene_category = scene_analysis.get('scene_category')
            if scene_category:
                tags.append(f"类别:{scene_category}")
            
            indoor_outdoor = scene_analysis.get('indoor_outdoor')
            if indoor_outdoor:
                tags.append(f"环境:{indoor_outdoor}")
            
            # 去重并排序
            tags = list(set(tags))
            tags.sort()
            
            return tags
            
        except Exception as e:
            logger.error(f"生成综合标签失败: {e}")
            return []
    
    def extract_image_features(self, image: np.ndarray) -> Dict:
        """
        提取图像特征向量
        
        Args:
            image: 输入图像
        
        Returns:
            特征向量字典
        """
        features = {
            'face_features': [],
            'scene_features': [],
            'color_histogram': [],
            'texture_features': []
        }
        
        try:
            # 提取人脸特征
            if self.face_model:
                faces = self.face_model.detect_faces(image)
                for face in faces:
                    encoding = self.face_model.extract_face_encoding(image, face['bbox'])
                    if encoding is not None:
                        features['face_features'].append(encoding.tolist())
            
            # 提取颜色直方图
            features['color_histogram'] = self._extract_color_histogram(image)
            
            # 提取纹理特征
            features['texture_features'] = self._extract_texture_features(image)
            
            return features
            
        except Exception as e:
            logger.error(f"特征提取失败: {e}")
            return features
    
    def _extract_color_histogram(self, image: np.ndarray) -> List[float]:
        """
        提取颜色直方图特征
        
        Args:
            image: 输入图像
        
        Returns:
            颜色直方图特征
        """
        try:
            # 转换为HSV颜色空间
            hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
            
            # 计算直方图
            hist_h = cv2.calcHist([hsv], [0], None, [50], [0, 180])
            hist_s = cv2.calcHist([hsv], [1], None, [60], [0, 256])
            hist_v = cv2.calcHist([hsv], [2], None, [60], [0, 256])
            
            # 归一化
            hist_h = cv2.normalize(hist_h, hist_h).flatten()
            hist_s = cv2.normalize(hist_s, hist_s).flatten()
            hist_v = cv2.normalize(hist_v, hist_v).flatten()
            
            # 合并特征
            color_features = np.concatenate([hist_h, hist_s, hist_v])
            return color_features.tolist()
            
        except Exception as e:
            logger.error(f"颜色直方图提取失败: {e}")
            return []
    
    def _extract_texture_features(self, image: np.ndarray) -> List[float]:
        """
        提取纹理特征
        
        Args:
            image: 输入图像
        
        Returns:
            纹理特征
        """
        try:
            # 转换为灰度图
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # 计算LBP特征（简化版本）
            # 这里使用简单的梯度特征作为纹理特征
            grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
            grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
            
            # 计算梯度幅值和方向的直方图
            magnitude = np.sqrt(grad_x**2 + grad_y**2)
            direction = np.arctan2(grad_y, grad_x)
            
            # 计算直方图
            mag_hist, _ = np.histogram(magnitude, bins=20, range=(0, 255))
            dir_hist, _ = np.histogram(direction, bins=20, range=(-np.pi, np.pi))
            
            # 归一化
            mag_hist = mag_hist / np.sum(mag_hist)
            dir_hist = dir_hist / np.sum(dir_hist)
            
            texture_features = np.concatenate([mag_hist, dir_hist])
            return texture_features.tolist()
            
        except Exception as e:
            logger.error(f"纹理特征提取失败: {e}")
            return []
    
    def batch_process_images(self, image_paths: List[str]) -> List[Dict]:
        """
        批量处理图像
        
        Args:
            image_paths: 图像路径列表
        
        Returns:
            处理结果列表
        """
        results = []
        
        try:
            # 分批处理
            for i in range(0, len(image_paths), self.batch_size):
                batch_paths = image_paths[i:i + self.batch_size]
                batch_results = []
                
                # 并行处理批次内的图像
                futures = []
                for path in batch_paths:
                    future = self.executor.submit(self._process_single_image, path)
                    futures.append((path, future))
                
                # 收集批次结果
                for path, future in futures:
                    try:
                        result = future.result(timeout=60)
                        result['image_path'] = path
                        batch_results.append(result)
                    except Exception as e:
                        logger.error(f"处理图像 {path} 失败: {e}")
                        batch_results.append({
                            'image_path': path,
                            'error': str(e)
                        })
                
                results.extend(batch_results)
                logger.info(f"批次处理完成: {len(batch_results)}/{len(batch_paths)}")
            
            return results
            
        except Exception as e:
            logger.error(f"批量处理失败: {e}")
            return results
    
    def _process_single_image(self, image_path: str) -> Dict:
        """
        处理单张图像
        
        Args:
            image_path: 图像路径
        
        Returns:
            处理结果
        """
        try:
            # 读取图像
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError(f"无法读取图像: {image_path}")
            
            # 综合处理
            result = self.process_image_comprehensive(image)
            return result
            
        except Exception as e:
            logger.error(f"处理图像 {image_path} 失败: {e}")
            return {'error': str(e)}
    
    def get_statistics(self) -> Dict:
        """
        获取AI服务统计信息
        
        Returns:
            统计信息字典
        """
        avg_processing_time = 0
        if self.stats['processing_times']:
            avg_processing_time = np.mean(self.stats['processing_times'])
        
        stats = {
            'total_processed': self.stats['total_processed'],
            'face_detections': self.stats['face_detections'],
            'object_detections': self.stats['object_detections'],
            'scene_classifications': self.stats['scene_classifications'],
            'errors': self.stats['errors'],
            'average_processing_time': avg_processing_time,
            'success_rate': (self.stats['total_processed'] - self.stats['errors']) / max(self.stats['total_processed'], 1),
            'face_model_info': self.face_model.get_face_statistics() if self.face_model else {},
            'object_model_info': self.object_model.get_model_info() if self.object_model else {},
            'scene_model_info': self.scene_model.get_model_info() if self.scene_model else {},
            'ascend_accelerated': self.stats['ascend_accelerated']
        }
        
        if self.stats['total_processed'] > 0:
            stats['ascend_acceleration_rate'] = (self.stats['ascend_accelerated'] / self.stats['total_processed']) * 100
        else:
            stats['ascend_acceleration_rate'] = 0.0
        
        # 添加昇腾设备信息
        if self.accelerator:
            stats['ascend_device_info'] = self.accelerator.get_device_info()
            stats['ascend_performance'] = self.accelerator.get_performance_stats()
        
        # 添加性能监控信息
        if self.monitor:
            stats['performance_summary'] = self.monitor.get_performance_summary()
        
        return stats
    
    def optimize_models(self) -> Dict[str, str]:
        """
        优化所有模型以适配昇腾硬件
        
        Returns:
            优化结果字典
        """
        if not self.optimizer:
            logger.warning("模型优化器未初始化")
            return {}
        
        try:
            optimized_models = self.optimizer.optimize_all_models()
            
            # 重新加载优化后的模型
            for model_name, model_path in optimized_models.items():
                if self.accelerator:
                    success = self.accelerator.load_model(model_name, model_path)
                    if success:
                        logger.info(f"优化模型加载成功: {model_name}")
                    else:
                        logger.warning(f"优化模型加载失败: {model_name}")
            
            return optimized_models
            
        except Exception as e:
            logger.error(f"模型优化失败: {e}")
            return {}
    
    def get_performance_report(self) -> Dict:
        """
        获取详细的性能报告
        
        Returns:
            性能报告字典
        """
        report = {
            'ai_service_stats': self.get_statistics(),
            'system_performance': {},
            'model_performance': {},
            'recommendations': []
        }
        
        # 系统性能信息
        if self.monitor:
            report['system_performance'] = self.monitor.get_performance_summary()
            
            # 各模型性能
            for model_name in ['face_recognition', 'object_detection', 'scene_classification']:
                model_perf = self.monitor.get_model_performance(model_name)
                if model_perf:
                    report['model_performance'][model_name] = model_perf
        
        # 性能优化建议
        report['recommendations'] = self._generate_performance_recommendations(report)
        
        return report
    
    def _generate_performance_recommendations(self, report: Dict) -> List[str]:
        """
        生成性能优化建议
        
        Args:
            report: 性能报告
        
        Returns:
            建议列表
        """
        recommendations = []
        
        try:
            ai_stats = report.get('ai_service_stats', {})
            sys_perf = report.get('system_performance', {})
            
            # 检查昇腾加速使用率
            accel_rate = ai_stats.get('ascend_acceleration_rate', 0)
            if accel_rate < 50:
                recommendations.append("建议优化更多模型以使用昇腾加速，当前加速率较低")
            
            # 检查平均处理时间
            avg_time = ai_stats.get('average_processing_time', 0)
            if avg_time > 1.0:
                recommendations.append("平均处理时间较长，建议检查模型优化和硬件配置")
            
            # 检查错误率
            success_rate = ai_stats.get('success_rate', 1.0)
            if success_rate < 0.95:
                recommendations.append("处理成功率较低，建议检查输入数据质量和模型稳定性")
            
            # 检查CPU使用率
            cpu_usage = sys_perf.get('cpu_usage', {}).get('average', 0)
            if cpu_usage > 80:
                recommendations.append("CPU使用率较高，建议增加昇腾加速使用或优化算法")
            
            # 检查内存使用率
            memory_usage = sys_perf.get('memory_usage', {}).get('average', 0)
            if memory_usage > 85:
                recommendations.append("内存使用率较高，建议优化内存管理或增加系统内存")
            
        except Exception as e:
            logger.error(f"生成性能建议失败: {e}")
        
        return recommendations
    
    def shutdown(self):
        """
        关闭AI服务
        """
        try:
            # 停止性能监控
            if self.monitor:
                self.monitor.stop_monitoring()
            
            # 关闭昇腾加速器
            if self.accelerator:
                self.accelerator.shutdown()
            
            self.executor.shutdown(wait=True)
            logger.info("AI服务已关闭")
        except Exception as e:
            logger.error(f"关闭AI服务失败: {e}")
    
    def __del__(self):
        """
        析构函数
        """
        self.shutdown()