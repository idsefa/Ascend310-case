#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自然语言处理模块

提供文本预处理、后处理、意图识别、实体识别等NLP功能。
"""

import re
import json
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import jieba
import jieba.posseg as pseg
from loguru import logger


class IntentType(Enum):
    """意图类型枚举"""
    GREETING = "greeting"  # 问候
    QUESTION = "question"  # 提问
    COMMAND = "command"   # 命令
    CHAT = "chat"         # 闲聊
    GOODBYE = "goodbye"   # 告别
    UNKNOWN = "unknown"   # 未知


class EntityType(Enum):
    """实体类型枚举"""
    PERSON = "PERSON"     # 人名
    ORG = "ORG"           # 组织机构
    LOC = "LOC"           # 地点
    TIME = "TIME"         # 时间
    NUMBER = "NUMBER"     # 数字
    PRODUCT = "PRODUCT"   # 产品
    OTHER = "OTHER"       # 其他


@dataclass
class Entity:
    """实体信息"""
    text: str           # 实体文本
    type: EntityType    # 实体类型
    start: int          # 开始位置
    end: int            # 结束位置
    confidence: float   # 置信度


@dataclass
class Intent:
    """意图信息"""
    type: IntentType    # 意图类型
    confidence: float   # 置信度
    entities: List[Entity]  # 相关实体


@dataclass
class ProcessedText:
    """处理后的文本信息"""
    original: str       # 原始文本
    cleaned: str        # 清理后文本
    tokens: List[str]   # 分词结果
    intent: Intent      # 意图识别结果
    entities: List[Entity]  # 实体识别结果
    sentiment: Optional[str] = None  # 情感分析结果


class TextPreprocessor:
    """文本预处理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.max_length = config.get('max_input_length', 512)
        self.remove_special_chars = config.get('remove_special_chars', True)
        self.normalize_whitespace = config.get('normalize_whitespace', True)
        
        # 初始化jieba
        jieba.initialize()
        
        # 加载自定义词典
        self._load_custom_dict()
    
    def _load_custom_dict(self):
        """加载自定义词典"""
        try:
            # 添加领域相关词汇
            domain_words = [
                ('昇腾310B', 10, 'n'),
                ('人工智能', 8, 'n'),
                ('机器学习', 8, 'n'),
                ('深度学习', 8, 'n'),
                ('自然语言处理', 8, 'n'),
                ('语音识别', 6, 'n'),
                ('语音合成', 6, 'n'),
                ('聊天机器人', 6, 'n')
            ]
            
            for word, freq, tag in domain_words:
                jieba.add_word(word, freq, tag)
                
            logger.info("自定义词典加载完成")
            
        except Exception as e:
            logger.warning(f"加载自定义词典失败: {e}")
    
    def preprocess(self, text: str) -> str:
        """预处理文本
        
        Args:
            text: 原始文本
            
        Returns:
            预处理后的文本
        """
        if not text or not isinstance(text, str):
            return ""
        
        # 长度限制
        if len(text) > self.max_length:
            text = text[:self.max_length]
            logger.warning(f"文本长度超限，已截断到{self.max_length}字符")
        
        # 移除特殊字符
        if self.remove_special_chars:
            text = self._remove_special_chars(text)
        
        # 标准化空白字符
        if self.normalize_whitespace:
            text = self._normalize_whitespace(text)
        
        return text.strip()
    
    def _remove_special_chars(self, text: str) -> str:
        """移除特殊字符"""
        # 保留中文、英文、数字、基本标点
        pattern = r'[^\u4e00-\u9fff\w\s.,!?;:""''()\[\]{}（）【】「」《》〈〉