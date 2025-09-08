#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
工具模块
提供数据集处理、配置管理、日志记录等辅助功能

主要功能:
- 数据集收集和标注
- 数据预处理和增强
- 配置文件管理
- 日志系统
- 性能监控
"""

from .dataset_processor import (
    DatasetCollector,
    DatasetAnnotator,
    DatasetPreprocessor
)

from .config_manager import (
    CameraConfig,
    ModelConfig,
    InferenceConfig,
    ControlConfig,
    LoggingConfig,
    PerformanceConfig,
    UIConfig,
    SystemConfig,
    ConfigManager
)

from .logger import (
    LogLevel,
    LogCategory,
    LogEntry,
    PerformanceLogger,
    GestureLogger,
    get_logger,
    setup_logging,
    log_performance
)

__all__ = [
    # 数据集处理
    'DatasetCollector',
    'DatasetAnnotator',
    'DatasetPreprocessor',
    
    # 配置管理
    'CameraConfig',
    'ModelConfig',
    'InferenceConfig',
    'ControlConfig',
    'LoggingConfig',
    'PerformanceConfig',
    'UIConfig',
    'SystemConfig',
    'ConfigManager',
    
    # 日志管理
    'LogLevel',
    'LogCategory',
    'LogEntry',
    'PerformanceLogger',
    'GestureLogger',
    'get_logger',
    'setup_logging',
    'log_performance'
]

__version__ = '1.0.0'
__author__ = 'Gesture Recognition Team'
__description__ = '手势识别工具模块 - 基于昇腾310B平台的数据处理和管理工具'