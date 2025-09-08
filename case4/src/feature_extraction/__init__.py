#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹特征提取模块

本模块提供掌纹特征提取的相关功能，包括：
- 深度学习特征提取网络
- 传统特征提取方法
- 特征融合和降维
- 模型训练和推理

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

from .feature_extractor import (
    PalmNetBackbone,
    TripletLoss,
    TraditionalFeatureExtractor,
    FeatureExtractor
)

from .train import (
    PalmDataset,
    TripletDataset,
    PalmTrainer
)

__all__ = [
    'PalmNetBackbone',
    'TripletLoss',
    'TraditionalFeatureExtractor',
    'FeatureExtractor',
    'PalmDataset',
    'TripletDataset',
    'PalmTrainer'
]

__version__ = '1.0.0'
__author__ = 'Ascend Team'