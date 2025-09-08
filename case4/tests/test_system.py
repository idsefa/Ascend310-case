#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹识别系统测试框架

本模块提供完整的系统测试和评估功能，包括：
- 单元测试
- 集成测试
- 性能测试
- 准确率评估
- 压力测试

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import unittest
import numpy as np
import cv2
import time
import os
import sys
from pathlib import Path
from typing import List, Dict, Tuple
import yaml
from loguru import logger
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
import seaborn as sns

# 添加项目根目录到路径
sys.path.append(str(Path(__file__).parent.parent))

from src.data_collection import PalmCaptureSystem
from src.preprocessing import ImageProcessor
from src.feature_extraction import FeatureExtractor, PalmTrainer
from src.recognition import PalmMatcher
from src.deployment import AscendInferenceService


class TestDataGenerator:
    """
    测试数据生成器
    
    生成用于测试的模拟掌纹数据
    """
    
    def __init__(self, num_users: int = 10, samples_per_user: int = 5):
        """
        初始化测试数据生成器
        
        Args:
            num_users: 用户数量
            samples_per_user: 每个用户的样本数量
        """
        self.num_users = num_users
        self.samples_per_user = samples_per_user
        
        logger.info(f"测试数据生成器初始化: {num_users} 用户, 每用户 {samples_per_user} 样本")
    
    def generate_synthetic_palm(self, user_id: int, sample_id: int, 
                               size: Tuple[int, int] = (224, 224)) -> np.ndarray:
        """
        生成合成掌纹图像
        
        Args:
            user_id: 用户ID
            sample_id: 样本ID
            size: 图像尺寸
            
        Returns:
            合成掌纹图像
        """
        # 设置随机种子以确保同一用户的图像相似
        np.random.seed(user_id * 1000 + sample_id)
        
        # 生成基础纹理
        base_texture = np.random.randn(*size) * 50 + 128
        
        # 添加掌纹特有的线条模式
        for i in range(3):  # 主线
            start_x = np.random.randint(0, size[1] // 4)
            start_y = np.random.randint(size[0] // 4, 3 * size[0] // 4)
            end_x = np.random.randint(3 * size[1] // 4, size[1])
            end_y = np.random.randint(size[0] // 4, 3 * size[0] // 4)
            
            cv2.line(base_texture, (start_x, start_y), (end_x, end_y), 
                    np.random.randint(80, 120), thickness=np.random.randint(2, 5))
        
        # 添加细纹理
        for i in range(10):
            x = np.random.randint(0, size[1])
            y = np.random.randint(0, size[0])
            radius = np.random.randint(5, 15)
            cv2.circle(base_texture, (x, y), radius, 
                      np.random.randint(100, 150), thickness=1)
        
        # 添加噪声
        noise = np.random.randn(*size) * 10
        palm_image = base_texture + noise
        
        # 确保像素值在有效范围内
        palm_image = np.clip(palm_image, 0, 255).astype(np.uint8)
        
        # 转换为3通道
        if len(palm_image.shape) == 2:
            palm_image = cv2.cvtColor(palm_image, cv2.COLOR_GRAY2RGB)
        
        return palm_image
    
    def generate_test_dataset(self, save_dir: str = None) -> Dict[str, List[np.ndarray]]:
        """
        生成测试数据集
        
        Args:
            save_dir: 保存目录
            
        Returns:
            测试数据集字典 {user_id: [images...]}
        """
        dataset = {}
        
        for user_id in range(self.num_users):
            user_key = f"user_{user_id:03d}"
            dataset[user_key] = []
            
            for sample_id in range(self.samples_per_user):
                palm_image = self.generate_synthetic_palm(user_id, sample_id)
                dataset[user_key].append(palm_image)
                
                # 保存图像（如果指定了保存目录）
                if save_dir:
                    save_path = Path(save_dir) / user_key
                    save_path.mkdir(parents=True, exist_ok=True)
                    
                    img_path = save_path / f"sample_{sample_id:03d}.jpg"
                    cv2.imwrite(str(img_path), cv2.cvtColor(palm_image, cv2.COLOR_RGB2BGR))
        
        logger.info(f"测试数据集生成完成: {len(dataset)} 用户")
        return dataset


class SystemPerformanceEvaluator:
    """
    系统性能评估器
    
    评估掌纹识别系统的各项性能指标
    """
    
    def __init__(self, config: dict = None):
        """
        初始化性能评估器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.results = {}
        
        logger.info("系统性能评估器初始化完成")
    
    def evaluate_accuracy(self, matcher: PalmMatcher, test_data: Dict[str, List[np.ndarray]], 
                         feature_extractor: FeatureExtractor) -> Dict[str, float]:
        """
        评估识别准确率
        
        Args:
            matcher: 掌纹匹配器
            test_data: 测试数据
            feature_extractor: 特征提取器
            
        Returns:
            准确率评估结果
        """
        try:
            logger.info("开始评估识别准确率...")
            
            # 准备测试数据
            all_features = []
            all_labels = []
            user_ids = list(test_data.keys())
            
            # 注册用户（使用前几个样本）
            for user_id, images in test_data.items():
                # 使用前3个样本进行注册
                register_images = images[:3]
                register_features = []
                
                for img in register_images:
                    feature = feature_extractor.extract_features(img)
                    if feature is not None:
                        register_features.append(feature)
                
                if register_features:
                    matcher.register_palm(user_id, f"User {user_id}", register_features)
            
            # 使用剩余样本进行测试
            correct_predictions = 0
            total_predictions = 0
            
            predictions = []
            ground_truth = []
            
            for user_id, images in test_data.items():
                # 使用后面的样本进行测试
                test_images = images[3:]
                
                for img in test_images:
                    feature = feature_extractor.extract_features(img)
                    if feature is not None:
                        # 进行识别
                        results = matcher.identify_palm(feature, top_k=1)
                        
                        if results:
                            predicted_user = results[0][0]
                            predictions.append(predicted_user)
                        else:
                            predictions.append("unknown")
                        
                        ground_truth.append(user_id)
                        total_predictions += 1
                        
                        if results and results[0][0] == user_id:
                            correct_predictions += 1
            
            # 计算准确率
            accuracy = correct_predictions / max(1, total_predictions)
            
            # 计算其他指标
            precision, recall, f1, _ = precision_recall_fscore_support(
                ground_truth, predictions, average='weighted', zero_division=0
            )
            
            results = {
                'accuracy': accuracy,
                'precision': precision,
                'recall': recall,
                'f1_score': f1,
                'total_tests': total_predictions,
                'correct_predictions': correct_predictions
            }
            
            logger.info(f"准确率评估完成: {accuracy:.4f}")
            return results
            
        except Exception as e:
            logger.error(f"准确率评估失败: {e}")
            return {}
    
    def evaluate_performance(self, feature_extractor: FeatureExtractor, 
                           test_images: List[np.ndarray], num_runs: int = 100) -> Dict[str, float]:
        """
        评估性能指标
        
        Args:
            feature_extractor: 特征提取器
            test_images: 测试图像
            num_runs: 运行次数
            
        Returns:
            性能评估结果
        """
        try:
            logger.info(f"开始性能评估，运行 {num_runs} 次...")
            
            extraction_times = []
            
            for i in range(num_runs):
                # 随机选择一张图像
                img = test_images[i % len(test_images)]
                
                # 测量特征提取时间
                start_time = time.time()
                feature = feature_extractor.extract_features(img)
                end_time = time.time()
                
                if feature is not None:
                    extraction_times.append(end_time - start_time)
            
            # 计算统计指标
            avg_time = np.mean(extraction_times)
            min_time = np.min(extraction_times)
            max_time = np.max(extraction_times)
            std_time = np.std(extraction_times)
            fps = 1.0 / avg_time if avg_time > 0 else 0
            
            results = {
                'avg_extraction_time': avg_time,
                'min_extraction_time': min_time,
                'max_extraction_time': max_time,
                'std_extraction_time': std_time,
                'fps': fps,
                'total_runs': len(extraction_times)
            }
            
            logger.info(f"性能评估完成，平均FPS: {fps:.2f}")
            return results
            
        except Exception as e:
            logger.error(f"性能评估失败: {e}")
            return {}
    
    def evaluate_robustness(self, matcher: PalmMatcher, feature_extractor: FeatureExtractor,
                           clean_images: List[np.ndarray], user_ids: List[str]) -> Dict[str, float]:
        """
        评估系统鲁棒性
        
        Args:
            matcher: 掌纹匹配器
            feature_extractor: 特征提取器
            clean_images: 干净图像
            user_ids: 用户ID列表
            
        Returns:
            鲁棒性评估结果
        """
        try:
            logger.info("开始鲁棒性评估...")
            
            robustness_results = {}
            
            # 测试不同类型的噪声
            noise_types = {
                'gaussian': lambda img: self._add_gaussian_noise(img, std=20),
                'salt_pepper': lambda img: self._add_salt_pepper_noise(img, prob=0.05),
                'blur': lambda img: cv2.GaussianBlur(img, (5, 5), 1.0),
                'brightness': lambda img: cv2.convertScaleAbs(img, alpha=1.2, beta=30)
            }
            
            for noise_name, noise_func in noise_types.items():
                correct = 0
                total = 0
                
                for i, (img, user_id) in enumerate(zip(clean_images, user_ids)):
                    # 添加噪声
                    noisy_img = noise_func(img)
                    
                    # 提取特征
                    feature = feature_extractor.extract_features(noisy_img)
                    if feature is not None:
                        # 进行识别
                        results = matcher.identify_palm(feature, top_k=1)
                        
                        total += 1
                        if results and results[0][0] == user_id:
                            correct += 1
                
                accuracy = correct / max(1, total)
                robustness_results[f'{noise_name}_accuracy'] = accuracy
            
            logger.info("鲁棒性评估完成")
            return robustness_results
            
        except Exception as e:
            logger.error(f"鲁棒性评估失败: {e}")
            return {}
    
    def _add_gaussian_noise(self, image: np.ndarray, std: float = 25) -> np.ndarray:
        """添加高斯噪声"""
        noise = np.random.normal(0, std, image.shape)
        noisy_image = image.astype(np.float32) + noise
        return np.clip(noisy_image, 0, 255).astype(np.uint8)
    
    def _add_salt_pepper_noise(self, image: np.ndarray, prob: float = 0.05) -> np.ndarray:
        """添加椒盐噪声"""
        noisy_image = image.copy()
        
        # 盐噪声
        salt_mask = np.random.random(image.shape[:2]) < prob / 2
        noisy_image[salt_mask] = 255
        
        # 椒噪声
        pepper_mask = np.random.random(image.shape[:2]) < prob / 2
        noisy_image[pepper_mask] = 0
        
        return noisy_image
    
    def generate_report(self, results: Dict[str, any], save_path: str = None) -> str:
        """
        生成评估报告
        
        Args:
            results: 评估结果
            save_path: 保存路径
            
        Returns:
            报告内容
        """
        try:
            report_lines = [
                "# 掌纹识别系统评估报告",
                "",
                f"## 评估时间: {time.strftime('%Y-%m-%d %H:%M:%S')}",
                ""
            ]
            
            # 准确率结果
            if 'accuracy' in results:
                acc_results = results['accuracy']
                report_lines.extend([
                    "## 识别准确率评估",
                    f"- 总体准确率: {acc_results.get('accuracy', 0):.4f}",
                    f"- 精确率: {acc_results.get('precision', 0):.4f}",
                    f"- 召回率: {acc_results.get('recall', 0):.4f}",
                    f"- F1分数: {acc_results.get('f1_score', 0):.4f}",
                    f"- 测试样本数: {acc_results.get('total_tests', 0)}",
                    f"- 正确预测数: {acc_results.get('correct_predictions', 0)}",
                    ""
                ])
            
            # 性能结果
            if 'performance' in results:
                perf_results = results['performance']
                report_lines.extend([
                    "## 性能评估",
                    f"- 平均特征提取时间: {perf_results.get('avg_extraction_time', 0):.4f}s",
                    f"- 最小提取时间: {perf_results.get('min_extraction_time', 0):.4f}s",
                    f"- 最大提取时间: {perf_results.get('max_extraction_time', 0):.4f}s",
                    f"- 标准差: {perf_results.get('std_extraction_time', 0):.4f}s",
                    f"- 平均FPS: {perf_results.get('fps', 0):.2f}",
                    f"- 测试运行次数: {perf_results.get('total_runs', 0)}",
                    ""
                ])
            
            # 鲁棒性结果
            if 'robustness' in results:
                rob_results = results['robustness']
                report_lines.extend([
                    "## 鲁棒性评估",
                    f"- 高斯噪声下准确率: {rob_results.get('gaussian_accuracy', 0):.4f}",
                    f"- 椒盐噪声下准确率: {rob_results.get('salt_pepper_accuracy', 0):.4f}",
                    f"- 模糊处理下准确率: {rob_results.get('blur_accuracy', 0):.4f}",
                    f"- 亮度变化下准确率: {rob_results.get('brightness_accuracy', 0):.4f}",
                    ""
                ])
            
            report_content = "\n".join(report_lines)
            
            # 保存报告
            if save_path:
                with open(save_path, 'w', encoding='utf-8') as f:
                    f.write(report_content)
                logger.info(f"评估报告已保存: {save_path}")
            
            return report_content
            
        except Exception as e:
            logger.error(f"生成评估报告失败: {e}")
            return ""


class PalmRecognitionSystemTest(unittest.TestCase):
    """
    掌纹识别系统单元测试
    """
    
    @classmethod
    def setUpClass(cls):
        """测试类初始化"""
        cls.config = {
            'system': {
                'image_size': [224, 224],
                'feature_dim': 512
            },
            'model': {
                'backbone': 'resnet50',
                'feature_dim': 512,
                'pretrained': False
            },
            'recognition': {
                'similarity_threshold': 0.7,
                'similarity_method': 'cosine'
            }
        }
        
        # 生成测试数据
        cls.data_generator = TestDataGenerator(num_users=5, samples_per_user=4)
        cls.test_data = cls.data_generator.generate_test_dataset()
        
        logger.info("测试类初始化完成")
    
    def test_data_collection(self):
        """测试数据采集模块"""
        try:
            capture_system = PalmCaptureSystem(self.config)
            self.assertIsNotNone(capture_system)
            
            # 测试图像质量检测
            test_image = list(self.test_data.values())[0][0]
            quality_score = capture_system.assess_image_quality(test_image)
            self.assertIsInstance(quality_score, float)
            self.assertGreaterEqual(quality_score, 0.0)
            self.assertLessEqual(quality_score, 1.0)
            
            logger.info("数据采集模块测试通过")
            
        except Exception as e:
            self.fail(f"数据采集模块测试失败: {e}")
    
    def test_image_preprocessing(self):
        """测试图像预处理模块"""
        try:
            processor = ImageProcessor(self.config)
            self.assertIsNotNone(processor)
            
            # 测试图像处理
            test_image = list(self.test_data.values())[0][0]
            processed_image = processor.process_image(test_image)
            
            self.assertIsNotNone(processed_image)
            self.assertEqual(processed_image.shape[:2], (224, 224))
            
            logger.info("图像预处理模块测试通过")
            
        except Exception as e:
            self.fail(f"图像预处理模块测试失败: {e}")
    
    def test_feature_extraction(self):
        """测试特征提取模块"""
        try:
            extractor = FeatureExtractor(self.config)
            self.assertIsNotNone(extractor)
            
            # 测试特征提取
            test_image = list(self.test_data.values())[0][0]
            features = extractor.extract_features(test_image)
            
            self.assertIsNotNone(features)
            self.assertEqual(len(features), 512)  # 特征维度
            
            logger.info("特征提取模块测试通过")
            
        except Exception as e:
            self.fail(f"特征提取模块测试失败: {e}")
    
    def test_palm_matching(self):
        """测试掌纹匹配模块"""
        try:
            matcher = PalmMatcher(self.config)
            self.assertIsNotNone(matcher)
            
            # 注册用户
            user_id = "test_user"
            test_features = [np.random.randn(512) for _ in range(3)]
            success = matcher.register_palm(user_id, "Test User", test_features)
            self.assertTrue(success)
            
            # 测试验证
            query_feature = test_features[0] + np.random.randn(512) * 0.1
            is_match, similarity = matcher.verify_palm(user_id, query_feature)
            self.assertIsInstance(is_match, bool)
            self.assertIsInstance(similarity, float)
            
            logger.info("掌纹匹配模块测试通过")
            
        except Exception as e:
            self.fail(f"掌纹匹配模块测试失败: {e}")
    
    def test_system_integration(self):
        """测试系统集成"""
        try:
            # 创建系统组件
            processor = ImageProcessor(self.config)
            extractor = FeatureExtractor(self.config)
            matcher = PalmMatcher(self.config)
            
            # 端到端测试
            test_image = list(self.test_data.values())[0][0]
            
            # 预处理
            processed_image = processor.process_image(test_image)
            self.assertIsNotNone(processed_image)
            
            # 特征提取
            features = extractor.extract_features(processed_image)
            self.assertIsNotNone(features)
            
            # 注册和识别
            user_id = "integration_test_user"
            success = matcher.register_palm(user_id, "Integration Test", [features])
            self.assertTrue(success)
            
            results = matcher.identify_palm(features, top_k=1)
            self.assertGreater(len(results), 0)
            self.assertEqual(results[0][0], user_id)
            
            logger.info("系统集成测试通过")
            
        except Exception as e:
            self.fail(f"系统集成测试失败: {e}")


def run_comprehensive_evaluation():
    """运行综合评估"""
    print("开始掌纹识别系统综合评估...")
    
    # 加载配置
    config_path = Path(__file__).parent.parent / "config" / "config.yaml"
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
    else:
        config = {
            'system': {'image_size': [224, 224], 'feature_dim': 512},
            'model': {'backbone': 'resnet50', 'feature_dim': 512, 'pretrained': False},
            'recognition': {'similarity_threshold': 0.7, 'similarity_method': 'cosine'}
        }
    
    # 生成测试数据
    data_generator = TestDataGenerator(num_users=20, samples_per_user=6)
    test_data = data_generator.generate_test_dataset()
    
    # 创建系统组件
    extractor = FeatureExtractor(config)
    matcher = PalmMatcher(config)
    evaluator = SystemPerformanceEvaluator(config)
    
    # 评估结果
    evaluation_results = {}
    
    # 1. 准确率评估
    print("\n1. 评估识别准确率...")
    accuracy_results = evaluator.evaluate_accuracy(matcher, test_data, extractor)
    evaluation_results['accuracy'] = accuracy_results
    
    # 2. 性能评估
    print("\n2. 评估系统性能...")
    all_images = []
    for images in test_data.values():
        all_images.extend(images[:2])  # 每个用户取2张图像
    
    performance_results = evaluator.evaluate_performance(extractor, all_images, num_runs=50)
    evaluation_results['performance'] = performance_results
    
    # 3. 鲁棒性评估
    print("\n3. 评估系统鲁棒性...")
    test_images = [images[0] for images in test_data.values()]  # 每个用户取1张图像
    user_ids = list(test_data.keys())
    
    # 先注册用户
    for user_id, images in test_data.items():
        features = []
        for img in images[:3]:  # 用前3张图像注册
            feature = extractor.extract_features(img)
            if feature is not None:
                features.append(feature)
        if features:
            matcher.register_palm(user_id, f"User {user_id}", features)
    
    robustness_results = evaluator.evaluate_robustness(matcher, extractor, test_images, user_ids)
    evaluation_results['robustness'] = robustness_results
    
    # 生成报告
    print("\n4. 生成评估报告...")
    report_path = Path(__file__).parent.parent / "evaluation_report.md"
    report_content = evaluator.generate_report(evaluation_results, str(report_path))
    
    print("\n=== 评估报告 ===")
    print(report_content)
    
    print("\n综合评估完成！")
    return evaluation_results


if __name__ == "__main__":
    # 运行单元测试
    print("运行单元测试...")
    unittest.main(argv=[''], exit=False, verbosity=2)
    
    print("\n" + "="*50)
    
    # 运行综合评估
    run_comprehensive_evaluation()