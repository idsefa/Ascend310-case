#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹识别系统测试模块

本模块提供完整的测试框架，包括：
- 单元测试
- 集成测试
- 性能测试
- 准确率评估
- 鲁棒性测试

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

from .test_system import (
    TestDataGenerator,
    SystemPerformanceEvaluator,
    PalmRecognitionSystemTest,
    run_comprehensive_evaluation
)

__all__ = [
    'TestDataGenerator',
    'SystemPerformanceEvaluator', 
    'PalmRecognitionSystemTest',
    'run_comprehensive_evaluation'
]

__version__ = '1.0.0'
__author__ = 'Ascend Team'
__description__ = '掌纹识别系统测试框架'