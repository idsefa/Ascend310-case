import cv2
import numpy as np
from typing import List, Optional, Tuple
import yaml
import os
from loguru import logger

from ..detection.ascend_inference import AscendInference

class FeatureExtractor:
    """目标外观特征提取器"""
    
    def __init__(self, config_path: str):
        """
        初始化特征提取器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        
        # 初始化昇腾推理引擎
        self.inference_engine = AscendInference(config_path)
        
        # 加载特征提取模型
        model_path = self.config['ascend_config']['model']['feature_model']['path']
        if not os.path.isabs(model_path):
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            model_path = os.path.join(base_dir, model_path)
            
        self.inference_engine.load_model(model_path)
        
        # 模型参数
        self.input_size = tuple(self.config['tracking_config']['feature_extractor']['input_size'])
        self.feature_dim = self.config['tracking_config']['feature_extractor']['feature_dim']
        
        logger.info("特征提取器初始化完成")
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
            
    def extract_features(self, image: np.ndarray, bboxes: List[List[int]]) -> List[np.ndarray]:
        """
        提取多个目标的特征
        
        Args:
            image: 输入图像
            bboxes: 检测框列表 [[x1, y1, x2, y2], ...]
            
        Returns:
            特征向量列表
        """
        if not bboxes:
            return []
            
        try:
            # 裁剪目标区域
            crops = self._crop_targets(image, bboxes)
            
            # 预处理
            processed_crops = [self._preprocess_crop(crop) for crop in crops]
            
            # 批量推理
            features = []
            for processed_crop in processed_crops:
                feature = self._extract_single_feature(processed_crop)
                if feature is not None:
                    features.append(feature)
                else:
                    # 如果提取失败，使用零向量
                    features.append(np.zeros(self.feature_dim, dtype=np.float32))
                    
            return features
            
        except Exception as e:
            logger.error(f"特征提取失败: {e}")
            # 返回零向量
            return [np.zeros(self.feature_dim, dtype=np.float32) for _ in bboxes]
            
    def extract_single_feature(self, image: np.ndarray, bbox: List[int]) -> Optional[np.ndarray]:
        """
        提取单个目标的特征
        
        Args:
            image: 输入图像
            bbox: 检测框 [x1, y1, x2, y2]
            
        Returns:
            特征向量
        """
        features = self.extract_features(image, [bbox])
        return features[0] if features else None
        
    def _crop_targets(self, image: np.ndarray, bboxes: List[List[int]]) -> List[np.ndarray]:
        """
        裁剪目标区域
        
        Args:
            image: 输入图像
            bboxes: 检测框列表
            
        Returns:
            裁剪后的图像列表
        """
        crops = []
        h, w = image.shape[:2]
        
        for bbox in bboxes:
            x1, y1, x2, y2 = bbox
            
            # 限制在图像范围内
            x1 = max(0, min(x1, w))
            y1 = max(0, min(y1, h))
            x2 = max(0, min(x2, w))
            y2 = max(0, min(y2, h))
            
            # 检查有效性
            if x2 <= x1 or y2 <= y1:
                # 无效框，创建一个小的默认区域
                crop = np.zeros((64, 32, 3), dtype=np.uint8)
            else:
                crop = image[y1:y2, x1:x2]
                
            crops.append(crop)
            
        return crops
        
    def _preprocess_crop(self, crop: np.ndarray) -> np.ndarray:
        """
        预处理裁剪图像
        
        Args:
            crop: 裁剪图像
            
        Returns:
            预处理后的图像
        """
        # 调整尺寸
        resized = cv2.resize(crop, self.input_size, interpolation=cv2.INTER_LINEAR)
        
        # 转换为RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # 归一化到[0, 1]
        normalized = rgb.astype(np.float32) / 255.0
        
        # 标准化（使用ImageNet统计值）
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        standardized = (normalized - mean) / std
        
        # 转换为NCHW格式
        transposed = np.transpose(standardized, (2, 0, 1))
        batched = np.expand_dims(transposed, axis=0)
        
        return batched
        
    def _extract_single_feature(self, processed_crop: np.ndarray) -> Optional[np.ndarray]:
        """
        提取单个预处理图像的特征
        
        Args:
            processed_crop: 预处理后的图像
            
        Returns:
            特征向量
        """
        try:
            # 执行推理
            outputs = self.inference_engine.inference([processed_crop])
            
            if not outputs:
                return None
                
            # 获取特征向量
            feature = outputs[0].flatten()
            
            # L2归一化
            norm = np.linalg.norm(feature)
            if norm > 0:
                feature = feature / norm
            else:
                feature = np.zeros_like(feature)
                
            return feature.astype(np.float32)
            
        except Exception as e:
            logger.error(f"单个特征提取失败: {e}")
            return None
            
    def compute_distance_matrix(self, features1: List[np.ndarray], 
                               features2: List[np.ndarray]) -> np.ndarray:
        """
        计算特征距离矩阵
        
        Args:
            features1: 第一组特征
            features2: 第二组特征
            
        Returns:
            距离矩阵 [len(features1), len(features2)]
        """
        if not features1 or not features2:
            return np.empty((len(features1), len(features2)))
            
        # 转换为矩阵
        feat1_matrix = np.array(features1)
        feat2_matrix = np.array(features2)
        
        # 计算余弦距离矩阵
        # 余弦相似度 = A·B / (|A||B|)
        # 余弦距离 = 1 - 余弦相似度
        
        # 计算点积
        dot_product = np.dot(feat1_matrix, feat2_matrix.T)
        
        # 计算范数
        norm1 = np.linalg.norm(feat1_matrix, axis=1, keepdims=True)
        norm2 = np.linalg.norm(feat2_matrix, axis=1, keepdims=True)
        
        # 避免除零
        norm1 = np.maximum(norm1, 1e-8)
        norm2 = np.maximum(norm2, 1e-8)
        
        # 计算余弦相似度
        cosine_similarity = dot_product / (norm1 * norm2.T)
        
        # 转换为余弦距离
        cosine_distance = 1.0 - cosine_similarity
        
        # 限制在[0, 2]范围内
        cosine_distance = np.clip(cosine_distance, 0.0, 2.0)
        
        return cosine_distance
        
    def compute_pairwise_distance(self, feature1: np.ndarray, feature2: np.ndarray) -> float:
        """
        计算两个特征向量的距离
        
        Args:
            feature1: 特征向量1
            feature2: 特征向量2
            
        Returns:
            余弦距离
        """
        # 计算余弦相似度
        norm1 = np.linalg.norm(feature1)
        norm2 = np.linalg.norm(feature2)
        
        if norm1 == 0 or norm2 == 0:
            return 1.0  # 最大距离
            
        cosine_similarity = np.dot(feature1, feature2) / (norm1 * norm2)
        cosine_distance = 1.0 - cosine_similarity
        
        return np.clip(cosine_distance, 0.0, 2.0)
        
    def create_feature_gallery(self, features: List[np.ndarray], max_size: int = 100) -> np.ndarray:
        """
        创建特征库
        
        Args:
            features: 特征列表
            max_size: 最大特征库大小
            
        Returns:
            特征库矩阵
        """
        if not features:
            return np.empty((0, self.feature_dim))
            
        # 限制特征库大小
        if len(features) > max_size:
            features = features[-max_size:]
            
        return np.array(features)
        
    def update_feature_gallery(self, gallery: np.ndarray, new_feature: np.ndarray, 
                              max_size: int = 100) -> np.ndarray:
        """
        更新特征库
        
        Args:
            gallery: 当前特征库
            new_feature: 新特征
            max_size: 最大特征库大小
            
        Returns:
            更新后的特征库
        """
        if gallery.size == 0:
            return new_feature.reshape(1, -1)
            
        # 添加新特征
        updated_gallery = np.vstack([gallery, new_feature.reshape(1, -1)])
        
        # 限制大小
        if len(updated_gallery) > max_size:
            updated_gallery = updated_gallery[-max_size:]
            
        return updated_gallery
        
    def __del__(self):
        """析构函数"""
        if hasattr(self, 'inference_engine'):
            self.inference_engine.cleanup()
            
    def cleanup(self):
        """清理资源"""
        if hasattr(self, 'inference_engine'):
            self.inference_engine.cleanup()
        logger.info("特征提取器资源清理完成")