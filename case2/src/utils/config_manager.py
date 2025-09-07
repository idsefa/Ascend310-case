import yaml
import json
import os
from typing import Dict, Any, Optional, Union, List
from pathlib import Path
import logging
from copy import deepcopy

class ConfigManager:
    """
    配置管理器
    
    支持YAML和JSON格式的配置文件加载、保存、合并和验证
    """
    
    def __init__(self, config_dir: str = "config", default_config: Optional[Dict[str, Any]] = None):
        """
        初始化配置管理器
        
        Args:
            config_dir: 配置文件目录
            default_config: 默认配置
        """
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # 配置数据
        self.config = default_config or {}
        self.default_config = deepcopy(self.config)
        
        # 配置文件路径
        self.config_files = {
            'detection': self.config_dir / 'detection_config.yaml',
            'tracking': self.config_dir / 'tracking_config.yaml',
            'ascend': self.config_dir / 'ascend_config.yaml',
            'system': self.config_dir / 'system_config.yaml'
        }
        
        # 日志
        self.logger = logging.getLogger(__name__)
        
        # 加载所有配置
        self._load_all_configs()
        
    def _load_all_configs(self) -> None:
        """
        加载所有配置文件
        """
        for config_name, config_path in self.config_files.items():
            if config_path.exists():
                try:
                    config_data = self.load_config(str(config_path))
                    self.config[config_name] = config_data
                    self.logger.info(f"已加载配置: {config_name} from {config_path}")
                except Exception as e:
                    self.logger.warning(f"加载配置失败 {config_name}: {e}")
                    
    def load_config(self, config_path: str) -> Dict[str, Any]:
        """
        加载配置文件
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            配置字典
        """
        config_path = Path(config_path)
        
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
            
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                if config_path.suffix.lower() in ['.yaml', '.yml']:
                    return yaml.safe_load(f) or {}
                elif config_path.suffix.lower() == '.json':
                    return json.load(f)
                else:
                    raise ValueError(f"不支持的配置文件格式: {config_path.suffix}")
                    
        except Exception as e:
            self.logger.error(f"加载配置文件失败 {config_path}: {e}")
            raise
            
    def save_config(self, config_data: Dict[str, Any], config_path: str) -> None:
        """
        保存配置文件
        
        Args:
            config_data: 配置数据
            config_path: 配置文件路径
        """
        config_path = Path(config_path)
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                if config_path.suffix.lower() in ['.yaml', '.yml']:
                    yaml.dump(config_data, f, default_flow_style=False, 
                             allow_unicode=True, indent=2)
                elif config_path.suffix.lower() == '.json':
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
                else:
                    raise ValueError(f"不支持的配置文件格式: {config_path.suffix}")
                    
            self.logger.info(f"配置已保存到: {config_path}")
            
        except Exception as e:
            self.logger.error(f"保存配置文件失败 {config_path}: {e}")
            raise
            
    def get_config(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        Args:
            key: 配置键，支持点分隔的嵌套键（如 'detection.model.name'）
            default: 默认值
            
        Returns:
            配置值
        """
        keys = key.split('.')
        value = self.config
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
            
    def set_config(self, key: str, value: Any) -> None:
        """
        设置配置值
        
        Args:
            key: 配置键，支持点分隔的嵌套键
            value: 配置值
        """
        keys = key.split('.')
        config = self.config
        
        # 创建嵌套字典结构
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
            
        config[keys[-1]] = value
        
    def update_config(self, updates: Dict[str, Any], section: Optional[str] = None) -> None:
        """
        更新配置
        
        Args:
            updates: 更新的配置数据
            section: 配置节名称
        """
        if section:
            if section not in self.config:
                self.config[section] = {}
            self._deep_update(self.config[section], updates)
        else:
            self._deep_update(self.config, updates)
            
    def _deep_update(self, base_dict: Dict[str, Any], update_dict: Dict[str, Any]) -> None:
        """
        深度更新字典
        
        Args:
            base_dict: 基础字典
            update_dict: 更新字典
        """
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value
                
    def merge_configs(self, *config_paths: str) -> Dict[str, Any]:
        """
        合并多个配置文件
        
        Args:
            *config_paths: 配置文件路径列表
            
        Returns:
            合并后的配置字典
        """
        merged_config = {}
        
        for config_path in config_paths:
            try:
                config_data = self.load_config(config_path)
                self._deep_update(merged_config, config_data)
            except Exception as e:
                self.logger.warning(f"合并配置失败 {config_path}: {e}")
                
        return merged_config
        
    def validate_config(self, schema: Dict[str, Any], config_data: Optional[Dict[str, Any]] = None) -> bool:
        """
        验证配置格式
        
        Args:
            schema: 配置模式
            config_data: 要验证的配置数据，默认为当前配置
            
        Returns:
            是否验证通过
        """
        if config_data is None:
            config_data = self.config
            
        try:
            return self._validate_recursive(config_data, schema)
        except Exception as e:
            self.logger.error(f"配置验证失败: {e}")
            return False
            
    def _validate_recursive(self, data: Any, schema: Any) -> bool:
        """
        递归验证配置
        
        Args:
            data: 数据
            schema: 模式
            
        Returns:
            是否验证通过
        """
        if isinstance(schema, dict):
            if not isinstance(data, dict):
                return False
                
            for key, value_schema in schema.items():
                if key.startswith('_'):  # 跳过元数据键
                    continue
                    
                if key not in data:
                    if schema.get('_required', True):
                        return False
                    continue
                    
                if not self._validate_recursive(data[key], value_schema):
                    return False
                    
        elif isinstance(schema, list):
            if not isinstance(data, list):
                return False
                
            if len(schema) > 0:
                item_schema = schema[0]
                for item in data:
                    if not self._validate_recursive(item, item_schema):
                        return False
                        
        elif isinstance(schema, type):
            if not isinstance(data, schema):
                return False
                
        return True
        
    def get_detection_config(self) -> Dict[str, Any]:
        """
        获取检测配置
        
        Returns:
            检测配置字典
        """
        return self.get_config('detection', {})
        
    def get_tracking_config(self) -> Dict[str, Any]:
        """
        获取跟踪配置
        
        Returns:
            跟踪配置字典
        """
        return self.get_config('tracking', {})
        
    def get_ascend_config(self) -> Dict[str, Any]:
        """
        获取昇腾配置
        
        Returns:
            昇腾配置字典
        """
        return self.get_config('ascend', {})
        
    def get_system_config(self) -> Dict[str, Any]:
        """
        获取系统配置
        
        Returns:
            系统配置字典
        """
        return self.get_config('system', {})
        
    def create_default_configs(self) -> None:
        """
        创建默认配置文件
        """
        # 系统配置
        system_config = {
            'video': {
                'input_source': 0,  # 摄像头索引或视频文件路径
                'output_path': 'output/result.mp4',
                'fps': 30,
                'resolution': [1920, 1080],
                'buffer_size': 10
            },
            'display': {
                'show_window': True,
                'window_size': [1280, 720],
                'show_fps': True,
                'show_trajectory': True,
                'show_id': True,
                'show_confidence': True
            },
            'performance': {
                'enable_monitoring': True,
                'log_interval': 10,
                'save_stats': True,
                'stats_file': 'logs/performance.json'
            },
            'logging': {
                'level': 'INFO',
                'file': 'logs/system.log',
                'max_size': '10MB',
                'backup_count': 5
            }
        }
        
        # 保存系统配置
        system_config_path = self.config_files.get('system', self.config_dir / 'system_config.yaml')
        if not system_config_path.exists():
            self.save_config(system_config, str(system_config_path))
            
    def backup_config(self, backup_dir: str = "config_backup") -> str:
        """
        备份当前配置
        
        Args:
            backup_dir: 备份目录
            
        Returns:
            备份文件路径
        """
        import datetime
        
        backup_path = Path(backup_dir)
        backup_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = backup_path / f"config_backup_{timestamp}.json"
        
        try:
            with open(backup_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
                
            self.logger.info(f"配置已备份到: {backup_file}")
            return str(backup_file)
            
        except Exception as e:
            self.logger.error(f"备份配置失败: {e}")
            raise
            
    def restore_config(self, backup_file: str) -> None:
        """
        从备份恢复配置
        
        Args:
            backup_file: 备份文件路径
        """
        try:
            with open(backup_file, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
                
            self.logger.info(f"配置已从备份恢复: {backup_file}")
            
        except Exception as e:
            self.logger.error(f"恢复配置失败: {e}")
            raise
            
    def reset_to_default(self) -> None:
        """
        重置为默认配置
        """
        self.config = deepcopy(self.default_config)
        self.logger.info("配置已重置为默认值")
        
    def export_config(self, export_path: str, format: str = 'yaml') -> None:
        """
        导出配置到文件
        
        Args:
            export_path: 导出文件路径
            format: 导出格式 ('yaml' 或 'json')
        """
        export_path = Path(export_path)
        
        if format.lower() == 'yaml':
            if not export_path.suffix:
                export_path = export_path.with_suffix('.yaml')
        elif format.lower() == 'json':
            if not export_path.suffix:
                export_path = export_path.with_suffix('.json')
        else:
            raise ValueError(f"不支持的导出格式: {format}")
            
        self.save_config(self.config, str(export_path))
        
    def get_config_summary(self) -> Dict[str, Any]:
        """
        获取配置摘要
        
        Returns:
            配置摘要字典
        """
        summary = {
            'config_dir': str(self.config_dir),
            'config_files': {k: str(v) for k, v in self.config_files.items()},
            'sections': list(self.config.keys()),
            'total_keys': self._count_keys(self.config)
        }
        
        return summary
        
    def _count_keys(self, config_dict: Dict[str, Any]) -> int:
        """
        递归计算配置键的总数
        
        Args:
            config_dict: 配置字典
            
        Returns:
            键的总数
        """
        count = 0
        for key, value in config_dict.items():
            count += 1
            if isinstance(value, dict):
                count += self._count_keys(value)
        return count
        
    def __getitem__(self, key: str) -> Any:
        """
        字典式访问接口
        
        Args:
            key: 配置键
            
        Returns:
            配置值
        """
        return self.get_config(key)
        
    def __setitem__(self, key: str, value: Any) -> None:
        """
        字典式设置接口
        
        Args:
            key: 配置键
            value: 配置值
        """
        self.set_config(key, value)
        
    def __contains__(self, key: str) -> bool:
        """
        检查配置键是否存在
        
        Args:
            key: 配置键
            
        Returns:
            是否存在
        """
        return self.get_config(key) is not None