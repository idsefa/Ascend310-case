#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理器模块
负责加载、验证和管理系统配置
"""

import yaml
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, Union
from loguru import logger
import copy

class ConfigManager:
    """配置管理器类"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self.config = {}
        self.default_config = self._get_default_config()
        
        if config_path:
            self.load_config(config_path)
        else:
            self.config = copy.deepcopy(self.default_config)
            
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            # 硬件配置
            'hardware': {
                'motor': {
                    'left_pin': 18,
                    'right_pin': 19,
                    'pwm_frequency': 1000,
                    'max_speed': 100,
                    'min_speed': 20,
                    'acceleration_time': 1.0,
                    'deceleration_time': 0.5
                },
                'sensors': {
                    'ultrasonic': {
                        'trigger_pin': 23,
                        'echo_pin': 24,
                        'max_distance': 4.0,
                        'timeout': 0.1
                    },
                    'imu': {
                        'i2c_address': 0x68,
                        'sample_rate': 100,
                        'gyro_range': 250,
                        'accel_range': 2
                    },
                    'infrared': {
                        'pins': [2, 3, 4, 5, 6],
                        'threshold': 500,
                        'sample_rate': 50
                    }
                },
                'camera': {
                    'device_id': 0,
                    'width': 640,
                    'height': 480,
                    'fps': 30,
                    'buffer_size': 5
                }
            },
            
            # AI算法配置
            'ai': {
                'object_detection': {
                    'model_path': 'models/yolo_v5s.onnx',
                    'confidence_threshold': 0.5,
                    'nms_threshold': 0.4,
                    'input_size': [640, 640],
                    'classes': ['person', 'car', 'truck', 'bus', 'bicycle']
                },
                'path_detection': {
                    'model_path': 'models/path_detection.onnx',
                    'confidence_threshold': 0.6,
                    'use_traditional_cv': True,
                    'roi_height_ratio': 0.6
                },
                'ascend_inference': {
                    'device_id': 0,
                    'model_path': 'models/ascend_model.om',
                    'batch_size': 1,
                    'precision_mode': 'allow_fp32_to_fp16'
                }
            },
            
            # 导航配置
            'navigation': {
                'path_planning': {
                    'algorithm': 'a_star',
                    'grid_resolution': 0.1,
                    'robot_radius': 0.3,
                    'safety_margin': 0.2,
                    'max_iterations': 10000
                },
                'map': {
                    'width': 20.0,
                    'height': 20.0,
                    'origin_x': -10.0,
                    'origin_y': -10.0
                }
            },
            
            # 控制配置
            'control': {
                'pid': {
                    'linear': {
                        'kp': 1.0,
                        'ki': 0.1,
                        'kd': 0.05,
                        'max_output': 100,
                        'min_output': -100
                    },
                    'angular': {
                        'kp': 2.0,
                        'ki': 0.2,
                        'kd': 0.1,
                        'max_output': 50,
                        'min_output': -50
                    }
                },
                'trajectory_tracking': {
                    'controller_type': 'pure_pursuit',
                    'lookahead_distance': 2.0,
                    'min_lookahead': 1.0,
                    'max_lookahead': 5.0,
                    'wheelbase': 0.5,
                    'adaptive_lookahead': True,
                    'completion_threshold': 0.5
                },
                'obstacle_avoidance': {
                    'avoidance_algorithm': 'dwa',
                    'max_linear_velocity': 2.0,
                    'max_angular_velocity': 1.0,
                    'max_linear_acceleration': 1.0,
                    'max_angular_acceleration': 1.0,
                    'robot_radius': 0.3,
                    'safety_margin': 0.2,
                    'min_obstacle_distance': 0.5
                }
            },
            
            # 循迹配置
            'line_following': {
                'pid': {
                    'kp': 1.5,
                    'ki': 0.0,
                    'kd': 0.3
                },
                'speed': {
                    'base_speed': 60,
                    'max_speed': 80,
                    'min_speed': 30,
                    'turn_speed_factor': 0.7
                },
                'sensor_weights': [1, 2, 4, 2, 1]
            },
            
            # 系统配置
            'system': {
                'log_level': 'INFO',
                'log_file': 'logs/smart_car.log',
                'update_frequency': 50,
                'safety_timeout': 2.0,
                'emergency_stop_enabled': True,
                'performance_monitoring': True
            }
        }
        
    def load_config(self, config_path: str) -> bool:
        """加载配置文件"""
        try:
            config_path = Path(config_path)
            
            if not config_path.exists():
                logger.error(f"配置文件不存在: {config_path}")
                return False
                
            with open(config_path, 'r', encoding='utf-8') as f:
                if config_path.suffix.lower() == '.yaml' or config_path.suffix.lower() == '.yml':
                    loaded_config = yaml.safe_load(f)
                elif config_path.suffix.lower() == '.json':
                    loaded_config = json.load(f)
                else:
                    logger.error(f"不支持的配置文件格式: {config_path.suffix}")
                    return False
                    
            # 合并配置（用加载的配置覆盖默认配置）
            self.config = self._merge_configs(self.default_config, loaded_config)
            self.config_path = str(config_path)
            
            # 验证配置
            if self._validate_config():
                logger.info(f"成功加载配置文件: {config_path}")
                return True
            else:
                logger.error("配置验证失败")
                return False
                
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            return False
            
    def save_config(self, config_path: Optional[str] = None) -> bool:
        """保存配置文件"""
        try:
            if config_path is None:
                config_path = self.config_path
                
            if config_path is None:
                logger.error("未指定配置文件路径")
                return False
                
            config_path = Path(config_path)
            
            # 确保目录存在
            config_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(config_path, 'w', encoding='utf-8') as f:
                if config_path.suffix.lower() == '.yaml' or config_path.suffix.lower() == '.yml':
                    yaml.dump(self.config, f, default_flow_style=False, allow_unicode=True, indent=2)
                elif config_path.suffix.lower() == '.json':
                    json.dump(self.config, f, indent=2, ensure_ascii=False)
                else:
                    logger.error(f"不支持的配置文件格式: {config_path.suffix}")
                    return False
                    
            logger.info(f"配置文件已保存: {config_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
            return False
            
    def _merge_configs(self, default: Dict[str, Any], loaded: Dict[str, Any]) -> Dict[str, Any]:
        """递归合并配置"""
        result = copy.deepcopy(default)
        
        for key, value in loaded.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._merge_configs(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
                
        return result
        
    def _validate_config(self) -> bool:
        """验证配置"""
        try:
            # 检查必需的配置项
            required_sections = ['hardware', 'ai', 'navigation', 'control', 'system']
            
            for section in required_sections:
                if section not in self.config:
                    logger.error(f"缺少必需的配置节: {section}")
                    return False
                    
            # 验证硬件配置
            if not self._validate_hardware_config():
                return False
                
            # 验证AI配置
            if not self._validate_ai_config():
                return False
                
            # 验证控制配置
            if not self._validate_control_config():
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"配置验证失败: {e}")
            return False
            
    def _validate_hardware_config(self) -> bool:
        """验证硬件配置"""
        hardware = self.config.get('hardware', {})
        
        # 验证电机配置
        motor = hardware.get('motor', {})
        if motor.get('max_speed', 0) <= motor.get('min_speed', 0):
            logger.error("电机最大速度必须大于最小速度")
            return False
            
        # 验证摄像头配置
        camera = hardware.get('camera', {})
        if camera.get('width', 0) <= 0 or camera.get('height', 0) <= 0:
            logger.error("摄像头分辨率必须大于0")
            return False
            
        return True
        
    def _validate_ai_config(self) -> bool:
        """验证AI配置"""
        ai = self.config.get('ai', {})
        
        # 验证目标检测配置
        obj_det = ai.get('object_detection', {})
        if not (0 < obj_det.get('confidence_threshold', 0) <= 1):
            logger.error("目标检测置信度阈值必须在(0, 1]范围内")
            return False
            
        # 验证路径检测配置
        path_det = ai.get('path_detection', {})
        if not (0 < path_det.get('confidence_threshold', 0) <= 1):
            logger.error("路径检测置信度阈值必须在(0, 1]范围内")
            return False
            
        return True
        
    def _validate_control_config(self) -> bool:
        """验证控制配置"""
        control = self.config.get('control', {})
        
        # 验证PID参数
        pid = control.get('pid', {})
        for controller_type in ['linear', 'angular']:
            controller = pid.get(controller_type, {})
            if controller.get('max_output', 0) <= controller.get('min_output', 0):
                logger.error(f"{controller_type} PID控制器最大输出必须大于最小输出")
                return False
                
        # 验证轨迹跟踪配置
        traj = control.get('trajectory_tracking', {})
        if traj.get('max_lookahead', 0) <= traj.get('min_lookahead', 0):
            logger.error("最大前瞻距离必须大于最小前瞻距离")
            return False
            
        return True
        
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值（支持点分隔的键）"""
        try:
            keys = key.split('.')
            value = self.config
            
            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return default
                    
            return value
            
        except Exception:
            return default
            
    def set(self, key: str, value: Any) -> bool:
        """设置配置值（支持点分隔的键）"""
        try:
            keys = key.split('.')
            config = self.config
            
            # 导航到最后一级
            for k in keys[:-1]:
                if k not in config:
                    config[k] = {}
                config = config[k]
                
            # 设置值
            config[keys[-1]] = value
            return True
            
        except Exception as e:
            logger.error(f"设置配置值失败: {e}")
            return False
            
    def get_section(self, section: str) -> Dict[str, Any]:
        """获取配置节"""
        return self.config.get(section, {})
        
    def update_section(self, section: str, values: Dict[str, Any]) -> bool:
        """更新配置节"""
        try:
            if section not in self.config:
                self.config[section] = {}
                
            self.config[section].update(values)
            return True
            
        except Exception as e:
            logger.error(f"更新配置节失败: {e}")
            return False
            
    def reset_to_default(self):
        """重置为默认配置"""
        self.config = copy.deepcopy(self.default_config)
        logger.info("配置已重置为默认值")
        
    def get_all_config(self) -> Dict[str, Any]:
        """获取完整配置"""
        return copy.deepcopy(self.config)
        
    def reload_config(self) -> bool:
        """重新加载配置文件"""
        if self.config_path:
            return self.load_config(self.config_path)
        else:
            logger.warning("没有配置文件路径，无法重新加载")
            return False
            
    def create_backup(self, backup_path: Optional[str] = None) -> bool:
        """创建配置备份"""
        try:
            if backup_path is None:
                if self.config_path:
                    config_path = Path(self.config_path)
                    backup_path = config_path.parent / f"{config_path.stem}_backup{config_path.suffix}"
                else:
                    backup_path = "config_backup.yaml"
                    
            return self.save_config(str(backup_path))
            
        except Exception as e:
            logger.error(f"创建配置备份失败: {e}")
            return False
            
    def restore_from_backup(self, backup_path: str) -> bool:
        """从备份恢复配置"""
        try:
            if not Path(backup_path).exists():
                logger.error(f"备份文件不存在: {backup_path}")
                return False
                
            return self.load_config(backup_path)
            
        except Exception as e:
            logger.error(f"从备份恢复配置失败: {e}")
            return False
            
    def get_config_info(self) -> Dict[str, Any]:
        """获取配置信息"""
        info = {
            'config_path': self.config_path,
            'sections': list(self.config.keys()),
            'total_keys': self._count_keys(self.config)
        }
        
        if self.config_path:
            config_path = Path(self.config_path)
            if config_path.exists():
                stat = config_path.stat()
                info.update({
                    'file_size': stat.st_size,
                    'last_modified': stat.st_mtime
                })
                
        return info
        
    def _count_keys(self, config: Dict[str, Any]) -> int:
        """递归计算配置键的数量"""
        count = 0
        for value in config.values():
            if isinstance(value, dict):
                count += self._count_keys(value)
            else:
                count += 1
        return count
        
    def validate_and_fix(self) -> bool:
        """验证并修复配置"""
        try:
            # 确保所有必需的配置项存在
            fixed = False
            
            for section_name, section_config in self.default_config.items():
                if section_name not in self.config:
                    self.config[section_name] = copy.deepcopy(section_config)
                    fixed = True
                    logger.info(f"添加缺失的配置节: {section_name}")
                else:
                    # 递归检查子配置
                    if self._fix_missing_keys(self.config[section_name], section_config):
                        fixed = True
                        
            if fixed:
                logger.info("配置已自动修复")
                
            return self._validate_config()
            
        except Exception as e:
            logger.error(f"配置验证和修复失败: {e}")
            return False
            
    def _fix_missing_keys(self, current: Dict[str, Any], default: Dict[str, Any]) -> bool:
        """修复缺失的配置键"""
        fixed = False
        
        for key, value in default.items():
            if key not in current:
                current[key] = copy.deepcopy(value)
                fixed = True
                logger.debug(f"添加缺失的配置键: {key}")
            elif isinstance(value, dict) and isinstance(current[key], dict):
                if self._fix_missing_keys(current[key], value):
                    fixed = True
                    
        return fixed

# 全局配置管理器实例
_config_manager = None

def get_config_manager(config_path: Optional[str] = None) -> ConfigManager:
    """获取全局配置管理器实例"""
    global _config_manager
    
    if _config_manager is None:
        _config_manager = ConfigManager(config_path)
    elif config_path and config_path != _config_manager.config_path:
        _config_manager.load_config(config_path)
        
    return _config_manager

def get_config(key: str, default: Any = None) -> Any:
    """快速获取配置值"""
    return get_config_manager().get(key, default)

def set_config(key: str, value: Any) -> bool:
    """快速设置配置值"""
    return get_config_manager().set(key, value)