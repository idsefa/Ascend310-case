#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能小车核心控制类
集成导航、避障、循迹等功能的主控制器
"""

import time
import threading
from enum import Enum
from loguru import logger

from ..hardware.motor_controller import MotorController
from ..hardware.sensor_manager import SensorManager
from ..vision.camera_manager import CameraManager
from ..vision.object_detector import ObjectDetector
from ..vision.path_detector import PathDetector
from ..navigation.path_planner import PathPlanner
from ..navigation.motion_controller import MotionController
from ..navigation.obstacle_avoider import ObstacleAvoider
from ..ai.ascend_inference import AscendInference
from ..utils.state_machine import StateMachine

class CarMode(Enum):
    """小车运行模式"""
    IDLE = "idle"
    NAVIGATION = "navigation"
    LINE_FOLLOWING = "line_following"
    OBSTACLE_AVOIDANCE = "obstacle_avoidance"
    MANUAL = "manual"
    EMERGENCY = "emergency"

class SmartCar:
    """智能小车主控制类"""
    
    def __init__(self, config):
        self.config = config
        self.current_mode = CarMode.IDLE
        self.running = False
        self.emergency_stop = False
        
        # 硬件模块
        self.motor_controller = None
        self.sensor_manager = None
        self.camera_manager = None
        
        # AI模块
        self.object_detector = None
        self.path_detector = None
        self.ascend_inference = None
        
        # 导航模块
        self.path_planner = None
        self.motion_controller = None
        self.obstacle_avoider = None
        
        # 状态机
        self.state_machine = None
        
        # 线程锁
        self.lock = threading.Lock()
        
        # 性能监控
        self.last_update_time = time.time()
        self.update_frequency = 0.0
        
    def initialize(self):
        """初始化所有模块"""
        try:
            logger.info("初始化智能小车模块...")
            
            # 初始化硬件模块
            self.motor_controller = MotorController(self.config.hardware.motors)
            self.sensor_manager = SensorManager(self.config.hardware.sensors)
            self.camera_manager = CameraManager(self.config.hardware.sensors.camera)
            
            # 初始化AI模块
            self.ascend_inference = AscendInference(self.config.ai.ascend)
            self.object_detector = ObjectDetector(self.config.ai.object_detection, self.ascend_inference)
            self.path_detector = PathDetector(self.config.ai.path_detection, self.ascend_inference)
            
            # 初始化导航模块
            self.path_planner = PathPlanner(self.config.navigation.path_planning)
            self.motion_controller = MotionController(self.config.navigation.motion_control)
            self.obstacle_avoider = ObstacleAvoider(self.config.navigation.obstacle_avoidance)
            
            # 初始化状态机
            self.state_machine = StateMachine()
            self._setup_state_machine()
            
            # 初始化各模块
            if not self._initialize_modules():
                return False
                
            logger.info("智能小车模块初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"智能小车初始化失败: {e}")
            return False
            
    def _initialize_modules(self):
        """初始化各个模块"""
        modules = [
            ("电机控制器", self.motor_controller),
            ("传感器管理器", self.sensor_manager),
            ("摄像头管理器", self.camera_manager),
            ("昇腾推理引擎", self.ascend_inference),
            ("目标检测器", self.object_detector),
            ("路径检测器", self.path_detector),
            ("路径规划器", self.path_planner),
            ("运动控制器", self.motion_controller),
            ("障碍物避让器", self.obstacle_avoider)
        ]
        
        for name, module in modules:
            try:
                if hasattr(module, 'initialize') and not module.initialize():
                    logger.error(f"{name}初始化失败")
                    return False
                logger.debug(f"{name}初始化成功")
            except Exception as e:
                logger.error(f"{name}初始化异常: {e}")
                return False
                
        return True
        
    def _setup_state_machine(self):
        """设置状态机"""
        # 添加状态
        for mode in CarMode:
            self.state_machine.add_state(mode.value)
            
        # 设置状态转换
        self.state_machine.add_transition("idle", "navigation", self._enter_navigation)
        self.state_machine.add_transition("idle", "line_following", self._enter_line_following)
        self.state_machine.add_transition("idle", "obstacle_avoidance", self._enter_obstacle_avoidance)
        self.state_machine.add_transition("idle", "manual", self._enter_manual)
        
        # 紧急停止转换
        for mode in CarMode:
            if mode != CarMode.EMERGENCY:
                self.state_machine.add_transition(mode.value, "emergency", self._enter_emergency)
                
        # 设置初始状态
        self.state_machine.set_state("idle")
        
    def update(self):
        """主更新循环"""
        with self.lock:
            try:
                # 更新传感器数据
                self.sensor_manager.update()
                
                # 检查紧急停止条件
                if self._check_emergency_conditions():
                    self.emergency_stop_now()
                    return
                    
                # 根据当前模式执行相应逻辑
                if self.current_mode == CarMode.NAVIGATION:
                    self._update_navigation()
                elif self.current_mode == CarMode.LINE_FOLLOWING:
                    self._update_line_following()
                elif self.current_mode == CarMode.OBSTACLE_AVOIDANCE:
                    self._update_obstacle_avoidance()
                elif self.current_mode == CarMode.MANUAL:
                    self._update_manual()
                elif self.current_mode == CarMode.EMERGENCY:
                    self._update_emergency()
                    
                # 更新性能统计
                self._update_performance_stats()
                
            except Exception as e:
                logger.error(f"更新循环异常: {e}")
                self.emergency_stop_now()
                
    def _check_emergency_conditions(self):
        """检查紧急停止条件"""
        # 检查前方障碍物距离
        distance = self.sensor_manager.get_ultrasonic_distance()
        if distance < self.config.system.safety.emergency_stop_distance:
            logger.warning(f"前方障碍物过近: {distance}m")
            return True
            
        # 检查系统温度
        temperature = self.sensor_manager.get_temperature()
        if temperature > self.config.system.safety.temperature_threshold:
            logger.warning(f"系统温度过高: {temperature}°C")
            return True
            
        return False
        
    def _update_navigation(self):
        """更新导航模式"""
        # 获取摄像头图像
        frame = self.camera_manager.get_frame()
        if frame is None:
            return
            
        # 目标检测
        objects = self.object_detector.detect(frame)
        
        # 路径检测
        path_info = self.path_detector.detect(frame)
        
        # 路径规划
        target_path = self.path_planner.plan(objects, path_info)
        
        # 运动控制
        control_cmd = self.motion_controller.compute_control(target_path)
        
        # 执行控制命令
        self.motor_controller.execute_command(control_cmd)
        
    def _update_line_following(self):
        """更新循迹模式"""
        # 读取红外传感器
        ir_values = self.sensor_manager.get_ir_sensors()
        
        # 计算线位置
        line_position = self._calculate_line_position(ir_values)
        
        # PID控制
        control_output = self._line_following_pid(line_position)
        
        # 执行控制
        self.motor_controller.set_differential_speed(control_output)
        
    def _update_obstacle_avoidance(self):
        """更新避障模式"""
        # 获取传感器数据
        distance = self.sensor_manager.get_ultrasonic_distance()
        
        # 避障决策
        avoidance_cmd = self.obstacle_avoider.compute_avoidance(distance)
        
        # 执行避障
        self.motor_controller.execute_command(avoidance_cmd)
        
    def _update_manual(self):
        """更新手动模式"""
        # 手动模式下等待外部控制命令
        pass
        
    def _update_emergency(self):
        """更新紧急模式"""
        # 紧急模式下停止所有运动
        self.motor_controller.stop()
        
    def start_navigation_mode(self):
        """启动导航模式"""
        self.state_machine.trigger("navigation")
        
    def start_line_following_mode(self):
        """启动循迹模式"""
        self.state_machine.trigger("line_following")
        
    def start_obstacle_avoidance_mode(self):
        """启动避障模式"""
        self.state_machine.trigger("obstacle_avoidance")
        
    def start_manual_mode(self):
        """启动手动模式"""
        self.state_machine.trigger("manual")
        
    def emergency_stop_now(self):
        """立即紧急停止"""
        self.emergency_stop = True
        self.motor_controller.emergency_stop()
        self.state_machine.trigger("emergency")
        logger.warning("执行紧急停止")
        
    def is_healthy(self):
        """检查系统健康状态"""
        if self.emergency_stop:
            return False
            
        # 检查各模块状态
        modules = [self.motor_controller, self.sensor_manager, self.camera_manager]
        for module in modules:
            if hasattr(module, 'is_healthy') and not module.is_healthy():
                return False
                
        return True
        
    def enter_safe_mode(self):
        """进入安全模式"""
        logger.info("进入安全模式")
        self.motor_controller.set_safe_mode(True)
        
    def shutdown(self):
        """关闭系统"""
        logger.info("关闭智能小车系统")
        self.running = False
        
        # 停止电机
        if self.motor_controller:
            self.motor_controller.stop()
            
        # 关闭各模块
        modules = [self.motor_controller, self.sensor_manager, self.camera_manager,
                  self.ascend_inference]
        for module in modules:
            if hasattr(module, 'shutdown'):
                try:
                    module.shutdown()
                except Exception as e:
                    logger.error(f"模块关闭异常: {e}")
                    
    def _calculate_line_position(self, ir_values):
        """计算线位置"""
        weights = self.config.line_following.sensor_weights
        weighted_sum = sum(val * weight for val, weight in zip(ir_values, weights))
        total_weight = sum(weights)
        return weighted_sum / total_weight if total_weight > 0 else 0
        
    def _line_following_pid(self, line_position):
        """循迹PID控制"""
        # 简化的PID实现
        error = line_position - 2  # 中心位置
        pid_config = self.config.line_following.pid
        
        # 这里应该实现完整的PID控制
        # 暂时使用简化版本
        control_output = error * pid_config.kp
        
        return control_output
        
    def _update_performance_stats(self):
        """更新性能统计"""
        current_time = time.time()
        dt = current_time - self.last_update_time
        if dt > 0:
            self.update_frequency = 1.0 / dt
        self.last_update_time = current_time
        
    # 状态机回调函数
    def _enter_navigation(self):
        self.current_mode = CarMode.NAVIGATION
        logger.info("进入导航模式")
        
    def _enter_line_following(self):
        self.current_mode = CarMode.LINE_FOLLOWING
        logger.info("进入循迹模式")
        
    def _enter_obstacle_avoidance(self):
        self.current_mode = CarMode.OBSTACLE_AVOIDANCE
        logger.info("进入避障模式")
        
    def _enter_manual(self):
        self.current_mode = CarMode.MANUAL
        logger.info("进入手动模式")
        
    def _enter_emergency(self):
        self.current_mode = CarMode.EMERGENCY
        logger.warning("进入紧急模式")
        
    def get_status(self):
        """获取系统状态"""
        return {
            "mode": self.current_mode.value,
            "emergency_stop": self.emergency_stop,
            "update_frequency": self.update_frequency,
            "healthy": self.is_healthy()
        }