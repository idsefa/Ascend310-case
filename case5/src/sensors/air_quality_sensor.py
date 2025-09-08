#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
空气质量传感器
支持PM2.5、PM10、CO2、VOC、甲醛等多参数空气质量检测
"""

import asyncio
import random
import time
import math
from typing import Dict, Any, Optional
from loguru import logger

from .base_sensor import BaseSensor


class AirQualitySensor(BaseSensor):
    """
    空气质量传感器实现
    支持多参数空气质量检测
    """
    
    def __init__(self, sensor_id: str, config: Dict[str, Any]):
        """
        初始化空气质量传感器
        
        Args:
            sensor_id: 传感器ID
            config: 传感器配置
        """
        super().__init__(sensor_id, config)
        
        self.sensor_model = config.get("type", "AIR_MULTI")
        self.interface_type = config.get("interface", "uart")  # uart, i2c
        self.use_simulation = config.get("simulation", True)
        
        # 传感器参数范围
        self.pm25_range = config.get("pm25_range", (0, 500))  # μg/m³
        self.pm10_range = config.get("pm10_range", (0, 500))  # μg/m³
        self.co2_range = config.get("co2_range", (400, 5000))  # ppm
        self.voc_range = config.get("voc_range", (0, 1000))  # ppb
        self.formaldehyde_range = config.get("formaldehyde_range", (0, 1.0))  # mg/m³
        
        # 模拟数据基准值
        self.base_pm25 = 25.0  # 基础PM2.5
        self.base_pm10 = 40.0  # 基础PM10
        self.base_co2 = 450.0  # 基础CO2
        self.base_voc = 50.0   # 基础VOC
        self.base_formaldehyde = 0.05  # 基础甲醛
        
        # 空气质量标准
        self.aqi_standards = {
            "pm25": [(0, 12), (12.1, 35.4), (35.5, 55.4), (55.5, 150.4), (150.5, 250.4), (250.5, 500.4)],
            "pm10": [(0, 54), (55, 154), (155, 254), (255, 354), (355, 424), (425, 604)],
            "co2": [(400, 600), (601, 800), (801, 1000), (1001, 1500), (1501, 2000), (2001, 5000)]
        }
        
        logger.info(f"空气质量传感器 {sensor_id} ({self.sensor_model}) 初始化完成")
    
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
                logger.info(f"空气质量传感器 {self.sensor_id} 模拟连接成功")
                return True
            else:
                # 实际硬件连接
                if self.interface_type == "uart":
                    try:
                        # import serial
                        # self.serial = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)
                        logger.info(f"空气质量传感器 {self.sensor_id} UART连接成功")
                        return True
                    except ImportError:
                        logger.warning(f"空气质量传感器 {self.sensor_id} Serial库未安装，切换到模拟模式")
                        self.use_simulation = True
                        return True
                elif self.interface_type == "i2c":
                    try:
                        # import smbus
                        # self.bus = smbus.SMBus(1)
                        logger.info(f"空气质量传感器 {self.sensor_id} I2C连接成功")
                        return True
                    except ImportError:
                        logger.warning(f"空气质量传感器 {self.sensor_id} I2C库未安装，切换到模拟模式")
                        self.use_simulation = True
                        return True
                else:
                    logger.error(f"不支持的接口类型: {self.interface_type}")
                    return False
                    
        except Exception as e:
            logger.error(f"空气质量传感器 {self.sensor_id} 连接失败: {e}")
            return False
    
    async def disconnect(self):
        """
        断开传感器连接
        """
        if not self.use_simulation:
            try:
                if self.interface_type == "uart":
                    # 关闭串口连接
                    # self.serial.close()
                    pass
                elif self.interface_type == "i2c":
                    # 关闭I2C连接
                    pass
            except Exception as e:
                logger.error(f"空气质量传感器 {self.sensor_id} 断开连接失败: {e}")
        
        logger.info(f"空气质量传感器 {self.sensor_id} 已断开连接")
    
    async def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取空气质量数据
        
        Returns:
            Optional[Dict[str, Any]]: 空气质量数据
        """
        try:
            if self.use_simulation:
                return await self._read_simulated_data()
            else:
                return await self._read_hardware_data()
                
        except Exception as e:
            logger.error(f"空气质量传感器 {self.sensor_id} 读取数据失败: {e}")
            return None
    
    async def _read_simulated_data(self) -> Dict[str, Any]:
        """
        读取模拟数据
        
        Returns:
            Dict[str, Any]: 模拟的空气质量数据
        """
        # 模拟读取延迟
        await asyncio.sleep(0.1)
        
        # 生成基于时间的变化模式
        current_time = time.time()
        hour_of_day = (current_time % 86400) / 3600
        
        # 模拟PM2.5变化（考虑交通高峰、工业活动等）
        traffic_factor = 1.0
        if 7 <= hour_of_day <= 9 or 17 <= hour_of_day <= 19:  # 交通高峰
            traffic_factor = 1.5
        elif 22 <= hour_of_day or hour_of_day <= 6:  # 夜间
            traffic_factor = 0.7
        
        pm25_variation = math.sin(current_time / 7200) * 10  # 2小时周期变化
        pm25 = self.base_pm25 * traffic_factor + pm25_variation
        pm25 += random.uniform(-5, 8)  # 随机变化，污染倾向
        pm25 = max(0, min(500, pm25))
        
        # PM10通常比PM2.5高
        pm10 = pm25 * random.uniform(1.2, 1.8) + random.uniform(-3, 5)
        pm10 = max(pm25, min(500, pm10))
        
        # 模拟CO2变化（室内外差异、人员活动）
        co2_variation = math.sin(hour_of_day * math.pi / 12) * 50  # 日变化
        co2 = self.base_co2 + co2_variation
        if 8 <= hour_of_day <= 18:  # 白天活动增加
            co2 += random.uniform(50, 150)
        co2 += random.uniform(-20, 30)
        co2 = max(400, min(5000, co2))
        
        # 模拟VOC变化
        voc_variation = math.sin(current_time / 3600) * 20  # 小时级变化
        voc = self.base_voc + voc_variation
        voc += random.uniform(-10, 15)
        voc = max(0, min(1000, voc))
        
        # 模拟甲醛变化（相对稳定，温度影响）
        formaldehyde = self.base_formaldehyde * random.uniform(0.8, 1.3)
        formaldehyde = max(0, min(1.0, formaldehyde))
        
        # 计算综合空气质量指数
        aqi = self._calculate_aqi(pm25, pm10, co2)
        
        return {
            "pm25": round(pm25, 1),
            "pm10": round(pm10, 1),
            "co2": round(co2, 0),
            "voc": round(voc, 1),
            "formaldehyde": round(formaldehyde, 3),
            "aqi": aqi,
            "air_quality_level": self._get_air_quality_level(aqi["aqi"]),
            "health_advice": self._get_health_advice(aqi["aqi"]),
            "pollution_sources": self._identify_pollution_sources(pm25, pm10, co2, voc, formaldehyde)
        }
    
    async def _read_hardware_data(self) -> Optional[Dict[str, Any]]:
        """
        读取硬件数据
        
        Returns:
            Optional[Dict[str, Any]]: 硬件空气质量数据
        """
        try:
            if self.interface_type == "uart":
                # UART接口读取
                # self.serial.write(b'\x42\x4D\xE2\x00\x00\x01\x71')  # 读取命令
                # response = self.serial.read(32)  # 读取响应
                # if len(response) >= 32:
                #     pm25 = (response[10] << 8) | response[11]
                #     pm10 = (response[12] << 8) | response[13]
                #     # 解析其他数据...
                pass
            elif self.interface_type == "i2c":
                # I2C接口读取
                # data = self.bus.read_i2c_block_data(self.i2c_address, 0x00, 20)
                # pm25 = (data[0] << 8) | data[1]
                # pm10 = (data[2] << 8) | data[3]
                # co2 = (data[4] << 8) | data[5]
                # # 解析其他数据...
                pass
            
            # 临时返回模拟数据
            logger.warning(f"空气质量传感器 {self.sensor_id} 硬件读取未实现，返回模拟数据")
            return await self._read_simulated_data()
            
        except Exception as e:
            logger.error(f"空气质量传感器 {self.sensor_id} 硬件读取失败: {e}")
            return None
    
    def _calculate_aqi(self, pm25: float, pm10: float, co2: float) -> Dict[str, Any]:
        """
        计算空气质量指数
        
        Args:
            pm25: PM2.5浓度
            pm10: PM10浓度
            co2: CO2浓度
            
        Returns:
            Dict[str, Any]: AQI信息
        """
        def calculate_sub_aqi(concentration: float, standards: list) -> int:
            """计算单项AQI"""
            aqi_ranges = [50, 100, 150, 200, 300, 500]
            
            for i, (low, high) in enumerate(standards):
                if low <= concentration <= high:
                    if i == 0:
                        return int((concentration - low) / (high - low) * aqi_ranges[i])
                    else:
                        return int(aqi_ranges[i-1] + (concentration - low) / (high - low) * 
                                 (aqi_ranges[i] - aqi_ranges[i-1]))
            
            return 500  # 超出范围
        
        # 计算各项AQI
        pm25_aqi = calculate_sub_aqi(pm25, self.aqi_standards["pm25"])
        pm10_aqi = calculate_sub_aqi(pm10, self.aqi_standards["pm10"])
        co2_aqi = calculate_sub_aqi(co2, self.aqi_standards["co2"])
        
        # 综合AQI取最大值
        overall_aqi = max(pm25_aqi, pm10_aqi, co2_aqi)
        
        # 确定主要污染物
        primary_pollutant = "PM2.5"
        if pm10_aqi == overall_aqi:
            primary_pollutant = "PM10"
        elif co2_aqi == overall_aqi:
            primary_pollutant = "CO2"
        
        return {
            "aqi": overall_aqi,
            "primary_pollutant": primary_pollutant,
            "pm25_aqi": pm25_aqi,
            "pm10_aqi": pm10_aqi,
            "co2_aqi": co2_aqi
        }
    
    def _get_air_quality_level(self, aqi: int) -> Dict[str, str]:
        """
        获取空气质量等级
        
        Args:
            aqi: 空气质量指数
            
        Returns:
            Dict[str, str]: 空气质量等级信息
        """
        if aqi <= 50:
            return {"level": "excellent", "description": "优", "color": "green"}
        elif aqi <= 100:
            return {"level": "good", "description": "良", "color": "yellow"}
        elif aqi <= 150:
            return {"level": "lightly_polluted", "description": "轻度污染", "color": "orange"}
        elif aqi <= 200:
            return {"level": "moderately_polluted", "description": "中度污染", "color": "red"}
        elif aqi <= 300:
            return {"level": "heavily_polluted", "description": "重度污染", "color": "purple"}
        else:
            return {"level": "severely_polluted", "description": "严重污染", "color": "maroon"}
    
    def _get_health_advice(self, aqi: int) -> Dict[str, Any]:
        """
        获取健康建议
        
        Args:
            aqi: 空气质量指数
            
        Returns:
            Dict[str, Any]: 健康建议
        """
        if aqi <= 50:
            return {
                "general": "空气质量令人满意，基本无空气污染",
                "sensitive": "各类人群可正常活动",
                "outdoor_activities": "适宜",
                "window_opening": "建议开窗通风"
            }
        elif aqi <= 100:
            return {
                "general": "空气质量可接受，但某些污染物可能对极少数异常敏感人群健康有较弱影响",
                "sensitive": "极少数异常敏感人群应减少户外活动",
                "outdoor_activities": "适宜",
                "window_opening": "可以开窗通风"
            }
        elif aqi <= 150:
            return {
                "general": "易感人群症状有轻度加剧，健康人群出现刺激症状",
                "sensitive": "儿童、老年人及心脏病、呼吸系统疾病患者应减少长时间、高强度的户外锻炼",
                "outdoor_activities": "减少户外活动",
                "window_opening": "减少开窗时间"
            }
        elif aqi <= 200:
            return {
                "general": "进一步加剧易感人群症状，可能对健康人群心脏、呼吸系统有影响",
                "sensitive": "儿童、老年人及心脏病、呼吸系统疾病患者避免长时间、高强度的户外锻炼，一般人群适量减少户外运动",
                "outdoor_activities": "不适宜",
                "window_opening": "关闭门窗"
            }
        elif aqi <= 300:
            return {
                "general": "心脏病和肺病患者症状显著加剧，运动耐受力降低，健康人群普遍出现症状",
                "sensitive": "儿童、老年人和病人应停留在室内，避免体力消耗，一般人群应避免户外活动",
                "outdoor_activities": "避免户外活动",
                "window_opening": "关闭门窗，使用空气净化器"
            }
        else:
            return {
                "general": "健康人群运动耐受力降低，有明显强烈症状，提前出现某些疾病",
                "sensitive": "儿童、老年人和病人应停留在室内，避免体力消耗，一般人群应避免户外活动",
                "outdoor_activities": "停止户外活动",
                "window_opening": "关闭门窗，使用空气净化器"
            }
    
    def _identify_pollution_sources(self, pm25: float, pm10: float, co2: float, 
                                  voc: float, formaldehyde: float) -> list:
        """
        识别可能的污染源
        
        Args:
            pm25: PM2.5浓度
            pm10: PM10浓度
            co2: CO2浓度
            voc: VOC浓度
            formaldehyde: 甲醛浓度
            
        Returns:
            list: 可能的污染源列表
        """
        sources = []
        
        if pm25 > 75:
            sources.append("机动车尾气")
            sources.append("工业排放")
        
        if pm10 > 150:
            sources.append("建筑工地扬尘")
            sources.append("道路扬尘")
        
        if co2 > 1000:
            sources.append("人员密集")
            sources.append("通风不良")
        
        if voc > 100:
            sources.append("装修材料")
            sources.append("化学用品")
            sources.append("油漆涂料")
        
        if formaldehyde > 0.1:
            sources.append("新装修")
            sources.append("人造板材")
            sources.append("纺织品")
        
        return sources
    
    def get_sensor_type(self) -> str:
        """
        获取传感器类型
        
        Returns:
            str: 传感器类型
        """
        return f"air_quality_{self.sensor_model.lower()}"
    
    def get_data_units(self) -> Dict[str, str]:
        """
        获取数据单位
        
        Returns:
            Dict[str, str]: 数据字段对应的单位
        """
        return {
            "pm25": "μg/m³",
            "pm10": "μg/m³",
            "co2": "ppm",
            "voc": "ppb",
            "formaldehyde": "mg/m³",
            "aqi": "index",
            "air_quality_level": "level",
            "health_advice": "text",
            "pollution_sources": "list"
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
            pm25 = data.get("pm25")
            pm10 = data.get("pm10")
            co2 = data.get("co2")
            voc = data.get("voc")
            formaldehyde = data.get("formaldehyde")
            
            # 检查各参数范围
            if pm25 is not None and not (self.pm25_range[0] <= pm25 <= self.pm25_range[1]):
                logger.warning(f"PM2.5 {pm25} μg/m³ 超出范围 {self.pm25_range}")
                return False
            
            if pm10 is not None and not (self.pm10_range[0] <= pm10 <= self.pm10_range[1]):
                logger.warning(f"PM10 {pm10} μg/m³ 超出范围 {self.pm10_range}")
                return False
            
            if co2 is not None and not (self.co2_range[0] <= co2 <= self.co2_range[1]):
                logger.warning(f"CO2 {co2} ppm 超出范围 {self.co2_range}")
                return False
            
            if voc is not None and not (self.voc_range[0] <= voc <= self.voc_range[1]):
                logger.warning(f"VOC {voc} ppb 超出范围 {self.voc_range}")
                return False
            
            if formaldehyde is not None and not (self.formaldehyde_range[0] <= formaldehyde <= self.formaldehyde_range[1]):
                logger.warning(f"甲醛 {formaldehyde} mg/m³ 超出范围 {self.formaldehyde_range}")
                return False
            
            # PM10应该大于等于PM2.5
            if pm25 is not None and pm10 is not None and pm10 < pm25:
                logger.warning(f"PM10 ({pm10}) 小于 PM2.5 ({pm25})，数据异常")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"数据范围验证失败: {e}")
            return False
    
    async def set_measurement_interval(self, interval_seconds: int) -> bool:
        """
        设置测量间隔
        
        Args:
            interval_seconds: 测量间隔（秒）
            
        Returns:
            bool: 设置是否成功
        """
        try:
            if self.use_simulation:
                self.sampling_rate = 1.0 / interval_seconds
                logger.info(f"空气质量传感器 {self.sensor_id} 模拟设置测量间隔: {interval_seconds}秒")
                return True
            else:
                # 实际硬件设置
                # 发送设置命令到传感器
                logger.info(f"空气质量传感器 {self.sensor_id} 设置测量间隔: {interval_seconds}秒")
                return True
                
        except Exception as e:
            logger.error(f"空气质量传感器 {self.sensor_id} 设置测量间隔失败: {e}")
            return False
    
    def get_air_quality_trends(self, historical_data: list) -> Dict[str, Any]:
        """
        分析空气质量趋势
        
        Args:
            historical_data: 历史数据列表
            
        Returns:
            Dict[str, Any]: 趋势分析结果
        """
        if len(historical_data) < 2:
            return {"trend": "insufficient_data"}
        
        # 计算各参数的趋势
        pm25_values = [d.get("pm25", 0) for d in historical_data[-10:]]
        aqi_values = [d.get("aqi", {}).get("aqi", 0) for d in historical_data[-10:]]
        
        # 简单线性趋势计算
        def calculate_trend(values):
            if len(values) < 2:
                return "stable"
            
            recent_avg = sum(values[-3:]) / len(values[-3:])
            earlier_avg = sum(values[:3]) / len(values[:3])
            
            change_rate = (recent_avg - earlier_avg) / earlier_avg * 100
            
            if change_rate > 10:
                return "worsening"
            elif change_rate < -10:
                return "improving"
            else:
                return "stable"
        
        pm25_trend = calculate_trend(pm25_values)
        aqi_trend = calculate_trend(aqi_values)
        
        return {
            "pm25_trend": pm25_trend,
            "aqi_trend": aqi_trend,
            "overall_trend": aqi_trend,
            "data_points": len(historical_data),
            "latest_aqi": aqi_values[-1] if aqi_values else 0
        }
    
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
            "pm25_range": self.pm25_range,
            "pm10_range": self.pm10_range,
            "co2_range": self.co2_range,
            "voc_range": self.voc_range,
            "formaldehyde_range": self.formaldehyde_range,
            "simulation_mode": self.use_simulation,
            "sampling_rate": self.sampling_rate,
            "status": self.status.value
        }