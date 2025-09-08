#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
推理模块
实现基于昇腾310B平台的高效模型推理和实时手势识别

主要功能:
- 昇腾AI处理器推理引擎
- 模型优化和量化
- 实时推理系统
- 手势跟踪和可视化
"""

from .ascend_engine import (
    ModelOptimizer,
    AscendInferenceEngine,
    InferenceManager
)

from .realtime_inference import (
    FrameBuffer,
    GestureTracker,
    RealtimeInference,
    RealtimeVisualizer
)

__all__ = [
    # 推理引擎
    'ModelOptimizer',
    'AscendInferenceEngine', 
    'InferenceManager',
    
    # 实时推理
    'FrameBuffer',
    'GestureTracker',
    'RealtimeInference',
    'RealtimeVisualizer'
]

__version__ = '1.0.0'
__author__ = 'Ascend AI Team'
__description__ = '昇腾310B手势识别推理模块'