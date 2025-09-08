#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理器
负责加载、验证和管理系统配置
"""

import os
import yaml
from typing import Dict, Any, Optional
from loguru import logger


class ConfigManager:
    """
    配置管理器
    负责系统配置的加载、验证和访问
    """
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        self._load_config()
        self._validate_config()
    
    def _load_config(self):
        """
        加载配置文件
        """
        try:
            if not os.path.exists(self.config_path):
                logger.warning(f"配置文件 {self.config_path} 不存在，使用默认配置")
                self._load_default_config()
                return
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f) or {}
            
            logger.info(f"成功加载配置文件: {self.config_path}")
            
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            self._load_default_config()
    
    def _load_default_config(self):
        """
        加载默认配置
        """
        self.config = {
            "system": {
                "name": "Ascend310B智能数据采集与分析系统",
                "version": "1.0.0",
                "debug": True,
                "log_level": "INFO",
                "data_dir": "./data",
                "model_dir": "./models",
                "log_dir": "./logs"
            },
            "ascend": {
                "device_id": 0,
                "model_path": "./models/inference_model.om",
                "batch_size": 1,
                "precision": "FP16",
                "memory_pool_size": 1024
            },
            "sensors": {
                "temperature_humidity": {
                    "enabled": True,
                    "type": "DHT22",
                    "pin": 4,
                    "sampling_rate": 10
                }
            },
            "data_processing": {
                "preprocessing": {
                    "outlier_detection": True,
                    "outlier_threshold": 3.0,
                    "smoothing": True,
                    "smoothing_window": 5,
                    "normalization": True
                }
            },
            "ai_algorithms": {
                "anomaly_detection": {
                    "enabled": True,
                    "algorithm": "isolation_forest",
                    "contamination": 0.1,
                    "threshold": 0.8
                }
            },
            "database": {
                "sqlite": {
                    "enabled": True,
                    "path": "./data/system.db"
                }
            },
            "web_server": {
                "enabled": True,
                "host": "0.0.0.0",
                "port": 8080,
                "cors_enabled": True,
                "websocket_enabled": True
            }
        }
        
        logger.info("使用默认配置")
    
    def _validate_config(self):
        """
        验证配置的有效性
        """
        required_sections = ["system", "sensors", "data_processing", "ai_algorithms"]
        
        for section in required_sections:
            if section not in self.config:
                logger.warning(f"配置中缺少必需的节: {section}")
                self.config[section] = {}
        
        # 验证系统配置
        system_config = self.config.get("system", {})
        if "data_dir" in system_config:
            data_dir = system_config["data_dir"]
            if not os.path.exists(data_dir):
                os.makedirs(data_dir, exist_ok=True)
                logger.info(f"创建数据目录: {data_dir}")
        
        if "log_dir" in system_config:
            log_dir = system_config["log_dir"]
            if not os.path.exists(log_dir):
                os.makedirs(log_dir, exist_ok=True)
                logger.info(f"创建日志目录: {log_dir}")
        
        if "model_dir" in system_config:
            model_dir = system_config["model_dir"]
            if not os.path.exists(model_dir):
                os.makedirs(model_dir, exist_ok=True)
                logger.info(f"创建模型目录: {model_dir}")
        
        logger.info("配置验证完成")
    
    def get_config(self) -> Dict[str, Any]:
        """
        获取完整配置
        
        Returns:
            Dict[str, Any]: 完整配置字典
        """
        return self.config.copy()
    
    def get_section(self, section: str) -> Dict[str, Any]:
        """
        获取指定配置节
        
        Args:
            section: 配置节名称
            
        Returns:
            Dict[str, Any]: 配置节内容
        """
        return self.config.get(section, {})
    
    def get_value(self, key_path: str, default: Any = None) -> Any:
        """
        获取指定路径的配置值
        
        Args:
            key_path: 配置键路径，用点号分隔，如 "system.debug"
            default: 默认值
            
        Returns:
            Any: 配置值
        """
        keys = key_path.split('.')
        value = self.config
        
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
    
    def set_value(self, key_path: str, value: Any):
        """
        设置指定路径的配置值
        
        Args:
            key_path: 配置键路径，用点号分隔
            value: 要设置的值
        """
        keys = key_path.split('.')
        config = self.config
        
        # 导航到目标位置
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        # 设置值
        config[keys[-1]] = value
        logger.debug(f"设置配置值: {key_path} = {value}")
    
    def save_config(self, file_path: Optional[str] = None):
        """
        保存配置到文件
        
        Args:
            file_path: 保存路径，如果为None则使用原路径
        """
        save_path = file_path or self.config_path
        
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                yaml.dump(self.config, f, default_flow_style=False, 
                         allow_unicode=True, indent=2)
            
            logger.info(f"配置已保存到: {save_path}")
            
        except Exception as e:
            logger.error(f"保存配置失败: {e}")
    
    def reload_config(self):
        """
        重新加载配置文件
        """
        logger.info("重新加载配置文件")
        self._load_config()
        self._validate_config()
    
    def is_debug_mode(self) -> bool:
        """
        检查是否为调试模式
        
        Returns:
            bool: 是否为调试模式
        """
        return self.get_value("system.debug", False)
    
    def get_log_level(self) -> str:
        """
        获取日志级别
        
        Returns:
            str: 日志级别
        """
        return self.get_value("system.log_level", "INFO")
    
    def get_data_dir(self) -> str:
        """
        获取数据目录
        
        Returns:
            str: 数据目录路径
        """
        return self.get_value("system.data_dir", "./data")
    
    def get_model_dir(self) -> str:
        """
        获取模型目录
        
        Returns:
            str: 模型目录路径
        """
        return self.get_value("system.model_dir", "./models")
    
    def get_log_dir(self) -> str:
        """
        获取日志目录
        
        Returns:
            str: 日志目录路径
        """
        return self.get_value("system.log_dir", "./logs")
    
    def get_enabled_sensors(self) -> Dict[str, Dict[str, Any]]:
        """
        获取启用的传感器配置
        
        Returns:
            Dict[str, Dict[str, Any]]: 启用的传感器配置
        """
        sensors = self.get_section("sensors")
        enabled_sensors = {}
        
        for sensor_name, sensor_config in sensors.items():
            if sensor_config.get("enabled", False):
                enabled_sensors[sensor_name] = sensor_config
        
        return enabled_sensors
    
    def __str__(self) -> str:
        """
        返回配置的字符串表示
        
        Returns:
            str: 配置字符串
        """
        return f"ConfigManager(config_path={self.config_path})"
    
    def __repr__(self) -> str:
        return self.__str__()