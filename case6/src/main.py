#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能小车主程序
基于昇腾310B平台的自主导航智能小车系统
"""

import sys
import time
import signal
import threading
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 导入各个模块
from src.utils.config_manager import get_config_manager
from src.utils.logger import get_logger_manager
from src.utils.performance_monitor import get_performance_monitor, performance_timer
from src.hardware.motor_controller import MotorController
from src.hardware.sensor_manager import SensorManager
from src.vision.camera_manager import CameraManager
from src.vision.object_detector import ObjectDetector
from src.vision.path_detector import PathDetector
from src.ai.ascend_inference import AscendInferenceEngine
from src.navigation.path_planner import PathPlanner
from src.control.pid_controller import MotionController
from src.control.trajectory_tracker import TrajectoryTracker
from src.control.obstacle_avoidance import ObstacleAvoidance

class SmartCarSystem:
    """智能小车系统主类"""
    
    def __init__(self, config_path: Optional[str] = None):
        """初始化智能小车系统"""
        # 加载配置
        self.config_manager = get_config_manager()
        if config_path:
            self.config_manager.load_config(config_path)
        self.config = self.config_manager.get_config()
        
        # 初始化日志系统
        self.logger_manager = get_logger_manager()
        self.logger_manager.setup_logging(self.config.get('logging', {}))
        
        # 初始化性能监控
        self.performance_monitor = get_performance_monitor(self.config.get('performance', {}))
        
        # 系统状态
        self.running = False
        self.emergency_stop = False
        self.current_mode = "manual"  # manual, auto, path_following
        self.system_health = {
            'hardware': False,
            'vision': False,
            'ai': False,
            'navigation': False,
            'control': False
        }
        
        # 硬件模块
        self.motor_controller = None
        self.sensor_manager = None
        
        # 视觉模块
        self.camera_manager = None
        self.object_detector = None
        self.path_detector = None
        
        # AI模块
        self.ai_engine = None
        
        # 导航模块
        self.path_planner = None
        
        # 控制模块
        self.motion_controller = None
        self.trajectory_tracker = None
        self.obstacle_avoidance = None
        
        # 线程管理
        self.threads = {}
        self.thread_stop_events = {}
        
        # 数据共享
        self.shared_data = {
            'sensor_data': {},
            'vision_data': {},
            'navigation_data': {},
            'control_data': {},
            'system_status': {}
        }
        self.data_lock = threading.Lock()
        
        logger.info("智能小车系统初始化完成")
        
    def initialize_hardware(self) -> bool:
        """初始化硬件模块"""
        try:
            with performance_timer("hardware_init"):
                logger.info("初始化硬件模块...")
                
                # 初始化电机控制器
                motor_config = self.config.get('hardware', {}).get('motor', {})
                self.motor_controller = MotorController(motor_config)
                if not self.motor_controller.initialize():
                    logger.error("电机控制器初始化失败")
                    return False
                    
                # 初始化传感器管理器
                sensor_config = self.config.get('hardware', {}).get('sensors', {})
                self.sensor_manager = SensorManager(sensor_config)
                if not self.sensor_manager.initialize():
                    logger.error("传感器管理器初始化失败")
                    return False
                    
                self.system_health['hardware'] = True
                logger.info("硬件模块初始化成功")
                return True
                
        except Exception as e:
            logger.error(f"硬件模块初始化异常: {e}")
            return False
            
    def initialize_vision(self) -> bool:
        """初始化视觉模块"""
        try:
            with performance_timer("vision_init"):
                logger.info("初始化视觉模块...")
                
                # 初始化摄像头管理器
                camera_config = self.config.get('vision', {}).get('camera', {})
                self.camera_manager = CameraManager(camera_config)
                if not self.camera_manager.initialize():
                    logger.error("摄像头管理器初始化失败")
                    return False
                    
                # 初始化目标检测器
                detector_config = self.config.get('vision', {}).get('object_detection', {})
                self.object_detector = ObjectDetector(detector_config)
                if not self.object_detector.initialize():
                    logger.error("目标检测器初始化失败")
                    return False
                    
                # 初始化路径检测器
                path_config = self.config.get('vision', {}).get('path_detection', {})
                self.path_detector = PathDetector(path_config)
                if not self.path_detector.initialize():
                    logger.error("路径检测器初始化失败")
                    return False
                    
                self.system_health['vision'] = True
                logger.info("视觉模块初始化成功")
                return True
                
        except Exception as e:
            logger.error(f"视觉模块初始化异常: {e}")
            return False
            
    def initialize_ai(self) -> bool:
        """初始化AI模块"""
        try:
            with performance_timer("ai_init"):
                logger.info("初始化AI模块...")
                
                # 初始化昇腾推理引擎
                ai_config = self.config.get('ai', {})
                self.ai_engine = AscendInferenceEngine(ai_config)
                if not self.ai_engine.initialize():
                    logger.error("AI推理引擎初始化失败")
                    return False
                    
                self.system_health['ai'] = True
                logger.info("AI模块初始化成功")
                return True
                
        except Exception as e:
            logger.error(f"AI模块初始化异常: {e}")
            return False
            
    def initialize_navigation(self) -> bool:
        """初始化导航模块"""
        try:
            with performance_timer("navigation_init"):
                logger.info("初始化导航模块...")
                
                # 初始化路径规划器
                nav_config = self.config.get('navigation', {})
                self.path_planner = PathPlanner(nav_config)
                if not self.path_planner.initialize():
                    logger.error("路径规划器初始化失败")
                    return False
                    
                self.system_health['navigation'] = True
                logger.info("导航模块初始化成功")
                return True
                
        except Exception as e:
            logger.error(f"导航模块初始化异常: {e}")
            return False
            
    def initialize_control(self) -> bool:
        """初始化控制模块"""
        try:
            with performance_timer("control_init"):
                logger.info("初始化控制模块...")
                
                # 初始化运动控制器
                control_config = self.config.get('control', {})
                self.motion_controller = MotionController(control_config)
                if not self.motion_controller.initialize():
                    logger.error("运动控制器初始化失败")
                    return False
                    
                # 初始化轨迹跟踪器
                self.trajectory_tracker = TrajectoryTracker(control_config.get('trajectory', {}))
                if not self.trajectory_tracker.initialize():
                    logger.error("轨迹跟踪器初始化失败")
                    return False
                    
                # 初始化障碍物避让
                self.obstacle_avoidance = ObstacleAvoidance(control_config.get('obstacle_avoidance', {}))
                if not self.obstacle_avoidance.initialize():
                    logger.error("障碍物避让模块初始化失败")
                    return False
                    
                self.system_health['control'] = True
                logger.info("控制模块初始化成功")
                return True
                
        except Exception as e:
            logger.error(f"控制模块初始化异常: {e}")
            return False
            
    def initialize_system(self) -> bool:
        """初始化整个系统"""
        logger.info("开始初始化智能小车系统...")
        
        # 启动性能监控
        self.performance_monitor.start_monitoring()
        
        # 按顺序初始化各个模块
        init_steps = [
            ("硬件模块", self.initialize_hardware),
            ("视觉模块", self.initialize_vision),
            ("AI模块", self.initialize_ai),
            ("导航模块", self.initialize_navigation),
            ("控制模块", self.initialize_control)
        ]
        
        for step_name, init_func in init_steps:
            logger.info(f"正在初始化{step_name}...")
            if not init_func():
                logger.error(f"{step_name}初始化失败，系统启动中止")
                return False
            logger.info(f"{step_name}初始化成功")
            
        logger.info("智能小车系统初始化完成")
        return True
        
    def start_threads(self):
        """启动各个工作线程"""
        logger.info("启动系统工作线程...")
        
        # 传感器数据采集线程
        self._start_thread("sensor_thread", self._sensor_thread)
        
        # 视觉处理线程
        self._start_thread("vision_thread", self._vision_thread)
        
        # 导航规划线程
        self._start_thread("navigation_thread", self._navigation_thread)
        
        # 控制执行线程
        self._start_thread("control_thread", self._control_thread)
        
        # 系统监控线程
        self._start_thread("monitor_thread", self._monitor_thread)
        
        logger.info("系统工作线程启动完成")
        
    def _start_thread(self, thread_name: str, target_func):
        """启动单个线程"""
        stop_event = threading.Event()
        self.thread_stop_events[thread_name] = stop_event
        
        thread = threading.Thread(
            target=target_func,
            args=(stop_event,),
            name=thread_name,
            daemon=True
        )
        self.threads[thread_name] = thread
        thread.start()
        
        logger.info(f"线程 {thread_name} 已启动")
        
    def _sensor_thread(self, stop_event: threading.Event):
        """传感器数据采集线程"""
        logger.info("传感器数据采集线程开始运行")
        
        while not stop_event.is_set() and self.running:
            try:
                with performance_timer("sensor_update"):
                    # 更新传感器数据
                    if self.sensor_manager:
                        self.sensor_manager.update_all_sensors()
                        sensor_data = self.sensor_manager.get_all_sensor_data()
                        
                        with self.data_lock:
                            self.shared_data['sensor_data'] = sensor_data
                            
                    time.sleep(0.05)  # 20Hz更新频率
                    
            except Exception as e:
                logger.error(f"传感器线程异常: {e}")
                time.sleep(0.1)
                
        logger.info("传感器数据采集线程结束")
        
    def _vision_thread(self, stop_event: threading.Event):
        """视觉处理线程"""
        logger.info("视觉处理线程开始运行")
        
        while not stop_event.is_set() and self.running:
            try:
                with performance_timer("vision_processing"):
                    # 获取图像
                    if self.camera_manager:
                        frame = self.camera_manager.get_latest_frame()
                        if frame is not None:
                            vision_data = {}
                            
                            # 目标检测
                            if self.object_detector:
                                objects = self.object_detector.detect_objects(frame)
                                vision_data['objects'] = objects
                                
                            # 路径检测
                            if self.path_detector:
                                path_info = self.path_detector.detect_path(frame)
                                vision_data['path'] = path_info
                                
                            with self.data_lock:
                                self.shared_data['vision_data'] = vision_data
                                
                    time.sleep(0.1)  # 10Hz更新频率
                    
            except Exception as e:
                logger.error(f"视觉处理线程异常: {e}")
                time.sleep(0.1)
                
        logger.info("视觉处理线程结束")
        
    def _navigation_thread(self, stop_event: threading.Event):
        """导航规划线程"""
        logger.info("导航规划线程开始运行")
        
        while not stop_event.is_set() and self.running:
            try:
                with performance_timer("navigation_planning"):
                    if self.current_mode == "auto" and self.path_planner:
                        # 获取传感器和视觉数据
                        with self.data_lock:
                            sensor_data = self.shared_data.get('sensor_data', {})
                            vision_data = self.shared_data.get('vision_data', {})
                            
                        # 更新地图和规划路径
                        if sensor_data:
                            # 这里可以根据传感器数据更新地图
                            pass
                            
                        # 规划路径（示例：简单的目标点）
                        # 实际应用中应该根据任务需求设置目标
                        
                    time.sleep(0.2)  # 5Hz更新频率
                    
            except Exception as e:
                logger.error(f"导航规划线程异常: {e}")
                time.sleep(0.1)
                
        logger.info("导航规划线程结束")
        
    def _control_thread(self, stop_event: threading.Event):
        """控制执行线程"""
        logger.info("控制执行线程开始运行")
        
        while not stop_event.is_set() and self.running:
            try:
                with performance_timer("control_execution"):
                    if self.emergency_stop:
                        # 紧急停车
                        if self.motor_controller:
                            self.motor_controller.emergency_stop()
                        continue
                        
                    # 获取各种数据
                    with self.data_lock:
                        sensor_data = self.shared_data.get('sensor_data', {})
                        vision_data = self.shared_data.get('vision_data', {})
                        nav_data = self.shared_data.get('navigation_data', {})
                        
                    if self.current_mode == "auto":
                        # 自动驾驶模式
                        self._execute_autonomous_control(sensor_data, vision_data, nav_data)
                    elif self.current_mode == "path_following":
                        # 路径跟踪模式
                        self._execute_path_following(sensor_data, vision_data)
                        
                    time.sleep(0.05)  # 20Hz控制频率
                    
            except Exception as e:
                logger.error(f"控制执行线程异常: {e}")
                time.sleep(0.1)
                
        logger.info("控制执行线程结束")
        
    def _execute_autonomous_control(self, sensor_data: Dict, vision_data: Dict, nav_data: Dict):
        """执行自主控制"""
        try:
            # 障碍物避让
            if self.obstacle_avoidance and vision_data.get('objects'):
                obstacles = vision_data['objects']
                # 更新障碍物信息
                self.obstacle_avoidance.update_obstacles(obstacles)
                
                # 计算避障速度命令
                current_velocity = sensor_data.get('velocity', {'linear': 0, 'angular': 0})
                avoidance_cmd = self.obstacle_avoidance.compute_velocity_command(
                    current_velocity, {'linear': 0.5, 'angular': 0}  # 目标速度
                )
                
                # 执行控制命令
                if self.motion_controller:
                    self.motion_controller.set_velocity_target(
                        avoidance_cmd.linear, avoidance_cmd.angular
                    )
                    control_output = self.motion_controller.compute_control()
                    
                    if self.motor_controller:
                        self.motor_controller.set_motor_speeds(
                            control_output['left_speed'],
                            control_output['right_speed']
                        )
                        
        except Exception as e:
            logger.error(f"自主控制执行异常: {e}")
            
    def _execute_path_following(self, sensor_data: Dict, vision_data: Dict):
        """执行路径跟踪"""
        try:
            # 路径跟踪控制
            if self.trajectory_tracker and vision_data.get('path'):
                path_info = vision_data['path']
                
                if path_info and path_info.is_valid:
                    # 获取当前位置（从传感器数据）
                    current_pose = sensor_data.get('pose', {'x': 0, 'y': 0, 'theta': 0})
                    
                    # 计算转向控制
                    steering_angle = self.trajectory_tracker.compute_steering_angle(
                        current_pose, path_info
                    )
                    
                    # 设置控制目标
                    if self.motion_controller:
                        target_speed = 0.3  # 固定速度
                        self.motion_controller.set_velocity_target(target_speed, steering_angle)
                        
                        control_output = self.motion_controller.compute_control()
                        
                        if self.motor_controller:
                            self.motor_controller.set_motor_speeds(
                                control_output['left_speed'],
                                control_output['right_speed']
                            )
                else:
                    # 没有检测到路径，停车
                    if self.motor_controller:
                        self.motor_controller.stop()
                        
        except Exception as e:
            logger.error(f"路径跟踪执行异常: {e}")
            
    def _monitor_thread(self, stop_event: threading.Event):
        """系统监控线程"""
        logger.info("系统监控线程开始运行")
        
        while not stop_event.is_set() and self.running:
            try:
                with performance_timer("system_monitoring"):
                    # 检查系统健康状态
                    self._check_system_health()
                    
                    # 更新系统状态
                    system_status = {
                        'mode': self.current_mode,
                        'emergency_stop': self.emergency_stop,
                        'health': self.system_health,
                        'uptime': time.time() - self.performance_monitor.stats['start_time']
                    }
                    
                    with self.data_lock:
                        self.shared_data['system_status'] = system_status
                        
                    time.sleep(1.0)  # 1Hz监控频率
                    
            except Exception as e:
                logger.error(f"系统监控线程异常: {e}")
                time.sleep(1.0)
                
        logger.info("系统监控线程结束")
        
    def _check_system_health(self):
        """检查系统健康状态"""
        try:
            # 检查硬件健康状态
            if self.motor_controller:
                self.system_health['hardware'] = self.motor_controller.is_healthy()
                
            # 检查视觉系统健康状态
            if self.camera_manager:
                self.system_health['vision'] = self.camera_manager.is_healthy()
                
            # 检查AI系统健康状态
            if self.ai_engine:
                self.system_health['ai'] = self.ai_engine.is_healthy()
                
            # 检查导航系统健康状态
            if self.path_planner:
                self.system_health['navigation'] = self.path_planner.is_healthy()
                
            # 检查控制系统健康状态
            if self.motion_controller:
                self.system_health['control'] = self.motion_controller.is_healthy()
                
        except Exception as e:
            logger.error(f"系统健康检查异常: {e}")
            
    def start(self) -> bool:
        """启动智能小车系统"""
        logger.info("启动智能小车系统...")
        
        # 初始化系统
        if not self.initialize_system():
            logger.error("系统初始化失败")
            return False
            
        # 设置运行标志
        self.running = True
        
        # 启动工作线程
        self.start_threads()
        
        logger.info("智能小车系统启动成功")
        return True
        
    def stop(self):
        """停止智能小车系统"""
        logger.info("停止智能小车系统...")
        
        # 设置停止标志
        self.running = False
        
        # 停止所有线程
        for thread_name, stop_event in self.thread_stop_events.items():
            logger.info(f"停止线程: {thread_name}")
            stop_event.set()
            
        # 等待线程结束
        for thread_name, thread in self.threads.items():
            thread.join(timeout=5.0)
            if thread.is_alive():
                logger.warning(f"线程 {thread_name} 未能正常结束")
                
        # 停止硬件
        if self.motor_controller:
            self.motor_controller.stop()
            self.motor_controller.shutdown()
            
        if self.sensor_manager:
            self.sensor_manager.shutdown()
            
        # 停止视觉系统
        if self.camera_manager:
            self.camera_manager.shutdown()
            
        # 停止AI系统
        if self.ai_engine:
            self.ai_engine.shutdown()
            
        # 停止性能监控
        self.performance_monitor.stop_monitoring()
        
        logger.info("智能小车系统已停止")
        
    def set_mode(self, mode: str) -> bool:
        """设置运行模式"""
        valid_modes = ["manual", "auto", "path_following"]
        if mode not in valid_modes:
            logger.error(f"无效的运行模式: {mode}")
            return False
            
        self.current_mode = mode
        logger.info(f"运行模式已切换为: {mode}")
        return True
        
    def emergency_stop_system(self):
        """紧急停车"""
        logger.warning("执行紧急停车")
        self.emergency_stop = True
        
        if self.motor_controller:
            self.motor_controller.emergency_stop()
            
    def resume_system(self):
        """恢复系统运行"""
        logger.info("恢复系统运行")
        self.emergency_stop = False
        
    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        with self.data_lock:
            return {
                'running': self.running,
                'mode': self.current_mode,
                'emergency_stop': self.emergency_stop,
                'health': self.system_health.copy(),
                'shared_data': self.shared_data.copy(),
                'performance': self.performance_monitor.get_system_summary()
            }
            
    def get_sensor_data(self) -> Dict[str, Any]:
        """获取传感器数据"""
        with self.data_lock:
            return self.shared_data.get('sensor_data', {})
            
    def get_vision_data(self) -> Dict[str, Any]:
        """获取视觉数据"""
        with self.data_lock:
            return self.shared_data.get('vision_data', {})

def signal_handler(signum, frame):
    """信号处理函数"""
    logger.info(f"接收到信号 {signum}，准备退出...")
    global smart_car
    if smart_car:
        smart_car.stop()
    sys.exit(0)

def main():
    """主函数"""
    global smart_car
    
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # 创建智能小车系统
        config_path = None
        if len(sys.argv) > 1:
            config_path = sys.argv[1]
            
        smart_car = SmartCarSystem(config_path)
        
        # 启动系统
        if not smart_car.start():
            logger.error("智能小车系统启动失败")
            return 1
            
        # 设置默认模式
        smart_car.set_mode("path_following")
        
        logger.info("智能小车系统运行中，按 Ctrl+C 退出")
        
        # 主循环
        try:
            while smart_car.running:
                time.sleep(1.0)
                
                # 定期输出系统状态
                status = smart_car.get_system_status()
                logger.info(f"系统状态: 模式={status['mode']}, 健康状态={status['health']}")
                
        except KeyboardInterrupt:
            logger.info("接收到键盘中断信号")
            
    except Exception as e:
        logger.error(f"主程序异常: {e}")
        return 1
        
    finally:
        if smart_car:
            smart_car.stop()
            
    logger.info("智能小车系统已退出")
    return 0

if __name__ == "__main__":
    smart_car = None
    exit_code = main()
    sys.exit(exit_code)