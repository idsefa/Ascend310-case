#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自然语言处理模块

提供文本预处理、意图识别、实体识别等NLP功能。
"""

from .processor import (
    NLPProcessor,
    TextPreprocessor,
    TextPostprocessor,
    IntentRecognizer,
    EntityRecognizer,
    ProcessedText,
    Intent,
    Entity,
    IntentType,
    EntityType
)

__all__ = [
    'NLPProcessor',
    'TextPreprocessor',
    'TextPostprocessor',
    'IntentRecognizer',
    'EntityRecognizer',
    'ProcessedText',
    'Intent',
    'Entity',
    'IntentType',
    'EntityType'
]

__version__ = '1.0.0'
__description__ = '自然语言处理模块'