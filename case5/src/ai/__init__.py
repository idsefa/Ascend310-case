#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI算法处理模块
集成昇腾310B推理能力，提供智能数据分析功能
"""

from .ai_engine import AIEngine
from .inference_engine import InferenceEngine
from .model_manager import ModelManager
from .data_preprocessor import DataPreprocessor
from .feature_extractor import FeatureExtractor
from .anomaly_detector import AnomalyDetector
from .trend_predictor import TrendPredictor

__all__ = [
    "AIEngine",
    "InferenceEngine", 
    "ModelManager",
    "DataPreprocessor",
    "FeatureExtractor",
    "AnomalyDetector",
    "TrendPredictor"
]

__version__ = "1.0.0"
__author__ = "Ascend310B Team"
__description__ = "AI算法处理引擎，基于昇腾310B平台的边缘AI推理能力"