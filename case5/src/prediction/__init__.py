#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
趋势预测分析模块
提供时间序列预测、趋势分析和预测模型管理功能
"""

__version__ = "1.0.0"
__author__ = "Ascend310 Team"
__description__ = "趋势预测分析模块，支持多种预测算法和趋势分析方法"

# 核心组件导入
from .trend_predictor import (
    TrendPredictor,
    PredictionConfig,
    PredictionResult,
    TrendType,
    PredictionMethod
)

from .time_series_predictor import (
    TimeSeriesPredictor,
    TimeSeriesConfig,
    SeasonalityType,
    TrendComponent
)

from .ml_predictor import (
    MLPredictor,
    MLPredictionConfig,
    ModelType
)

from .prediction_manager import (
    PredictionManager,
    PredictionTask,
    TaskStatus
)

# 数据类型导入
from .data_types import (
    TimeSeriesData,
    PredictionPoint,
    TrendAnalysis,
    SeasonalPattern
)

# 工具函数导入
from .utils import (
    prepare_time_series_data,
    evaluate_prediction_accuracy,
    detect_seasonality,
    smooth_time_series
)

# 模块级配置
import logging
from loguru import logger

# 配置日志
logger.add(
    "logs/prediction.log",
    rotation="10 MB",
    retention="30 days",
    level="INFO",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}"
)

# 导出列表
__all__ = [
    # 核心类
    "TrendPredictor",
    "TimeSeriesPredictor", 
    "MLPredictor",
    "PredictionManager",
    
    # 配置类
    "PredictionConfig",
    "TimeSeriesConfig",
    "MLPredictionConfig",
    
    # 结果类
    "PredictionResult",
    "TimeSeriesData",
    "PredictionPoint",
    "TrendAnalysis",
    "SeasonalPattern",
    
    # 枚举类
    "TrendType",
    "PredictionMethod",
    "SeasonalityType",
    "TrendComponent",
    "ModelType",
    "TaskStatus",
    
    # 任务类
    "PredictionTask",
    
    # 工具函数
    "prepare_time_series_data",
    "evaluate_prediction_accuracy",
    "detect_seasonality",
    "smooth_time_series",
    
    # 便捷函数
    "create_default_predictor",
    "quick_predict"
]

# 便捷函数
def create_default_predictor(method: PredictionMethod = PredictionMethod.AUTO) -> TrendPredictor:
    """
    创建默认预测器
    
    Args:
        method: 预测方法
        
    Returns:
        TrendPredictor: 预测器实例
    """
    config = PredictionConfig(
        method=method,
        prediction_horizon=24,  # 预测24个时间点
        confidence_level=0.95,
        enable_seasonality=True,
        enable_trend=True
    )
    
    return TrendPredictor(config)

def quick_predict(data, horizon: int = 24, method: PredictionMethod = PredictionMethod.AUTO):
    """
    快速预测
    
    Args:
        data: 时间序列数据
        horizon: 预测时间范围
        method: 预测方法
        
    Returns:
        PredictionResult: 预测结果
    """
    predictor = create_default_predictor(method)
    
    # 准备数据
    if not isinstance(data, TimeSeriesData):
        ts_data = prepare_time_series_data(data)
    else:
        ts_data = data
    
    # 训练和预测
    predictor.fit(ts_data)
    return predictor.predict(horizon)

logger.info(f"趋势预测分析模块 v{__version__} 初始化完成")