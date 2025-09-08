#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理模块
提供系统配置的加载、验证、保存和管理功能
"""

import os
import json
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, Union, List
from dataclasses import dataclass, asdict
import logging
from copy import deepcopy

@dataclass
class CameraConfig:
    """摄像头配置"""
    camera_id: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    auto_exposure: bool = True
    brightness: float = 0.5
    contrast: float = 0.5
    saturation: float = 0.5

@dataclass
class ModelConfig:
    """模型配置"""
    model_path: str = "models/gesture_model.onnx"
    input_size: List[int] = None
    sequence_length: int = 10
    num_classes: int = 15
    confidence_threshold: float = 0.7
    batch_size: int = 1
    use_gpu: bool = True
    optimization_level: str = "O2"
    
    def __post_init__(self):
        if self.input_size is None:
            self.input_size = [224, 224, 3]

@dataclass
class InferenceConfig:
    """推理配置"""
    fps_limit: int = 30
    buffer_size: int = 10
    min_detection_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    max_num_hands: int = 2
    enable_segmentation: bool = False
    smooth_landmarks: bool = True
    refine_landmarks: bool = True

@dataclass
class ControlConfig:
    """控制配置"""
    enable_system_control: bool = True
    enable_media_control: bool = True
    enable_navigation_control: bool = True
    command_timeout: float = 2.0
    min_gesture_duration: float = 0.5
    max_gesture_duration: float = 5.0
    gesture_cooldown: float = 1.0
    sensitivity: float = 0.8

@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_enabled: bool = True
    console_enabled: bool = True
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5
    log_dir: str = "logs"
    log_filename: str = "gesture_recognition.log"

@dataclass
class PerformanceConfig:
    """性能配置"""
    enable_profiling: bool = False
    enable_metrics: bool = True
    metrics_interval: float = 1.0
    memory_limit_mb: int = 1024
    cpu_limit_percent: float = 80.0
    gpu_memory_fraction: float = 0.8
    enable_optimization: bool = True

@dataclass
class UIConfig:
    """界面配置"""
    enable_visualization: bool = True
    window_width: int = 800
    window_height: int = 600
    show_fps: bool = True
    show_landmarks: bool = True
    show_bounding_box: bool = True
    show_gesture_name: bool = True
    show_confidence: bool = True
    font_scale: float = 0.7
    line_thickness: int = 2

@dataclass
class SystemConfig:
    """系统总配置"""
    camera: CameraConfig = None
    model: ModelConfig = None
    inference: InferenceConfig = None
    control: ControlConfig = None
    logging: LoggingConfig = None
    performance: PerformanceConfig = None
    ui: UIConfig = None
    
    def __post_init__(self):
        if self.camera is None:
            self.camera = CameraConfig()
        if self.model is None:
            self.model = ModelConfig()
        if self.inference is None:
            self.inference = InferenceConfig()
        if self.control is None:
            self.control = ControlConfig()
        if self.logging is None:
            self.logging = LoggingConfig()
        if self.performance is None:
            self.performance = PerformanceConfig()
        if self.ui is None:
            self.ui = UIConfig()

class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_dir: str = "config"):
        """
        初始化配置管理器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # 默认配置文件路径
        self.default_config_file = self.config_dir / "default_config.yaml"
        self.user_config_file = self.config_dir / "user_config.yaml"
        self.runtime_config_file = self.config_dir / "runtime_config.yaml"
        
        # 当前配置
        self.config = SystemConfig()
        
        # 配置历史
        self.config_history = []
        
        # 配置验证规则
        self.validation_rules = self._setup_validation_rules()
        
        # 初始化日志
        self.logger = logging.getLogger(__name__)
        
        # 加载配置
        self._load_configurations()
    
    def _setup_validation_rules(self) -> Dict[str, Dict]:
        """设置配置验证规则"""
        return {
            'camera': {
                'camera_id': {'type': int, 'min': 0, 'max': 10},
                'width': {'type': int, 'min': 320, 'max': 1920},
                'height': {'type': int, 'min': 240, 'max': 1080},
                'fps': {'type': int, 'min': 1, 'max': 60},
                'brightness': {'type': float, 'min': 0.0, 'max': 1.0},
                'contrast': {'type': float, 'min': 0.0, 'max': 2.0},
                'saturation': {'type': float, 'min': 0.0, 'max': 2.0}
            },
            'model': {
                'sequence_length': {'type': int, 'min': 1, 'max': 50},
                'num_classes': {'type': int, 'min': 2, 'max': 100},
                'confidence_threshold': {'type': float, 'min': 0.0, 'max': 1.0},
                'batch_size': {'type': int, 'min': 1, 'max': 32}
            },
            'inference': {
                'fps_limit': {'type': int, 'min': 1, 'max': 60},
                'buffer_size': {'type': int, 'min': 1, 'max': 100},
                'min_detection_confidence': {'type': float, 'min': 0.0, 'max': 1.0},
                'min_tracking_confidence': {'type': float, 'min': 0.0, 'max': 1.0},
                'max_num_hands': {'type': int, 'min': 1, 'max': 4}
            },
            'control': {
                'command_timeout': {'type': float, 'min': 0.1, 'max': 10.0},
                'min_gesture_duration': {'type': float, 'min': 0.1, 'max': 5.0},
                'max_gesture_duration': {'type': float, 'min': 1.0, 'max': 30.0},
                'gesture_cooldown': {'type': float, 'min': 0.0, 'max': 5.0},
                'sensitivity': {'type': float, 'min': 0.1, 'max': 1.0}
            },
            'performance': {
                'metrics_interval': {'type': float, 'min': 0.1, 'max': 10.0},
                'memory_limit_mb': {'type': int, 'min': 256, 'max': 8192},
                'cpu_limit_percent': {'type': float, 'min': 10.0, 'max': 100.0},
                'gpu_memory_fraction': {'type': float, 'min': 0.1, 'max': 1.0}
            },
            'ui': {
                'window_width': {'type': int, 'min': 400, 'max': 1920},
                'window_height': {'type': int, 'min': 300, 'max': 1080},
                'font_scale': {'type': float, 'min': 0.3, 'max': 2.0},
                'line_thickness': {'type': int, 'min': 1, 'max': 10}
            }
        }
    
    def _load_configurations(self):
        """加载所有配置"""
        try:
            # 1. 创建默认配置
            if not self.default_config_file.exists():
                self._create_default_config()
            
            # 2. 加载默认配置
            default_config = self._load_config_file(self.default_config_file)
            
            # 3. 加载用户配置（如果存在）
            user_config = {}
            if self.user_config_file.exists():
                user_config = self._load_config_file(self.user_config_file)
            
            # 4. 合并配置
            merged_config = self._merge_configs(default_config, user_config)
            
            # 5. 验证配置
            validated_config = self._validate_config(merged_config)
            
            # 6. 应用配置
            self.config = self._dict_to_config(validated_config)
            
            self.logger.info("配置加载完成")
            
        except Exception as e:
            self.logger.error(f"配置加载失败: {e}")
            # 使用默认配置
            self.config = SystemConfig()
    
    def _create_default_config(self):
        """创建默认配置文件"""
        default_config = asdict(SystemConfig())
        self._save_config_file(self.default_config_file, default_config)
        self.logger.info(f"创建默认配置文件: {self.default_config_file}")
    
    def _load_config_file(self, file_path: Path) -> Dict[str, Any]:
        """加载配置文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                if file_path.suffix.lower() == '.json':
                    return json.load(f)
                elif file_path.suffix.lower() in ['.yaml', '.yml']:
                    return yaml.safe_load(f)
                else:
                    raise ValueError(f"不支持的配置文件格式: {file_path.suffix}")
        
        except Exception as e:
            self.logger.error(f"加载配置文件失败 {file_path}: {e}")
            return {}
    
    def _save_config_file(self, file_path: Path, config: Dict[str, Any]):
        """保存配置文件"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                if file_path.suffix.lower() == '.json':
                    json.dump(config, f, indent=2, ensure_ascii=False)
                elif file_path.suffix.lower() in ['.yaml', '.yml']:
                    yaml.dump(config, f, default_flow_style=False, 
                             allow_unicode=True, indent=2)
                else:
                    raise ValueError(f"不支持的配置文件格式: {file_path.suffix}")
            
            self.logger.info(f"配置文件已保存: {file_path}")
            
        except Exception as e:
            self.logger.error(f"保存配置文件失败 {file_path}: {e}")
            raise
    
    def _merge_configs(self, base_config: Dict, override_config: Dict) -> Dict:
        """合并配置"""
        merged = deepcopy(base_config)
        
        def merge_dict(base: Dict, override: Dict):
            for key, value in override.items():
                if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                    merge_dict(base[key], value)
                else:
                    base[key] = value
        
        merge_dict(merged, override_config)
        return merged
    
    def _validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """验证配置"""
        validated = deepcopy(config)
        errors = []
        
        for section_name, section_config in config.items():
            if section_name not in self.validation_rules:
                continue
            
            section_rules = self.validation_rules[section_name]
            
            for field_name, field_value in section_config.items():
                if field_name not in section_rules:
                    continue
                
                rule = section_rules[field_name]
                error = self._validate_field(section_name, field_name, field_value, rule)
                
                if error:
                    errors.append(error)
                    # 使用默认值
                    default_config = asdict(SystemConfig())
                    if (section_name in default_config and 
                        field_name in default_config[section_name]):
                        validated[section_name][field_name] = default_config[section_name][field_name]
        
        if errors:
            self.logger.warning(f"配置验证发现问题: {errors}")
        
        return validated
    
    def _validate_field(self, section: str, field: str, value: Any, rule: Dict) -> Optional[str]:
        """验证单个字段"""
        # 类型检查
        expected_type = rule.get('type')
        if expected_type and not isinstance(value, expected_type):
            return f"{section}.{field}: 期望类型 {expected_type.__name__}，实际类型 {type(value).__name__}"
        
        # 数值范围检查
        if isinstance(value, (int, float)):
            min_val = rule.get('min')
            max_val = rule.get('max')
            
            if min_val is not None and value < min_val:
                return f"{section}.{field}: 值 {value} 小于最小值 {min_val}"
            
            if max_val is not None and value > max_val:
                return f"{section}.{field}: 值 {value} 大于最大值 {max_val}"
        
        # 字符串长度检查
        if isinstance(value, str):
            min_len = rule.get('min_length')
            max_len = rule.get('max_length')
            
            if min_len is not None and len(value) < min_len:
                return f"{section}.{field}: 长度 {len(value)} 小于最小长度 {min_len}"
            
            if max_len is not None and len(value) > max_len:
                return f"{section}.{field}: 长度 {len(value)} 大于最大长度 {max_len}"
        
        # 选项检查
        choices = rule.get('choices')
        if choices and value not in choices:
            return f"{section}.{field}: 值 {value} 不在允许的选项中 {choices}"
        
        return None
    
    def _dict_to_config(self, config_dict: Dict[str, Any]) -> SystemConfig:
        """将字典转换为配置对象"""
        try:
            return SystemConfig(
                camera=CameraConfig(**config_dict.get('camera', {})),
                model=ModelConfig(**config_dict.get('model', {})),
                inference=InferenceConfig(**config_dict.get('inference', {})),
                control=ControlConfig(**config_dict.get('control', {})),
                logging=LoggingConfig(**config_dict.get('logging', {})),
                performance=PerformanceConfig(**config_dict.get('performance', {})),
                ui=UIConfig(**config_dict.get('ui', {}))
            )
        except Exception as e:
            self.logger.error(f"配置对象转换失败: {e}")
            return SystemConfig()
    
    def get_config(self) -> SystemConfig:
        """获取当前配置"""
        return self.config
    
    def update_config(self, section: str, updates: Dict[str, Any]):
        """更新配置"""
        try:
            # 备份当前配置
            self.config_history.append(deepcopy(asdict(self.config)))
            
            # 更新配置
            if hasattr(self.config, section):
                section_config = getattr(self.config, section)
                
                for key, value in updates.items():
                    if hasattr(section_config, key):
                        # 验证新值
                        if section in self.validation_rules:
                            section_rules = self.validation_rules[section]
                            if key in section_rules:
                                error = self._validate_field(section, key, value, section_rules[key])
                                if error:
                                    raise ValueError(error)
                        
                        setattr(section_config, key, value)
                        self.logger.info(f"更新配置 {section}.{key} = {value}")
                    else:
                        self.logger.warning(f"未知配置项: {section}.{key}")
            else:
                raise ValueError(f"未知配置节: {section}")
        
        except Exception as e:
            self.logger.error(f"更新配置失败: {e}")
            # 恢复配置
            if self.config_history:
                self.config = self._dict_to_config(self.config_history.pop())
            raise
    
    def save_user_config(self):
        """保存用户配置"""
        try:
            user_config = asdict(self.config)
            self._save_config_file(self.user_config_file, user_config)
            self.logger.info("用户配置已保存")
        
        except Exception as e:
            self.logger.error(f"保存用户配置失败: {e}")
            raise
    
    def save_runtime_config(self):
        """保存运行时配置"""
        try:
            runtime_config = asdict(self.config)
            # 添加运行时信息
            runtime_config['_runtime_info'] = {
                'saved_at': str(Path.cwd()),
                'timestamp': str(pd.Timestamp.now()),
                'version': '1.0.0'
            }
            
            self._save_config_file(self.runtime_config_file, runtime_config)
            self.logger.info("运行时配置已保存")
        
        except Exception as e:
            self.logger.error(f"保存运行时配置失败: {e}")
    
    def reset_to_default(self):
        """重置为默认配置"""
        try:
            # 备份当前配置
            self.config_history.append(deepcopy(asdict(self.config)))
            
            # 重置为默认配置
            self.config = SystemConfig()
            
            self.logger.info("配置已重置为默认值")
        
        except Exception as e:
            self.logger.error(f"重置配置失败: {e}")
    
    def export_config(self, export_path: str, format: str = 'yaml'):
        """导出配置"""
        try:
            export_file = Path(export_path)
            
            if format.lower() == 'json':
                export_file = export_file.with_suffix('.json')
            else:
                export_file = export_file.with_suffix('.yaml')
            
            config_dict = asdict(self.config)
            self._save_config_file(export_file, config_dict)
            
            self.logger.info(f"配置已导出到: {export_file}")
            return str(export_file)
        
        except Exception as e:
            self.logger.error(f"导出配置失败: {e}")
            raise
    
    def import_config(self, import_path: str):
        """导入配置"""
        try:
            import_file = Path(import_path)
            
            if not import_file.exists():
                raise FileNotFoundError(f"配置文件不存在: {import_path}")
            
            # 备份当前配置
            self.config_history.append(deepcopy(asdict(self.config)))
            
            # 加载新配置
            imported_config = self._load_config_file(import_file)
            
            # 验证配置
            validated_config = self._validate_config(imported_config)
            
            # 应用配置
            self.config = self._dict_to_config(validated_config)
            
            self.logger.info(f"配置已从 {import_path} 导入")
        
        except Exception as e:
            self.logger.error(f"导入配置失败: {e}")
            # 恢复配置
            if self.config_history:
                self.config = self._dict_to_config(self.config_history.pop())
            raise
    
    def get_config_summary(self) -> Dict[str, Any]:
        """获取配置摘要"""
        config_dict = asdict(self.config)
        
        summary = {
            'sections': list(config_dict.keys()),
            'total_settings': sum(len(section) if isinstance(section, dict) else 1 
                                for section in config_dict.values()),
            'config_files': {
                'default': self.default_config_file.exists(),
                'user': self.user_config_file.exists(),
                'runtime': self.runtime_config_file.exists()
            },
            'validation_rules': len(self.validation_rules),
            'history_size': len(self.config_history)
        }
        
        return summary
    
    def validate_current_config(self) -> List[str]:
        """验证当前配置"""
        config_dict = asdict(self.config)
        errors = []
        
        for section_name, section_config in config_dict.items():
            if section_name not in self.validation_rules:
                continue
            
            section_rules = self.validation_rules[section_name]
            
            for field_name, field_value in section_config.items():
                if field_name not in section_rules:
                    continue
                
                rule = section_rules[field_name]
                error = self._validate_field(section_name, field_name, field_value, rule)
                
                if error:
                    errors.append(error)
        
        return errors

def main():
    """主函数 - 演示配置管理功能"""
    import argparse
    
    parser = argparse.ArgumentParser(description='配置管理工具')
    parser.add_argument('--config-dir', default='config', help='配置目录')
    parser.add_argument('--action', choices=['show', 'validate', 'export', 'import', 'reset'], 
                       default='show', help='操作类型')
    parser.add_argument('--file', help='导入/导出文件路径')
    parser.add_argument('--format', choices=['json', 'yaml'], default='yaml', help='文件格式')
    
    args = parser.parse_args()
    
    # 创建配置管理器
    config_manager = ConfigManager(args.config_dir)
    
    if args.action == 'show':
        # 显示配置摘要
        summary = config_manager.get_config_summary()
        print("=== 配置摘要 ===")
        for key, value in summary.items():
            print(f"{key}: {value}")
        
        # 显示当前配置
        print("\n=== 当前配置 ===")
        config_dict = asdict(config_manager.get_config())
        for section, settings in config_dict.items():
            print(f"\n[{section}]")
            for key, value in settings.items():
                print(f"  {key}: {value}")
    
    elif args.action == 'validate':
        # 验证配置
        errors = config_manager.validate_current_config()
        if errors:
            print("=== 配置验证错误 ===")
            for error in errors:
                print(f"  {error}")
        else:
            print("配置验证通过")
    
    elif args.action == 'export':
        # 导出配置
        if not args.file:
            args.file = f"exported_config.{args.format}"
        
        exported_file = config_manager.export_config(args.file, args.format)
        print(f"配置已导出到: {exported_file}")
    
    elif args.action == 'import':
        # 导入配置
        if not args.file:
            print("请指定导入文件路径")
            return
        
        config_manager.import_config(args.file)
        print(f"配置已从 {args.file} 导入")
    
    elif args.action == 'reset':
        # 重置配置
        config_manager.reset_to_default()
        print("配置已重置为默认值")

if __name__ == "__main__":
    main()