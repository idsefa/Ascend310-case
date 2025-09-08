#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B部署模块

本模块提供基于昇腾310B平台的模型部署功能，包括：
- 模型转换和优化
- 推理引擎
- 高性能推理服务
- 批量处理

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

from .ascend_inference import (
    AscendModelConverter,
    AscendInferenceEngine,
    AscendInferenceService
)

__all__ = [
    'AscendModelConverter',
    'AscendInferenceEngine',
    'AscendInferenceService'
]

__version__ = '1.0.0'
__author__ = 'Ascend Team'