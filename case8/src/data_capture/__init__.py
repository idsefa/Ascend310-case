#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据采集模块
包含摄像头捕获、图像预处理和手势检测功能
"""

from .camera_capture import CameraCapture, ImagePreprocessor, DataCaptureManager
from .gesture_detector import HandLandmarkDetector, GestureFeatureExtractor, GestureDetector

__all__ = [
    'CameraCapture',
    'ImagePreprocessor', 
    'DataCaptureManager',
    'HandLandmarkDetector',
    'GestureFeatureExtractor',
    'GestureDetector'
]

__version__ = '1.0.0'
__author__ = 'Ascend310B Gesture Recognition Team'
__description__ = '基于昇腾310B平台的手势识别数据采集模块'