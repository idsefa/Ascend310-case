#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API模块

提供RESTful API接口和WebSocket连接，支持Web界面交互。
"""

from .server import (
    create_app,
    ChatRequest,
    ChatResponse,
    HistoryRequest,
    SystemStatus,
    WebSocketManager
)

__all__ = [
    'create_app',
    'ChatRequest',
    'ChatResponse',
    'HistoryRequest',
    'SystemStatus',
    'WebSocketManager'
]

__version__ = "1.0.0"
__author__ = "昇腾310B团队"
__description__ = "智能聊天机器人API服务模块"