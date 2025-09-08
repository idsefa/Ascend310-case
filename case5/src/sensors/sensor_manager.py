#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
传感器管理器
负责管理所有传感器的生命周期和数据采集
"""

import asyncio
from typing import Dict, List, Any, Optional, Callable
from loguru import logger

from .base_sensor import BaseSensor, SensorReading
from .temperature_humidity_sensor import TemperatureHumiditySensor
from .light_sensor import LightSensor
from .soil_moisture_sensor import SoilMoistureSensor
from .air_quality_sensor import AirQualitySensor
from .pressure_sensor import PressureSensor
from ..core.event_manager import EventManager, EventTypes


class SensorManager:
    """
    传感器管理器
    负责传感器的注册、初始化、数据采集和生命周期管理
    """
    
    def __init__(self, config: Dict[str, Any], event_manager: EventManager):
        """
        初始化传感器管理器
        
        Args:
            config: 系统配置
            event_manager: 事件管理器
        """
        self.config = config
        self.event_manager = event_manager
        self.sensors: Dict[str, BaseSensor] = {}
        self.sensor_tasks: Dict[str, asyncio.Task] = {}
        self.is_running = False
        
        # 传感器类型映射
        self.sensor_types = {
            "DHT22": TemperatureHumiditySensor,
            "DHT11": TemperatureHumiditySensor,
            "BH1750": LightSensor,
            "Analog": SoilMoistureSensor,
            "MQ135": AirQualitySensor,
            "BMP280": PressureSensor,
            "BMP180": PressureSensor
        }
        
        logger.info("传感器管理器初始化完成")
    
    async def initialize(self) -> bool:
        """
        初始化所有传感器
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            sensors_config = self.config.get("sensors", {})
            
            if not sensors_config:
                logger.warning("没有配置传感器")
                return True
            
            # 创建传感器实例
            for sensor_name, sensor_config in sensors_config.items():
                if not sensor_config.get("enabled", False):
                    logger.info(f"传感器 {sensor_name} 已禁用")
                    continue
                
                sensor_type = sensor_config.get("type")
                if sensor_type not in self.sensor_types:
                    logger.error(f"不支持的传感器类型: {sensor_type}")
                    continue
                
                # 创建传感器实例
                sensor_class = self.sensor_types[sensor_type]
                sensor = sensor_class(sensor_name, sensor_config)
                
                # 初始化传感器
                if await sensor.initialize():
                    self.sensors[sensor_name] = sensor
                    logger.info(f"传感器 {sensor_name} 初始化成功")
                else:
                    logger.error(f"传感器 {sensor_name} 初始化失败")
            
            logger.info(f"传感器管理器初始化完成，共 {len(self.sensors)} 个传感器")
            return True
            
        except Exception as e:
            logger.error(f"传感器管理器初始化失败: {e}")
            return False
    
    async def start(self):
        """
        启动所有传感器数据采集
        """
        if self.is_running:
            logger.warning("传感器管理器已在运行")
            return
        
        self.is_running = True
        logger.info("启动传感器数据采集")
        
        # 启动每个传感器的数据采集任务
        for sensor_name, sensor in self.sensors.items():
            task = asyncio.create_task(
                sensor.start_reading(callback=self._on_sensor_data)
            )
            self.sensor_tasks[sensor_name] = task
            logger.info(f"启动传感器 {sensor_name} 数据采集任务")
        
        # 发布系统启动事件
        await self.event_manager.publish(
            EventTypes.SYSTEM_STARTED,
            {"component": "sensor_manager", "sensor_count": len(self.sensors)}
        )
    
    async def stop(self):
        """
        停止所有传感器数据采集
        """
        if not self.is_running:
            return
        
        logger.info("停止传感器数据采集")
        self.is_running = False
        
        # 停止所有传感器
        stop_tasks = []
        for sensor in self.sensors.values():
            stop_tasks.append(sensor.stop_reading())
        
        await asyncio.gather(*stop_tasks, return_exceptions=True)
        
        # 取消所有任务
        for task in self.sensor_tasks.values():
            if not task.done():
                task.cancel()
        
        # 等待任务完成
        if self.sensor_tasks:
            await asyncio.gather(*self.sensor_tasks.values(), return_exceptions=True)
        
        self.sensor_tasks.clear()
        
        # 发布系统停止事件
        await self.event_manager.publish(
            EventTypes.SYSTEM_STOPPED,
            {"component": "sensor_manager"}
        )
    
    async def shutdown(self):
        """
        关闭传感器管理器
        """
        await self.stop()
        
        # 关闭所有传感器
        shutdown_tasks = []
        for sensor in self.sensors.values():
            shutdown_tasks.append(sensor.shutdown())
        
        await asyncio.gather(*shutdown_tasks, return_exceptions=True)
        
        self.sensors.clear()
        logger.info("传感器管理器已关闭")
    
    async def _on_sensor_data(self, reading: SensorReading):
        """
        传感器数据回调处理
        
        Args:
            reading: 传感器读数
        """
        try:
            # 记录传感器数据日志
            from ..core.logger import Logger
            Logger.log_sensor_data(reading.sensor_type, reading.data)
            
            # 发布传感器数据事件
            await self.event_manager.publish(
                EventTypes.SENSOR_DATA,
                {
                    "sensor_id": reading.sensor_id,
                    "sensor_type": reading.sensor_type,
                    "timestamp": reading.timestamp,
                    "data": reading.data,
                    "unit": reading.unit,
                    "quality": reading.quality,
                    "metadata": reading.metadata
                }
            )
            
        except Exception as e:
            logger.error(f"处理传感器数据失败: {e}")
    
    def get_sensor(self, sensor_id: str) -> Optional[BaseSensor]:
        """
        获取指定传感器
        
        Args:
            sensor_id: 传感器ID
            
        Returns:
            Optional[BaseSensor]: 传感器实例
        """
        return self.sensors.get(sensor_id)
    
    def get_all_sensors(self) -> Dict[str, BaseSensor]:
        """
        获取所有传感器
        
        Returns:
            Dict[str, BaseSensor]: 所有传感器
        """
        return self.sensors.copy()
    
    def get_sensor_list(self) -> List[str]:
        """
        获取传感器ID列表
        
        Returns:
            List[str]: 传感器ID列表
        """
        return list(self.sensors.keys())
    
    async def get_sensor_status(self, sensor_id: str = None) -> Dict[str, Any]:
        """
        获取传感器状态
        
        Args:
            sensor_id: 传感器ID，None表示获取所有传感器状态
            
        Returns:
            Dict[str, Any]: 传感器状态信息
        """
        if sensor_id:
            sensor = self.sensors.get(sensor_id)
            if sensor:
                return sensor.get_statistics()
            else:
                return {"error": f"传感器 {sensor_id} 不存在"}
        else:
            status = {}
            for sid, sensor in self.sensors.items():
                status[sid] = sensor.get_statistics()
            return status
    
    async def run_sensor_self_test(self, sensor_id: str = None) -> Dict[str, Any]:
        """
        运行传感器自检
        
        Args:
            sensor_id: 传感器ID，None表示检测所有传感器
            
        Returns:
            Dict[str, Any]: 自检结果
        """
        if sensor_id:
            sensor = self.sensors.get(sensor_id)
            if sensor:
                return await sensor.self_test()
            else:
                return {"error": f"传感器 {sensor_id} 不存在"}
        else:
            results = {}
            for sid, sensor in self.sensors.items():
                results[sid] = await sensor.self_test()
            return results
    
    async def restart_sensor(self, sensor_id: str) -> bool:
        """
        重启指定传感器
        
        Args:
            sensor_id: 传感器ID
            
        Returns:
            bool: 重启是否成功
        """
        sensor = self.sensors.get(sensor_id)
        if not sensor:
            logger.error(f"传感器 {sensor_id} 不存在")
            return False
        
        try:
            # 停止当前任务
            if sensor_id in self.sensor_tasks:
                task = self.sensor_tasks[sensor_id]
                if not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                del self.sensor_tasks[sensor_id]
            
            # 重新初始化传感器
            await sensor.shutdown()
            success = await sensor.initialize()
            
            if success and self.is_running:
                # 重新启动数据采集
                task = asyncio.create_task(
                    sensor.start_reading(callback=self._on_sensor_data)
                )
                self.sensor_tasks[sensor_id] = task
            
            logger.info(f"传感器 {sensor_id} 重启{'成功' if success else '失败'}")
            return success
            
        except Exception as e:
            logger.error(f"重启传感器 {sensor_id} 失败: {e}")
            return False
    
    def add_sensor(self, sensor_id: str, sensor: BaseSensor) -> bool:
        """
        添加传感器
        
        Args:
            sensor_id: 传感器ID
            sensor: 传感器实例
            
        Returns:
            bool: 添加是否成功
        """
        if sensor_id in self.sensors:
            logger.warning(f"传感器 {sensor_id} 已存在")
            return False
        
        self.sensors[sensor_id] = sensor
        logger.info(f"添加传感器 {sensor_id}")
        return True
    
    async def remove_sensor(self, sensor_id: str) -> bool:
        """
        移除传感器
        
        Args:
            sensor_id: 传感器ID
            
        Returns:
            bool: 移除是否成功
        """
        if sensor_id not in self.sensors:
            logger.warning(f"传感器 {sensor_id} 不存在")
            return False
        
        try:
            # 停止任务
            if sensor_id in self.sensor_tasks:
                task = self.sensor_tasks[sensor_id]
                if not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                del self.sensor_tasks[sensor_id]
            
            # 关闭传感器
            sensor = self.sensors[sensor_id]
            await sensor.shutdown()
            
            # 从字典中移除
            del self.sensors[sensor_id]
            
            logger.info(f"移除传感器 {sensor_id}")
            return True
            
        except Exception as e:
            logger.error(f"移除传感器 {sensor_id} 失败: {e}")
            return False
    
    def get_manager_statistics(self) -> Dict[str, Any]:
        """
        获取管理器统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        total_sensors = len(self.sensors)
        active_sensors = sum(1 for s in self.sensors.values() if s.is_running)
        error_sensors = sum(1 for s in self.sensors.values() if s.status.value == "error")
        
        return {
            "total_sensors": total_sensors,
            "active_sensors": active_sensors,
            "error_sensors": error_sensors,
            "running_tasks": len(self.sensor_tasks),
            "is_running": self.is_running,
            "sensor_types": list(set(s.get_sensor_type() for s in self.sensors.values()))
        }
    
    def is_running(self) -> bool:
        """
        检查管理器是否运行中
        
        Returns:
            bool: 是否运行中
        """
        return self.is_running
    
    def __str__(self) -> str:
        return f"SensorManager(sensors={len(self.sensors)}, running={self.is_running})"
    
    def __repr__(self) -> str:
        return self.__str__()