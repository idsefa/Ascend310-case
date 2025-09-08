#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语音处理模块

包含语音识别（ASR）和语音合成（TTS）功能。
"""

from .asr import (
    ASRManager,
    ASREngine,
    ASRResult,
    AudioConfig,
    VoiceActivityDetector,
    AudioRecorder
)

from .tts import (
    TTSManager,
    TTSEngine,
    TTSResult,
    VoiceConfig,
    VoiceGender,
    AudioPlayer
)

__all__ = [
    # ASR
    'ASRManager',
    'ASREngine',
    'ASRResult',
    'AudioConfig',
    'VoiceActivityDetector',
    'AudioRecorder',
    
    # TTS
    'TTSManager',
    'TTSEngine',
    'TTSResult',
    'VoiceConfig',
    'VoiceGender',
    'AudioPlayer'
]

__version__ = "1.0.0"
__author__ = "昇腾310B团队"
__description__ = "智能聊天机器人语音处理模块"