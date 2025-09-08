#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹识别模块

本模块提供掌纹识别和匹配的相关功能，包括：
- 特征匹配算法
- 相似度计算
- 身份识别和验证
- 特征数据库管理

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

from .matcher import (
    FeatureDatabase,
    SimilarityCalculator,
    PalmMatcher
)

__all__ = [
    'FeatureDatabase',
    'SimilarityCalculator',
    'PalmMatcher'
]

__version__ = '1.0.0'
__author__ = 'Ascend Team'