#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
异常检测模块
实现多种异常检测算法，包括统计方法、机器学习方法和深度学习方法
"""

__version__ = "1.0.0"
__author__ = "Ascend310B Team"
__description__ = "智能异常检测模块，支持实时异常检测和预警"

# 核心组件
from .anomaly_detector import AnomalyDetector
from .statistical_detector import StatisticalDetector
from .ml_detector import MLDetector
from .ensemble_detector import EnsembleDetector
from .threshold_detector import ThresholdDetector

# 配置和数据类
from .anomaly_detector import (
    AnomalyDetectionConfig,
    AnomalyResult,
    AnomalyType,
    DetectionMethod,
    AnomalySeverity
)

# 导出的主要类和函数
__all__ = [
    # 核心检测器
    "AnomalyDetector",
    "StatisticalDetector", 
    "MLDetector",
    "EnsembleDetector",
    "ThresholdDetector",
    
    # 配置和数据类
    "AnomalyDetectionConfig",
    "AnomalyResult",
    "AnomalyType",
    "DetectionMethod",
    "AnomalySeverity",
    
    # 版本信息
    "__version__",
    "__author__",
    "__description__"
]

# 模块级日志配置
import logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 创建默认的异常检测器实例
def create_default_detector(config=None):
    """
    创建默认的异常检测器
    
    Args:
        config: 可选的配置对象
        
    Returns:
        AnomalyDetector: 异常检测器实例
    """
    if config is None:
        config = AnomalyDetectionConfig()
    return AnomalyDetector(config)

# 快速检测函数
def quick_detect(data, method="statistical", **kwargs):
    """
    快速异常检测
    
    Args:
        data: 输入数据
        method: 检测方法
        **kwargs: 其他参数
        
    Returns:
        AnomalyResult: 检测结果
    """
    config = AnomalyDetectionConfig(method=DetectionMethod(method), **kwargs)
    detector = AnomalyDetector(config)
    return detector.detect(data)