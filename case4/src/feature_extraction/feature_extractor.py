#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹特征提取模块

本模块实现掌纹特征提取功能，包括：
- 深度学习特征提取网络
- 传统特征提取方法
- 特征融合
- 模型训练和推理

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as models
import torchvision.transforms as transforms
import numpy as np
import cv2
from typing import Optional, Tuple, List, Dict
from loguru import logger
from pathlib import Path
import pickle
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


class PalmNetBackbone(nn.Module):
    """
    掌纹特征提取主干网络
    
    基于ResNet架构，针对掌纹识别进行优化
    """
    
    def __init__(self, backbone_name: str = 'resnet50', feature_dim: int = 512, pretrained: bool = True):
        """
        初始化主干网络
        
        Args:
            backbone_name: 主干网络名称
            feature_dim: 特征维度
            pretrained: 是否使用预训练权重
        """
        super(PalmNetBackbone, self).__init__()
        
        self.feature_dim = feature_dim
        
        # 加载预训练模型
        if backbone_name == 'resnet50':
            self.backbone = models.resnet50(pretrained=pretrained)
            backbone_dim = 2048
        elif backbone_name == 'resnet34':
            self.backbone = models.resnet34(pretrained=pretrained)
            backbone_dim = 512
        elif backbone_name == 'resnet18':
            self.backbone = models.resnet18(pretrained=pretrained)
            backbone_dim = 512
        else:
            raise ValueError(f"不支持的主干网络: {backbone_name}")
        
        # 移除最后的分类层
        self.backbone = nn.Sequential(*list(self.backbone.children())[:-1])
        
        # 添加特征投影层
        self.feature_projection = nn.Sequential(
            nn.Linear(backbone_dim, feature_dim * 2),
            nn.BatchNorm1d(feature_dim * 2),
            nn.ReLU(inplace=True),
            nn.Dropout(0.5),
            nn.Linear(feature_dim * 2, feature_dim),
            nn.BatchNorm1d(feature_dim)
        )
        
        # 注意力机制
        self.attention = nn.Sequential(
            nn.Linear(backbone_dim, backbone_dim // 16),
            nn.ReLU(inplace=True),
            nn.Linear(backbone_dim // 16, backbone_dim),
            nn.Sigmoid()
        )
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        前向传播
        
        Args:
            x: 输入图像张量 [B, C, H, W]
            
        Returns:
            特征向量 [B, feature_dim]
        """
        # 主干网络特征提取
        features = self.backbone(x)  # [B, backbone_dim, 1, 1]
        features = features.view(features.size(0), -1)  # [B, backbone_dim]
        
        # 注意力机制
        attention_weights = self.attention(features)
        features = features * attention_weights
        
        # 特征投影
        output_features = self.feature_projection(features)
        
        # L2归一化
        output_features = F.normalize(output_features, p=2, dim=1)
        
        return output_features


class TripletLoss(nn.Module):
    """
    三元组损失函数
    
    用于学习具有判别性的特征表示
    """
    
    def __init__(self, margin: float = 0.3):
        """
        初始化三元组损失
        
        Args:
            margin: 边界值
        """
        super(TripletLoss, self).__init__()
        self.margin = margin
    
    def forward(self, anchor: torch.Tensor, positive: torch.Tensor, negative: torch.Tensor) -> torch.Tensor:
        """
        计算三元组损失
        
        Args:
            anchor: 锚点样本
            positive: 正样本
            negative: 负样本
            
        Returns:
            损失值
        """
        # 计算距离
        pos_dist = F.pairwise_distance(anchor, positive, p=2)
        neg_dist = F.pairwise_distance(anchor, negative, p=2)
        
        # 三元组损失
        loss = F.relu(pos_dist - neg_dist + self.margin)
        
        return loss.mean()


class TraditionalFeatureExtractor:
    """
    传统特征提取器
    
    实现基于传统计算机视觉的特征提取方法
    """
    
    def __init__(self):
        """初始化传统特征提取器"""
        self.lbp_radius = 3
        self.lbp_n_points = 24
        self.hog_orientations = 9
        self.hog_pixels_per_cell = (8, 8)
        self.hog_cells_per_block = (2, 2)
    
    def extract_lbp_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取LBP（局部二值模式）特征
        
        Args:
            image: 输入图像
            
        Returns:
            LBP特征向量
        """
        from skimage.feature import local_binary_pattern
        
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 计算LBP
        lbp = local_binary_pattern(gray, self.lbp_n_points, self.lbp_radius, method='uniform')
        
        # 计算直方图
        hist, _ = np.histogram(lbp.ravel(), bins=self.lbp_n_points + 2, 
                             range=(0, self.lbp_n_points + 2))
        
        # 归一化
        hist = hist.astype(np.float32)
        hist /= (hist.sum() + 1e-7)
        
        return hist
    
    def extract_hog_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取HOG（方向梯度直方图）特征
        
        Args:
            image: 输入图像
            
        Returns:
            HOG特征向量
        """
        from skimage.feature import hog
        
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 计算HOG特征
        features = hog(gray, 
                      orientations=self.hog_orientations,
                      pixels_per_cell=self.hog_pixels_per_cell,
                      cells_per_block=self.hog_cells_per_block,
                      block_norm='L2-Hys',
                      visualize=False,
                      feature_vector=True)
        
        return features.astype(np.float32)
    
    def extract_gabor_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取Gabor滤波器特征
        
        Args:
            image: 输入图像
            
        Returns:
            Gabor特征向量
        """
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        features = []
        
        # 多尺度多方向Gabor滤波
        for theta in range(0, 180, 30):  # 6个方向
            for frequency in [0.1, 0.3, 0.5]:  # 3个频率
                kernel = cv2.getGaborKernel((21, 21), 3, np.radians(theta), 
                                          2*np.pi*frequency, 0.5, 0, ktype=cv2.CV_32F)
                filtered = cv2.filter2D(gray, cv2.CV_8UC3, kernel)
                
                # 统计特征
                features.extend([
                    np.mean(filtered),
                    np.std(filtered),
                    np.max(filtered),
                    np.min(filtered)
                ])
        
        return np.array(features, dtype=np.float32)
    
    def extract_combined_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取组合特征
        
        Args:
            image: 输入图像
            
        Returns:
            组合特征向量
        """
        # 提取各种特征
        lbp_features = self.extract_lbp_features(image)
        hog_features = self.extract_hog_features(image)
        gabor_features = self.extract_gabor_features(image)
        
        # 特征拼接
        combined_features = np.concatenate([lbp_features, hog_features, gabor_features])
        
        return combined_features


class FeatureExtractor:
    """
    特征提取器主类
    
    整合深度学习和传统方法的特征提取
    """
    
    def __init__(self, config: dict):
        """
        初始化特征提取器
        
        Args:
            config: 系统配置字典
        """
        self.config = config
        self.model_config = config.get('model', {})
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 初始化深度学习模型
        self._init_deep_model()
        
        # 初始化传统特征提取器
        self.traditional_extractor = TraditionalFeatureExtractor()
        
        # 图像预处理
        self.transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                               std=[0.229, 0.224, 0.225])
        ])
        
        # 特征降维器
        self.pca = None
        self.scaler = None
        
        logger.info(f"特征提取器初始化完成，设备: {self.device}")
    
    def _init_deep_model(self):
        """初始化深度学习模型"""
        backbone_name = self.model_config.get('backbone', 'resnet50')
        feature_dim = self.model_config.get('feature_dim', 512)
        pretrained = self.model_config.get('pretrained', True)
        
        self.model = PalmNetBackbone(backbone_name, feature_dim, pretrained)
        self.model.to(self.device)
        self.model.eval()
        
        # 尝试加载预训练权重
        checkpoint_path = Path(self.model_config.get('checkpoint_path', 'models/trained'))
        model_file = checkpoint_path / 'palm_feature_extractor.pth'
        
        if model_file.exists():
            try:
                checkpoint = torch.load(model_file, map_location=self.device)
                self.model.load_state_dict(checkpoint['model_state_dict'])
                logger.info(f"加载预训练模型: {model_file}")
            except Exception as e:
                logger.warning(f"加载预训练模型失败: {e}")
    
    def extract(self, image: np.ndarray, method: str = 'deep') -> np.ndarray:
        """
        提取特征
        
        Args:
            image: 输入图像
            method: 提取方法 ('deep', 'traditional', 'combined')
            
        Returns:
            特征向量
        """
        if image is None:
            logger.error("输入图像为空")
            return None
        
        try:
            if method == 'deep':
                return self._extract_deep_features(image)
            elif method == 'traditional':
                return self._extract_traditional_features(image)
            elif method == 'combined':
                return self._extract_combined_features(image)
            else:
                logger.error(f"未知的特征提取方法: {method}")
                return None
                
        except Exception as e:
            logger.error(f"特征提取失败: {e}")
            return None
    
    def _extract_deep_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取深度学习特征
        
        Args:
            image: 输入图像
            
        Returns:
            深度特征向量
        """
        # 预处理图像
        if len(image.shape) == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
        elif image.shape[2] == 4:
            image = cv2.cvtColor(image, cv2.COLOR_BGRA2RGB)
        elif image.shape[2] == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # 数据类型转换
        if image.dtype != np.uint8:
            image = (image * 255).astype(np.uint8)
        
        # 应用变换
        input_tensor = self.transform(image).unsqueeze(0).to(self.device)
        
        # 特征提取
        with torch.no_grad():
            features = self.model(input_tensor)
            features = features.cpu().numpy().flatten()
        
        return features
    
    def _extract_traditional_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取传统特征
        
        Args:
            image: 输入图像
            
        Returns:
            传统特征向量
        """
        return self.traditional_extractor.extract_combined_features(image)
    
    def _extract_combined_features(self, image: np.ndarray) -> np.ndarray:
        """
        提取组合特征
        
        Args:
            image: 输入图像
            
        Returns:
            组合特征向量
        """
        # 提取深度特征和传统特征
        deep_features = self._extract_deep_features(image)
        traditional_features = self._extract_traditional_features(image)
        
        # 特征拼接
        combined_features = np.concatenate([deep_features, traditional_features])
        
        # 特征降维（如果已训练）
        if self.pca is not None and self.scaler is not None:
            combined_features = self.scaler.transform(combined_features.reshape(1, -1))
            combined_features = self.pca.transform(combined_features)
            combined_features = combined_features.flatten()
        
        return combined_features
    
    def train_feature_reducer(self, features_list: List[np.ndarray], 
                            target_dim: int = 256) -> bool:
        """
        训练特征降维器
        
        Args:
            features_list: 特征列表
            target_dim: 目标维度
            
        Returns:
            是否训练成功
        """
        try:
            if len(features_list) == 0:
                logger.error("特征列表为空")
                return False
            
            # 堆叠特征
            features_matrix = np.vstack(features_list)
            
            # 标准化
            self.scaler = StandardScaler()
            features_scaled = self.scaler.fit_transform(features_matrix)
            
            # PCA降维
            self.pca = PCA(n_components=target_dim)
            self.pca.fit(features_scaled)
            
            # 保存降维器
            reducer_path = Path(self.model_config.get('checkpoint_path', 'models/trained'))
            reducer_path.mkdir(parents=True, exist_ok=True)
            
            with open(reducer_path / 'feature_reducer.pkl', 'wb') as f:
                pickle.dump({
                    'scaler': self.scaler,
                    'pca': self.pca
                }, f)
            
            logger.info(f"特征降维器训练完成，目标维度: {target_dim}")
            logger.info(f"解释方差比: {self.pca.explained_variance_ratio_.sum():.3f}")
            
            return True
            
        except Exception as e:
            logger.error(f"特征降维器训练失败: {e}")
            return False
    
    def load_feature_reducer(self) -> bool:
        """
        加载特征降维器
        
        Returns:
            是否加载成功
        """
        try:
            reducer_path = Path(self.model_config.get('checkpoint_path', 'models/trained'))
            reducer_file = reducer_path / 'feature_reducer.pkl'
            
            if reducer_file.exists():
                with open(reducer_file, 'rb') as f:
                    reducer_data = pickle.load(f)
                    self.scaler = reducer_data['scaler']
                    self.pca = reducer_data['pca']
                
                logger.info(f"特征降维器加载成功: {reducer_file}")
                return True
            else:
                logger.warning(f"特征降维器文件不存在: {reducer_file}")
                return False
                
        except Exception as e:
            logger.error(f"特征降维器加载失败: {e}")
            return False
    
    def batch_extract(self, images: List[np.ndarray], 
                     method: str = 'deep') -> List[np.ndarray]:
        """
        批量特征提取
        
        Args:
            images: 图像列表
            method: 提取方法
            
        Returns:
            特征列表
        """
        features_list = []
        
        for i, image in enumerate(images):
            logger.debug(f"提取第 {i+1}/{len(images)} 张图像的特征")
            features = self.extract(image, method)
            if features is not None:
                features_list.append(features)
            else:
                logger.warning(f"第 {i+1} 张图像特征提取失败")
        
        logger.info(f"批量特征提取完成，成功提取 {len(features_list)}/{len(images)} 个特征")
        return features_list
    
    def save_model(self, save_path: str) -> bool:
        """
        保存模型
        
        Args:
            save_path: 保存路径
            
        Returns:
            是否保存成功
        """
        try:
            save_path = Path(save_path)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            
            torch.save({
                'model_state_dict': self.model.state_dict(),
                'config': self.model_config
            }, save_path)
            
            logger.info(f"模型已保存: {save_path}")
            return True
            
        except Exception as e:
            logger.error(f"模型保存失败: {e}")
            return False
    
    def is_ready(self) -> bool:
        """
        检查特征提取器是否就绪
        
        Returns:
            是否就绪
        """
        return self.model is not None
    
    def get_feature_info(self) -> dict:
        """
        获取特征信息
        
        Returns:
            特征信息字典
        """
        info = {
            'model_type': self.model_config.get('backbone', 'resnet50'),
            'feature_dim': self.model_config.get('feature_dim', 512),
            'device': str(self.device),
            'has_reducer': self.pca is not None and self.scaler is not None
        }
        
        if info['has_reducer']:
            info['reduced_dim'] = self.pca.n_components_
            info['explained_variance'] = float(self.pca.explained_variance_ratio_.sum())
        
        return info


if __name__ == "__main__":
    # 测试代码
    import yaml
    
    # 加载配置
    with open("../../config/config.yaml", 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 创建特征提取器
    extractor = FeatureExtractor(config)
    
    # 测试特征提取
    test_image = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
    
    print("开始测试特征提取...")
    
    # 测试深度特征
    deep_features = extractor.extract(test_image, method='deep')
    if deep_features is not None:
        print(f"深度特征提取成功，维度: {deep_features.shape}")
    
    # 测试传统特征
    traditional_features = extractor.extract(test_image, method='traditional')
    if traditional_features is not None:
        print(f"传统特征提取成功，维度: {traditional_features.shape}")
    
    # 获取特征信息
    info = extractor.get_feature_info()
    print(f"特征提取器信息: {info}")