#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理模块

提供配置文件加载、验证和管理功能。
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger


def load_config(config_path: str) -> Dict[str, Any]:
    """加载配置文件
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        配置字典
        
    Raises:
        FileNotFoundError: 配置文件不存在
        yaml.YAMLError: YAML格式错误
    """
    config_file = Path(config_path)
    
    if not config_file.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # 验证配置
        validated_config = validate_config(config)
        
        # 处理环境变量替换
        processed_config = process_env_vars(validated_config)
        
        logger.info(f"配置文件加载成功: {config_path}")
        return processed_config
        
    except yaml.YAMLError as e:
        logger.error(f"配置文件格式错误: {e}")
        raise
    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        raise


def validate_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """验证配置文件
    
    Args:
        config: 原始配置字典
        
    Returns:
        验证后的配置字典
    """
    # 设置默认值
    default_config = {
        'system': {
            'device': 'npu',
            'device_id': 0,
            'log_level': 'INFO',
            'max_workers': 4
        },
        'model': {
            'llm': {
                'model_path': './models/chatglm2-6b',
                'model_type': 'chatglm2',
                'max_length': 2048,
                'temperature': 0.7,
                'top_p': 0.9,
                'top_k': 50,
                'repetition_penalty': 1.1
            },
            'optimization': {
                'precision': 'fp16',
                'batch_size': 1,
                'max_batch_size': 4,
                'enable_kv_cache': True,
                'enable_dynamic_shape': True
            }
        },
        'asr': {
            'enabled': True,
            'engine': 'whisper',
            'model_path': './models/whisper-small',
            'language': 'zh',
            'sample_rate': 16000,
            'chunk_duration': 5,
            'silence_threshold': 0.01
        },
        'tts': {
            'enabled': True,
            'engine': 'espnet',
            'model_path': './models/espnet_tts',
            'voice': 'zh_female_1',
            'speed': 1.0,
            'pitch': 1.0,
            'volume': 0.8
        },
        'dialogue': {
            'max_history': 10,
            'context_window': 4096,
            'enable_memory': True,
            'memory_decay': 0.9
        },
        'web': {
            'host': '0.0.0.0',
            'port': 8000,
            'cors_origins': ['*']
        },
        'api': {
            'prefix': '/api/v1',
            'rate_limit': 100,
            'timeout': 30
        },
        'monitoring': {
            'enabled': True,
            'metrics_interval': 10,
            'log_performance': True,
            'memory_threshold': 0.8
        },
        'logging': {
            'level': 'INFO',
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            'file': './logs/chatbot.log',
            'max_size': '100MB',
            'backup_count': 5
        }
    }
    
    # 递归合并配置
    merged_config = merge_configs(default_config, config)
    
    # 验证关键配置项
    _validate_required_fields(merged_config)
    
    return merged_config


def merge_configs(default: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    """递归合并配置字典
    
    Args:
        default: 默认配置
        user: 用户配置
        
    Returns:
        合并后的配置
    """
    result = default.copy()
    
    for key, value in user.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_configs(result[key], value)
        else:
            result[key] = value
    
    return result


def _validate_required_fields(config: Dict[str, Any]):
    """验证必需的配置字段
    
    Args:
        config: 配置字典
        
    Raises:
        ValueError: 缺少必需字段
    """
    required_fields = [
        'system.device',
        'model.llm.model_path',
        'web.host',
        'web.port'
    ]
    
    for field in required_fields:
        keys = field.split('.')
        current = config
        
        try:
            for key in keys:
                current = current[key]
        except KeyError:
            raise ValueError(f"缺少必需的配置字段: {field}")


def process_env_vars(config: Dict[str, Any]) -> Dict[str, Any]:
    """处理环境变量替换
    
    支持 ${ENV_VAR} 和 ${ENV_VAR:default_value} 格式
    
    Args:
        config: 配置字典
        
    Returns:
        处理后的配置字典
    """
    import re
    
    def replace_env_vars(obj):
        if isinstance(obj, dict):
            return {k: replace_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [replace_env_vars(item) for item in obj]
        elif isinstance(obj, str):
            # 匹配 ${VAR} 或 ${VAR:default} 格式
            pattern = r'\$\{([^}:]+)(?::([^}]*))?\}'
            
            def replacer(match):
                var_name = match.group(1)
                default_value = match.group(2) if match.group(2) is not None else ''
                return os.getenv(var_name, default_value)
            
            return re.sub(pattern, replacer, obj)
        else:
            return obj
    
    return replace_env_vars(config)


def save_config(config: Dict[str, Any], config_path: str):
    """保存配置到文件
    
    Args:
        config: 配置字典
        config_path: 配置文件路径
    """
    config_file = Path(config_path)
    config_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, 
                     allow_unicode=True, indent=2)
        
        logger.info(f"配置文件保存成功: {config_path}")
        
    except Exception as e:
        logger.error(f"保存配置文件失败: {e}")
        raise


def get_config_value(config: Dict[str, Any], key_path: str, default: Any = None) -> Any:
    """获取嵌套配置值
    
    Args:
        config: 配置字典
        key_path: 键路径，如 'model.llm.temperature'
        default: 默认值
        
    Returns:
        配置值
    """
    keys = key_path.split('.')
    current = config
    
    try:
        for key in keys:
            current = current[key]
        return current
    except (KeyError, TypeError):
        return default


def set_config_value(config: Dict[str, Any], key_path: str, value: Any):
    """设置嵌套配置值
    
    Args:
        config: 配置字典
        key_path: 键路径，如 'model.llm.temperature'
        value: 要设置的值
    """
    keys = key_path.split('.')
    current = config
    
    # 创建嵌套字典结构
    for key in keys[:-1]:
        if key not in current:
            current[key] = {}
        current = current[key]
    
    # 设置最终值
    current[keys[-1]] = value


class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.config = load_config(config_path)
        self._watchers = []
    
    def get(self, key_path: str, default: Any = None) -> Any:
        """获取配置值"""
        return get_config_value(self.config, key_path, default)
    
    def set(self, key_path: str, value: Any):
        """设置配置值"""
        set_config_value(self.config, key_path, value)
        self._notify_watchers(key_path, value)
    
    def reload(self):
        """重新加载配置"""
        self.config = load_config(self.config_path)
        logger.info("配置已重新加载")
    
    def save(self, path: Optional[str] = None):
        """保存配置"""
        save_path = path or self.config_path
        save_config(self.config, save_path)
    
    def watch(self, callback):
        """添加配置变更监听器"""
        self._watchers.append(callback)
    
    def _notify_watchers(self, key_path: str, value: Any):
        """通知配置变更监听器"""
        for callback in self._watchers:
            try:
                callback(key_path, value)
            except Exception as e:
                logger.error(f"配置监听器回调失败: {e}")