#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B掌纹识别系统

本系统基于昇腾310B平台构建高精度掌纹识别系统，包括：
- 掌纹图像数据采集
- 图像预处理和增强
- 深度学习特征提取
- 掌纹匹配和识别
- 昇腾310B推理部署

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

# 数据采集模块
from .data_collection import PalmCaptureSystem

# 图像预处理模块
from .preprocessing import ImageProcessor

# 特征提取模块
from .feature_extraction import (
    PalmNetBackbone,
    TripletLoss,
    TraditionalFeatureExtractor,
    FeatureExtractor,
    PalmTrainer
)

# 识别匹配模块
from .recognition import (
    FeatureDatabase,
    SimilarityCalculator,
    PalmMatcher
)

# 部署模块
from .deployment import (
    AscendModelConverter,
    AscendInferenceEngine,
    AscendInferenceService
)

__all__ = [
    # 数据采集
    'PalmCaptureSystem',
    
    # 图像预处理
    'ImageProcessor',
    
    # 特征提取
    'PalmNetBackbone',
    'TripletLoss',
    'TraditionalFeatureExtractor',
    'FeatureExtractor',
    'PalmTrainer',
    
    # 识别匹配
    'FeatureDatabase',
    'SimilarityCalculator',
    'PalmMatcher',
    
    # 部署
    'AscendModelConverter',
    'AscendInferenceEngine',
    'AscendInferenceService'
]

__version__ = '1.0.0'
__author__ = 'Ascend Team'
__description__ = '基于昇腾310B平台的高精度掌纹识别系统'