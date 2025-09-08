#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
事件管理器
实现系统内部的事件发布订阅机制
"""

import asyncio
from typing import Dict, List, Callable, Any, Optional
from collections import defaultdict
from loguru import logger
import time
import uuid


class EventManager:
    """
    事件管理器
    提供事件的发布、订阅和管理功能
    """
    
    def __init__(self):
        """
        初始化事件管理器
        """
        # 事件订阅者字典 {event_type: [callback_functions]}
        self._subscribers: Dict[str, List[Callable]] = defaultdict(list)
        
        # 事件历史记录
        self._event_history: List[Dict[str, Any]] = []
        
        # 最大历史记录数
        self._max_history = 1000
        
        # 事件统计
        self._event_stats: Dict[str, int] = defaultdict(int)
        
        # 运行状态
        self._running = True
        
        logger.info("事件管理器初始化完成")
    
    def subscribe(self, event_type: str, callback: Callable, priority: int = 0) -> str:
        """
        订阅事件
        
        Args:
            event_type: 事件类型
            callback: 回调函数
            priority: 优先级（数字越大优先级越高）
            
        Returns:
            str: 订阅ID
        """
        subscription_id = str(uuid.uuid4())
        
        # 创建订阅信息
        subscription_info = {
            'id': subscription_id,
            'callback': callback,
            'priority': priority,
            'created_at': time.time()
        }
        
        # 添加到订阅列表
        self._subscribers[event_type].append(subscription_info)
        
        # 按优先级排序
        self._subscribers[event_type].sort(key=lambda x: x['priority'], reverse=True)
        
        logger.debug(f"订阅事件: {event_type}, 订阅ID: {subscription_id}")
        return subscription_id
    
    def unsubscribe(self, event_type: str, subscription_id: str) -> bool:
        """
        取消订阅事件
        
        Args:
            event_type: 事件类型
            subscription_id: 订阅ID
            
        Returns:
            bool: 是否成功取消订阅
        """
        if event_type not in self._subscribers:
            return False
        
        # 查找并移除订阅
        for i, subscription in enumerate(self._subscribers[event_type]):
            if subscription['id'] == subscription_id:
                del self._subscribers[event_type][i]
                logger.debug(f"取消订阅事件: {event_type}, 订阅ID: {subscription_id}")
                return True
        
        return False
    
    def unsubscribe_all(self, event_type: str):
        """
        取消指定事件类型的所有订阅
        
        Args:
            event_type: 事件类型
        """
        if event_type in self._subscribers:
            count = len(self._subscribers[event_type])
            self._subscribers[event_type].clear()
            logger.debug(f"取消事件 {event_type} 的所有订阅，共 {count} 个")
    
    async def publish(self, event_type: str, data: Any = None, 
                     metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        发布事件
        
        Args:
            event_type: 事件类型
            data: 事件数据
            metadata: 事件元数据
            
        Returns:
            bool: 是否成功发布
        """
        if not self._running:
            return False
        
        # 创建事件对象
        event = {
            'id': str(uuid.uuid4()),
            'type': event_type,
            'data': data,
            'metadata': metadata or {},
            'timestamp': time.time(),
            'published_at': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # 记录事件历史
        self._add_to_history(event)
        
        # 更新统计
        self._event_stats[event_type] += 1
        
        # 获取订阅者
        subscribers = self._subscribers.get(event_type, [])
        
        if not subscribers:
            logger.debug(f"事件 {event_type} 没有订阅者")
            return True
        
        # 并发调用所有订阅者
        tasks = []
        for subscription in subscribers:
            callback = subscription['callback']
            task = self._call_callback_safely(callback, event)
            tasks.append(task)
        
        # 等待所有回调完成
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 检查是否有异常
        success_count = 0
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"事件回调执行失败: {result}")
            else:
                success_count += 1
        
        logger.debug(f"发布事件 {event_type}，{success_count}/{len(subscribers)} 个回调成功执行")
        return success_count > 0
    
    async def _call_callback_safely(self, callback: Callable, event: Dict[str, Any]):
        """
        安全地调用回调函数
        
        Args:
            callback: 回调函数
            event: 事件对象
        """
        try:
            # 检查是否为协程函数
            if asyncio.iscoroutinefunction(callback):
                await callback(event['data'])
            else:
                callback(event['data'])
        except Exception as e:
            logger.error(f"回调函数执行异常: {e}")
            raise
    
    def _add_to_history(self, event: Dict[str, Any]):
        """
        添加事件到历史记录
        
        Args:
            event: 事件对象
        """
        self._event_history.append(event)
        
        # 限制历史记录数量
        if len(self._event_history) > self._max_history:
            self._event_history = self._event_history[-self._max_history:]
    
    def get_event_history(self, event_type: Optional[str] = None, 
                         limit: int = 100) -> List[Dict[str, Any]]:
        """
        获取事件历史记录
        
        Args:
            event_type: 事件类型过滤，None表示所有类型
            limit: 返回记录数限制
            
        Returns:
            List[Dict[str, Any]]: 事件历史记录
        """
        history = self._event_history
        
        # 按事件类型过滤
        if event_type:
            history = [event for event in history if event['type'] == event_type]
        
        # 返回最新的记录
        return history[-limit:] if limit > 0 else history
    
    def get_event_stats(self) -> Dict[str, int]:
        """
        获取事件统计信息
        
        Returns:
            Dict[str, int]: 事件统计
        """
        return dict(self._event_stats)
    
    def get_subscribers_info(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        获取订阅者信息
        
        Returns:
            Dict[str, List[Dict[str, Any]]]: 订阅者信息
        """
        info = {}
        for event_type, subscribers in self._subscribers.items():
            info[event_type] = [
                {
                    'id': sub['id'],
                    'priority': sub['priority'],
                    'created_at': sub['created_at']
                }
                for sub in subscribers
            ]
        return info
    
    def clear_history(self):
        """
        清空事件历史记录
        """
        self._event_history.clear()
        logger.info("事件历史记录已清空")
    
    def clear_stats(self):
        """
        清空事件统计
        """
        self._event_stats.clear()
        logger.info("事件统计已清空")
    
    async def wait_for_event(self, event_type: str, timeout: float = 10.0) -> Optional[Any]:
        """
        等待指定类型的事件
        
        Args:
            event_type: 事件类型
            timeout: 超时时间（秒）
            
        Returns:
            Optional[Any]: 事件数据，超时返回None
        """
        event_received = asyncio.Event()
        received_data = None
        
        def event_handler(data):
            nonlocal received_data
            received_data = data
            event_received.set()
        
        # 订阅事件
        subscription_id = self.subscribe(event_type, event_handler)
        
        try:
            # 等待事件或超时
            await asyncio.wait_for(event_received.wait(), timeout=timeout)
            return received_data
        except asyncio.TimeoutError:
            logger.warning(f"等待事件 {event_type} 超时")
            return None
        finally:
            # 取消订阅
            self.unsubscribe(event_type, subscription_id)
    
    def shutdown(self):
        """
        关闭事件管理器
        """
        self._running = False
        self._subscribers.clear()
        logger.info("事件管理器已关闭")
    
    def is_running(self) -> bool:
        """
        检查事件管理器是否运行中
        
        Returns:
            bool: 是否运行中
        """
        return self._running
    
    def __str__(self) -> str:
        """
        返回事件管理器的字符串表示
        
        Returns:
            str: 字符串表示
        """
        subscriber_count = sum(len(subs) for subs in self._subscribers.values())
        return f"EventManager(subscribers={subscriber_count}, running={self._running})"
    
    def __repr__(self) -> str:
        return self.__str__()


# 事件类型常量
class EventTypes:
    """
    系统事件类型常量
    """
    # 传感器事件
    SENSOR_DATA = "sensor_data"
    SENSOR_ERROR = "sensor_error"
    SENSOR_CONNECTED = "sensor_connected"
    SENSOR_DISCONNECTED = "sensor_disconnected"
    
    # AI分析事件
    AI_ANALYSIS = "ai_analysis"
    AI_MODEL_LOADED = "ai_model_loaded"
    AI_INFERENCE_COMPLETE = "ai_inference_complete"
    
    # 异常检测事件
    ANOMALY_DETECTED = "anomaly_detected"
    ANOMALY_RESOLVED = "anomaly_resolved"
    
    # 系统事件
    SYSTEM_STARTED = "system_started"
    SYSTEM_STOPPED = "system_stopped"
    SYSTEM_STATUS = "system_status"
    SYSTEM_ERROR = "system_error"
    
    # 数据处理事件
    DATA_PROCESSED = "data_processed"
    DATA_STORED = "data_stored"
    DATA_ERROR = "data_error"
    
    # Web服务事件
    WEB_CLIENT_CONNECTED = "web_client_connected"
    WEB_CLIENT_DISCONNECTED = "web_client_disconnected"
    WEB_REQUEST = "web_request"