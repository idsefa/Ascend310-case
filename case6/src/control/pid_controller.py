#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PID控制器模块
实现PID控制算法，用于运动控制和轨迹跟踪
"""

import time
import numpy as np
from loguru import logger
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from collections import deque

@dataclass
class PIDParams:
    """PID参数类"""
    kp: float = 1.0  # 比例增益
    ki: float = 0.0  # 积分增益
    kd: float = 0.0  # 微分增益
    
    # 限制参数
    output_min: float = -1.0  # 输出最小值
    output_max: float = 1.0   # 输出最大值
    integral_min: float = -1.0  # 积分项最小值
    integral_max: float = 1.0   # 积分项最大值
    
    # 微分项滤波
    derivative_filter_alpha: float = 0.1  # 微分项低通滤波系数
    
    def __post_init__(self):
        """参数验证"""
        if self.output_min >= self.output_max:
            raise ValueError("output_min must be less than output_max")
        if self.integral_min >= self.integral_max:
            raise ValueError("integral_min must be less than integral_max")
        if not 0 < self.derivative_filter_alpha <= 1:
            raise ValueError("derivative_filter_alpha must be in (0, 1]")

class PIDController:
    """PID控制器类"""
    
    def __init__(self, params: PIDParams, name: str = "PID"):
        self.params = params
        self.name = name
        
        # 状态变量
        self.reset()
        
        # 性能统计
        self.update_count = 0
        self.error_history = deque(maxlen=1000)
        self.output_history = deque(maxlen=1000)
        
    def reset(self):
        """重置控制器状态"""
        self.last_error = 0.0
        self.integral = 0.0
        self.last_derivative = 0.0
        self.last_time = None
        self.last_setpoint = None
        
        logger.debug(f"{self.name} PID控制器已重置")
        
    def update(self, setpoint: float, measurement: float, dt: Optional[float] = None) -> float:
        """更新PID控制器
        
        Args:
            setpoint: 目标值
            measurement: 测量值
            dt: 时间间隔，如果为None则自动计算
            
        Returns:
            控制输出
        """
        current_time = time.time()
        
        # 计算时间间隔
        if dt is None:
            if self.last_time is not None:
                dt = current_time - self.last_time
            else:
                dt = 0.0
        
        # 防止除零
        if dt <= 0:
            dt = 1e-6
            
        # 计算误差
        error = setpoint - measurement
        
        # 比例项
        proportional = self.params.kp * error
        
        # 积分项
        self.integral += error * dt
        # 积分限幅
        self.integral = np.clip(self.integral, self.params.integral_min, self.params.integral_max)
        integral_term = self.params.ki * self.integral
        
        # 微分项
        derivative = (error - self.last_error) / dt
        # 微分项低通滤波
        filtered_derivative = (self.params.derivative_filter_alpha * derivative + 
                             (1 - self.params.derivative_filter_alpha) * self.last_derivative)
        derivative_term = self.params.kd * filtered_derivative
        
        # 计算总输出
        output = proportional + integral_term + derivative_term
        
        # 输出限幅
        output = np.clip(output, self.params.output_min, self.params.output_max)
        
        # 积分抗饱和（Back-calculation）
        if output != (proportional + integral_term + derivative_term):
            # 输出饱和时，调整积分项
            saturated_output = proportional + integral_term + derivative_term
            excess = saturated_output - output
            self.integral -= excess / max(self.params.ki, 1e-6) * dt
            
        # 更新历史值
        self.last_error = error
        self.last_derivative = filtered_derivative
        self.last_time = current_time
        self.last_setpoint = setpoint
        
        # 记录历史
        self.error_history.append(error)
        self.output_history.append(output)
        self.update_count += 1
        
        return output
        
    def set_params(self, params: PIDParams):
        """设置PID参数"""
        self.params = params
        logger.info(f"{self.name} PID参数已更新: Kp={params.kp}, Ki={params.ki}, Kd={params.kd}")
        
    def get_params(self) -> PIDParams:
        """获取PID参数"""
        return self.params
        
    def get_state(self) -> Dict[str, float]:
        """获取控制器状态"""
        return {
            'last_error': self.last_error,
            'integral': self.integral,
            'last_derivative': self.last_derivative,
            'update_count': self.update_count
        }
        
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        if not self.error_history:
            return {}
            
        errors = np.array(self.error_history)
        outputs = np.array(self.output_history)
        
        return {
            'mean_error': np.mean(np.abs(errors)),
            'max_error': np.max(np.abs(errors)),
            'rms_error': np.sqrt(np.mean(errors**2)),
            'steady_state_error': np.mean(np.abs(errors[-10:])) if len(errors) >= 10 else np.mean(np.abs(errors)),
            'mean_output': np.mean(outputs),
            'output_range': np.max(outputs) - np.min(outputs),
            'update_count': self.update_count
        }

class MotionController:
    """运动控制器类"""
    
    def __init__(self, config):
        self.config = config
        
        # PID控制器
        self.speed_pid = None
        self.steering_pid = None
        self.position_x_pid = None
        self.position_y_pid = None
        self.heading_pid = None
        
        # 控制状态
        self.target_speed = 0.0
        self.target_steering = 0.0
        self.target_position = (0.0, 0.0)
        self.target_heading = 0.0
        
        # 当前状态
        self.current_speed = 0.0
        self.current_steering = 0.0
        self.current_position = (0.0, 0.0)
        self.current_heading = 0.0
        
        # 控制模式
        self.control_mode = 'manual'  # manual, speed, position, trajectory
        
        # 性能统计
        self.control_times = deque(maxlen=1000)
        self.control_count = 0
        
    def initialize(self):
        """初始化运动控制器"""
        try:
            logger.info("初始化运动控制器...")
            
            # 初始化速度PID控制器
            speed_params = PIDParams(
                kp=self.config.get('speed_kp', 1.0),
                ki=self.config.get('speed_ki', 0.1),
                kd=self.config.get('speed_kd', 0.05),
                output_min=-1.0,
                output_max=1.0
            )
            self.speed_pid = PIDController(speed_params, "Speed")
            
            # 初始化转向PID控制器
            steering_params = PIDParams(
                kp=self.config.get('steering_kp', 2.0),
                ki=self.config.get('steering_ki', 0.0),
                kd=self.config.get('steering_kd', 0.1),
                output_min=-1.0,
                output_max=1.0
            )
            self.steering_pid = PIDController(steering_params, "Steering")
            
            # 初始化位置PID控制器
            position_params = PIDParams(
                kp=self.config.get('position_kp', 1.5),
                ki=self.config.get('position_ki', 0.0),
                kd=self.config.get('position_kd', 0.2),
                output_min=-2.0,
                output_max=2.0
            )
            self.position_x_pid = PIDController(position_params, "Position_X")
            self.position_y_pid = PIDController(position_params, "Position_Y")
            
            # 初始化航向PID控制器
            heading_params = PIDParams(
                kp=self.config.get('heading_kp', 3.0),
                ki=self.config.get('heading_ki', 0.0),
                kd=self.config.get('heading_kd', 0.1),
                output_min=-1.0,
                output_max=1.0
            )
            self.heading_pid = PIDController(heading_params, "Heading")
            
            logger.info("运动控制器初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"运动控制器初始化失败: {e}")
            return False
            
    def set_control_mode(self, mode: str):
        """设置控制模式"""
        valid_modes = ['manual', 'speed', 'position', 'trajectory']
        if mode not in valid_modes:
            logger.error(f"无效的控制模式: {mode}，有效模式: {valid_modes}")
            return False
            
        self.control_mode = mode
        logger.info(f"控制模式已设置为: {mode}")
        
        # 重置PID控制器
        if self.speed_pid:
            self.speed_pid.reset()
        if self.steering_pid:
            self.steering_pid.reset()
        if self.position_x_pid:
            self.position_x_pid.reset()
        if self.position_y_pid:
            self.position_y_pid.reset()
        if self.heading_pid:
            self.heading_pid.reset()
            
        return True
        
    def update_state(self, speed: float, steering: float, position: tuple, heading: float):
        """更新当前状态"""
        self.current_speed = speed
        self.current_steering = steering
        self.current_position = position
        self.current_heading = heading
        
    def set_speed_target(self, target_speed: float):
        """设置目标速度"""
        self.target_speed = np.clip(target_speed, -2.0, 2.0)  # 限制速度范围
        
    def set_steering_target(self, target_steering: float):
        """设置目标转向"""
        self.target_steering = np.clip(target_steering, -1.0, 1.0)  # 限制转向范围
        
    def set_position_target(self, target_x: float, target_y: float):
        """设置目标位置"""
        self.target_position = (target_x, target_y)
        
    def set_heading_target(self, target_heading: float):
        """设置目标航向"""
        # 将角度归一化到[-π, π]
        self.target_heading = self._normalize_angle(target_heading)
        
    def _normalize_angle(self, angle: float) -> float:
        """角度归一化到[-π, π]"""
        while angle > np.pi:
            angle -= 2 * np.pi
        while angle < -np.pi:
            angle += 2 * np.pi
        return angle
        
    def compute_control(self, dt: Optional[float] = None) -> Dict[str, float]:
        """计算控制输出"""
        start_time = time.time()
        
        try:
            if self.control_mode == 'manual':
                # 手动模式，直接返回目标值
                control_output = {
                    'speed': self.target_speed,
                    'steering': self.target_steering
                }
                
            elif self.control_mode == 'speed':
                # 速度控制模式
                speed_output = self.speed_pid.update(self.target_speed, self.current_speed, dt)
                steering_output = self.steering_pid.update(self.target_steering, self.current_steering, dt)
                
                control_output = {
                    'speed': speed_output,
                    'steering': steering_output
                }
                
            elif self.control_mode == 'position':
                # 位置控制模式
                target_x, target_y = self.target_position
                current_x, current_y = self.current_position
                
                # 计算位置误差
                x_error = target_x - current_x
                y_error = target_y - current_y
                
                # 计算目标航向
                target_heading = np.arctan2(y_error, x_error)
                
                # 计算目标速度（基于距离）
                distance = np.sqrt(x_error**2 + y_error**2)
                max_speed = self.config.get('max_speed', 1.0)
                target_speed = np.clip(distance * 0.5, 0, max_speed)
                
                # PID控制
                speed_output = self.speed_pid.update(target_speed, self.current_speed, dt)
                
                # 航向控制
                heading_error = self._normalize_angle(target_heading - self.current_heading)
                steering_output = self.heading_pid.update(0, heading_error, dt)
                
                control_output = {
                    'speed': speed_output,
                    'steering': steering_output,
                    'target_heading': target_heading,
                    'distance_to_target': distance
                }
                
            elif self.control_mode == 'trajectory':
                # 轨迹跟踪模式（更复杂的控制）
                control_output = self._trajectory_control(dt)
                
            else:
                logger.error(f"未知的控制模式: {self.control_mode}")
                control_output = {'speed': 0.0, 'steering': 0.0}
                
            # 记录性能统计
            control_time = time.time() - start_time
            self.control_times.append(control_time)
            self.control_count += 1
            
            return control_output
            
        except Exception as e:
            logger.error(f"控制计算失败: {e}")
            return {'speed': 0.0, 'steering': 0.0}
            
    def _trajectory_control(self, dt: Optional[float] = None) -> Dict[str, float]:
        """轨迹跟踪控制"""
        # 这里可以实现更复杂的轨迹跟踪算法
        # 如Pure Pursuit、Stanley控制器等
        
        # 简化版本：结合位置和航向控制
        target_x, target_y = self.target_position
        current_x, current_y = self.current_position
        
        # 位置误差
        x_error = target_x - current_x
        y_error = target_y - current_y
        distance = np.sqrt(x_error**2 + y_error**2)
        
        # 速度控制
        max_speed = self.config.get('max_speed', 1.0)
        target_speed = min(distance * 0.8, max_speed)
        speed_output = self.speed_pid.update(target_speed, self.current_speed, dt)
        
        # 航向控制
        heading_error = self._normalize_angle(self.target_heading - self.current_heading)
        steering_output = self.heading_pid.update(0, heading_error, dt)
        
        # 横向误差补偿
        lateral_error = x_error * np.sin(self.current_heading) - y_error * np.cos(self.current_heading)
        lateral_correction = np.clip(lateral_error * 0.5, -0.3, 0.3)
        steering_output += lateral_correction
        steering_output = np.clip(steering_output, -1.0, 1.0)
        
        return {
            'speed': speed_output,
            'steering': steering_output,
            'lateral_error': lateral_error,
            'heading_error': heading_error,
            'distance_to_target': distance
        }
        
    def emergency_stop(self):
        """紧急停车"""
        logger.warning("执行紧急停车")
        self.target_speed = 0.0
        self.target_steering = 0.0
        
        # 重置PID控制器
        if self.speed_pid:
            self.speed_pid.reset()
        if self.steering_pid:
            self.steering_pid.reset()
            
    def tune_pid(self, controller_name: str, kp: float = None, ki: float = None, kd: float = None):
        """调整PID参数"""
        controllers = {
            'speed': self.speed_pid,
            'steering': self.steering_pid,
            'position_x': self.position_x_pid,
            'position_y': self.position_y_pid,
            'heading': self.heading_pid
        }
        
        if controller_name not in controllers:
            logger.error(f"未知的控制器: {controller_name}")
            return False
            
        controller = controllers[controller_name]
        if controller is None:
            logger.error(f"控制器未初始化: {controller_name}")
            return False
            
        params = controller.get_params()
        
        if kp is not None:
            params.kp = kp
        if ki is not None:
            params.ki = ki
        if kd is not None:
            params.kd = kd
            
        controller.set_params(params)
        logger.info(f"已调整{controller_name}控制器参数: Kp={params.kp}, Ki={params.ki}, Kd={params.kd}")
        return True
        
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        stats = {
            'control_mode': self.control_mode,
            'control_count': self.control_count,
            'avg_control_time': np.mean(self.control_times) if self.control_times else 0,
            'max_control_time': np.max(self.control_times) if self.control_times else 0,
            'control_frequency': 1.0 / np.mean(self.control_times) if self.control_times else 0
        }
        
        # 添加各PID控制器的统计
        controllers = {
            'speed': self.speed_pid,
            'steering': self.steering_pid,
            'position_x': self.position_x_pid,
            'position_y': self.position_y_pid,
            'heading': self.heading_pid
        }
        
        for name, controller in controllers.items():
            if controller:
                controller_stats = controller.get_performance_stats()
                for key, value in controller_stats.items():
                    stats[f'{name}_{key}'] = value
                    
        return stats
        
    def get_current_targets(self) -> Dict[str, Any]:
        """获取当前目标值"""
        return {
            'target_speed': self.target_speed,
            'target_steering': self.target_steering,
            'target_position': self.target_position,
            'target_heading': self.target_heading
        }
        
    def get_current_state(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            'current_speed': self.current_speed,
            'current_steering': self.current_steering,
            'current_position': self.current_position,
            'current_heading': self.current_heading,
            'control_mode': self.control_mode
        }
        
    def is_healthy(self) -> bool:
        """检查控制器健康状态"""
        # 检查PID控制器是否正常
        controllers = [self.speed_pid, self.steering_pid, self.position_x_pid, 
                      self.position_y_pid, self.heading_pid]
        
        for controller in controllers:
            if controller is None:
                continue
                
            # 检查控制器状态
            state = controller.get_state()
            if np.isnan(state['integral']) or np.isinf(state['integral']):
                return False
                
        return True
        
    def reset(self):
        """重置控制器"""
        logger.info("重置运动控制器")
        
        # 重置目标值
        self.target_speed = 0.0
        self.target_steering = 0.0
        self.target_position = (0.0, 0.0)
        self.target_heading = 0.0
        
        # 重置PID控制器
        controllers = [self.speed_pid, self.steering_pid, self.position_x_pid,
                      self.position_y_pid, self.heading_pid]
        
        for controller in controllers:
            if controller:
                controller.reset()
                
        # 清空统计
        self.control_times.clear()
        self.control_count = 0
        
    def shutdown(self):
        """关闭运动控制器"""
        logger.info("关闭运动控制器")
        self.reset()