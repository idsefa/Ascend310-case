#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理器
负责加载、验证和管理系统配置

Author: AI Assistant
Date: 2024
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger


class ConfigManager:
    """配置管理器类"""
    
    def __init__(self, config_path: str):
        """初始化配置管理器
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = Path(config_path)
        self.config = {}
        self._load_config()
        self._validate_config()
    
    def _load_config(self):
        """加载配置文件"""
        try:
            if not self.config_path.exists():
                raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f)
            
            logger.info(f"配置文件加载成功: {self.config_path}")
            
        except yaml.YAMLError as e:
            raise ValueError(f"配置文件格式错误: {e}")
        except Exception as e:
            raise RuntimeError(f"配置文件加载失败: {e}")
    
    def _validate_config(self):
        """验证配置文件的完整性"""
        required_sections = [
            'system', 'ascend', 'video', 'gesture', 
            'audio', 'ui', 'performance'
        ]
        
        for section in required_sections:
            if section not in self.config:
                logger.warning(f"配置文件缺少必需的节: {section}")
                self.config[section] = {}
        
        # 验证昇腾配置
        ascend_config = self.config.get('ascend', {})
        if 'model_path' in ascend_config:
            model_path = Path(ascend_config['model_path'])
            if not model_path.exists():
                logger.warning(f"模型文件不存在: {model_path}")
        
        # 验证目录存在性
        self._ensure_directories()
        
        logger.info("配置验证完成")
    
    def _ensure_directories(self):
        """确保必要的目录存在"""
        directories = [
            'logs',
            'models', 
            'data',
            'recordings'
        ]
        
        for dir_name in directories:
            dir_path = Path(dir_name)
            if not dir_path.exists():
                dir_path.mkdir(parents=True, exist_ok=True)
                logger.info(f"创建目录: {dir_path}")
    
    def get_config(self) -> Dict[str, Any]:
        """获取完整配置
        
        Returns:
            配置字典
        """
        return self.config.copy()
    
    def get_section(self, section: str) -> Dict[str, Any]:
        """获取指定配置节
        
        Args:
            section: 配置节名称
            
        Returns:
            配置节字典
        """
        return self.config.get(section, {})
    
    def get_value(self, section: str, key: str, default: Any = None) -> Any:
        """获取指定配置值
        
        Args:
            section: 配置节名称
            key: 配置键名
            default: 默认值
            
        Returns:
            配置值
        """
        return self.config.get(section, {}).get(key, default)
    
    def set_value(self, section: str, key: str, value: Any):
        """设置配置值
        
        Args:
            section: 配置节名称
            key: 配置键名
            value: 配置值
        """
        if section not in self.config:
            self.config[section] = {}
        
        self.config[section][key] = value
        logger.debug(f"设置配置: {section}.{key} = {value}")
    
    def save_config(self, output_path: Optional[str] = None):
        """保存配置到文件
        
        Args:
            output_path: 输出文件路径，默认为原配置文件路径
        """
        save_path = Path(output_path) if output_path else self.config_path
        
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                yaml.dump(
                    self.config, 
                    f, 
                    default_flow_style=False,
                    allow_unicode=True,
                    indent=2
                )
            
            logger.info(f"配置文件保存成功: {save_path}")
            
        except Exception as e:
            logger.error(f"配置文件保存失败: {e}")
            raise
    
    def reload_config(self):
        """重新加载配置文件"""
        logger.info("重新加载配置文件")
        self._load_config()
        self._validate_config()
    
    def get_model_path(self) -> str:
        """获取模型文件路径
        
        Returns:
            模型文件路径
        """
        return self.get_value('ascend', 'model_path', 'models/gesture_recognition.om')
    
    def get_device_id(self) -> int:
        """获取设备ID
        
        Returns:
            设备ID
        """
        return self.get_value('ascend', 'device_id', 0)
    
    def get_camera_config(self) -> Dict[str, Any]:
        """获取摄像头配置
        
        Returns:
            摄像头配置字典
        """
        return self.get_section('video')
    
    def get_audio_config(self) -> Dict[str, Any]:
        """获取音频配置
        
        Returns:
            音频配置字典
        """
        return self.get_section('audio')
    
    def get_gesture_classes(self) -> list:
        """获取手势类别列表
        
        Returns:
            手势类别列表
        """
        return self.get_value('gesture', 'gesture_classes', [])
    
    def get_note_mapping(self) -> Dict[str, Any]:
        """获取音符映射
        
        Returns:
            音符映射字典
        """
        return self.get_value('audio', 'note_mapping', {})
    
    def is_debug_mode(self) -> bool:
        """检查是否为调试模式
        
        Returns:
            是否为调试模式
        """
        return self.get_value('system', 'debug', False)
    
    def get_log_level(self) -> str:
        """获取日志级别
        
        Returns:
            日志级别
        """
        return self.get_value('system', 'log_level', 'INFO')
    
    def __str__(self) -> str:
        """字符串表示"""
        return f"ConfigManager(config_path={self.config_path})"
    
    def __repr__(self) -> str:
        """对象表示"""
        return self.__str__()