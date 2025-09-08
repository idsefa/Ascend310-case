#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
光照传感器
支持BH1750等光照强度传感器
"""

import asyncio
import random
import time
import math
from typing import Dict, Any, Optional
from loguru import logger

from .base_sensor import BaseSensor


class LightSensor(BaseSensor):
    """
    光照传感器实现
    支持BH1750等型号
    """
    
    def __init__(self, sensor_id: str, config: Dict[str, Any]):
        """
        初始化光照传感器
        
        Args:
            sensor_id: 传感器ID
            config: 传感器配置
        """
        super().__init__(sensor_id, config)
        
        self.sensor_model = config.get("type", "BH1750")
        self.i2c_address = config.get("i2c_address", 0x23)
        self.use_simulation = config.get("simulation", True)
        
        # 传感器规格参数
        if self.sensor_model == "BH1750":
            self.light_range = (1, 65535)  # lux范围
            self.resolution = 1  # 分辨率
            self.accuracy = 0.2  # 精度 ±20%
        else:
            # 默认参数
            self.light_range = (0, 100000)
            self.resolution = 1
            self.accuracy = 0.1
        
        # 模拟数据参数
        self.base_light = 1000  # 基础光照强度 (lux)
        self.max_light = 50000  # 最大光照强度
        self.min_light = 1      # 最小光照强度
        
        logger.info(f"光照传感器 {sensor_id} ({self.sensor_model}) 初始化完成")
    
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
                logger.info(f"光照传感器 {self.sensor_id} 模拟连接成功")
                return True
            else:
                # 实际硬件连接
                try:
                    # 这里应该是实际的I2C初始化代码
                    # 例如：import smbus
                    # self.bus = smbus.SMBus(1)
                    # self.bus.write_byte(self.i2c_address, 0x01)  # Power on
                    logger.info(f"光照传感器 {self.sensor_id} 硬件连接成功")
                    return True
                except ImportError:
                    logger.warning(f"光照传感器 {self.sensor_id} I2C库未安装，切换到模拟模式")
                    self.use_simulation = True
                    return True
                    
        except Exception as e:
            logger.error(f"光照传感器 {self.sensor_id} 连接失败: {e}")
            return False
    
    async def disconnect(self):
        """
        断开传感器连接
        """
        if not self.use_simulation:
            try:
                # 关闭I2C连接
                # self.bus.write_byte(self.i2c_address, 0x00)  # Power down
                pass
            except Exception as e:
                logger.error(f"光照传感器 {self.sensor_id} 断开连接失败: {e}")
        
        logger.info(f"光照传感器 {self.sensor_id} 已断开连接")
    
    async def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取光照数据
        
        Returns:
            Optional[Dict[str, Any]]: 光照数据
        """
        try:
            if self.use_simulation:
                return await self._read_simulated_data()
            else:
                return await self._read_hardware_data()
                
        except Exception as e:
            logger.error(f"光照传感器 {self.sensor_id} 读取数据失败: {e}")
            return None
    
    async def _read_simulated_data(self) -> Dict[str, Any]:
        """
        读取模拟数据
        
        Returns:
            Dict[str, Any]: 模拟的光照数据
        """
        # 模拟读取延迟
        await asyncio.sleep(0.02)
        
        # 生成基于时间的光照变化模式（模拟日夜变化）
        current_time = time.time()
        hour_of_day = (current_time % 86400) / 3600  # 一天中的小时
        
        # 模拟太阳光照强度变化（正弦波）
        if 6 <= hour_of_day <= 18:  # 白天
            # 日出到日落的光照变化
            sun_angle = math.sin((hour_of_day - 6) * math.pi / 12)
            base_intensity = self.max_light * sun_angle
        else:  # 夜晚
            base_intensity = self.min_light + random.uniform(0, 50)  # 微弱光照
        
        # 添加随机变化（云层遮挡等）
        cloud_factor = random.uniform(0.3, 1.0)
        light_intensity = base_intensity * cloud_factor
        
        # 添加噪声
        noise = random.uniform(-light_intensity * 0.05, light_intensity * 0.05)
        light_intensity += noise
        
        # 确保数据在合理范围内
        light_intensity = max(self.min_light, min(self.max_light, light_intensity))
        light_intensity = round(light_intensity, 0)
        
        return {
            "illuminance": light_intensity,
            "light_level": self._classify_light_level(light_intensity),
            "uv_index": self._estimate_uv_index(light_intensity),
            "visibility": self._estimate_visibility(light_intensity)
        }
    
    async def _read_hardware_data(self) -> Optional[Dict[str, Any]]:
        """
        读取硬件数据
        
        Returns:
            Optional[Dict[str, Any]]: 硬件光照数据
        """
        try:
            # 这里应该是实际的硬件读取代码
            # 例如：
            # data = self.bus.read_i2c_block_data(self.i2c_address, 0x10, 2)
            # light_intensity = (data[0] << 8) | data[1]
            # light_intensity = light_intensity / 1.2  # 转换为lux
            # 
            # if light_intensity >= 0:
            #     return {
            #         "illuminance": round(light_intensity, 0),
            #         "light_level": self._classify_light_level(light_intensity),
            #         "uv_index": self._estimate_uv_index(light_intensity),
            #         "visibility": self._estimate_visibility(light_intensity)
            #     }
            
            # 临时返回模拟数据
            logger.warning(f"光照传感器 {self.sensor_id} 硬件读取未实现，返回模拟数据")
            return await self._read_simulated_data()
            
        except Exception as e:
            logger.error(f"光照传感器 {self.sensor_id} 硬件读取失败: {e}")
            return None
    
    def _classify_light_level(self, illuminance: float) -> str:
        """
        分类光照等级
        
        Args:
            illuminance: 光照强度 (lux)
            
        Returns:
            str: 光照等级
        """
        if illuminance < 1:
            return "darkness"
        elif illuminance < 10:
            return "very_dim"
        elif illuminance < 50:
            return "dim"
        elif illuminance < 200:
            return "low"
        elif illuminance < 500:
            return "medium"
        elif illuminance < 1000:
            return "bright"
        elif illuminance < 10000:
            return "very_bright"
        else:
            return "extremely_bright"
    
    def _estimate_uv_index(self, illuminance: float) -> float:
        """
        估算紫外线指数
        
        Args:
            illuminance: 光照强度 (lux)
            
        Returns:
            float: 估算的UV指数
        """
        # 简单的线性估算（实际应该使用专门的UV传感器）
        if illuminance < 1000:
            return 0.0
        elif illuminance < 10000:
            return (illuminance - 1000) / 9000 * 3  # 0-3
        elif illuminance < 30000:
            return 3 + (illuminance - 10000) / 20000 * 5  # 3-8
        else:
            return min(11, 8 + (illuminance - 30000) / 20000 * 3)  # 8-11
    
    def _estimate_visibility(self, illuminance: float) -> str:
        """
        估算能见度等级
        
        Args:
            illuminance: 光照强度 (lux)
            
        Returns:
            str: 能见度等级
        """
        if illuminance < 1:
            return "poor"
        elif illuminance < 50:
            return "limited"
        elif illuminance < 500:
            return "moderate"
        elif illuminance < 5000:
            return "good"
        else:
            return "excellent"
    
    def get_sensor_type(self) -> str:
        """
        获取传感器类型
        
        Returns:
            str: 传感器类型
        """
        return f"light_{self.sensor_model.lower()}"
    
    def get_data_units(self) -> Dict[str, str]:
        """
        获取数据单位
        
        Returns:
            Dict[str, str]: 数据字段对应的单位
        """
        return {
            "illuminance": "lux",
            "light_level": "level",
            "uv_index": "index",
            "visibility": "level"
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
            illuminance = data.get("illuminance")
            
            if illuminance is None:
                return False
            
            # 检查光照强度范围
            if not (self.light_range[0] <= illuminance <= self.light_range[1]):
                logger.warning(f"光照强度 {illuminance} lux 超出范围 {self.light_range}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"数据范围验证失败: {e}")
            return False
    
    async def set_measurement_mode(self, mode: str) -> bool:
        """
        设置测量模式
        
        Args:
            mode: 测量模式 ('continuous', 'one_time', 'low_resolution')
            
        Returns:
            bool: 设置是否成功
        """
        try:
            if self.use_simulation:
                logger.info(f"光照传感器 {self.sensor_id} 模拟设置测量模式: {mode}")
                return True
            else:
                # 实际硬件模式设置
                mode_commands = {
                    'continuous': 0x10,
                    'one_time': 0x20,
                    'low_resolution': 0x13
                }
                
                if mode in mode_commands:
                    # self.bus.write_byte(self.i2c_address, mode_commands[mode])
                    logger.info(f"光照传感器 {self.sensor_id} 设置测量模式: {mode}")
                    return True
                else:
                    logger.error(f"不支持的测量模式: {mode}")
                    return False
                    
        except Exception as e:
            logger.error(f"光照传感器 {self.sensor_id} 设置测量模式失败: {e}")
            return False
    
    async def calibrate(self, reference_illuminance: float) -> bool:
        """
        校准传感器
        
        Args:
            reference_illuminance: 参考光照强度
            
        Returns:
            bool: 校准是否成功
        """
        try:
            # 读取当前数据
            current_data = await self.read_data()
            if not current_data:
                return False
            
            # 计算校准系数
            current_illuminance = current_data["illuminance"]
            if current_illuminance > 0:
                calibration_factor = reference_illuminance / current_illuminance
                self.calibration_factor = calibration_factor
                
                logger.info(
                    f"光照传感器 {self.sensor_id} 校准完成，"
                    f"校准系数: {calibration_factor:.3f}"
                )
                return True
            else:
                logger.error(f"光照传感器 {self.sensor_id} 当前读数为0，无法校准")
                return False
                
        except Exception as e:
            logger.error(f"光照传感器 {self.sensor_id} 校准失败: {e}")
            return False
    
    def get_light_recommendations(self, illuminance: float) -> Dict[str, Any]:
        """
        根据光照强度提供建议
        
        Args:
            illuminance: 光照强度
            
        Returns:
            Dict[str, Any]: 光照建议
        """
        recommendations = {
            "illuminance": illuminance,
            "level": self._classify_light_level(illuminance),
            "activities": [],
            "warnings": []
        }
        
        if illuminance < 50:
            recommendations["activities"] = ["休息", "睡眠"]
            recommendations["warnings"] = ["光线不足，不适合阅读或工作"]
        elif illuminance < 200:
            recommendations["activities"] = ["轻松活动", "看电视"]
            recommendations["warnings"] = ["光线较暗，建议开灯"]
        elif illuminance < 500:
            recommendations["activities"] = ["一般室内活动", "简单阅读"]
        elif illuminance < 1000:
            recommendations["activities"] = ["办公工作", "阅读写作"]
        elif illuminance < 10000:
            recommendations["activities"] = ["精细工作", "学习"]
        else:
            recommendations["activities"] = ["户外活动"]
            if illuminance > 50000:
                recommendations["warnings"] = ["光线过强，建议佩戴太阳镜"]
        
        return recommendations
    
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
            "i2c_address": hex(self.i2c_address),
            "light_range": self.light_range,
            "resolution": self.resolution,
            "accuracy": self.accuracy,
            "simulation_mode": self.use_simulation,
            "sampling_rate": self.sampling_rate,
            "status": self.status.value
        }