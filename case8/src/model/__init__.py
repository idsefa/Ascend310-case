#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势识别模型模块
包含深度学习模型定义、训练器和相关工具
"""

from .gesture_model import (
    GestureRecognitionModel,
    GestureModelConfig,
    SpatialFeatureExtractor,
    TemporalFeatureExtractor,
    StaticGestureClassifier,
    DynamicGestureClassifier,
    create_model
)

from .trainer import (
    GestureTrainer,
    GestureLoss,
    MetricsCalculator
)

__all__ = [
    'GestureRecognitionModel',
    'GestureModelConfig',
    'SpatialFeatureExtractor',
    'TemporalFeatureExtractor',
    'StaticGestureClassifier',
    'DynamicGestureClassifier',
    'create_model',
    'GestureTrainer',
    'GestureLoss',
    'MetricsCalculator'
]

__version__ = '1.0.0'
__author__ = 'Ascend310B Gesture Recognition Team'
__description__ = '基于昇腾310B平台的手势识别深度学习模型'