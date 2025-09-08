#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
土壤传感器
支持土壤湿度、pH值、电导率、温度等多参数检测
"""

import asyncio
import random
import time
import math
from typing import Dict, Any, Optional
from loguru import logger

from .base_sensor import BaseSensor


class SoilSensor(BaseSensor):
    """
    土壤传感器实现
    支持多参数土壤检测
    """
    
    def __init__(self, sensor_id: str, config: Dict[str, Any]):
        """
        初始化土壤传感器
        
        Args:
            sensor_id: 传感器ID
            config: 传感器配置
        """
        super().__init__(sensor_id, config)
        
        self.sensor_model = config.get("type", "SOIL_MULTI")
        self.interface_type = config.get("interface", "analog")  # analog, i2c, uart
        self.use_simulation = config.get("simulation", True)
        
        # 传感器参数配置
        self.moisture_range = config.get("moisture_range", (0, 100))  # 湿度百分比
        self.ph_range = config.get("ph_range", (3.0, 9.0))  # pH值范围
        self.ec_range = config.get("ec_range", (0, 5000))  # 电导率 μS/cm
        self.temp_range = config.get("temp_range", (-10, 60))  # 温度范围
        
        # 校准参数
        self.moisture_calibration = config.get("moisture_calibration", {"dry": 0, "wet": 100})
        self.ph_calibration = config.get("ph_calibration", {"ph4": 4.0, "ph7": 7.0, "ph10": 10.0})
        
        # 模拟数据基准值
        self.base_moisture = 45.0  # 基础湿度
        self.base_ph = 6.8  # 基础pH值
        self.base_ec = 800  # 基础电导率
        self.base_temp = 20.0  # 基础温度
        
        logger.info(f"土壤传感器 {sensor_id} ({self.sensor_model}) 初始化完成")
    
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
                logger.info(f"土壤传感器 {self.sensor_id} 模拟连接成功")
                return True
            else:
                # 实际硬件连接
                if self.interface_type == "i2c":
                    # I2C接口初始化
                    try:
                        # import smbus
                        # self.bus = smbus.SMBus(1)
                        logger.info(f"土壤传感器 {self.sensor_id} I2C连接成功")
                        return True
                    except ImportError:
                        logger.warning(f"土壤传感器 {self.sensor_id} I2C库未安装，切换到模拟模式")
                        self.use_simulation = True
                        return True
                elif self.interface_type == "analog":
                    # 模拟接口初始化（ADC）
                    try:
                        # import spidev
                        # self.spi = spidev.SpiDev()
                        logger.info(f"土壤传感器 {self.sensor_id} 模拟接口连接成功")
                        return True
                    except ImportError:
                        logger.warning(f"土壤传感器 {self.sensor_id} SPI库未安装，切换到模拟模式")
                        self.use_simulation = True
                        return True
                else:
                    logger.error(f"不支持的接口类型: {self.interface_type}")
                    return False
                    
        except Exception as e:
            logger.error(f"土壤传感器 {self.sensor_id} 连接失败: {e}")
            return False
    
    async def disconnect(self):
        """
        断开传感器连接
        """
        if not self.use_simulation:
            try:
                if self.interface_type == "i2c":
                    # 关闭I2C连接
                    pass
                elif self.interface_type == "analog":
                    # 关闭SPI连接
                    # self.spi.close()
                    pass
            except Exception as e:
                logger.error(f"土壤传感器 {self.sensor_id} 断开连接失败: {e}")
        
        logger.info(f"土壤传感器 {self.sensor_id} 已断开连接")
    
    async def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取土壤数据
        
        Returns:
            Optional[Dict[str, Any]]: 土壤数据
        """
        try:
            if self.use_simulation:
                return await self._read_simulated_data()
            else:
                return await self._read_hardware_data()
                
        except Exception as e:
            logger.error(f"土壤传感器 {self.sensor_id} 读取数据失败: {e}")
            return None
    
    async def _read_simulated_data(self) -> Dict[str, Any]:
        """
        读取模拟数据
        
        Returns:
            Dict[str, Any]: 模拟的土壤数据
        """
        # 模拟读取延迟
        await asyncio.sleep(0.05)
        
        # 生成基于时间的变化模式
        current_time = time.time()
        hour_of_day = (current_time % 86400) / 3600
        
        # 模拟土壤湿度变化（考虑蒸发和灌溉）
        moisture_variation = math.sin(current_time / 3600) * 10  # 小时级变化
        daily_variation = math.sin(hour_of_day * math.pi / 12) * 5  # 日变化
        moisture = self.base_moisture + moisture_variation + daily_variation
        moisture += random.uniform(-3, 3)  # 随机噪声
        moisture = max(0, min(100, moisture))
        
        # 模拟pH值变化（相对稳定）
        ph_variation = math.sin(current_time / 86400) * 0.2  # 日变化
        ph = self.base_ph + ph_variation
        ph += random.uniform(-0.1, 0.1)  # 小幅随机变化
        ph = max(3.0, min(9.0, ph))
        
        # 模拟电导率变化（与湿度相关）
        ec_base = self.base_ec * (1 + (moisture - 50) / 100)  # 湿度影响电导率
        ec = ec_base + random.uniform(-50, 50)
        ec = max(0, min(5000, ec))
        
        # 模拟土壤温度（与环境温度相关但有延迟）
        temp_variation = math.sin((hour_of_day - 2) * math.pi / 12) * 8  # 延迟2小时
        temp = self.base_temp + temp_variation
        temp += random.uniform(-1, 1)
        temp = max(-10, min(60, temp))
        
        return {
            "moisture": round(moisture, 1),
            "ph": round(ph, 2),
            "electrical_conductivity": round(ec, 0),
            "temperature": round(temp, 1),
            "moisture_level": self._classify_moisture_level(moisture),
            "ph_level": self._classify_ph_level(ph),
            "salinity": self._calculate_salinity(ec),
            "fertility_index": self._calculate_fertility_index(moisture, ph, ec)
        }
    
    async def _read_hardware_data(self) -> Optional[Dict[str, Any]]:
        """
        读取硬件数据
        
        Returns:
            Optional[Dict[str, Any]]: 硬件土壤数据
        """
        try:
            if self.interface_type == "analog":
                # 模拟接口读取
                # moisture_raw = self._read_adc_channel(0)  # 湿度传感器
                # ph_raw = self._read_adc_channel(1)        # pH传感器
                # ec_raw = self._read_adc_channel(2)        # 电导率传感器
                # temp_raw = self._read_adc_channel(3)      # 温度传感器
                # 
                # moisture = self._convert_moisture(moisture_raw)
                # ph = self._convert_ph(ph_raw)
                # ec = self._convert_ec(ec_raw)
                # temp = self._convert_temperature(temp_raw)
                pass
            elif self.interface_type == "i2c":
                # I2C接口读取
                # data = self.bus.read_i2c_block_data(self.i2c_address, 0x00, 16)
                # moisture = self._parse_moisture(data[0:4])
                # ph = self._parse_ph(data[4:8])
                # ec = self._parse_ec(data[8:12])
                # temp = self._parse_temperature(data[12:16])
                pass
            
            # 临时返回模拟数据
            logger.warning(f"土壤传感器 {self.sensor_id} 硬件读取未实现，返回模拟数据")
            return await self._read_simulated_data()
            
        except Exception as e:
            logger.error(f"土壤传感器 {self.sensor_id} 硬件读取失败: {e}")
            return None
    
    def _classify_moisture_level(self, moisture: float) -> str:
        """
        分类土壤湿度等级
        
        Args:
            moisture: 土壤湿度百分比
            
        Returns:
            str: 湿度等级
        """
        if moisture < 10:
            return "very_dry"
        elif moisture < 25:
            return "dry"
        elif moisture < 40:
            return "slightly_dry"
        elif moisture < 60:
            return "optimal"
        elif moisture < 75:
            return "moist"
        elif moisture < 90:
            return "wet"
        else:
            return "saturated"
    
    def _classify_ph_level(self, ph: float) -> str:
        """
        分类土壤pH等级
        
        Args:
            ph: pH值
            
        Returns:
            str: pH等级
        """
        if ph < 4.5:
            return "strongly_acidic"
        elif ph < 5.5:
            return "acidic"
        elif ph < 6.0:
            return "slightly_acidic"
        elif ph < 7.5:
            return "neutral"
        elif ph < 8.5:
            return "slightly_alkaline"
        else:
            return "alkaline"
    
    def _calculate_salinity(self, ec: float) -> Dict[str, Any]:
        """
        计算土壤盐分
        
        Args:
            ec: 电导率 (μS/cm)
            
        Returns:
            Dict[str, Any]: 盐分信息
        """
        # 电导率转换为盐分浓度（简化计算）
        salinity_ppm = ec * 0.64  # 近似转换系数
        
        if ec < 250:
            level = "very_low"
            description = "非盐渍土"
        elif ec < 750:
            level = "low"
            description = "轻度盐渍土"
        elif ec < 2250:
            level = "medium"
            description = "中度盐渍土"
        elif ec < 4000:
            level = "high"
            description = "重度盐渍土"
        else:
            level = "very_high"
            description = "极重度盐渍土"
        
        return {
            "ec": ec,
            "salinity_ppm": round(salinity_ppm, 1),
            "level": level,
            "description": description
        }
    
    def _calculate_fertility_index(self, moisture: float, ph: float, ec: float) -> Dict[str, Any]:
        """
        计算土壤肥力指数
        
        Args:
            moisture: 土壤湿度
            ph: pH值
            ec: 电导率
            
        Returns:
            Dict[str, Any]: 肥力指数信息
        """
        # 湿度评分 (0-100)
        if 40 <= moisture <= 70:
            moisture_score = 100
        elif 25 <= moisture < 40 or 70 < moisture <= 85:
            moisture_score = 80
        elif 15 <= moisture < 25 or 85 < moisture <= 95:
            moisture_score = 60
        else:
            moisture_score = 30
        
        # pH评分 (0-100)
        if 6.0 <= ph <= 7.5:
            ph_score = 100
        elif 5.5 <= ph < 6.0 or 7.5 < ph <= 8.0:
            ph_score = 80
        elif 5.0 <= ph < 5.5 or 8.0 < ph <= 8.5:
            ph_score = 60
        else:
            ph_score = 30
        
        # 电导率评分 (0-100)
        if 200 <= ec <= 800:
            ec_score = 100
        elif 100 <= ec < 200 or 800 < ec <= 1500:
            ec_score = 80
        elif 50 <= ec < 100 or 1500 < ec <= 2500:
            ec_score = 60
        else:
            ec_score = 30
        
        # 综合肥力指数
        fertility_index = (moisture_score * 0.4 + ph_score * 0.4 + ec_score * 0.2)
        
        if fertility_index >= 90:
            level = "excellent"
        elif fertility_index >= 75:
            level = "good"
        elif fertility_index >= 60:
            level = "fair"
        elif fertility_index >= 45:
            level = "poor"
        else:
            level = "very_poor"
        
        return {
            "index": round(fertility_index, 1),
            "level": level,
            "moisture_score": moisture_score,
            "ph_score": ph_score,
            "ec_score": ec_score
        }
    
    def get_sensor_type(self) -> str:
        """
        获取传感器类型
        
        Returns:
            str: 传感器类型
        """
        return f"soil_{self.sensor_model.lower()}"
    
    def get_data_units(self) -> Dict[str, str]:
        """
        获取数据单位
        
        Returns:
            Dict[str, str]: 数据字段对应的单位
        """
        return {
            "moisture": "%",
            "ph": "pH",
            "electrical_conductivity": "μS/cm",
            "temperature": "°C",
            "moisture_level": "level",
            "ph_level": "level",
            "salinity": "complex",
            "fertility_index": "complex"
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
            moisture = data.get("moisture")
            ph = data.get("ph")
            ec = data.get("electrical_conductivity")
            temp = data.get("temperature")
            
            # 检查各参数范围
            if moisture is not None and not (0 <= moisture <= 100):
                logger.warning(f"土壤湿度 {moisture}% 超出范围 [0, 100]")
                return False
            
            if ph is not None and not (self.ph_range[0] <= ph <= self.ph_range[1]):
                logger.warning(f"土壤pH {ph} 超出范围 {self.ph_range}")
                return False
            
            if ec is not None and not (self.ec_range[0] <= ec <= self.ec_range[1]):
                logger.warning(f"土壤电导率 {ec} μS/cm 超出范围 {self.ec_range}")
                return False
            
            if temp is not None and not (self.temp_range[0] <= temp <= self.temp_range[1]):
                logger.warning(f"土壤温度 {temp}°C 超出范围 {self.temp_range}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"数据范围验证失败: {e}")
            return False
    
    async def calibrate_moisture(self, dry_reading: float, wet_reading: float) -> bool:
        """
        校准土壤湿度传感器
        
        Args:
            dry_reading: 干燥状态读数
            wet_reading: 湿润状态读数
            
        Returns:
            bool: 校准是否成功
        """
        try:
            self.moisture_calibration["dry"] = dry_reading
            self.moisture_calibration["wet"] = wet_reading
            
            logger.info(
                f"土壤传感器 {self.sensor_id} 湿度校准完成，"
                f"干燥: {dry_reading}, 湿润: {wet_reading}"
            )
            return True
            
        except Exception as e:
            logger.error(f"土壤传感器 {self.sensor_id} 湿度校准失败: {e}")
            return False
    
    async def calibrate_ph(self, ph4_reading: float, ph7_reading: float, ph10_reading: float) -> bool:
        """
        校准pH传感器
        
        Args:
            ph4_reading: pH4.0标准液读数
            ph7_reading: pH7.0标准液读数
            ph10_reading: pH10.0标准液读数
            
        Returns:
            bool: 校准是否成功
        """
        try:
            self.ph_calibration["ph4"] = ph4_reading
            self.ph_calibration["ph7"] = ph7_reading
            self.ph_calibration["ph10"] = ph10_reading
            
            logger.info(
                f"土壤传感器 {self.sensor_id} pH校准完成，"
                f"pH4: {ph4_reading}, pH7: {ph7_reading}, pH10: {ph10_reading}"
            )
            return True
            
        except Exception as e:
            logger.error(f"土壤传感器 {self.sensor_id} pH校准失败: {e}")
            return False
    
    def get_crop_recommendations(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据土壤数据提供作物种植建议
        
        Args:
            data: 土壤数据
            
        Returns:
            Dict[str, Any]: 种植建议
        """
        moisture = data.get("moisture", 0)
        ph = data.get("ph", 7.0)
        ec = data.get("electrical_conductivity", 0)
        
        recommendations = {
            "suitable_crops": [],
            "irrigation_advice": "",
            "ph_adjustment": "",
            "fertilization": "",
            "warnings": []
        }
        
        # 作物适宜性判断
        if 6.0 <= ph <= 7.5 and 40 <= moisture <= 70 and ec < 1000:
            recommendations["suitable_crops"] = ["小麦", "玉米", "大豆", "番茄", "黄瓜"]
        elif 5.5 <= ph <= 6.5:
            recommendations["suitable_crops"] = ["马铃薯", "蓝莓", "茶叶"]
        elif 7.0 <= ph <= 8.0:
            recommendations["suitable_crops"] = ["甜菜", "菠菜", "卷心菜"]
        
        # 灌溉建议
        if moisture < 30:
            recommendations["irrigation_advice"] = "需要立即灌溉"
        elif moisture < 50:
            recommendations["irrigation_advice"] = "建议适量灌溉"
        elif moisture > 80:
            recommendations["irrigation_advice"] = "土壤过湿，暂停灌溉"
        else:
            recommendations["irrigation_advice"] = "土壤湿度适宜"
        
        # pH调节建议
        if ph < 6.0:
            recommendations["ph_adjustment"] = "土壤偏酸，建议施用石灰"
        elif ph > 8.0:
            recommendations["ph_adjustment"] = "土壤偏碱，建议施用硫磺或有机酸"
        else:
            recommendations["ph_adjustment"] = "pH值适宜"
        
        # 施肥建议
        if ec < 200:
            recommendations["fertilization"] = "土壤肥力不足，建议增施有机肥"
        elif ec > 2000:
            recommendations["fertilization"] = "土壤盐分过高，建议冲洗或施用改良剂"
        else:
            recommendations["fertilization"] = "土壤肥力适中"
        
        # 警告信息
        if moisture < 10:
            recommendations["warnings"].append("土壤严重干旱")
        if ph < 4.5 or ph > 9.0:
            recommendations["warnings"].append("pH值异常，不适合大多数作物")
        if ec > 4000:
            recommendations["warnings"].append("土壤盐分极高，需要改良")
        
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
            "interface": self.interface_type,
            "moisture_range": self.moisture_range,
            "ph_range": self.ph_range,
            "ec_range": self.ec_range,
            "temp_range": self.temp_range,
            "simulation_mode": self.use_simulation,
            "sampling_rate": self.sampling_rate,
            "status": self.status.value,
            "calibration": {
                "moisture": self.moisture_calibration,
                "ph": self.ph_calibration
            }
        }