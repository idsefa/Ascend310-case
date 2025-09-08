#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
控制模块
实现手势识别结果到系统控制指令的转换和执行

主要功能:
- 手势到指令的映射转换
- 系统操作执行
- 媒体控制
- 导航控制
- 主应用程序
"""

from .command_converter import (
    CommandType,
    ActionType,
    Command,
    GestureCommandMapping,
    CommandConverter
)

from .system_executor import (
    SystemExecutor,
    MediaExecutor,
    NavigationExecutor
)

from .main_app import GestureControlApp

__all__ = [
    # 指令转换
    'CommandType',
    'ActionType', 
    'Command',
    'GestureCommandMapping',
    'CommandConverter',
    
    # 系统执行
    'SystemExecutor',
    'MediaExecutor',
    'NavigationExecutor',
    
    # 主应用
    'GestureControlApp'
]

__version__ = '1.0.0'
__author__ = 'Gesture Recognition Team'
__description__ = '手势识别控制模块 - 基于昇腾310B平台的实时手势控制系统'