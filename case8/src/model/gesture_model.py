#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势识别深度学习模型
实现CNN+LSTM混合架构用于静态和动态手势识别
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging

class SpatialFeatureExtractor(nn.Module):
    """空间特征提取器 - CNN部分"""
    
    def __init__(self, input_dim: int = 63, hidden_dims: List[int] = [128, 256, 512]):
        """
        初始化空间特征提取器
        
        Args:
            input_dim: 输入维度 (21个关键点 * 3个坐标 = 63)
            hidden_dims: 隐藏层维度列表
        """
        super(SpatialFeatureExtractor, self).__init__()
        
        self.input_dim = input_dim
        self.hidden_dims = hidden_dims
        
        # 构建全连接层
        layers = []
        prev_dim = input_dim
        
        for hidden_dim in hidden_dims:
            layers.extend([
                nn.Linear(prev_dim, hidden_dim),
                nn.BatchNorm1d(hidden_dim),
                nn.ReLU(inplace=True),
                nn.Dropout(0.3)
            ])
            prev_dim = hidden_dim
        
        self.feature_extractor = nn.Sequential(*layers)
        
        # 输出维度
        self.output_dim = hidden_dims[-1]
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        前向传播
        
        Args:
            x: 输入张量 (batch_size, input_dim)
            
        Returns:
            torch.Tensor: 特征张量 (batch_size, output_dim)
        """
        return self.feature_extractor(x)

class TemporalFeatureExtractor(nn.Module):
    """时序特征提取器 - LSTM部分"""
    
    def __init__(self, 
                 input_dim: int = 512,
                 hidden_dim: int = 256,
                 num_layers: int = 2,
                 bidirectional: bool = True):
        """
        初始化时序特征提取器
        
        Args:
            input_dim: 输入特征维度
            hidden_dim: LSTM隐藏层维度
            num_layers: LSTM层数
            bidirectional: 是否使用双向LSTM
        """
        super(TemporalFeatureExtractor, self).__init__()
        
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.bidirectional = bidirectional
        
        # LSTM层
        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=bidirectional,
            dropout=0.3 if num_layers > 1 else 0
        )
        
        # 输出维度
        self.output_dim = hidden_dim * (2 if bidirectional else 1)
        
        # 注意力机制
        self.attention = nn.MultiheadAttention(
            embed_dim=self.output_dim,
            num_heads=8,
            dropout=0.1,
            batch_first=True
        )
        
        # 层归一化
        self.layer_norm = nn.LayerNorm(self.output_dim)
    
    def forward(self, x: torch.Tensor, lengths: Optional[torch.Tensor] = None) -> torch.Tensor:
        """
        前向传播
        
        Args:
            x: 输入张量 (batch_size, seq_len, input_dim)
            lengths: 序列长度 (batch_size,)
            
        Returns:
            torch.Tensor: 时序特征 (batch_size, output_dim)
        """
        batch_size, seq_len, _ = x.shape
        
        # LSTM前向传播
        if lengths is not None:
            # 打包序列以处理变长序列
            packed_x = nn.utils.rnn.pack_padded_sequence(
                x, lengths.cpu(), batch_first=True, enforce_sorted=False
            )
            packed_output, (hidden, cell) = self.lstm(packed_x)
            lstm_output, _ = nn.utils.rnn.pad_packed_sequence(
                packed_output, batch_first=True
            )
        else:
            lstm_output, (hidden, cell) = self.lstm(x)
        
        # 应用注意力机制
        attn_output, attn_weights = self.attention(
            lstm_output, lstm_output, lstm_output
        )
        
        # 残差连接和层归一化
        output = self.layer_norm(lstm_output + attn_output)
        
        # 全局平均池化
        if lengths is not None:
            # 根据实际长度进行掩码平均
            mask = torch.arange(seq_len, device=x.device).expand(
                batch_size, seq_len
            ) < lengths.unsqueeze(1)
            mask = mask.unsqueeze(-1).float()
            
            masked_output = output * mask
            pooled_output = masked_output.sum(dim=1) / lengths.unsqueeze(1).float()
        else:
            pooled_output = output.mean(dim=1)
        
        return pooled_output

class StaticGestureClassifier(nn.Module):
    """静态手势分类器"""
    
    def __init__(self, 
                 input_dim: int = 512,
                 num_classes: int = 10,
                 hidden_dims: List[int] = [256, 128]):
        """
        初始化静态手势分类器
        
        Args:
            input_dim: 输入特征维度
            num_classes: 手势类别数
            hidden_dims: 隐藏层维度列表
        """
        super(StaticGestureClassifier, self).__init__()
        
        layers = []
        prev_dim = input_dim
        
        for hidden_dim in hidden_dims:
            layers.extend([
                nn.Linear(prev_dim, hidden_dim),
                nn.BatchNorm1d(hidden_dim),
                nn.ReLU(inplace=True),
                nn.Dropout(0.5)
            ])
            prev_dim = hidden_dim
        
        # 输出层
        layers.append(nn.Linear(prev_dim, num_classes))
        
        self.classifier = nn.Sequential(*layers)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        前向传播
        
        Args:
            x: 输入特征 (batch_size, input_dim)
            
        Returns:
            torch.Tensor: 分类logits (batch_size, num_classes)
        """
        return self.classifier(x)

class DynamicGestureClassifier(nn.Module):
    """动态手势分类器"""
    
    def __init__(self, 
                 input_dim: int = 512,
                 num_classes: int = 5,
                 hidden_dims: List[int] = [256, 128]):
        """
        初始化动态手势分类器
        
        Args:
            input_dim: 输入特征维度
            num_classes: 手势类别数
            hidden_dims: 隐藏层维度列表
        """
        super(DynamicGestureClassifier, self).__init__()
        
        layers = []
        prev_dim = input_dim
        
        for hidden_dim in hidden_dims:
            layers.extend([
                nn.Linear(prev_dim, hidden_dim),
                nn.BatchNorm1d(hidden_dim),
                nn.ReLU(inplace=True),
                nn.Dropout(0.5)
            ])
            prev_dim = hidden_dim
        
        # 输出层
        layers.append(nn.Linear(prev_dim, num_classes))
        
        self.classifier = nn.Sequential(*layers)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        前向传播
        
        Args:
            x: 输入特征 (batch_size, input_dim)
            
        Returns:
            torch.Tensor: 分类logits (batch_size, num_classes)
        """
        return self.classifier(x)

class GestureRecognitionModel(nn.Module):
    """手势识别主模型"""
    
    def __init__(self, 
                 input_dim: int = 63,
                 static_classes: int = 10,
                 dynamic_classes: int = 5,
                 spatial_hidden_dims: List[int] = [128, 256, 512],
                 temporal_hidden_dim: int = 256,
                 temporal_layers: int = 2):
        """
        初始化手势识别模型
        
        Args:
            input_dim: 输入维度 (21个关键点 * 3个坐标)
            static_classes: 静态手势类别数
            dynamic_classes: 动态手势类别数
            spatial_hidden_dims: 空间特征提取器隐藏层维度
            temporal_hidden_dim: 时序特征提取器隐藏层维度
            temporal_layers: LSTM层数
        """
        super(GestureRecognitionModel, self).__init__()
        
        self.input_dim = input_dim
        self.static_classes = static_classes
        self.dynamic_classes = dynamic_classes
        
        # 空间特征提取器
        self.spatial_extractor = SpatialFeatureExtractor(
            input_dim=input_dim,
            hidden_dims=spatial_hidden_dims
        )
        
        # 时序特征提取器
        self.temporal_extractor = TemporalFeatureExtractor(
            input_dim=self.spatial_extractor.output_dim,
            hidden_dim=temporal_hidden_dim,
            num_layers=temporal_layers,
            bidirectional=True
        )
        
        # 静态手势分类器
        self.static_classifier = StaticGestureClassifier(
            input_dim=self.spatial_extractor.output_dim,
            num_classes=static_classes
        )
        
        # 动态手势分类器
        self.dynamic_classifier = DynamicGestureClassifier(
            input_dim=self.temporal_extractor.output_dim,
            num_classes=dynamic_classes
        )
        
        # 手势类型分类器 (静态/动态)
        self.gesture_type_classifier = nn.Sequential(
            nn.Linear(self.temporal_extractor.output_dim, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(128, 2)  # 0: 静态, 1: 动态
        )
    
    def forward(self, x: torch.Tensor, lengths: Optional[torch.Tensor] = None) -> Dict[str, torch.Tensor]:
        """
        前向传播
        
        Args:
            x: 输入张量 (batch_size, seq_len, input_dim)
            lengths: 序列长度 (batch_size,)
            
        Returns:
            Dict: 包含各种预测结果的字典
        """
        batch_size, seq_len, _ = x.shape
        
        # 重塑输入以进行空间特征提取
        x_reshaped = x.view(-1, self.input_dim)  # (batch_size * seq_len, input_dim)
        
        # 提取空间特征
        spatial_features = self.spatial_extractor(x_reshaped)  # (batch_size * seq_len, spatial_dim)
        spatial_features = spatial_features.view(batch_size, seq_len, -1)  # (batch_size, seq_len, spatial_dim)
        
        # 提取时序特征
        temporal_features = self.temporal_extractor(spatial_features, lengths)  # (batch_size, temporal_dim)
        
        # 静态手势分类 (使用最后一帧的空间特征)
        if lengths is not None:
            last_frame_indices = lengths - 1
            last_spatial_features = spatial_features[torch.arange(batch_size), last_frame_indices]
        else:
            last_spatial_features = spatial_features[:, -1, :]  # 使用最后一帧
        
        static_logits = self.static_classifier(last_spatial_features)
        
        # 动态手势分类
        dynamic_logits = self.dynamic_classifier(temporal_features)
        
        # 手势类型分类
        gesture_type_logits = self.gesture_type_classifier(temporal_features)
        
        return {
            'static_logits': static_logits,
            'dynamic_logits': dynamic_logits,
            'gesture_type_logits': gesture_type_logits,
            'spatial_features': spatial_features,
            'temporal_features': temporal_features
        }
    
    def predict(self, x: torch.Tensor, lengths: Optional[torch.Tensor] = None) -> Dict[str, torch.Tensor]:
        """
        预测手势
        
        Args:
            x: 输入张量
            lengths: 序列长度
            
        Returns:
            Dict: 预测结果
        """
        self.eval()
        with torch.no_grad():
            outputs = self.forward(x, lengths)
            
            # 计算概率
            static_probs = F.softmax(outputs['static_logits'], dim=1)
            dynamic_probs = F.softmax(outputs['dynamic_logits'], dim=1)
            gesture_type_probs = F.softmax(outputs['gesture_type_logits'], dim=1)
            
            # 获取预测类别
            static_preds = torch.argmax(static_probs, dim=1)
            dynamic_preds = torch.argmax(dynamic_probs, dim=1)
            gesture_type_preds = torch.argmax(gesture_type_probs, dim=1)
            
            return {
                'static_predictions': static_preds,
                'dynamic_predictions': dynamic_preds,
                'gesture_type_predictions': gesture_type_preds,
                'static_probabilities': static_probs,
                'dynamic_probabilities': dynamic_probs,
                'gesture_type_probabilities': gesture_type_probs
            }

class GestureModelConfig:
    """模型配置类"""
    
    def __init__(self):
        # 模型参数
        self.input_dim = 63  # 21个关键点 * 3个坐标
        self.static_classes = 10  # 静态手势类别数
        self.dynamic_classes = 5  # 动态手势类别数
        
        # 网络架构参数
        self.spatial_hidden_dims = [128, 256, 512]
        self.temporal_hidden_dim = 256
        self.temporal_layers = 2
        
        # 训练参数
        self.learning_rate = 0.001
        self.batch_size = 32
        self.num_epochs = 100
        self.weight_decay = 1e-4
        
        # 数据参数
        self.max_sequence_length = 30
        self.min_sequence_length = 5
        
        # 静态手势类别映射
        self.static_gesture_names = [
            'thumbs_up', 'thumbs_down', 'stop', 'ok', 'victory',
            'point_up', 'point_down', 'point_left', 'point_right', 'fist'
        ]
        
        # 动态手势类别映射
        self.dynamic_gesture_names = [
            'wave', 'swipe_left', 'swipe_right', 'zoom_in', 'zoom_out'
        ]
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'input_dim': self.input_dim,
            'static_classes': self.static_classes,
            'dynamic_classes': self.dynamic_classes,
            'spatial_hidden_dims': self.spatial_hidden_dims,
            'temporal_hidden_dim': self.temporal_hidden_dim,
            'temporal_layers': self.temporal_layers,
            'learning_rate': self.learning_rate,
            'batch_size': self.batch_size,
            'num_epochs': self.num_epochs,
            'weight_decay': self.weight_decay,
            'max_sequence_length': self.max_sequence_length,
            'min_sequence_length': self.min_sequence_length,
            'static_gesture_names': self.static_gesture_names,
            'dynamic_gesture_names': self.dynamic_gesture_names
        }
    
    @classmethod
    def from_dict(cls, config_dict: Dict):
        """从字典创建配置"""
        config = cls()
        for key, value in config_dict.items():
            if hasattr(config, key):
                setattr(config, key, value)
        return config

def create_model(config: GestureModelConfig) -> GestureRecognitionModel:
    """创建手势识别模型"""
    model = GestureRecognitionModel(
        input_dim=config.input_dim,
        static_classes=config.static_classes,
        dynamic_classes=config.dynamic_classes,
        spatial_hidden_dims=config.spatial_hidden_dims,
        temporal_hidden_dim=config.temporal_hidden_dim,
        temporal_layers=config.temporal_layers
    )
    return model

if __name__ == "__main__":
    # 测试模型
    config = GestureModelConfig()
    model = create_model(config)
    
    # 创建测试数据
    batch_size = 4
    seq_len = 20
    input_dim = 63
    
    x = torch.randn(batch_size, seq_len, input_dim)
    lengths = torch.tensor([20, 15, 18, 12])
    
    print(f"输入形状: {x.shape}")
    print(f"序列长度: {lengths}")
    
    # 前向传播
    outputs = model(x, lengths)
    
    print("\n模型输出:")
    for key, value in outputs.items():
        print(f"{key}: {value.shape}")
    
    # 预测
    predictions = model.predict(x, lengths)
    
    print("\n预测结果:")
    for key, value in predictions.items():
        print(f"{key}: {value.shape if hasattr(value, 'shape') else value}")
    
    # 计算模型参数数量
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    
    print(f"\n模型参数统计:")
    print(f"总参数数: {total_params:,}")
    print(f"可训练参数数: {trainable_params:,}")