#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
系统控制执行器
实现具体的系统操作功能
"""

import os
import sys
import time
import logging
import subprocess
from typing import Dict, List, Optional, Any
import threading
from pathlib import Path

try:
    import pyautogui
    import pycaw
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    from ctypes import cast, POINTER
except ImportError as e:
    logging.warning(f"某些依赖库未安装: {e}")
    pyautogui = None
    pycaw = None

try:
    import win32api
    import win32con
    import win32gui
except ImportError:
    logging.warning("win32api未安装，某些Windows特定功能将不可用")
    win32api = None
    win32con = None
    win32gui = None

from .command_converter import Command, CommandType, ActionType

class SystemExecutor:
    """系统控制执行器"""
    
    def __init__(self):
        """
        初始化系统执行器
        """
        self.logger = logging.getLogger(__name__)
        
        # 初始化PyAutoGUI
        if pyautogui:
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.1
        
        # 音频控制
        self.audio_interface = None
        self._init_audio_control()
        
        # 屏幕信息
        self.screen_width, self.screen_height = self._get_screen_size()
        
        # 执行锁
        self.execution_lock = threading.Lock()
        
        self.logger.info("系统执行器初始化完成")
    
    def _init_audio_control(self):
        """初始化音频控制"""
        try:
            if pycaw:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                self.audio_interface = cast(interface, POINTER(IAudioEndpointVolume))
                self.logger.info("音频控制初始化成功")
        except Exception as e:
            self.logger.error(f"音频控制初始化失败: {e}")
            self.audio_interface = None
    
    def _get_screen_size(self) -> tuple:
        """获取屏幕尺寸"""
        try:
            if pyautogui:
                return pyautogui.size()
            elif win32api:
                return win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1)
            else:
                return 1920, 1080  # 默认分辨率
        except Exception as e:
            self.logger.error(f"获取屏幕尺寸失败: {e}")
            return 1920, 1080
    
    def execute_command(self, command: Command) -> bool:
        """
        执行系统指令
        
        Args:
            command: 要执行的指令
            
        Returns:
            bool: 执行是否成功
        """
        with self.execution_lock:
            try:
                self.logger.info(f"执行系统指令: {command.action_type.value}")
                
                if command.action_type == ActionType.CLICK:
                    return self._execute_click(command)
                elif command.action_type == ActionType.DOUBLE_CLICK:
                    return self._execute_double_click(command)
                elif command.action_type == ActionType.SCROLL:
                    return self._execute_scroll(command)
                elif command.action_type == ActionType.VOLUME:
                    return self._execute_volume(command)
                elif command.action_type == ActionType.BRIGHTNESS:
                    return self._execute_brightness(command)
                elif command.action_type == ActionType.ZOOM:
                    return self._execute_zoom(command)
                elif command.action_type == ActionType.SWITCH:
                    return self._execute_switch(command)
                elif command.action_type == ActionType.CONFIRM:
                    return self._execute_confirm(command)
                elif command.action_type == ActionType.CANCEL:
                    return self._execute_cancel(command)
                else:
                    self.logger.warning(f"不支持的系统指令类型: {command.action_type.value}")
                    return False
                    
            except Exception as e:
                self.logger.error(f"执行系统指令失败: {e}")
                return False
    
    def _execute_click(self, command: Command) -> bool:
        """执行点击操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            button = params.get('button', 'left')
            x = params.get('x')
            y = params.get('y')
            
            if x is not None and y is not None:
                # 指定位置点击
                pyautogui.click(x, y, button=button)
            else:
                # 当前位置点击
                pyautogui.click(button=button)
            
            self.logger.info(f"执行点击: 按钮={button}, 位置=({x}, {y})")
            return True
            
        except Exception as e:
            self.logger.error(f"点击操作失败: {e}")
            return False
    
    def _execute_double_click(self, command: Command) -> bool:
        """执行双击操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            x = params.get('x')
            y = params.get('y')
            
            if x is not None and y is not None:
                pyautogui.doubleClick(x, y)
            else:
                pyautogui.doubleClick()
            
            self.logger.info(f"执行双击: 位置=({x}, {y})")
            return True
            
        except Exception as e:
            self.logger.error(f"双击操作失败: {e}")
            return False
    
    def _execute_scroll(self, command: Command) -> bool:
        """执行滚动操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            direction = params.get('direction', 'up')
            clicks = params.get('clicks', 3)
            x = params.get('x')
            y = params.get('y')
            
            scroll_amount = clicks if direction == 'up' else -clicks
            
            if x is not None and y is not None:
                pyautogui.scroll(scroll_amount, x, y)
            else:
                pyautogui.scroll(scroll_amount)
            
            self.logger.info(f"执行滚动: 方向={direction}, 量={scroll_amount}")
            return True
            
        except Exception as e:
            self.logger.error(f"滚动操作失败: {e}")
            return False
    
    def _execute_volume(self, command: Command) -> bool:
        """执行音量控制"""
        try:
            params = command.parameters
            direction = params.get('direction', 'up')
            step = params.get('step', 10)
            
            if self.audio_interface:
                # 使用pycaw控制音量
                current_volume = self.audio_interface.GetMasterScalarVolume()
                
                if direction == 'up':
                    new_volume = min(1.0, current_volume + step / 100.0)
                else:
                    new_volume = max(0.0, current_volume - step / 100.0)
                
                self.audio_interface.SetMasterScalarVolume(new_volume, None)
                
                self.logger.info(f"音量调节: {direction}, 从 {current_volume:.2f} 到 {new_volume:.2f}")
                return True
            
            elif pyautogui:
                # 使用键盘快捷键
                if direction == 'up':
                    for _ in range(step // 2):
                        pyautogui.press('volumeup')
                else:
                    for _ in range(step // 2):
                        pyautogui.press('volumedown')
                
                self.logger.info(f"音量调节: {direction}, 步数={step}")
                return True
            
            else:
                self.logger.error("音量控制不可用")
                return False
                
        except Exception as e:
            self.logger.error(f"音量控制失败: {e}")
            return False
    
    def _execute_brightness(self, command: Command) -> bool:
        """执行亮度控制"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            direction = params.get('direction', 'up')
            step = params.get('step', 10)
            
            # 使用Windows快捷键控制亮度
            if direction == 'up':
                for _ in range(step // 10):
                    pyautogui.hotkey('fn', 'f6')  # 或其他亮度增加键
            else:
                for _ in range(step // 10):
                    pyautogui.hotkey('fn', 'f5')  # 或其他亮度减少键
            
            self.logger.info(f"亮度调节: {direction}, 步数={step}")
            return True
            
        except Exception as e:
            self.logger.error(f"亮度控制失败: {e}")
            return False
    
    def _execute_zoom(self, command: Command) -> bool:
        """执行缩放操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            direction = params.get('direction', 'in')
            factor = params.get('factor', 1.2)
            
            if direction == 'in':
                pyautogui.hotkey('ctrl', '+')
            else:
                pyautogui.hotkey('ctrl', '-')
            
            self.logger.info(f"缩放操作: {direction}, 因子={factor}")
            return True
            
        except Exception as e:
            self.logger.error(f"缩放操作失败: {e}")
            return False
    
    def _execute_switch(self, command: Command) -> bool:
        """执行切换操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            action = params.get('action', 'switch_window')
            
            if action == 'switch_window':
                pyautogui.hotkey('alt', 'tab')
            elif action == 'switch_desktop':
                pyautogui.hotkey('win', 'tab')
            elif action == 'switch_app':
                pyautogui.hotkey('ctrl', 'tab')
            
            self.logger.info(f"切换操作: {action}")
            return True
            
        except Exception as e:
            self.logger.error(f"切换操作失败: {e}")
            return False
    
    def _execute_confirm(self, command: Command) -> bool:
        """执行确认操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            pyautogui.press('enter')
            
            self.logger.info("执行确认操作")
            return True
            
        except Exception as e:
            self.logger.error(f"确认操作失败: {e}")
            return False
    
    def _execute_cancel(self, command: Command) -> bool:
        """执行取消操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            pyautogui.press('esc')
            
            self.logger.info("执行取消操作")
            return True
            
        except Exception as e:
            self.logger.error(f"取消操作失败: {e}")
            return False
    
    def get_system_info(self) -> Dict:
        """获取系统信息"""
        return {
            'screen_size': (self.screen_width, self.screen_height),
            'audio_available': self.audio_interface is not None,
            'pyautogui_available': pyautogui is not None,
            'win32_available': win32api is not None,
            'platform': sys.platform
        }
    
    def test_functionality(self) -> Dict[str, bool]:
        """测试各项功能是否可用"""
        results = {}
        
        # 测试鼠标控制
        try:
            if pyautogui:
                current_pos = pyautogui.position()
                results['mouse_control'] = True
            else:
                results['mouse_control'] = False
        except Exception:
            results['mouse_control'] = False
        
        # 测试键盘控制
        try:
            if pyautogui:
                # 这里不实际按键，只检查功能是否可用
                results['keyboard_control'] = True
            else:
                results['keyboard_control'] = False
        except Exception:
            results['keyboard_control'] = False
        
        # 测试音频控制
        try:
            if self.audio_interface:
                current_volume = self.audio_interface.GetMasterScalarVolume()
                results['audio_control'] = True
            else:
                results['audio_control'] = False
        except Exception:
            results['audio_control'] = False
        
        return results

class MediaExecutor:
    """媒体控制执行器"""
    
    def __init__(self):
        """
        初始化媒体执行器
        """
        self.logger = logging.getLogger(__name__)
        self.execution_lock = threading.Lock()
        
        self.logger.info("媒体执行器初始化完成")
    
    def execute_command(self, command: Command) -> bool:
        """
        执行媒体指令
        
        Args:
            command: 要执行的指令
            
        Returns:
            bool: 执行是否成功
        """
        with self.execution_lock:
            try:
                self.logger.info(f"执行媒体指令: {command.action_type.value}")
                
                if command.action_type == ActionType.PLAY:
                    return self._execute_play(command)
                elif command.action_type == ActionType.PAUSE:
                    return self._execute_pause(command)
                elif command.action_type == ActionType.STOP:
                    return self._execute_stop(command)
                elif command.action_type == ActionType.NEXT:
                    return self._execute_next(command)
                elif command.action_type == ActionType.PREVIOUS:
                    return self._execute_previous(command)
                else:
                    self.logger.warning(f"不支持的媒体指令类型: {command.action_type.value}")
                    return False
                    
            except Exception as e:
                self.logger.error(f"执行媒体指令失败: {e}")
                return False
    
    def _execute_play(self, command: Command) -> bool:
        """执行播放操作"""
        try:
            if pyautogui:
                pyautogui.press('playpause')
            else:
                # 使用其他方法
                subprocess.run(['powershell', '-Command', 
                              '(New-Object -com "WMPlayer.OCX").controls.play()'], 
                              capture_output=True)
            
            self.logger.info("执行播放操作")
            return True
            
        except Exception as e:
            self.logger.error(f"播放操作失败: {e}")
            return False
    
    def _execute_pause(self, command: Command) -> bool:
        """执行暂停操作"""
        try:
            if pyautogui:
                pyautogui.press('playpause')
            else:
                subprocess.run(['powershell', '-Command', 
                              '(New-Object -com "WMPlayer.OCX").controls.pause()'], 
                              capture_output=True)
            
            self.logger.info("执行暂停操作")
            return True
            
        except Exception as e:
            self.logger.error(f"暂停操作失败: {e}")
            return False
    
    def _execute_stop(self, command: Command) -> bool:
        """执行停止操作"""
        try:
            if pyautogui:
                pyautogui.press('stop')
            else:
                subprocess.run(['powershell', '-Command', 
                              '(New-Object -com "WMPlayer.OCX").controls.stop()'], 
                              capture_output=True)
            
            self.logger.info("执行停止操作")
            return True
            
        except Exception as e:
            self.logger.error(f"停止操作失败: {e}")
            return False
    
    def _execute_next(self, command: Command) -> bool:
        """执行下一首操作"""
        try:
            if pyautogui:
                pyautogui.press('nexttrack')
            else:
                subprocess.run(['powershell', '-Command', 
                              '(New-Object -com "WMPlayer.OCX").controls.next()'], 
                              capture_output=True)
            
            self.logger.info("执行下一首操作")
            return True
            
        except Exception as e:
            self.logger.error(f"下一首操作失败: {e}")
            return False
    
    def _execute_previous(self, command: Command) -> bool:
        """执行上一首操作"""
        try:
            if pyautogui:
                pyautogui.press('prevtrack')
            else:
                subprocess.run(['powershell', '-Command', 
                              '(New-Object -com "WMPlayer.OCX").controls.previous()'], 
                              capture_output=True)
            
            self.logger.info("执行上一首操作")
            return True
            
        except Exception as e:
            self.logger.error(f"上一首操作失败: {e}")
            return False

class NavigationExecutor:
    """导航控制执行器"""
    
    def __init__(self):
        """
        初始化导航执行器
        """
        self.logger = logging.getLogger(__name__)
        self.execution_lock = threading.Lock()
        
        self.logger.info("导航执行器初始化完成")
    
    def execute_command(self, command: Command) -> bool:
        """
        执行导航指令
        
        Args:
            command: 要执行的指令
            
        Returns:
            bool: 执行是否成功
        """
        with self.execution_lock:
            try:
                self.logger.info(f"执行导航指令: {command.action_type.value}")
                
                if command.action_type == ActionType.NAVIGATE:
                    return self._execute_navigate(command)
                elif command.action_type == ActionType.SWIPE:
                    return self._execute_swipe(command)
                else:
                    self.logger.warning(f"不支持的导航指令类型: {command.action_type.value}")
                    return False
                    
            except Exception as e:
                self.logger.error(f"执行导航指令失败: {e}")
                return False
    
    def _execute_navigate(self, command: Command) -> bool:
        """执行导航操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            direction = params.get('direction', 'right')
            
            if direction == 'left':
                pyautogui.press('left')
            elif direction == 'right':
                pyautogui.press('right')
            elif direction == 'up':
                pyautogui.press('up')
            elif direction == 'down':
                pyautogui.press('down')
            
            self.logger.info(f"执行导航: {direction}")
            return True
            
        except Exception as e:
            self.logger.error(f"导航操作失败: {e}")
            return False
    
    def _execute_swipe(self, command: Command) -> bool:
        """执行滑动操作"""
        try:
            if not pyautogui:
                self.logger.error("PyAutoGUI不可用")
                return False
            
            params = command.parameters
            direction = params.get('direction', 'right')
            distance = params.get('distance', 100)
            
            # 获取当前鼠标位置
            current_x, current_y = pyautogui.position()
            
            # 计算目标位置
            if direction == 'left':
                target_x = current_x - distance
                target_y = current_y
            elif direction == 'right':
                target_x = current_x + distance
                target_y = current_y
            elif direction == 'up':
                target_x = current_x
                target_y = current_y - distance
            elif direction == 'down':
                target_x = current_x
                target_y = current_y + distance
            else:
                return False
            
            # 执行拖拽
            pyautogui.drag(target_x - current_x, target_y - current_y, duration=0.5)
            
            self.logger.info(f"执行滑动: {direction}, 距离={distance}")
            return True
            
        except Exception as e:
            self.logger.error(f"滑动操作失败: {e}")
            return False

if __name__ == "__main__":
    # 测试执行器
    logging.basicConfig(level=logging.INFO)
    
    # 创建执行器
    system_executor = SystemExecutor()
    media_executor = MediaExecutor()
    navigation_executor = NavigationExecutor()
    
    # 测试系统信息
    system_info = system_executor.get_system_info()
    print(f"系统信息: {system_info}")
    
    # 测试功能可用性
    functionality = system_executor.test_functionality()
    print(f"功能测试: {functionality}")
    
    # 创建测试指令
    test_command = Command(
        command_type=CommandType.SYSTEM,
        action_type=ActionType.VOLUME,
        parameters={'direction': 'up', 'step': 5},
        timestamp=time.time(),
        gesture_name='point_up',
        confidence=0.9
    )
    
    # 执行测试指令
    success = system_executor.execute_command(test_command)
    print(f"指令执行结果: {success}")