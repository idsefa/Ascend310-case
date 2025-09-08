#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据处理模块
负责实时数据预处理、特征提取、数据流管理和数据质量控制
"""

__version__ = "1.0.0"
__author__ = "Ascend310B Team"
__description__ = "智能数据采集与分析系统 - 数据处理模块"

# 导入核心组件
from .data_processor import DataProcessor
from .stream_processor import StreamProcessor
from .feature_extractor import FeatureExtractor
from .data_quality_controller import DataQualityController
from .data_buffer import DataBuffer
from .data_aggregator import DataAggregator

# 导入配置和工具
from .config import (
    ProcessingConfig,
    StreamConfig,
    QualityConfig,
    BufferConfig
)

# 导入数据类型
from .types import (
    ProcessedData,
    StreamData,
    QualityMetrics,
    ProcessingResult
)

# 导出所有公共接口
__all__ = [
    # 核心处理器
    "DataProcessor",
    "StreamProcessor", 
    "FeatureExtractor",
    "DataQualityController",
    "DataBuffer",
    "DataAggregator",
    
    # 配置类
    "ProcessingConfig",
    "StreamConfig",
    "QualityConfig",
    "BufferConfig",
    
    # 数据类型
    "ProcessedData",
    "StreamData",
    "QualityMetrics",
    "ProcessingResult",
    
    # 版本信息
    "__version__",
    "__author__",
    "__description__"
]

# 模块级别的日志配置
import logging
logger = logging.getLogger(__name__)
logger.info(f"数据处理模块 v{__version__} 已加载")