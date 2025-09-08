#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
核心模块
提供隔空弹琴系统的核心功能组件

Author: AI Assistant
Date: 2024
"""

from .ascend_inference import AscendInferenceEngine
from .gesture_recognizer import GestureRecognizer
from .video_capture import VideoCapture
from .audio_engine import AudioEngine

__all__ = [
    'AscendInferenceEngine',
    'GestureRecognizer',
    'VideoCapture',
    'AudioEngine'
]