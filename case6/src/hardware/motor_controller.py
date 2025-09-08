#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
电机控制器模块
负责控制智能小车的电机运动
"""

import time
import threading
from loguru import logger

try:
    import RPi.GPIO as GPIO
except ImportError:
    # 模拟GPIO模块用于开发测试
    class MockGPIO:
        BCM = "BCM"
        OUT = "OUT"
        HIGH = 1
        LOW = 0
        
        @staticmethod
        def setmode(mode):
            pass
            
        @staticmethod
        def setup(pin, mode):
            pass
            
        @staticmethod
        def output(pin, value):
            pass
            
        @staticmethod
        def PWM(pin, frequency):
            return MockPWM()
            
        @staticmethod
        def cleanup():
            pass
    
    class MockPWM:
        def __init__(self):
            self.duty_cycle = 0
            
        def start(self, duty_cycle):
            self.duty_cycle = duty_cycle
            
        def ChangeDutyCycle(self, duty_cycle):
            self.duty_cycle = duty_cycle
            
        def stop(self):
            pass
    
    GPIO = MockGPIO()
    logger.warning("使用模拟GPIO模块（开发模式）")

class MotorController:
    """电机控制器类"""
    
    def __init__(self, config):
        self.config = config
        self.left_motor_pin = config.left_motor_pin
        self.right_motor_pin = config.right_motor_pin
        self.pwm_frequency = config.pwm_frequency
        self.max_speed = config.max_speed
        
        # PWM对象
        self.left_pwm = None
        self.right_pwm = None
        
        # 当前速度
        self.left_speed = 0
        self.right_speed = 0
        
        # 安全模式
        self.safe_mode = False
        self.emergency_stopped = False
        
        # 线程锁
        self.lock = threading.Lock()
        
        # 状态监控
        self.last_command_time = time.time()
        self.command_timeout = 1.0  # 1秒超时
        
    def initialize(self):
        """初始化电机控制器"""
        try:
            logger.info("初始化电机控制器...")
            
            # 设置GPIO模式
            GPIO.setmode(GPIO.BCM)
            
            # 设置电机引脚
            GPIO.setup(self.left_motor_pin, GPIO.OUT)
            GPIO.setup(self.right_motor_pin, GPIO.OUT)
            
            # 创建PWM对象
            self.left_pwm = GPIO.PWM(self.left_motor_pin, self.pwm_frequency)
            self.right_pwm = GPIO.PWM(self.right_motor_pin, self.pwm_frequency)
            
            # 启动PWM
            self.left_pwm.start(0)
            self.right_pwm.start(0)
            
            logger.info("电机控制器初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"电机控制器初始化失败: {e}")
            return False
            
    def set_speed(self, left_speed, right_speed):
        """设置左右电机速度"""
        with self.lock:
            if self.emergency_stopped:
                logger.warning("紧急停止状态，忽略速度设置命令")
                return False
                
            if self.safe_mode:
                # 安全模式下限制最大速度
                max_safe_speed = self.max_speed * 0.5
                left_speed = max(-max_safe_speed, min(max_safe_speed, left_speed))
                right_speed = max(-max_safe_speed, min(max_safe_speed, right_speed))
                
            # 限制速度范围
            left_speed = max(-self.max_speed, min(self.max_speed, left_speed))
            right_speed = max(-self.max_speed, min(self.max_speed, right_speed))
            
            try:
                # 设置PWM占空比
                left_duty = abs(left_speed)
                right_duty = abs(right_speed)
                
                self.left_pwm.ChangeDutyCycle(left_duty)
                self.right_pwm.ChangeDutyCycle(right_duty)
                
                # 更新当前速度
                self.left_speed = left_speed
                self.right_speed = right_speed
                
                # 更新命令时间
                self.last_command_time = time.time()
                
                logger.debug(f"设置电机速度: 左={left_speed}, 右={right_speed}")
                return True
                
            except Exception as e:
                logger.error(f"设置电机速度失败: {e}")
                return False
                
    def set_differential_speed(self, control_output):
        """设置差速控制"""
        base_speed = 50  # 基础速度
        
        # 计算左右轮速度
        left_speed = base_speed - control_output
        right_speed = base_speed + control_output
        
        return self.set_speed(left_speed, right_speed)
        
    def move_forward(self, speed=None):
        """前进"""
        if speed is None:
            speed = self.max_speed * 0.7
        return self.set_speed(speed, speed)
        
    def move_backward(self, speed=None):
        """后退"""
        if speed is None:
            speed = self.max_speed * 0.7
        return self.set_speed(-speed, -speed)
        
    def turn_left(self, speed=None):
        """左转"""
        if speed is None:
            speed = self.max_speed * 0.5
        return self.set_speed(-speed, speed)
        
    def turn_right(self, speed=None):
        """右转"""
        if speed is None:
            speed = self.max_speed * 0.5
        return self.set_speed(speed, -speed)
        
    def stop(self):
        """停止"""
        return self.set_speed(0, 0)
        
    def emergency_stop(self):
        """紧急停止"""
        with self.lock:
            self.emergency_stopped = True
            try:
                self.left_pwm.ChangeDutyCycle(0)
                self.right_pwm.ChangeDutyCycle(0)
                self.left_speed = 0
                self.right_speed = 0
                logger.warning("执行紧急停止")
                return True
            except Exception as e:
                logger.error(f"紧急停止失败: {e}")
                return False
                
    def reset_emergency_stop(self):
        """重置紧急停止状态"""
        with self.lock:
            self.emergency_stopped = False
            logger.info("重置紧急停止状态")
            
    def set_safe_mode(self, enabled):
        """设置安全模式"""
        self.safe_mode = enabled
        logger.info(f"安全模式: {'启用' if enabled else '禁用'}")
        
    def execute_command(self, command):
        """执行控制命令"""
        if not isinstance(command, dict):
            logger.error("无效的控制命令格式")
            return False
            
        cmd_type = command.get('type')
        
        if cmd_type == 'speed':
            left_speed = command.get('left_speed', 0)
            right_speed = command.get('right_speed', 0)
            return self.set_speed(left_speed, right_speed)
            
        elif cmd_type == 'move':
            direction = command.get('direction')
            speed = command.get('speed')
            
            if direction == 'forward':
                return self.move_forward(speed)
            elif direction == 'backward':
                return self.move_backward(speed)
            elif direction == 'left':
                return self.turn_left(speed)
            elif direction == 'right':
                return self.turn_right(speed)
            elif direction == 'stop':
                return self.stop()
                
        elif cmd_type == 'differential':
            control_output = command.get('control_output', 0)
            return self.set_differential_speed(control_output)
            
        logger.error(f"未知的控制命令类型: {cmd_type}")
        return False
        
    def is_healthy(self):
        """检查电机控制器健康状态"""
        # 检查命令超时
        if time.time() - self.last_command_time > self.command_timeout:
            logger.warning("电机控制器命令超时")
            return False
            
        # 检查PWM对象状态
        if self.left_pwm is None or self.right_pwm is None:
            return False
            
        return True
        
    def get_status(self):
        """获取电机状态"""
        return {
            'left_speed': self.left_speed,
            'right_speed': self.right_speed,
            'safe_mode': self.safe_mode,
            'emergency_stopped': self.emergency_stopped,
            'healthy': self.is_healthy()
        }
        
    def shutdown(self):
        """关闭电机控制器"""
        logger.info("关闭电机控制器")
        
        try:
            # 停止电机
            self.stop()
            
            # 停止PWM
            if self.left_pwm:
                self.left_pwm.stop()
            if self.right_pwm:
                self.right_pwm.stop()
                
            # 清理GPIO
            GPIO.cleanup()
            
        except Exception as e:
            logger.error(f"电机控制器关闭异常: {e}")
            
    def calibrate(self):
        """电机校准"""
        logger.info("开始电机校准...")
        
        try:
            # 测试各个方向的运动
            test_speed = self.max_speed * 0.3
            
            # 前进测试
            self.move_forward(test_speed)
            time.sleep(1)
            
            # 后退测试
            self.move_backward(test_speed)
            time.sleep(1)
            
            # 左转测试
            self.turn_left(test_speed)
            time.sleep(1)
            
            # 右转测试
            self.turn_right(test_speed)
            time.sleep(1)
            
            # 停止
            self.stop()
            
            logger.info("电机校准完成")
            return True
            
        except Exception as e:
            logger.error(f"电机校准失败: {e}")
            return False