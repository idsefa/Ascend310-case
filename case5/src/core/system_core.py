#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能数据采集与分析系统 - 系统核心模块
负责系统的初始化、启动、停止和模块间协调
"""

import asyncio
import signal
import sys
from typing import Dict, Any, Optional
from loguru import logger

from .config_manager import ConfigManager
from .event_manager import EventManager
from ..sensors.sensor_manager import SensorManager
from ..ai_engine.ai_engine import AIEngine
from ..data_processor.data_processor import DataProcessor
from ..web_server.web_server import WebServer
from ..database.database_manager import DatabaseManager


class SystemCore:
    """
    系统核心控制器
    负责管理所有子系统的生命周期和协调工作
    """
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化系统核心
        
        Args:
            config_path: 配置文件路径
        """
        self.config_manager = ConfigManager(config_path)
        self.event_manager = EventManager()
        self.running = False
        
        # 子系统实例
        self.sensor_manager: Optional[SensorManager] = None
        self.ai_engine: Optional[AIEngine] = None
        self.data_processor: Optional[DataProcessor] = None
        self.web_server: Optional[WebServer] = None
        self.database_manager: Optional[DatabaseManager] = None
        
        # 设置信号处理
        self._setup_signal_handlers()
        
        logger.info("系统核心初始化完成")
    
    def _setup_signal_handlers(self):
        """
        设置系统信号处理器
        """
        def signal_handler(signum, frame):
            logger.info(f"接收到信号 {signum}，开始优雅关闭系统")
            asyncio.create_task(self.shutdown())
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    async def initialize(self) -> bool:
        """
        初始化所有子系统
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            logger.info("开始初始化系统组件")
            
            # 初始化数据库管理器
            self.database_manager = DatabaseManager(self.config_manager.get_config())
            await self.database_manager.initialize()
            
            # 初始化数据处理器
            self.data_processor = DataProcessor(
                self.config_manager.get_config(),
                self.event_manager
            )
            await self.data_processor.initialize()
            
            # 初始化AI引擎
            self.ai_engine = AIEngine(
                self.config_manager.get_config(),
                self.event_manager
            )
            await self.ai_engine.initialize()
            
            # 初始化传感器管理器
            self.sensor_manager = SensorManager(
                self.config_manager.get_config(),
                self.event_manager
            )
            await self.sensor_manager.initialize()
            
            # 初始化Web服务器
            if self.config_manager.get_config().get("web_server", {}).get("enabled", False):
                self.web_server = WebServer(
                    self.config_manager.get_config(),
                    self.event_manager
                )
                await self.web_server.initialize()
            
            # 注册事件处理器
            self._register_event_handlers()
            
            logger.info("所有系统组件初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"系统初始化失败: {e}")
            return False
    
    def _register_event_handlers(self):
        """
        注册事件处理器
        """
        # 传感器数据事件
        self.event_manager.subscribe("sensor_data", self._handle_sensor_data)
        
        # AI分析结果事件
        self.event_manager.subscribe("ai_analysis", self._handle_ai_analysis)
        
        # 异常检测事件
        self.event_manager.subscribe("anomaly_detected", self._handle_anomaly)
        
        # 系统状态事件
        self.event_manager.subscribe("system_status", self._handle_system_status)
    
    async def _handle_sensor_data(self, data: Dict[str, Any]):
        """
        处理传感器数据事件
        
        Args:
            data: 传感器数据
        """
        try:
            # 存储原始数据
            if self.database_manager:
                await self.database_manager.store_sensor_data(data)
            
            # 发送给数据处理器
            if self.data_processor:
                await self.data_processor.process_data(data)
            
        except Exception as e:
            logger.error(f"处理传感器数据失败: {e}")
    
    async def _handle_ai_analysis(self, result: Dict[str, Any]):
        """
        处理AI分析结果事件
        
        Args:
            result: AI分析结果
        """
        try:
            # 存储分析结果
            if self.database_manager:
                await self.database_manager.store_analysis_result(result)
            
            # 广播给Web客户端
            if self.web_server:
                await self.web_server.broadcast_analysis_result(result)
            
        except Exception as e:
            logger.error(f"处理AI分析结果失败: {e}")
    
    async def _handle_anomaly(self, anomaly: Dict[str, Any]):
        """
        处理异常检测事件
        
        Args:
            anomaly: 异常信息
        """
        try:
            logger.warning(f"检测到异常: {anomaly}")
            
            # 存储异常记录
            if self.database_manager:
                await self.database_manager.store_anomaly(anomaly)
            
            # 发送告警
            await self._send_alert(anomaly)
            
        except Exception as e:
            logger.error(f"处理异常事件失败: {e}")
    
    async def _handle_system_status(self, status: Dict[str, Any]):
        """
        处理系统状态事件
        
        Args:
            status: 系统状态信息
        """
        try:
            # 更新系统状态
            if self.database_manager:
                await self.database_manager.update_system_status(status)
            
        except Exception as e:
            logger.error(f"处理系统状态失败: {e}")
    
    async def _send_alert(self, alert_data: Dict[str, Any]):
        """
        发送告警
        
        Args:
            alert_data: 告警数据
        """
        # TODO: 实现邮件、短信、Webhook等告警方式
        logger.info(f"发送告警: {alert_data}")
    
    async def start(self) -> bool:
        """
        启动系统
        
        Returns:
            bool: 启动是否成功
        """
        try:
            if not await self.initialize():
                return False
            
            self.running = True
            logger.info("系统启动成功")
            
            # 启动所有子系统
            tasks = []
            
            if self.sensor_manager:
                tasks.append(self.sensor_manager.start())
            
            if self.data_processor:
                tasks.append(self.data_processor.start())
            
            if self.ai_engine:
                tasks.append(self.ai_engine.start())
            
            if self.web_server:
                tasks.append(self.web_server.start())
            
            # 等待所有任务完成
            await asyncio.gather(*tasks, return_exceptions=True)
            
            return True
            
        except Exception as e:
            logger.error(f"系统启动失败: {e}")
            return False
    
    async def shutdown(self):
        """
        关闭系统
        """
        if not self.running:
            return
        
        logger.info("开始关闭系统")
        self.running = False
        
        # 关闭所有子系统
        shutdown_tasks = []
        
        if self.web_server:
            shutdown_tasks.append(self.web_server.shutdown())
        
        if self.sensor_manager:
            shutdown_tasks.append(self.sensor_manager.shutdown())
        
        if self.ai_engine:
            shutdown_tasks.append(self.ai_engine.shutdown())
        
        if self.data_processor:
            shutdown_tasks.append(self.data_processor.shutdown())
        
        if self.database_manager:
            shutdown_tasks.append(self.database_manager.shutdown())
        
        # 等待所有关闭任务完成
        await asyncio.gather(*shutdown_tasks, return_exceptions=True)
        
        logger.info("系统已关闭")
    
    def get_system_status(self) -> Dict[str, Any]:
        """
        获取系统状态
        
        Returns:
            Dict[str, Any]: 系统状态信息
        """
        status = {
            "running": self.running,
            "components": {
                "sensor_manager": self.sensor_manager is not None and self.sensor_manager.is_running(),
                "ai_engine": self.ai_engine is not None and self.ai_engine.is_running(),
                "data_processor": self.data_processor is not None and self.data_processor.is_running(),
                "web_server": self.web_server is not None and self.web_server.is_running(),
                "database_manager": self.database_manager is not None and self.database_manager.is_running()
            }
        }
        
        return status


if __name__ == "__main__":
    async def main():
        system = SystemCore()
        
        try:
            await system.start()
            
            # 保持运行直到收到停止信号
            while system.running:
                await asyncio.sleep(1)
                
        except KeyboardInterrupt:
            logger.info("收到中断信号")
        finally:
            await system.shutdown()
    
    asyncio.run(main())