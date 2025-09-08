#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
传感器基类
定义所有传感器的通用接口和行为
"""

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from loguru import logger
from dataclasses import dataclass
from enum import Enum


class SensorStatus(Enum):
    """
    传感器状态枚举
    """
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    READING = "reading"
    ERROR = "error"
    MAINTENANCE = "maintenance"


@dataclass
class SensorReading:
    """
    传感器读数数据类
    """
    sensor_id: str
    sensor_type: str
    timestamp: float
    data: Dict[str, Any]
    unit: Dict[str, str]
    quality: float = 1.0  # 数据质量评分 0-1
    metadata: Optional[Dict[str, Any]] = None


class BaseSensor(ABC):
    """
    传感器基类
    所有具体传感器都应继承此类
    """
    
    def __init__(self, sensor_id: str, config: Dict[str, Any]):
        """
        初始化传感器
        
        Args:
            sensor_id: 传感器唯一标识
            config: 传感器配置
        """
        self.sensor_id = sensor_id
        self.config = config
        self.status = SensorStatus.DISCONNECTED
        self.last_reading: Optional[SensorReading] = None
        self.error_count = 0
        self.total_readings = 0
        self.start_time = time.time()
        self.is_running = False
        
        # 从配置中获取参数
        self.sampling_rate = config.get("sampling_rate", 10)  # 秒
        self.max_retries = config.get("max_retries", 3)
        self.timeout = config.get("timeout", 5.0)
        self.enabled = config.get("enabled", True)
        
        logger.info(f"传感器 {self.sensor_id} 初始化完成")
    
    @abstractmethod
    async def connect(self) -> bool:
        """
        连接传感器
        
        Returns:
            bool: 连接是否成功
        """
        pass
    
    @abstractmethod
    async def disconnect(self):
        """
        断开传感器连接
        """
        pass
    
    @abstractmethod
    async def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取传感器数据
        
        Returns:
            Optional[Dict[str, Any]]: 传感器数据，失败返回None
        """
        pass
    
    @abstractmethod
    def get_sensor_type(self) -> str:
        """
        获取传感器类型
        
        Returns:
            str: 传感器类型
        """
        pass
    
    @abstractmethod
    def get_data_units(self) -> Dict[str, str]:
        """
        获取数据单位
        
        Returns:
            Dict[str, str]: 数据字段对应的单位
        """
        pass
    
    async def initialize(self) -> bool:
        """
        初始化传感器
        
        Returns:
            bool: 初始化是否成功
        """
        if not self.enabled:
            logger.info(f"传感器 {self.sensor_id} 已禁用")
            return False
        
        try:
            self.status = SensorStatus.CONNECTING
            success = await self.connect()
            
            if success:
                self.status = SensorStatus.CONNECTED
                logger.info(f"传感器 {self.sensor_id} 初始化成功")
                return True
            else:
                self.status = SensorStatus.ERROR
                logger.error(f"传感器 {self.sensor_id} 初始化失败")
                return False
                
        except Exception as e:
            self.status = SensorStatus.ERROR
            logger.error(f"传感器 {self.sensor_id} 初始化异常: {e}")
            return False
    
    async def start_reading(self, callback=None):
        """
        开始读取数据
        
        Args:
            callback: 数据回调函数
        """
        if not self.enabled or self.status != SensorStatus.CONNECTED:
            logger.warning(f"传感器 {self.sensor_id} 未连接或已禁用")
            return
        
        self.is_running = True
        logger.info(f"传感器 {self.sensor_id} 开始数据采集")
        
        while self.is_running:
            try:
                self.status = SensorStatus.READING
                
                # 读取数据
                data = await self.read_data()
                
                if data is not None:
                    # 创建传感器读数对象
                    reading = SensorReading(
                        sensor_id=self.sensor_id,
                        sensor_type=self.get_sensor_type(),
                        timestamp=time.time(),
                        data=data,
                        unit=self.get_data_units(),
                        quality=self._calculate_data_quality(data),
                        metadata=self._get_metadata()
                    )
                    
                    self.last_reading = reading
                    self.total_readings += 1
                    self.error_count = 0  # 重置错误计数
                    
                    # 调用回调函数
                    if callback:
                        try:
                            if asyncio.iscoroutinefunction(callback):
                                await callback(reading)
                            else:
                                callback(reading)
                        except Exception as e:
                            logger.error(f"传感器回调函数执行失败: {e}")
                    
                    self.status = SensorStatus.CONNECTED
                    
                else:
                    self.error_count += 1
                    logger.warning(f"传感器 {self.sensor_id} 读取数据失败")
                    
                    if self.error_count >= self.max_retries:
                        logger.error(f"传感器 {self.sensor_id} 连续失败次数过多，停止读取")
                        self.status = SensorStatus.ERROR
                        break
                
                # 等待下次采样
                await asyncio.sleep(self.sampling_rate)
                
            except Exception as e:
                self.error_count += 1
                logger.error(f"传感器 {self.sensor_id} 读取异常: {e}")
                
                if self.error_count >= self.max_retries:
                    logger.error(f"传感器 {self.sensor_id} 异常次数过多，停止读取")
                    self.status = SensorStatus.ERROR
                    break
                
                await asyncio.sleep(self.sampling_rate)
        
        logger.info(f"传感器 {self.sensor_id} 停止数据采集")
    
    async def stop_reading(self):
        """
        停止读取数据
        """
        self.is_running = False
        logger.info(f"传感器 {self.sensor_id} 停止读取请求已发送")
    
    async def shutdown(self):
        """
        关闭传感器
        """
        await self.stop_reading()
        await self.disconnect()
        self.status = SensorStatus.DISCONNECTED
        logger.info(f"传感器 {self.sensor_id} 已关闭")
    
    def _calculate_data_quality(self, data: Dict[str, Any]) -> float:
        """
        计算数据质量评分
        
        Args:
            data: 传感器数据
            
        Returns:
            float: 质量评分 0-1
        """
        # 基础质量评分
        quality = 1.0
        
        # 根据错误率调整
        if self.total_readings > 0:
            error_rate = self.error_count / self.total_readings
            quality *= (1 - error_rate)
        
        # 检查数据完整性
        expected_fields = self.get_data_units().keys()
        missing_fields = set(expected_fields) - set(data.keys())
        if missing_fields:
            quality *= 0.8
        
        # 检查数据范围合理性
        if not self._validate_data_range(data):
            quality *= 0.9
        
        return max(0.0, min(1.0, quality))
    
    def _validate_data_range(self, data: Dict[str, Any]) -> bool:
        """
        验证数据范围合理性
        
        Args:
            data: 传感器数据
            
        Returns:
            bool: 数据是否在合理范围内
        """
        # 子类可以重写此方法实现具体的范围验证
        return True
    
    def _get_metadata(self) -> Dict[str, Any]:
        """
        获取传感器元数据
        
        Returns:
            Dict[str, Any]: 元数据
        """
        return {
            "sensor_id": self.sensor_id,
            "sensor_type": self.get_sensor_type(),
            "status": self.status.value,
            "error_count": self.error_count,
            "total_readings": self.total_readings,
            "uptime": time.time() - self.start_time,
            "sampling_rate": self.sampling_rate,
            "config": self.config
        }
    
    async def self_test(self) -> Dict[str, Any]:
        """
        传感器自检
        
        Returns:
            Dict[str, Any]: 自检结果
        """
        test_result = {
            "sensor_id": self.sensor_id,
            "sensor_type": self.get_sensor_type(),
            "status": self.status.value,
            "connection_test": False,
            "data_test": False,
            "overall_health": "unknown"
        }
        
        try:
            # 连接测试
            if self.status == SensorStatus.CONNECTED:
                test_result["connection_test"] = True
            else:
                connection_success = await self.connect()
                test_result["connection_test"] = connection_success
            
            # 数据读取测试
            if test_result["connection_test"]:
                test_data = await self.read_data()
                test_result["data_test"] = test_data is not None
            
            # 综合健康状态
            if test_result["connection_test"] and test_result["data_test"]:
                test_result["overall_health"] = "healthy"
            elif test_result["connection_test"]:
                test_result["overall_health"] = "warning"
            else:
                test_result["overall_health"] = "error"
            
        except Exception as e:
            logger.error(f"传感器 {self.sensor_id} 自检异常: {e}")
            test_result["overall_health"] = "error"
            test_result["error"] = str(e)
        
        return test_result
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取传感器统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        uptime = time.time() - self.start_time
        
        stats = {
            "sensor_id": self.sensor_id,
            "sensor_type": self.get_sensor_type(),
            "status": self.status.value,
            "uptime": uptime,
            "total_readings": self.total_readings,
            "error_count": self.error_count,
            "success_rate": 0.0,
            "average_sampling_rate": 0.0,
            "last_reading_time": None
        }
        
        if self.total_readings > 0:
            stats["success_rate"] = (self.total_readings - self.error_count) / self.total_readings
            stats["average_sampling_rate"] = self.total_readings / uptime if uptime > 0 else 0
        
        if self.last_reading:
            stats["last_reading_time"] = self.last_reading.timestamp
        
        return stats
    
    def __str__(self) -> str:
        return f"Sensor(id={self.sensor_id}, type={self.get_sensor_type()}, status={self.status.value})"
    
    def __repr__(self) -> str:
        return self.__str__()