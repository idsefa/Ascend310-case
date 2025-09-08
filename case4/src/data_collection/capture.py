#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹图像采集模块

本模块实现掌纹图像的采集功能，包括：
- 摄像头控制
- 图像质量检测
- ROI区域提取
- 实时预览

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import cv2
import numpy as np
import time
from typing import Optional, Tuple, List
from loguru import logger
from pathlib import Path


class PalmCaptureSystem:
    """
    掌纹采集系统
    
    负责掌纹图像的采集、质量检测和预处理
    """
    
    def __init__(self, config: dict):
        """
        初始化采集系统
        
        Args:
            config: 系统配置字典
        """
        self.config = config
        self.capture_config = config.get('capture', {})
        self.camera_config = self.capture_config.get('camera', {})
        self.roi_config = self.capture_config.get('roi', {})
        self.quality_config = self.capture_config.get('quality', {})
        
        self.camera = None
        self.is_initialized = False
        
        # 初始化摄像头
        self._init_camera()
    
    def _init_camera(self):
        """初始化摄像头"""
        try:
            device_id = self.camera_config.get('device_id', 0)
            self.camera = cv2.VideoCapture(device_id)
            
            if not self.camera.isOpened():
                raise RuntimeError(f"无法打开摄像头 {device_id}")
            
            # 设置摄像头参数
            resolution = self.camera_config.get('resolution', [1920, 1080])
            fps = self.camera_config.get('fps', 30)
            
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, resolution[0])
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, resolution[1])
            self.camera.set(cv2.CAP_PROP_FPS, fps)
            
            # 设置自动对焦和曝光
            self.camera.set(cv2.CAP_PROP_AUTOFOCUS, 1)
            self.camera.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            
            self.is_initialized = True
            logger.info(f"摄像头初始化成功: 分辨率 {resolution}, FPS {fps}")
            
        except Exception as e:
            logger.error(f"摄像头初始化失败: {e}")
            self.is_initialized = False
    
    def capture_frame(self) -> Optional[np.ndarray]:
        """
        采集单帧图像
        
        Returns:
            采集的图像，失败返回None
        """
        if not self.is_initialized or not self.camera.isOpened():
            logger.error("摄像头未初始化或已断开")
            return None
        
        ret, frame = self.camera.read()
        if not ret:
            logger.error("图像采集失败")
            return None
        
        return frame
    
    def extract_roi(self, image: np.ndarray) -> np.ndarray:
        """
        提取感兴趣区域(ROI)
        
        Args:
            image: 输入图像
            
        Returns:
            ROI区域图像
        """
        if image is None:
            return None
        
        h, w = image.shape[:2]
        
        # 获取ROI参数
        x = self.roi_config.get('x', w // 4)
        y = self.roi_config.get('y', h // 4)
        roi_width = self.roi_config.get('width', w // 2)
        roi_height = self.roi_config.get('height', h // 2)
        
        # 确保ROI在图像范围内
        x = max(0, min(x, w - roi_width))
        y = max(0, min(y, h - roi_height))
        roi_width = min(roi_width, w - x)
        roi_height = min(roi_height, h - y)
        
        roi = image[y:y+roi_height, x:x+roi_width]
        return roi
    
    def check_image_quality(self, image: np.ndarray) -> dict:
        """
        检查图像质量
        
        Args:
            image: 输入图像
            
        Returns:
            质量检测结果字典
        """
        if image is None:
            return {'valid': False, 'reason': '图像为空'}
        
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 亮度检测
        brightness = np.mean(gray)
        min_brightness = self.quality_config.get('min_brightness', 50)
        max_brightness = self.quality_config.get('max_brightness', 200)
        
        if brightness < min_brightness:
            return {'valid': False, 'reason': f'图像过暗: {brightness:.1f}'}
        if brightness > max_brightness:
            return {'valid': False, 'reason': f'图像过亮: {brightness:.1f}'}
        
        # 对比度检测
        contrast = np.std(gray)
        min_contrast = self.quality_config.get('min_contrast', 30)
        
        if contrast < min_contrast:
            return {'valid': False, 'reason': f'对比度不足: {contrast:.1f}'}
        
        # 模糊检测（拉普拉斯方差）
        blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
        blur_threshold = self.quality_config.get('blur_threshold', 100)
        
        if blur_score < blur_threshold:
            return {'valid': False, 'reason': f'图像模糊: {blur_score:.1f}'}
        
        return {
            'valid': True,
            'brightness': brightness,
            'contrast': contrast,
            'blur_score': blur_score
        }
    
    def detect_palm_presence(self, image: np.ndarray) -> bool:
        """
        检测是否存在掌纹
        
        Args:
            image: 输入图像
            
        Returns:
            是否检测到掌纹
        """
        if image is None:
            return False
        
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 使用边缘检测判断是否有足够的纹理信息
        edges = cv2.Canny(gray, 50, 150)
        edge_density = np.sum(edges > 0) / edges.size
        
        # 如果边缘密度超过阈值，认为存在掌纹
        threshold = 0.05  # 可调整的阈值
        return edge_density > threshold
    
    def capture_palm(self, timeout: int = 10, show_preview: bool = True) -> Optional[np.ndarray]:
        """
        采集掌纹图像
        
        Args:
            timeout: 超时时间(秒)
            show_preview: 是否显示预览窗口
            
        Returns:
            采集的掌纹图像，失败返回None
        """
        if not self.is_initialized:
            logger.error("采集系统未初始化")
            return None
        
        logger.info("开始掌纹采集，请将手掌放在摄像头前...")
        
        start_time = time.time()
        best_image = None
        best_score = 0
        
        try:
            while time.time() - start_time < timeout:
                # 采集图像
                frame = self.capture_frame()
                if frame is None:
                    continue
                
                # 提取ROI
                roi = self.extract_roi(frame)
                if roi is None:
                    continue
                
                # 检测掌纹存在
                if not self.detect_palm_presence(roi):
                    if show_preview:
                        self._show_preview(frame, "请将手掌放在框内")
                    continue
                
                # 检查图像质量
                quality_result = self.check_image_quality(roi)
                
                if quality_result['valid']:
                    # 计算综合质量分数
                    score = (
                        quality_result['contrast'] * 0.4 +
                        quality_result['blur_score'] * 0.4 +
                        (255 - abs(quality_result['brightness'] - 128)) * 0.2
                    )
                    
                    if score > best_score:
                        best_score = score
                        best_image = roi.copy()
                    
                    if show_preview:
                        self._show_preview(frame, f"质量良好 (分数: {score:.1f})")
                    
                    # 如果质量足够好，直接返回
                    if score > 200:  # 可调整的阈值
                        logger.info(f"采集成功，质量分数: {score:.1f}")
                        break
                else:
                    if show_preview:
                        self._show_preview(frame, quality_result['reason'])
                
                # 检查是否按下ESC键退出
                if show_preview and cv2.waitKey(1) & 0xFF == 27:
                    logger.info("用户取消采集")
                    break
            
            if show_preview:
                cv2.destroyAllWindows()
            
            if best_image is not None:
                logger.info(f"掌纹采集完成，最佳质量分数: {best_score:.1f}")
                return best_image
            else:
                logger.warning("未能采集到合格的掌纹图像")
                return None
                
        except Exception as e:
            logger.error(f"掌纹采集过程中发生错误: {e}")
            if show_preview:
                cv2.destroyAllWindows()
            return None
    
    def _show_preview(self, frame: np.ndarray, message: str):
        """
        显示预览窗口
        
        Args:
            frame: 显示的图像
            message: 状态消息
        """
        if frame is None:
            return
        
        # 复制图像以避免修改原图
        display_frame = frame.copy()
        
        # 绘制ROI框
        h, w = display_frame.shape[:2]
        x = self.roi_config.get('x', w // 4)
        y = self.roi_config.get('y', h // 4)
        roi_width = self.roi_config.get('width', w // 2)
        roi_height = self.roi_config.get('height', h // 2)
        
        cv2.rectangle(display_frame, (x, y), (x + roi_width, y + roi_height), (0, 255, 0), 2)
        
        # 添加状态文本
        cv2.putText(display_frame, message, (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.putText(display_frame, "Press ESC to exit", (10, h - 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        # 显示图像
        cv2.imshow('Palm Capture', display_frame)
    
    def capture_multiple(self, count: int, interval: float = 1.0) -> List[np.ndarray]:
        """
        采集多张掌纹图像
        
        Args:
            count: 采集数量
            interval: 采集间隔(秒)
            
        Returns:
            采集的图像列表
        """
        images = []
        
        for i in range(count):
            logger.info(f"采集第 {i+1}/{count} 张图像")
            
            image = self.capture_palm(timeout=30)
            if image is not None:
                images.append(image)
                
                # 保存图像（可选）
                timestamp = int(time.time() * 1000)
                filename = f"palm_{timestamp}_{i+1}.jpg"
                self.save_image(image, filename)
                
                if i < count - 1:  # 最后一张不需要等待
                    time.sleep(interval)
            else:
                logger.warning(f"第 {i+1} 张图像采集失败")
        
        logger.info(f"采集完成，成功采集 {len(images)}/{count} 张图像")
        return images
    
    def save_image(self, image: np.ndarray, filename: str, 
                   save_dir: str = "data/raw") -> bool:
        """
        保存图像到文件
        
        Args:
            image: 要保存的图像
            filename: 文件名
            save_dir: 保存目录
            
        Returns:
            是否保存成功
        """
        try:
            # 创建保存目录
            Path(save_dir).mkdir(parents=True, exist_ok=True)
            
            # 保存图像
            filepath = Path(save_dir) / filename
            success = cv2.imwrite(str(filepath), image)
            
            if success:
                logger.info(f"图像已保存: {filepath}")
                return True
            else:
                logger.error(f"图像保存失败: {filepath}")
                return False
                
        except Exception as e:
            logger.error(f"保存图像时发生错误: {e}")
            return False
    
    def is_ready(self) -> bool:
        """
        检查采集系统是否就绪
        
        Returns:
            系统是否就绪
        """
        return self.is_initialized and self.camera is not None and self.camera.isOpened()
    
    def get_camera_info(self) -> dict:
        """
        获取摄像头信息
        
        Returns:
            摄像头信息字典
        """
        if not self.is_ready():
            return {'status': 'not_ready'}
        
        info = {
            'status': 'ready',
            'width': int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': int(self.camera.get(cv2.CAP_PROP_FPS)),
            'brightness': self.camera.get(cv2.CAP_PROP_BRIGHTNESS),
            'contrast': self.camera.get(cv2.CAP_PROP_CONTRAST),
            'saturation': self.camera.get(cv2.CAP_PROP_SATURATION)
        }
        
        return info
    
    def cleanup(self):
        """清理资源"""
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        
        cv2.destroyAllWindows()
        self.is_initialized = False
        logger.info("采集系统资源已清理")


if __name__ == "__main__":
    # 测试代码
    import yaml
    
    # 加载配置
    with open("../../config/config.yaml", 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 创建采集系统
    capture_system = PalmCaptureSystem(config)
    
    try:
        # 测试单次采集
        print("开始测试掌纹采集...")
        palm_image = capture_system.capture_palm(timeout=30)
        
        if palm_image is not None:
            print(f"采集成功，图像尺寸: {palm_image.shape}")
            capture_system.save_image(palm_image, "test_palm.jpg")
        else:
            print("采集失败")
    
    finally:
        capture_system.cleanup()