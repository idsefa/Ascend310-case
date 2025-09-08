#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对话管理模块

提供多轮对话管理、上下文维护、对话状态跟踪等功能。
"""

from .manager import (
    DialogueManager,
    ContextManager,
    ResponseGenerator,
    DialogueContext,
    DialogueTurn,
    DialogueState
)

__all__ = [
    'DialogueManager',
    'ContextManager',
    'ResponseGenerator',
    'DialogueContext',
    'DialogueTurn',
    'DialogueState'
]

__version__ = '1.0.0'
__description__ = '对话管理系统'