#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B推理引擎模块

本模块提供基于昇腾310B平台的高效推理能力，
包括模型加载、优化和推理等功能。
"""

from .ascend_engine import AscendInferenceEngine, ModelOptimizer

__all__ = [
    'AscendInferenceEngine',
    'ModelOptimizer'
]

__version__ = '1.0.0'
__author__ = 'Ascend AI Team'
__description__ = '昇腾310B智能推理引擎'