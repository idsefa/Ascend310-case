#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
系统集成测试
测试各模块之间的协同工作和整体系统功能
"""

import pytest
import numpy as np
import time
import threading
import tempfile
import os
import json
import asyncio
from unittest.mock import Mock, patch, MagicMock, AsyncMock
import sys
from pathlib import Path
import cv2

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 导入所有模块
from src.utils.config_manager import ConfigManager
from src.utils.logger import LogManager
from src.utils.performance_monitor import PerformanceMonitor
from src.utils.math_utils import Point2D, Pose2D, AngleUtils
from src.hardware.motor_controller import MotorController
from src.hardware.sensors import SensorManager
from src.vision.camera_manager import CameraManager
from src.vision.object_detector import ObjectDetector
from src.vision.path_detector import PathDetector
from src.ai.model_manager import ModelManager
from src.ai.inference_engine import InferenceEngine
from src.ai.ai_service import AIService
from src.navigation.path_planner import PathPlanner
from src.navigation.map_manager import MapManager
from src.navigation.navigation_service import NavigationService
from src.control.motion_controller import MotionController
from src.control.obstacle_avoidance import ObstacleAvoidance
from src.control.control_service import ControlService

class TestHardwareVisionIntegration:
    """硬件与视觉模块集成测试"""
    
    def setup_method(self):
        """测试前的设置"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'config.json')
        
        # 创建配置管理器
        self.config_manager = ConfigManager(self.config_file)
        
        # 创建日志管理器
        self.log_manager = LogManager()
        
    def teardown_method(self):
        """测试后的清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    @patch('cv2.VideoCapture')
    def test_camera_sensor_integration(self, mock_video_capture):
        """测试摄像头与传感器集成"""
        # 模拟摄像头
        mock_cap = Mock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        mock_cap.get.return_value = 30.0  # FPS
        mock_video_capture.return_value = mock_cap
        
        # 创建摄像头管理器
        camera_manager = CameraManager()
        
        # 创建传感器管理器
        sensor_manager = SensorManager()
        
        # 初始化
        camera_manager.initialize()
        sensor_manager.initialize()
        
        # 测试数据获取
        frame = camera_manager.get_frame()
        sensor_data = sensor_manager.get_all_sensor_data()
        
        assert frame is not None
        assert 'ultrasonic' in sensor_data
        assert 'imu' in sensor_data
        assert 'infrared' in sensor_data
        
        # 清理
        camera_manager.cleanup()
        sensor_manager.cleanup()
        
    @patch('cv2.VideoCapture')
    def test_vision_motor_coordination(self, mock_video_capture):
        """测试视觉与电机协调"""
        # 模拟摄像头
        mock_cap = Mock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        mock_video_capture.return_value = mock_cap
        
        # 创建组件
        camera_manager = CameraManager()
        motor_controller = MotorController()
        path_detector = PathDetector()
        
        # 初始化
        camera_manager.initialize()
        motor_controller.initialize()
        
        # 模拟路径检测
        frame = camera_manager.get_frame()
        path_info = path_detector.detect_path(frame)
        
        # 根据路径信息控制电机
        if path_info and 'center_offset' in path_info:
            offset = path_info['center_offset']
            
            # 简单的转向控制
            if abs(offset) > 10:  # 偏移阈值
                turn_speed = min(abs(offset) * 0.1, 50)  # 转向速度
                if offset > 0:  # 向右偏移，左转
                    motor_controller.set_motor_speeds(-turn_speed, turn_speed)
                else:  # 向左偏移，右转
                    motor_controller.set_motor_speeds(turn_speed, -turn_speed)
            else:
                # 直行
                motor_controller.set_motor_speeds(30, 30)
                
        # 验证电机状态
        motor_status = motor_controller.get_status()
        assert motor_status['left_motor']['is_running'] or motor_status['right_motor']['is_running']
        
        # 清理
        motor_controller.stop_all_motors()
        camera_manager.cleanup()
        motor_controller.cleanup()

class TestAINavigationIntegration:
    """AI与导航模块集成测试"""
    
    def setup_method(self):
        """测试前的设置"""
        self.temp_dir = tempfile.mkdtemp()
        
    def teardown_method(self):
        """测试后的清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    @patch('src.ai.inference_engine.InferenceEngine.load_model')
    def test_ai_path_planning_integration(self, mock_load_model):
        """测试AI与路径规划集成"""
        # 模拟AI推理
        mock_load_model.return_value = True
        
        # 创建组件
        ai_service = AIService()
        path_planner = PathPlanner()
        map_manager = MapManager()
        
        # 初始化
        ai_service.initialize()
        map_manager.initialize()
        
        # 创建测试地图
        test_map = np.zeros((100, 100), dtype=np.uint8)
        # 添加一些障碍物
        test_map[30:40, 30:40] = 255
        test_map[60:70, 60:70] = 255
        
        map_manager.update_map(test_map)
        
        # 模拟AI检测到的障碍物
        mock_detections = [
            {'class': 'obstacle', 'bbox': [25, 25, 35, 35], 'confidence': 0.9},
            {'class': 'obstacle', 'bbox': [55, 55, 65, 65], 'confidence': 0.8}
        ]
        
        # 更新地图中的AI检测结果
        for detection in mock_detections:
            bbox = detection['bbox']
            x1, y1, x2, y2 = bbox
            map_manager.add_obstacle(x1, y1, x2-x1, y2-y1)
            
        # 规划路径
        start = Point2D(x=10, y=10)
        goal = Point2D(x=90, y=90)
        
        path = path_planner.plan_path(start, goal, map_manager.get_map())
        
        # 验证路径
        assert path is not None
        assert len(path.points) > 0
        assert path.points[0].x == start.x
        assert path.points[0].y == start.y
        
        # 验证路径避开障碍物
        for point in path.points:
            map_value = test_map[int(point.y), int(point.x)]
            assert map_value == 0  # 路径点应该在自由空间
            
    @patch('src.ai.inference_engine.InferenceEngine.infer')
    def test_ai_navigation_feedback_loop(self, mock_infer):
        """测试AI导航反馈循环"""
        # 模拟AI推理结果
        mock_infer.return_value = {
            'objects': [
                {'class': 'person', 'bbox': [100, 100, 150, 200], 'confidence': 0.95}
            ],
            'path': {
                'center_line': [(320, 400), (320, 350), (320, 300)],
                'confidence': 0.8
            }
        }
        
        # 创建组件
        ai_service = AIService()
        navigation_service = NavigationService()
        
        # 初始化
        ai_service.initialize()
        navigation_service.initialize()
        
        # 模拟导航循环
        current_pose = Pose2D(x=0, y=0, theta=0)
        target_pose = Pose2D(x=10, y=10, theta=0)
        
        # 设置目标
        navigation_service.set_target(target_pose)
        
        # 模拟几个导航步骤
        for step in range(5):
            # AI感知
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            ai_result = ai_service.process_frame(frame)
            
            # 更新导航状态
            navigation_service.update_current_pose(current_pose)
            
            # 获取导航命令
            nav_command = navigation_service.get_navigation_command()
            
            # 验证导航命令
            assert nav_command is not None
            assert 'linear_velocity' in nav_command
            assert 'angular_velocity' in nav_command
            
            # 模拟移动
            current_pose.x += nav_command['linear_velocity'] * 0.1
            current_pose.y += nav_command['linear_velocity'] * 0.1 * np.sin(nav_command['angular_velocity'])
            current_pose.theta += nav_command['angular_velocity'] * 0.1
            
        # 验证导航进度
        distance_to_target = np.sqrt(
            (current_pose.x - target_pose.x)**2 + 
            (current_pose.y - target_pose.y)**2
        )
        
        # 应该朝目标移动
        initial_distance = np.sqrt(target_pose.x**2 + target_pose.y**2)
        assert distance_to_target < initial_distance

class TestControlSystemIntegration:
    """控制系统集成测试"""
    
    def setup_method(self):
        """测试前的设置"""
        self.temp_dir = tempfile.mkdtemp()
        
    def teardown_method(self):
        """测试后的清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_motion_control_integration(self):
        """测试运动控制集成"""
        # 创建组件
        motion_controller = MotionController()
        motor_controller = MotorController()
        sensor_manager = SensorManager()
        
        # 初始化
        motion_controller.initialize()
        motor_controller.initialize()
        sensor_manager.initialize()
        
        # 设置目标速度
        target_linear = 0.5  # m/s
        target_angular = 0.1  # rad/s
        
        motion_controller.set_velocity(target_linear, target_angular)
        
        # 模拟控制循环
        for step in range(10):
            # 获取传感器数据
            sensor_data = sensor_manager.get_all_sensor_data()
            
            # 更新运动控制器
            motion_controller.update(sensor_data)
            
            # 获取电机命令
            motor_commands = motion_controller.get_motor_commands()
            
            # 应用到电机
            if motor_commands:
                motor_controller.set_motor_speeds(
                    motor_commands['left_speed'],
                    motor_commands['right_speed']
                )
                
            time.sleep(0.01)  # 10ms控制周期
            
        # 验证电机状态
        motor_status = motor_controller.get_status()
        assert motor_status['left_motor']['is_running']
        assert motor_status['right_motor']['is_running']
        
        # 清理
        motion_controller.stop()
        motor_controller.stop_all_motors()
        
    def test_obstacle_avoidance_integration(self):
        """测试障碍物避让集成"""
        # 创建组件
        obstacle_avoidance = ObstacleAvoidance()
        sensor_manager = SensorManager()
        motion_controller = MotionController()
        
        # 初始化
        obstacle_avoidance.initialize()
        sensor_manager.initialize()
        motion_controller.initialize()
        
        # 模拟障碍物检测
        mock_sensor_data = {
            'ultrasonic': {
                'front': 0.3,  # 30cm - 接近障碍物
                'left': 1.0,
                'right': 1.0,
                'back': 1.0
            },
            'infrared': {
                'sensors': [0.2, 0.8, 0.8, 0.8, 0.8]  # 前方检测到障碍物
            }
        }
        
        # 设置原始运动命令
        original_command = {
            'linear_velocity': 0.5,
            'angular_velocity': 0.0
        }
        
        # 应用障碍物避让
        modified_command = obstacle_avoidance.avoid_obstacles(
            original_command, mock_sensor_data
        )
        
        # 验证避让行为
        assert modified_command is not None
        
        # 应该减速或停止
        assert modified_command['linear_velocity'] < original_command['linear_velocity']
        
        # 可能有转向动作
        assert 'angular_velocity' in modified_command
        
        # 应用修改后的命令
        motion_controller.set_velocity(
            modified_command['linear_velocity'],
            modified_command['angular_velocity']
        )
        
        # 验证安全性
        safety_status = obstacle_avoidance.get_safety_status()
        assert 'obstacle_detected' in safety_status
        assert 'safe_to_move' in safety_status
        
    def test_control_service_integration(self):
        """测试控制服务集成"""
        # 创建控制服务
        control_service = ControlService()
        
        # 初始化
        control_service.initialize()
        
        # 设置控制模式
        control_service.set_control_mode('autonomous')
        
        # 设置目标
        target_pose = Pose2D(x=5.0, y=5.0, theta=0.0)
        control_service.set_target_pose(target_pose)
        
        # 模拟控制循环
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        
        for step in range(20):
            # 更新当前位置
            control_service.update_current_pose(current_pose)
            
            # 模拟传感器数据
            sensor_data = {
                'ultrasonic': {'front': 2.0, 'left': 2.0, 'right': 2.0, 'back': 2.0},
                'imu': {'angular_velocity': 0.0, 'linear_acceleration': [0.0, 0.0, 0.0]},
                'infrared': {'sensors': [1.0, 1.0, 1.0, 1.0, 1.0]}
            }
            
            # 更新传感器数据
            control_service.update_sensor_data(sensor_data)
            
            # 执行控制步骤
            control_service.control_step()
            
            # 获取控制状态
            status = control_service.get_status()
            
            # 验证状态
            assert 'current_pose' in status
            assert 'target_pose' in status
            assert 'control_mode' in status
            
            # 模拟移动（简化）
            if 'motor_commands' in status:
                commands = status['motor_commands']
                # 简单的运动学模型
                dt = 0.1
                v = (commands.get('left_speed', 0) + commands.get('right_speed', 0)) / 2 * 0.01
                w = (commands.get('right_speed', 0) - commands.get('left_speed', 0)) / 0.2 * 0.01
                
                current_pose.x += v * np.cos(current_pose.theta) * dt
                current_pose.y += v * np.sin(current_pose.theta) * dt
                current_pose.theta += w * dt
                
        # 验证是否朝目标移动
        final_distance = np.sqrt(
            (current_pose.x - target_pose.x)**2 + 
            (current_pose.y - target_pose.y)**2
        )
        initial_distance = np.sqrt(target_pose.x**2 + target_pose.y**2)
        
        assert final_distance < initial_distance
        
        # 清理
        control_service.cleanup()

class TestFullSystemIntegration:
    """完整系统集成测试"""
    
    def setup_method(self):
        """测试前的设置"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'config.json')
        
    def teardown_method(self):
        """测试后的清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    @patch('cv2.VideoCapture')
    @patch('src.ai.inference_engine.InferenceEngine.load_model')
    @patch('src.ai.inference_engine.InferenceEngine.infer')
    def test_autonomous_navigation_scenario(self, mock_infer, mock_load_model, mock_video_capture):
        """测试自主导航场景"""
        # 模拟设置
        mock_load_model.return_value = True
        mock_infer.return_value = {
            'objects': [],
            'path': {'center_line': [(320, 400), (320, 350)], 'confidence': 0.9}
        }
        
        mock_cap = Mock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        mock_video_capture.return_value = mock_cap
        
        # 创建系统组件
        config_manager = ConfigManager(self.config_file)
        log_manager = LogManager()
        perf_monitor = PerformanceMonitor()
        
        # 硬件组件
        motor_controller = MotorController()
        sensor_manager = SensorManager()
        camera_manager = CameraManager()
        
        # AI组件
        ai_service = AIService()
        
        # 导航组件
        navigation_service = NavigationService()
        map_manager = MapManager()
        
        # 控制组件
        control_service = ControlService()
        
        try:
            # 系统初始化
            log_manager.info('Initializing autonomous navigation system')
            
            # 初始化所有组件
            motor_controller.initialize()
            sensor_manager.initialize()
            camera_manager.initialize()
            ai_service.initialize()
            navigation_service.initialize()
            map_manager.initialize()
            control_service.initialize()
            
            # 设置导航目标
            target = Pose2D(x=10.0, y=10.0, theta=0.0)
            navigation_service.set_target(target)
            control_service.set_target_pose(target)
            
            # 启动性能监控
            perf_monitor.start(interval=1.0)
            
            # 主控制循环
            current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
            
            for step in range(10):  # 模拟10个控制周期
                log_manager.debug(f'Control step {step}')
                
                # 1. 获取传感器数据
                sensor_data = sensor_manager.get_all_sensor_data()
                
                # 2. 获取摄像头图像
                frame = camera_manager.get_frame()
                
                # 3. AI处理
                ai_result = ai_service.process_frame(frame)
                
                # 4. 更新地图
                if ai_result and 'objects' in ai_result:
                    for obj in ai_result['objects']:
                        if obj['class'] == 'obstacle':
                            # 将检测到的障碍物添加到地图
                            bbox = obj['bbox']
                            map_manager.add_obstacle(
                                bbox[0], bbox[1], 
                                bbox[2] - bbox[0], bbox[3] - bbox[1]
                            )
                            
                # 5. 路径规划
                navigation_service.update_current_pose(current_pose)
                nav_command = navigation_service.get_navigation_command()
                
                # 6. 控制执行
                control_service.update_current_pose(current_pose)
                control_service.update_sensor_data(sensor_data)
                
                if nav_command:
                    control_service.execute_navigation_command(nav_command)
                    
                control_service.control_step()
                
                # 7. 获取电机命令
                status = control_service.get_status()
                if 'motor_commands' in status:
                    commands = status['motor_commands']
                    motor_controller.set_motor_speeds(
                        commands.get('left_speed', 0),
                        commands.get('right_speed', 0)
                    )
                    
                # 8. 更新位置（简化运动学）
                motor_status = motor_controller.get_status()
                left_speed = motor_status['left_motor']['current_speed']
                right_speed = motor_status['right_motor']['current_speed']
                
                # 差速驱动运动学
                dt = 0.1
                wheel_base = 0.2
                v = (left_speed + right_speed) / 2 * 0.01  # 转换为m/s
                w = (right_speed - left_speed) / wheel_base * 0.01  # 转换为rad/s
                
                current_pose.x += v * np.cos(current_pose.theta) * dt
                current_pose.y += v * np.sin(current_pose.theta) * dt
                current_pose.theta += w * dt
                current_pose.theta = AngleUtils.normalize_angle(current_pose.theta)
                
                # 9. 记录性能数据
                log_manager.debug(f'Current pose: ({current_pose.x:.2f}, {current_pose.y:.2f}, {current_pose.theta:.2f})')
                
                time.sleep(0.1)  # 控制周期
                
            # 验证系统运行
            final_distance = np.sqrt(
                (current_pose.x - target.x)**2 + 
                (current_pose.y - target.y)**2
            )
            initial_distance = np.sqrt(target.x**2 + target.y**2)
            
            # 应该朝目标移动
            assert final_distance < initial_distance
            
            # 验证各组件状态
            assert motor_controller.get_status()['system_status'] == 'running'
            assert sensor_manager.get_status()['system_status'] == 'running'
            assert camera_manager.get_status()['is_initialized'] == True
            
            log_manager.info('Autonomous navigation test completed successfully')
            
        finally:
            # 系统清理
            perf_monitor.stop()
            control_service.cleanup()
            navigation_service.cleanup()
            ai_service.cleanup()
            camera_manager.cleanup()
            sensor_manager.cleanup()
            motor_controller.cleanup()
            
    def test_emergency_stop_scenario(self):
        """测试紧急停止场景"""
        # 创建控制服务
        control_service = ControlService()
        motor_controller = MotorController()
        sensor_manager = SensorManager()
        
        # 初始化
        control_service.initialize()
        motor_controller.initialize()
        sensor_manager.initialize()
        
        # 设置正常运行状态
        control_service.set_control_mode('autonomous')
        motor_controller.set_motor_speeds(50, 50)  # 正常行驶
        
        # 验证正常运行
        status = motor_controller.get_status()
        assert status['left_motor']['is_running']
        assert status['right_motor']['is_running']
        
        # 模拟紧急情况（检测到近距离障碍物）
        emergency_sensor_data = {
            'ultrasonic': {
                'front': 0.05,  # 5cm - 非常接近
                'left': 0.1,
                'right': 0.1,
                'back': 1.0
            },
            'infrared': {
                'sensors': [0.05, 0.05, 0.8, 0.8, 0.8]  # 前方多个传感器检测到障碍物
            }
        }
        
        # 触发紧急停止
        control_service.update_sensor_data(emergency_sensor_data)
        control_service.emergency_stop()
        
        # 验证紧急停止
        time.sleep(0.1)  # 等待停止命令执行
        
        status = motor_controller.get_status()
        assert not status['left_motor']['is_running']
        assert not status['right_motor']['is_running']
        
        # 验证系统状态
        control_status = control_service.get_status()
        assert control_status['control_mode'] == 'emergency_stop'
        
        # 清理
        control_service.cleanup()
        motor_controller.cleanup()
        sensor_manager.cleanup()
        
    def test_system_recovery_scenario(self):
        """测试系统恢复场景"""
        # 创建系统组件
        config_manager = ConfigManager(self.config_file)
        log_manager = LogManager()
        motor_controller = MotorController()
        sensor_manager = SensorManager()
        
        # 初始化
        motor_controller.initialize()
        sensor_manager.initialize()
        
        # 模拟系统故障
        log_manager.error('Simulating system fault')
        
        # 模拟电机故障
        motor_controller.left_motor.fault = True
        
        # 尝试运行
        motor_controller.set_motor_speeds(50, 50)
        
        # 检查故障状态
        status = motor_controller.get_status()
        assert status['left_motor']['has_fault']
        
        # 执行故障恢复
        log_manager.info('Attempting system recovery')
        
        # 重置故障
        motor_controller.reset_faults()
        
        # 重新初始化
        motor_controller.cleanup()
        motor_controller.initialize()
        
        # 验证恢复
        status = motor_controller.get_status()
        assert not status['left_motor']['has_fault']
        assert status['system_status'] == 'running'
        
        log_manager.info('System recovery completed')
        
        # 清理
        motor_controller.cleanup()
        sensor_manager.cleanup()

class TestPerformanceIntegration:
    """性能集成测试"""
    
    def test_system_performance_under_load(self):
        """测试系统负载下的性能"""
        # 创建性能监控
        perf_monitor = PerformanceMonitor()
        
        # 创建系统组件
        motor_controller = MotorController()
        sensor_manager = SensorManager()
        
        # 初始化
        motor_controller.initialize()
        sensor_manager.initialize()
        perf_monitor.start(interval=0.1)
        
        try:
            # 高频率控制循环
            start_time = time.time()
            iterations = 100
            
            for i in range(iterations):
                # 传感器读取
                sensor_data = sensor_manager.get_all_sensor_data()
                
                # 电机控制
                speed = 30 + 20 * np.sin(i * 0.1)  # 变化的速度
                motor_controller.set_motor_speeds(speed, speed)
                
                # 状态查询
                motor_status = motor_controller.get_status()
                sensor_status = sensor_manager.get_status()
                
                time.sleep(0.01)  # 10ms周期
                
            end_time = time.time()
            total_time = end_time - start_time
            
            # 性能分析
            avg_cycle_time = total_time / iterations
            frequency = 1.0 / avg_cycle_time
            
            # 验证性能要求
            assert avg_cycle_time < 0.02  # 平均周期时间应小于20ms
            assert frequency > 50  # 频率应大于50Hz
            
            # 获取性能统计
            perf_stats = perf_monitor.get_statistics()
            
            # 验证系统资源使用
            if 'cpu_usage' in perf_stats:
                assert perf_stats['cpu_usage']['max'] < 90  # CPU使用率不应超过90%
                
            if 'memory_usage' in perf_stats:
                assert perf_stats['memory_usage']['avg'] > 0  # 内存使用应大于0
                
        finally:
            perf_monitor.stop()
            motor_controller.cleanup()
            sensor_manager.cleanup()
            
    def test_concurrent_operations(self):
        """测试并发操作"""
        # 创建组件
        motor_controller = MotorController()
        sensor_manager = SensorManager()
        
        # 初始化
        motor_controller.initialize()
        sensor_manager.initialize()
        
        # 并发任务结果
        results = {'motor_errors': 0, 'sensor_errors': 0}
        
        def motor_task():
            """电机控制任务"""
            try:
                for i in range(50):
                    speed = 20 + 10 * np.sin(i * 0.2)
                    motor_controller.set_motor_speeds(speed, speed)
                    time.sleep(0.02)
            except Exception as e:
                results['motor_errors'] += 1
                
        def sensor_task():
            """传感器读取任务"""
            try:
                for i in range(100):
                    sensor_data = sensor_manager.get_all_sensor_data()
                    assert sensor_data is not None
                    time.sleep(0.01)
            except Exception as e:
                results['sensor_errors'] += 1
                
        # 启动并发任务
        motor_thread = threading.Thread(target=motor_task)
        sensor_thread = threading.Thread(target=sensor_task)
        
        motor_thread.start()
        sensor_thread.start()
        
        # 等待任务完成
        motor_thread.join(timeout=5.0)
        sensor_thread.join(timeout=5.0)
        
        # 验证并发安全性
        assert results['motor_errors'] == 0
        assert results['sensor_errors'] == 0
        
        # 验证系统状态
        motor_status = motor_controller.get_status()
        sensor_status = sensor_manager.get_status()
        
        assert motor_status['system_status'] == 'running'
        assert sensor_status['system_status'] == 'running'
        
        # 清理
        motor_controller.cleanup()
        sensor_manager.cleanup()

if __name__ == '__main__':
    # 运行集成测试
    pytest.main([__file__, '-v', '--tb=short'])