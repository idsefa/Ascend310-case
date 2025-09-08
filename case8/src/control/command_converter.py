#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
控制指令转换模块
将手势识别结果转换为具体的控制指令
"""

import json
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from dataclasses import dataclass
from pathlib import Path

class CommandType(Enum):
    """指令类型枚举"""
    SYSTEM = "system"           # 系统控制
    MEDIA = "media"             # 媒体控制
    NAVIGATION = "navigation"   # 导航控制
    SMART_HOME = "smart_home"   # 智能家居
    GAME = "game"               # 游戏控制
    PRESENTATION = "presentation" # 演示控制
    CUSTOM = "custom"           # 自定义指令

class ActionType(Enum):
    """动作类型枚举"""
    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    SCROLL = "scroll"
    SWIPE = "swipe"
    ZOOM = "zoom"
    ROTATE = "rotate"
    VOLUME = "volume"
    BRIGHTNESS = "brightness"
    POWER = "power"
    SWITCH = "switch"
    NAVIGATE = "navigate"
    CONFIRM = "confirm"
    CANCEL = "cancel"
    PAUSE = "pause"
    PLAY = "play"
    STOP = "stop"
    NEXT = "next"
    PREVIOUS = "previous"

@dataclass
class Command:
    """控制指令数据类"""
    command_type: CommandType
    action_type: ActionType
    parameters: Dict[str, Any]
    timestamp: float
    gesture_name: str
    confidence: float
    duration: float = 0.0
    repeat_count: int = 1
    
    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            'command_type': self.command_type.value,
            'action_type': self.action_type.value,
            'parameters': self.parameters,
            'timestamp': self.timestamp,
            'gesture_name': self.gesture_name,
            'confidence': self.confidence,
            'duration': self.duration,
            'repeat_count': self.repeat_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Command':
        """从字典创建指令对象"""
        return cls(
            command_type=CommandType(data['command_type']),
            action_type=ActionType(data['action_type']),
            parameters=data['parameters'],
            timestamp=data['timestamp'],
            gesture_name=data['gesture_name'],
            confidence=data['confidence'],
            duration=data.get('duration', 0.0),
            repeat_count=data.get('repeat_count', 1)
        )

class GestureCommandMapping:
    """手势指令映射配置"""
    
    def __init__(self, config_file: Optional[str] = None):
        """
        初始化手势指令映射
        
        Args:
            config_file: 配置文件路径
        """
        self.logger = logging.getLogger(__name__)
        self.mappings = {}
        self.config_file = config_file
        
        # 加载默认映射
        self._load_default_mappings()
        
        # 加载自定义配置
        if config_file and Path(config_file).exists():
            self._load_config(config_file)
    
    def _load_default_mappings(self):
        """加载默认手势指令映射"""
        self.mappings = {
            # 静态手势映射
            'thumbs_up': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.CONFIRM,
                'parameters': {'action': 'confirm'}
            },
            'thumbs_down': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.CANCEL,
                'parameters': {'action': 'cancel'}
            },
            'stop': {
                'command_type': CommandType.MEDIA,
                'action_type': ActionType.STOP,
                'parameters': {'action': 'stop'}
            },
            'ok': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.CLICK,
                'parameters': {'button': 'left'}
            },
            'victory': {
                'command_type': CommandType.PRESENTATION,
                'action_type': ActionType.NEXT,
                'parameters': {'direction': 'next'}
            },
            'point_up': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.VOLUME,
                'parameters': {'direction': 'up', 'step': 10}
            },
            'point_down': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.VOLUME,
                'parameters': {'direction': 'down', 'step': 10}
            },
            'point_left': {
                'command_type': CommandType.NAVIGATION,
                'action_type': ActionType.NAVIGATE,
                'parameters': {'direction': 'left'}
            },
            'point_right': {
                'command_type': CommandType.NAVIGATION,
                'action_type': ActionType.NAVIGATE,
                'parameters': {'direction': 'right'}
            },
            'fist': {
                'command_type': CommandType.MEDIA,
                'action_type': ActionType.PAUSE,
                'parameters': {'action': 'pause'}
            },
            
            # 动态手势映射
            'wave': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.SWITCH,
                'parameters': {'action': 'switch_window'}
            },
            'swipe_left': {
                'command_type': CommandType.NAVIGATION,
                'action_type': ActionType.SWIPE,
                'parameters': {'direction': 'left', 'distance': 100}
            },
            'swipe_right': {
                'command_type': CommandType.NAVIGATION,
                'action_type': ActionType.SWIPE,
                'parameters': {'direction': 'right', 'distance': 100}
            },
            'zoom_in': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.ZOOM,
                'parameters': {'direction': 'in', 'factor': 1.2}
            },
            'zoom_out': {
                'command_type': CommandType.SYSTEM,
                'action_type': ActionType.ZOOM,
                'parameters': {'direction': 'out', 'factor': 0.8}
            }
        }
    
    def _load_config(self, config_file: str):
        """加载配置文件"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # 更新映射
            for gesture_name, mapping in config.get('gesture_mappings', {}).items():
                self.mappings[gesture_name] = {
                    'command_type': CommandType(mapping['command_type']),
                    'action_type': ActionType(mapping['action_type']),
                    'parameters': mapping['parameters']
                }
            
            self.logger.info(f"已加载配置文件: {config_file}")
            
        except Exception as e:
            self.logger.error(f"加载配置文件失败: {e}")
    
    def save_config(self, config_file: str):
        """保存配置到文件"""
        try:
            config = {
                'gesture_mappings': {}
            }
            
            for gesture_name, mapping in self.mappings.items():
                config['gesture_mappings'][gesture_name] = {
                    'command_type': mapping['command_type'].value,
                    'action_type': mapping['action_type'].value,
                    'parameters': mapping['parameters']
                }
            
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"配置已保存到: {config_file}")
            
        except Exception as e:
            self.logger.error(f"保存配置文件失败: {e}")
    
    def get_mapping(self, gesture_name: str) -> Optional[Dict]:
        """获取手势映射"""
        return self.mappings.get(gesture_name)
    
    def set_mapping(self, gesture_name: str, command_type: CommandType, 
                   action_type: ActionType, parameters: Dict):
        """设置手势映射"""
        self.mappings[gesture_name] = {
            'command_type': command_type,
            'action_type': action_type,
            'parameters': parameters
        }
    
    def remove_mapping(self, gesture_name: str) -> bool:
        """移除手势映射"""
        if gesture_name in self.mappings:
            del self.mappings[gesture_name]
            return True
        return False
    
    def get_all_mappings(self) -> Dict:
        """获取所有映射"""
        return self.mappings.copy()

class CommandConverter:
    """指令转换器"""
    
    def __init__(self, 
                 mapping_config: Optional[str] = None,
                 min_confidence: float = 0.7,
                 min_duration: float = 0.5):
        """
        初始化指令转换器
        
        Args:
            mapping_config: 映射配置文件路径
            min_confidence: 最小置信度阈值
            min_duration: 最小持续时间阈值
        """
        self.logger = logging.getLogger(__name__)
        self.min_confidence = min_confidence
        self.min_duration = min_duration
        
        # 手势映射
        self.gesture_mapping = GestureCommandMapping(mapping_config)
        
        # 指令历史
        self.command_history = []
        self.max_history_size = 1000
        
        # 重复检测
        self.last_command = None
        self.last_command_time = 0
        self.repeat_threshold = 1.0  # 重复指令间隔阈值（秒）
        
        # 指令执行器
        self.command_executors = {}
        
        # 统计信息
        self.stats = {
            'total_gestures': 0,
            'valid_commands': 0,
            'filtered_commands': 0,
            'execution_errors': 0
        }
    
    def register_executor(self, command_type: CommandType, executor: Callable[[Command], bool]):
        """注册指令执行器"""
        self.command_executors[command_type] = executor
        self.logger.info(f"已注册 {command_type.value} 类型的指令执行器")
    
    def convert_gesture_to_command(self, gesture_result: Dict) -> Optional[Command]:
        """
        将手势识别结果转换为控制指令
        
        Args:
            gesture_result: 手势识别结果
            
        Returns:
            Optional[Command]: 转换后的指令，如果不满足条件则返回None
        """
        try:
            self.stats['total_gestures'] += 1
            
            # 检查是否有跟踪到的手势
            tracked_gesture = gesture_result.get('tracked_gesture')
            if not tracked_gesture or tracked_gesture['status'] != 'start':
                return None
            
            gesture_name = tracked_gesture['gesture']
            confidence = tracked_gesture['confidence']
            duration = tracked_gesture.get('duration', 0)
            
            # 检查置信度
            if confidence < self.min_confidence:
                self.logger.debug(f"手势 {gesture_name} 置信度不足: {confidence:.2f} < {self.min_confidence}")
                self.stats['filtered_commands'] += 1
                return None
            
            # 检查持续时间（对于需要持续的手势）
            if duration < self.min_duration and gesture_name in ['fist', 'stop']:
                self.logger.debug(f"手势 {gesture_name} 持续时间不足: {duration:.2f}s < {self.min_duration}s")
                self.stats['filtered_commands'] += 1
                return None
            
            # 获取手势映射
            mapping = self.gesture_mapping.get_mapping(gesture_name)
            if not mapping:
                self.logger.warning(f"未找到手势 {gesture_name} 的映射配置")
                self.stats['filtered_commands'] += 1
                return None
            
            # 创建指令
            command = Command(
                command_type=mapping['command_type'],
                action_type=mapping['action_type'],
                parameters=mapping['parameters'].copy(),
                timestamp=time.time(),
                gesture_name=gesture_name,
                confidence=confidence,
                duration=duration
            )
            
            # 检查重复指令
            if self._is_duplicate_command(command):
                self.logger.debug(f"过滤重复指令: {gesture_name}")
                self.stats['filtered_commands'] += 1
                return None
            
            # 添加到历史记录
            self._add_to_history(command)
            
            # 更新最后指令
            self.last_command = command
            self.last_command_time = command.timestamp
            
            self.stats['valid_commands'] += 1
            self.logger.info(f"生成指令: {gesture_name} -> {command.action_type.value}")
            
            return command
            
        except Exception as e:
            self.logger.error(f"指令转换失败: {e}")
            return None
    
    def _is_duplicate_command(self, command: Command) -> bool:
        """检查是否为重复指令"""
        if not self.last_command:
            return False
        
        # 检查时间间隔
        time_diff = command.timestamp - self.last_command_time
        if time_diff < self.repeat_threshold:
            # 检查是否为相同的手势和指令类型
            if (command.gesture_name == self.last_command.gesture_name and
                command.action_type == self.last_command.action_type):
                return True
        
        return False
    
    def _add_to_history(self, command: Command):
        """添加指令到历史记录"""
        self.command_history.append(command)
        
        # 限制历史记录大小
        if len(self.command_history) > self.max_history_size:
            self.command_history = self.command_history[-self.max_history_size:]
    
    def execute_command(self, command: Command) -> bool:
        """执行指令"""
        try:
            executor = self.command_executors.get(command.command_type)
            if not executor:
                self.logger.warning(f"未找到 {command.command_type.value} 类型的执行器")
                return False
            
            # 执行指令
            success = executor(command)
            
            if success:
                self.logger.info(f"指令执行成功: {command.gesture_name} -> {command.action_type.value}")
            else:
                self.logger.error(f"指令执行失败: {command.gesture_name} -> {command.action_type.value}")
                self.stats['execution_errors'] += 1
            
            return success
            
        except Exception as e:
            self.logger.error(f"指令执行异常: {e}")
            self.stats['execution_errors'] += 1
            return False
    
    def process_gesture_result(self, gesture_result: Dict) -> Optional[Dict]:
        """
        处理手势识别结果，转换并执行指令
        
        Args:
            gesture_result: 手势识别结果
            
        Returns:
            Optional[Dict]: 处理结果
        """
        # 转换为指令
        command = self.convert_gesture_to_command(gesture_result)
        if not command:
            return None
        
        # 执行指令
        success = self.execute_command(command)
        
        return {
            'command': command.to_dict(),
            'execution_success': success,
            'timestamp': time.time()
        }
    
    def get_command_history(self, limit: int = 100) -> List[Dict]:
        """获取指令历史"""
        recent_commands = self.command_history[-limit:] if limit > 0 else self.command_history
        return [cmd.to_dict() for cmd in recent_commands]
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        stats = self.stats.copy()
        
        if stats['total_gestures'] > 0:
            stats['command_rate'] = stats['valid_commands'] / stats['total_gestures']
            stats['filter_rate'] = stats['filtered_commands'] / stats['total_gestures']
        else:
            stats['command_rate'] = 0.0
            stats['filter_rate'] = 0.0
        
        if stats['valid_commands'] > 0:
            stats['error_rate'] = stats['execution_errors'] / stats['valid_commands']
        else:
            stats['error_rate'] = 0.0
        
        return stats
    
    def reset_statistics(self):
        """重置统计信息"""
        self.stats = {
            'total_gestures': 0,
            'valid_commands': 0,
            'filtered_commands': 0,
            'execution_errors': 0
        }
    
    def clear_history(self):
        """清空指令历史"""
        self.command_history.clear()
        self.last_command = None
        self.last_command_time = 0
    
    def update_config(self, 
                     min_confidence: Optional[float] = None,
                     min_duration: Optional[float] = None,
                     repeat_threshold: Optional[float] = None):
        """更新配置参数"""
        if min_confidence is not None:
            self.min_confidence = min_confidence
            self.logger.info(f"更新最小置信度: {min_confidence}")
        
        if min_duration is not None:
            self.min_duration = min_duration
            self.logger.info(f"更新最小持续时间: {min_duration}s")
        
        if repeat_threshold is not None:
            self.repeat_threshold = repeat_threshold
            self.logger.info(f"更新重复阈值: {repeat_threshold}s")
    
    def export_mappings(self, filepath: str):
        """导出手势映射配置"""
        self.gesture_mapping.save_config(filepath)
    
    def import_mappings(self, filepath: str):
        """导入手势映射配置"""
        self.gesture_mapping = GestureCommandMapping(filepath)

if __name__ == "__main__":
    # 测试指令转换器
    logging.basicConfig(level=logging.INFO)
    
    # 创建转换器
    converter = CommandConverter()
    
    # 模拟手势识别结果
    test_gesture_result = {
        'tracked_gesture': {
            'gesture': 'thumbs_up',
            'confidence': 0.85,
            'status': 'start',
            'duration': 1.0
        },
        'timestamp': time.time()
    }
    
    # 定义测试执行器
    def test_executor(command: Command) -> bool:
        print(f"执行指令: {command.action_type.value}, 参数: {command.parameters}")
        return True
    
    # 注册执行器
    converter.register_executor(CommandType.SYSTEM, test_executor)
    
    # 处理手势结果
    result = converter.process_gesture_result(test_gesture_result)
    
    if result:
        print(f"处理结果: {result}")
    
    # 显示统计信息
    stats = converter.get_statistics()
    print(f"统计信息: {stats}")
    
    # 显示指令历史
    history = converter.get_command_history()
    print(f"指令历史: {history}")