#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置加载工具模块
用于加载和管理系统配置文件
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any
from loguru import logger

class ConfigLoader:
    """
    配置加载器类
    """
    
    def __init__(self, config_path: str = None):
        """
        初始化配置加载器
        
        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            # 默认配置文件路径
            project_root = Path(__file__).parent.parent.parent
            config_path = project_root / "config" / "config.yaml"
        
        self.config_path = Path(config_path)
        self._config = None
    
    def load_config(self) -> Dict[str, Any]:
        """
        加载配置文件
        
        Returns:
            配置字典
        """
        try:
            if not self.config_path.exists():
                raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 环境变量覆盖
            config = self._override_with_env(config)
            
            self._config = config
            logger.info(f"配置文件加载成功: {self.config_path}")
            return config
            
        except Exception as e:
            logger.error(f"配置文件加载失败: {e}")
            raise
    
    def _override_with_env(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        使用环境变量覆盖配置
        
        Args:
            config: 原始配置字典
        
        Returns:
            覆盖后的配置字典
        """
        # 数据库配置覆盖
        if 'DATABASE_HOST' in os.environ:
            config['database']['host'] = os.environ['DATABASE_HOST']
        if 'DATABASE_PORT' in os.environ:
            config['database']['port'] = int(os.environ['DATABASE_PORT'])
        if 'DATABASE_NAME' in os.environ:
            config['database']['name'] = os.environ['DATABASE_NAME']
        if 'DATABASE_USER' in os.environ:
            config['database']['username'] = os.environ['DATABASE_USER']
        if 'DATABASE_PASSWORD' in os.environ:
            config['database']['password'] = os.environ['DATABASE_PASSWORD']
        
        # Redis配置覆盖
        if 'REDIS_HOST' in os.environ:
            config['redis']['host'] = os.environ['REDIS_HOST']
        if 'REDIS_PORT' in os.environ:
            config['redis']['port'] = int(os.environ['REDIS_PORT'])
        if 'REDIS_DB' in os.environ:
            config['redis']['db'] = int(os.environ['REDIS_DB'])
        
        # 安全配置覆盖
        if 'SECRET_KEY' in os.environ:
            config['app']['secret_key'] = os.environ['SECRET_KEY']
        if 'JWT_SECRET_KEY' in os.environ:
            config['security']['jwt_secret_key'] = os.environ['JWT_SECRET_KEY']
        
        # 昇腾配置覆盖
        if 'ASCEND_DEVICE_ID' in os.environ:
            config['ascend']['device_id'] = int(os.environ['ASCEND_DEVICE_ID'])
        if 'ASCEND_PRECISION_MODE' in os.environ:
            config['ascend']['precision_mode'] = os.environ['ASCEND_PRECISION_MODE']
        
        # 日志配置覆盖
        if 'LOG_LEVEL' in os.environ:
            config['logging']['level'] = os.environ['LOG_LEVEL']
        if 'LOG_FILE' in os.environ:
            config['logging']['log_file'] = os.environ['LOG_FILE']
        
        return config
    
    def get_config(self) -> Dict[str, Any]:
        """
        获取配置
        
        Returns:
            配置字典
        """
        if self._config is None:
            return self.load_config()
        return self._config
    
    def get_section(self, section: str) -> Dict[str, Any]:
        """
        获取配置的特定部分
        
        Args:
            section: 配置部分名称
        
        Returns:
            配置部分字典
        """
        config = self.get_config()
        return config.get(section, {})
    
    def get_value(self, key_path: str, default=None):
        """
        获取配置值，支持嵌套键路径
        
        Args:
            key_path: 键路径，如 'database.host'
            default: 默认值
        
        Returns:
            配置值
        """
        config = self.get_config()
        keys = key_path.split('.')
        
        value = config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value

# 全局配置加载器实例
_config_loader = None

def get_config_loader() -> ConfigLoader:
    """
    获取全局配置加载器实例
    
    Returns:
        配置加载器实例
    """
    global _config_loader
    if _config_loader is None:
        _config_loader = ConfigLoader()
    return _config_loader

def load_config(config_path: str = None) -> Dict[str, Any]:
    """
    加载配置文件的便捷函数
    
    Args:
        config_path: 配置文件路径
    
    Returns:
        配置字典
    """
    if config_path:
        loader = ConfigLoader(config_path)
    else:
        loader = get_config_loader()
    
    return loader.load_config()

def get_config() -> Dict[str, Any]:
    """
    获取配置的便捷函数
    
    Returns:
        配置字典
    """
    return get_config_loader().get_config()

def get_config_section(section: str) -> Dict[str, Any]:
    """
    获取配置部分的便捷函数
    
    Args:
        section: 配置部分名称
    
    Returns:
        配置部分字典
    """
    return get_config_loader().get_section(section)

def get_config_value(key_path: str, default=None):
    """
    获取配置值的便捷函数
    
    Args:
        key_path: 键路径
        default: 默认值
    
    Returns:
        配置值
    """
    return get_config_loader().get_value(key_path, default)