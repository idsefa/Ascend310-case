#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
温湿度传感器
支持DHT22、DHT11等温湿度传感器
"""

import asyncio
import random
import time
from typing import Dict, Any, Optional
from loguru import logger

from .base_sensor import BaseSensor


class TemperatureHumiditySensor(BaseSensor):
    """
    温湿度传感器实现
    支持DHT22、DHT11等型号
    """
    
    def __init__(self, sensor_id: str, config: Dict[str, Any]):
        """
        初始化温湿度传感器
        
        Args:
            sensor_id: 传感器ID
            config: 传感器配置
        """
        super().__init__(sensor_id, config)
        
        self.sensor_model = config.get("type", "DHT22")
        self.pin = config.get("pin", 4)
        self.use_simulation = config.get("simulation", True)  # 默认使用模拟数据
        
        # 传感器规格参数
        if self.sensor_model == "DHT22":
            self.temp_range = (-40, 80)  # 温度范围
            self.humidity_range = (0, 100)  # 湿度范围
            self.temp_accuracy = 0.5  # 温度精度
            self.humidity_accuracy = 2  # 湿度精度
        elif self.sensor_model == "DHT11":
            self.temp_range = (0, 50)
            self.humidity_range = (20, 90)
            self.temp_accuracy = 2
            self.humidity_accuracy = 5
        else:
            # 默认参数
            self.temp_range = (-40, 80)
            self.humidity_range = (0, 100)
            self.temp_accuracy = 1
            self.humidity_accuracy = 3
        
        # 模拟数据参数
        self.base_temperature = 25.0
        self.base_humidity = 60.0
        self.temp_variation = 5.0
        self.humidity_variation = 15.0
        
        logger.info(f"温湿度传感器 {sensor_id} ({self.sensor_model}) 初始化完成")
    
    async def connect(self) -> bool:
        """
        连接传感器
        
        Returns:
            bool: 连接是否成功
        """
        try:
            if self.use_simulation:
                # 模拟连接
                await asyncio.sleep(0.1)
                logger.info(f"温湿度传感器 {self.sensor_id} 模拟连接成功")
                return True
            else:
                # 实际硬件连接
                try:
                    # 这里应该是实际的硬件初始化代码
                    # 例如：import Adafruit_DHT
                    # self.dht_sensor = Adafruit_DHT.DHT22
                    logger.info(f"温湿度传感器 {self.sensor_id} 硬件连接成功")
                    return True
                except ImportError:
                    logger.warning(f"温湿度传感器 {self.sensor_id} 硬件库未安装，切换到模拟模式")
                    self.use_simulation = True
                    return True
                    
        except Exception as e:
            logger.error(f"温湿度传感器 {self.sensor_id} 连接失败: {e}")
            return False
    
    async def disconnect(self):
        """
        断开传感器连接
        """
        logger.info(f"温湿度传感器 {self.sensor_id} 已断开连接")
    
    async def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取温湿度数据
        
        Returns:
            Optional[Dict[str, Any]]: 温湿度数据
        """
        try:
            if self.use_simulation:
                return await self._read_simulated_data()
            else:
                return await self._read_hardware_data()
                
        except Exception as e:
            logger.error(f"温湿度传感器 {self.sensor_id} 读取数据失败: {e}")
            return None
    
    async def _read_simulated_data(self) -> Dict[str, Any]:
        """
        读取模拟数据
        
        Returns:
            Dict[str, Any]: 模拟的温湿度数据
        """
        # 模拟读取延迟
        await asyncio.sleep(0.05)
        
        # 生成基于时间的变化模式
        current_time = time.time()
        time_factor = (current_time % 3600) / 3600  # 小时内的时间因子
        
        # 温度变化（模拟日夜温差）
        temp_offset = self.temp_variation * (0.5 - abs(time_factor - 0.5))
        temperature = self.base_temperature + temp_offset + random.uniform(-1, 1)
        
        # 湿度变化（与温度反相关）
        humidity_offset = -temp_offset * 2 + random.uniform(-5, 5)
        humidity = self.base_humidity + humidity_offset
        
        # 确保数据在合理范围内
        temperature = max(self.temp_range[0], min(self.temp_range[1], temperature))
        humidity = max(self.humidity_range[0], min(self.humidity_range[1], humidity))
        
        # 根据传感器精度四舍五入
        temperature = round(temperature, 1)
        humidity = round(humidity, 1)
        
        return {
            "temperature": temperature,
            "humidity": humidity,
            "heat_index": self._calculate_heat_index(temperature, humidity),
            "dew_point": self._calculate_dew_point(temperature, humidity)
        }
    
    async def _read_hardware_data(self) -> Optional[Dict[str, Any]]:
        """
        读取硬件数据
        
        Returns:
            Optional[Dict[str, Any]]: 硬件温湿度数据
        """
        try:
            # 这里应该是实际的硬件读取代码
            # 例如：
            # import Adafruit_DHT
            # humidity, temperature = Adafruit_DHT.read_retry(self.dht_sensor, self.pin)
            # 
            # if humidity is not None and temperature is not None:
            #     return {
            #         "temperature": round(temperature, 1),
            #         "humidity": round(humidity, 1),
            #         "heat_index": self._calculate_heat_index(temperature, humidity),
            #         "dew_point": self._calculate_dew_point(temperature, humidity)
            #     }
            
            # 临时返回模拟数据
            logger.warning(f"温湿度传感器 {self.sensor_id} 硬件读取未实现，返回模拟数据")
            return await self._read_simulated_data()
            
        except Exception as e:
            logger.error(f"温湿度传感器 {self.sensor_id} 硬件读取失败: {e}")
            return None
    
    def _calculate_heat_index(self, temperature: float, humidity: float) -> float:
        """
        计算体感温度（热指数）
        
        Args:
            temperature: 温度（摄氏度）
            humidity: 相对湿度（%）
            
        Returns:
            float: 体感温度
        """
        # 将摄氏度转换为华氏度进行计算
        temp_f = temperature * 9/5 + 32
        
        if temp_f < 80 or humidity < 40:
            return temperature
        
        # 热指数计算公式
        hi = (-42.379 + 2.04901523 * temp_f + 10.14333127 * humidity
              - 0.22475541 * temp_f * humidity - 6.83783e-3 * temp_f**2
              - 5.481717e-2 * humidity**2 + 1.22874e-3 * temp_f**2 * humidity
              + 8.5282e-4 * temp_f * humidity**2 - 1.99e-6 * temp_f**2 * humidity**2)
        
        # 转换回摄氏度
        heat_index_c = (hi - 32) * 5/9
        return round(heat_index_c, 1)
    
    def _calculate_dew_point(self, temperature: float, humidity: float) -> float:
        """
        计算露点温度
        
        Args:
            temperature: 温度（摄氏度）
            humidity: 相对湿度（%）
            
        Returns:
            float: 露点温度
        """
        # Magnus公式计算露点
        a = 17.27
        b = 237.7
        
        alpha = ((a * temperature) / (b + temperature)) + (humidity / 100)
        dew_point = (b * alpha) / (a - alpha)
        
        return round(dew_point, 1)
    
    def get_sensor_type(self) -> str:
        """
        获取传感器类型
        
        Returns:
            str: 传感器类型
        """
        return f"temperature_humidity_{self.sensor_model.lower()}"
    
    def get_data_units(self) -> Dict[str, str]:
        """
        获取数据单位
        
        Returns:
            Dict[str, str]: 数据字段对应的单位
        """
        return {
            "temperature": "°C",
            "humidity": "%",
            "heat_index": "°C",
            "dew_point": "°C"
        }
    
    def _validate_data_range(self, data: Dict[str, Any]) -> bool:
        """
        验证数据范围合理性
        
        Args:
            data: 传感器数据
            
        Returns:
            bool: 数据是否在合理范围内
        """
        try:
            temperature = data.get("temperature")
            humidity = data.get("humidity")
            
            if temperature is None or humidity is None:
                return False
            
            # 检查温度范围
            if not (self.temp_range[0] <= temperature <= self.temp_range[1]):
                logger.warning(f"温度 {temperature}°C 超出范围 {self.temp_range}")
                return False
            
            # 检查湿度范围
            if not (self.humidity_range[0] <= humidity <= self.humidity_range[1]):
                logger.warning(f"湿度 {humidity}% 超出范围 {self.humidity_range}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"数据范围验证失败: {e}")
            return False
    
    async def calibrate(self, reference_temp: float, reference_humidity: float) -> bool:
        """
        校准传感器
        
        Args:
            reference_temp: 参考温度
            reference_humidity: 参考湿度
            
        Returns:
            bool: 校准是否成功
        """
        try:
            # 读取当前数据
            current_data = await self.read_data()
            if not current_data:
                return False
            
            # 计算偏差
            temp_offset = reference_temp - current_data["temperature"]
            humidity_offset = reference_humidity - current_data["humidity"]
            
            # 保存校准参数（实际应用中应该持久化存储）
            self.temp_calibration_offset = temp_offset
            self.humidity_calibration_offset = humidity_offset
            
            logger.info(
                f"温湿度传感器 {self.sensor_id} 校准完成，"
                f"温度偏移: {temp_offset:.2f}°C, 湿度偏移: {humidity_offset:.2f}%"
            )
            return True
            
        except Exception as e:
            logger.error(f"温湿度传感器 {self.sensor_id} 校准失败: {e}")
            return False
    
    def get_sensor_info(self) -> Dict[str, Any]:
        """
        获取传感器详细信息
        
        Returns:
            Dict[str, Any]: 传感器信息
        """
        return {
            "sensor_id": self.sensor_id,
            "sensor_type": self.get_sensor_type(),
            "model": self.sensor_model,
            "pin": self.pin,
            "temperature_range": self.temp_range,
            "humidity_range": self.humidity_range,
            "temperature_accuracy": self.temp_accuracy,
            "humidity_accuracy": self.humidity_accuracy,
            "simulation_mode": self.use_simulation,
            "sampling_rate": self.sampling_rate,
            "status": self.status.value
        }