#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对话管理系统

负责管理多轮对话、上下文维护、对话状态跟踪等功能。
"""

import asyncio
import time
import uuid
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import deque

from loguru import logger

from ..nlp import NLPProcessor, ProcessedText, IntentType
from ..inference import AscendInferenceEngine


class DialogueState(Enum):
    """对话状态枚举"""
    IDLE = "idle"                    # 空闲
    ACTIVE = "active"                # 活跃对话中
    WAITING_INPUT = "waiting_input"  # 等待用户输入
    PROCESSING = "processing"        # 处理中
    ERROR = "error"                  # 错误状态


@dataclass
class DialogueTurn:
    """对话轮次"""
    turn_id: str
    user_input: str
    processed_input: ProcessedText
    bot_response: str
    timestamp: float
    latency: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DialogueContext:
    """对话上下文"""
    user_id: str
    session_id: str
    turns: deque  # DialogueTurn队列
    state: DialogueState
    created_at: float
    last_active: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not isinstance(self.turns, deque):
            self.turns = deque(self.turns or [], maxlen=10)


class ContextManager:
    """上下文管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.max_history = config.get('max_history', 10)
        self.context_window = config.get('context_window', 4096)
        self.enable_memory = config.get('enable_memory', True)
        self.memory_decay = config.get('memory_decay', 0.9)
        
        # 存储所有对话上下文
        self.contexts: Dict[str, DialogueContext] = {}
        
        # 清理任务
        self._cleanup_task = None
    
    def get_or_create_context(self, user_id: str, session_id: Optional[str] = None) -> DialogueContext:
        """获取或创建对话上下文"""
        if session_id is None:
            session_id = str(uuid.uuid4())
        
        context_key = f"{user_id}:{session_id}"
        
        if context_key not in self.contexts:
            self.contexts[context_key] = DialogueContext(
                user_id=user_id,
                session_id=session_id,
                turns=deque(maxlen=self.max_history),
                state=DialogueState.IDLE,
                created_at=time.time(),
                last_active=time.time()
            )
            logger.info(f"创建新对话上下文: {context_key}")
        
        # 更新最后活跃时间
        self.contexts[context_key].last_active = time.time()
        return self.contexts[context_key]
    
    def add_turn(self, context: DialogueContext, turn: DialogueTurn):
        """添加对话轮次"""
        context.turns.append(turn)
        context.last_active = time.time()
        
        logger.debug(f"添加对话轮次: {turn.turn_id}")
    
    def get_context_text(self, context: DialogueContext, max_tokens: Optional[int] = None) -> str:
        """获取上下文文本"""
        if not self.enable_memory or not context.turns:
            return ""
        
        max_tokens = max_tokens or self.context_window
        context_parts = []
        current_tokens = 0
        
        # 从最新的对话开始，逆序添加
        for turn in reversed(context.turns):
            turn_text = f"用户: {turn.user_input}\n助手: {turn.bot_response}\n"
            turn_tokens = len(turn_text)  # 简单估算
            
            if current_tokens + turn_tokens > max_tokens:
                break
            
            context_parts.insert(0, turn_text)
            current_tokens += turn_tokens
        
        return "".join(context_parts)
    
    def clear_context(self, user_id: str, session_id: str):
        """清除对话上下文"""
        context_key = f"{user_id}:{session_id}"
        if context_key in self.contexts:
            del self.contexts[context_key]
            logger.info(f"清除对话上下文: {context_key}")
    
    def cleanup_expired_contexts(self, max_age: float = 3600):
        """清理过期的对话上下文"""
        current_time = time.time()
        expired_keys = []
        
        for key, context in self.contexts.items():
            if current_time - context.last_active > max_age:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.contexts[key]
            logger.info(f"清理过期上下文: {key}")
        
        if expired_keys:
            logger.info(f"清理了 {len(expired_keys)} 个过期上下文")


class ResponseGenerator:
    """响应生成器"""
    
    def __init__(self, inference_engine: AscendInferenceEngine):
        self.inference_engine = inference_engine
        
        # 预定义响应模板
        self.response_templates = {
            IntentType.GREETING: [
                "你好！我是基于昇腾310B的智能助手，很高兴为您服务！",
                "您好！有什么我可以帮助您的吗？",
                "嗨！我是您的AI助手，请问有什么需要帮助的？"
            ],
            IntentType.GOODBYE: [
                "再见！期待下次为您服务！",
                "拜拜！有需要随时找我哦！",
                "再见！祝您生活愉快！"
            ],
            IntentType.UNKNOWN: [
                "抱歉，我没有完全理解您的意思，能否换个方式表达？",
                "我可能没有理解清楚，请您再详细说明一下好吗？",
                "不好意思，这个问题有点复杂，您能提供更多信息吗？"
            ]
        }
    
    async def generate_response(
        self, 
        processed_input: ProcessedText,
        context: DialogueContext,
        context_text: str = ""
    ) -> str:
        """生成响应"""
        try:
            # 检查是否有预定义响应
            template_response = self._get_template_response(processed_input)
            if template_response:
                return template_response
            
            # 构建提示词
            prompt = self._build_prompt(processed_input, context_text)
            
            # 调用推理引擎生成响应
            result = await self.inference_engine.generate_response(
                prompt=prompt,
                max_new_tokens=256,
                temperature=0.7
            )
            
            response = result.get('response', '')
            
            # 后处理响应
            response = self._postprocess_response(response, processed_input)
            
            return response
            
        except Exception as e:
            logger.error(f"生成响应失败: {e}")
            return "抱歉，我现在遇到了一些技术问题，请稍后再试。"
    
    def _get_template_response(self, processed_input: ProcessedText) -> Optional[str]:
        """获取模板响应"""
        intent_type = processed_input.intent.type
        
        if intent_type in self.response_templates:
            templates = self.response_templates[intent_type]
            # 简单选择第一个模板，可以扩展为更智能的选择
            return templates[0] if templates else None
        
        return None
    
    def _build_prompt(self, processed_input: ProcessedText, context_text: str) -> str:
        """构建提示词"""
        # 基础系统提示
        system_prompt = (
            "你是一个基于昇腾310B平台的智能助手，具有以下特点：\n"
            "1. 友好、专业、有帮助\n"
            "2. 回答简洁明了，不超过100字\n"
            "3. 如果不知道答案，会诚实地说不知道\n"
            "4. 专注于提供有价值的信息和建议\n\n"
        )
        
        # 添加上下文
        if context_text:
            prompt = f"{system_prompt}对话历史：\n{context_text}\n\n"
        else:
            prompt = system_prompt
        
        # 添加当前用户输入
        prompt += f"用户: {processed_input.cleaned}\n助手: "
        
        return prompt
    
    def _postprocess_response(self, response: str, processed_input: ProcessedText) -> str:
        """后处理响应"""
        if not response:
            return "抱歉，我没有生成合适的回复。"
        
        # 移除可能的提示词残留
        response = response.replace("助手:", "").replace("用户:", "")
        
        # 清理多余空白
        response = response.strip()
        
        # 长度限制
        if len(response) > 200:
            response = response[:200] + "..."
        
        return response


class DialogueManager:
    """对话管理器主类"""
    
    def __init__(self, config: Dict[str, Any], inference_engine: AscendInferenceEngine):
        self.config = config
        self.inference_engine = inference_engine
        
        # 初始化组件
        self.context_manager = ContextManager(config)
        self.nlp_processor = NLPProcessor(config.get('nlp', {}))
        self.response_generator = ResponseGenerator(inference_engine)
        
        # 统计信息
        self.stats = {
            'total_conversations': 0,
            'total_turns': 0,
            'avg_response_time': 0.0,
            'active_sessions': 0
        }
        
        # 清理任务
        self._cleanup_task = None
    
    async def initialize(self):
        """初始化对话管理器"""
        try:
            logger.info("初始化对话管理器...")
            
            # 启动清理任务
            self._cleanup_task = asyncio.create_task(self._periodic_cleanup())
            
            logger.info("对话管理器初始化完成")
            
        except Exception as e:
            logger.error(f"对话管理器初始化失败: {e}")
            raise
    
    async def process_message(
        self, 
        user_input: str,
        user_id: str,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """处理用户消息"""
        start_time = time.time()
        turn_id = str(uuid.uuid4())
        
        try:
            # 获取或创建对话上下文
            context = self.context_manager.get_or_create_context(user_id, session_id)
            context.state = DialogueState.PROCESSING
            
            # NLP处理
            processed_input = self.nlp_processor.process(user_input)
            
            # 获取上下文文本
            context_text = self.context_manager.get_context_text(context)
            
            # 生成响应
            bot_response = await self.response_generator.generate_response(
                processed_input, context, context_text
            )
            
            # 后处理响应
            bot_response = self.nlp_processor.postprocess_response(bot_response)
            
            # 计算延迟
            latency = time.time() - start_time
            
            # 创建对话轮次
            turn = DialogueTurn(
                turn_id=turn_id,
                user_input=user_input,
                processed_input=processed_input,
                bot_response=bot_response,
                timestamp=start_time,
                latency=latency,
                metadata=metadata or {}
            )
            
            # 添加到上下文
            self.context_manager.add_turn(context, turn)
            
            # 更新状态
            context.state = DialogueState.ACTIVE
            
            # 更新统计
            self._update_stats(latency)
            
            return {
                'turn_id': turn_id,
                'response': bot_response,
                'session_id': context.session_id,
                'intent': processed_input.intent.type.value,
                'confidence': processed_input.intent.confidence,
                'entities': [
                    {
                        'text': entity.text,
                        'type': entity.type.value,
                        'confidence': entity.confidence
                    }
                    for entity in processed_input.entities
                ],
                'latency': latency,
                'timestamp': start_time
            }
            
        except Exception as e:
            logger.error(f"处理消息失败: {e}")
            
            # 更新上下文状态
            if 'context' in locals():
                context.state = DialogueState.ERROR
            
            return {
                'turn_id': turn_id,
                'response': "抱歉，处理您的消息时出现了错误，请稍后再试。",
                'session_id': session_id or str(uuid.uuid4()),
                'error': str(e),
                'latency': time.time() - start_time,
                'timestamp': start_time
            }
    
    def get_conversation_history(
        self, 
        user_id: str, 
        session_id: str,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """获取对话历史"""
        context_key = f"{user_id}:{session_id}"
        
        if context_key not in self.context_manager.contexts:
            return []
        
        context = self.context_manager.contexts[context_key]
        turns = list(context.turns)
        
        if limit:
            turns = turns[-limit:]
        
        return [
            {
                'turn_id': turn.turn_id,
                'user_input': turn.user_input,
                'bot_response': turn.bot_response,
                'timestamp': turn.timestamp,
                'latency': turn.latency,
                'intent': turn.processed_input.intent.type.value,
                'confidence': turn.processed_input.intent.confidence
            }
            for turn in turns
        ]
    
    def clear_conversation(
        self, 
        user_id: str, 
        session_id: str
    ) -> bool:
        """清除对话历史"""
        try:
            self.context_manager.clear_context(user_id, session_id)
            return True
        except Exception as e:
            logger.error(f"清除对话失败: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        self.stats['active_sessions'] = len(self.context_manager.contexts)
        return self.stats.copy()
    
    def _update_stats(self, latency: float):
        """更新统计信息"""
        self.stats['total_turns'] += 1
        
        # 计算平均响应时间
        total_time = self.stats['avg_response_time'] * (self.stats['total_turns'] - 1)
        self.stats['avg_response_time'] = (total_time + latency) / self.stats['total_turns']
    
    async def _periodic_cleanup(self):
        """定期清理任务"""
        while True:
            try:
                await asyncio.sleep(300)  # 每5分钟清理一次
                self.context_manager.cleanup_expired_contexts()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"清理任务出错: {e}")
    
    async def shutdown(self):
        """关闭对话管理器"""
        logger.info("关闭对话管理器...")
        
        try:
            # 取消清理任务
            if self._cleanup_task:
                self._cleanup_task.cancel()
                try:
                    await self._cleanup_task
                except asyncio.CancelledError:
                    pass
            
            # 清理所有上下文
            self.context_manager.contexts.clear()
            
            logger.info("对话管理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭对话管理器时出错: {e}")