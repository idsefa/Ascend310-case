#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
控制模块单元测试
测试PID控制器、运动控制器和障碍物避让的功能
"""

import pytest
import numpy as np
import time
import threading
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path
import math

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.control.pid_controller import PIDController
from src.control.motion_controller import MotionController, MotionCommand, RobotState
from src.control.obstacle_avoidance import ObstacleAvoidance, Obstacle, VelocityCommand
from src.utils.math_utils import Point2D, Pose2D

class TestPIDController:
    """PID控制器测试类"""
    
    def test_pid_initialization(self):
        """测试PID控制器初始化"""
        pid = PIDController(kp=1.0, ki=0.1, kd=0.05)
        
        assert pid.kp == 1.0
        assert pid.ki == 0.1
        assert pid.kd == 0.05
        assert pid.integral == 0.0
        assert pid.previous_error == 0.0
        assert pid.previous_time is None
        
    def test_pid_proportional_only(self):
        """测试纯比例控制"""
        pid = PIDController(kp=2.0, ki=0.0, kd=0.0)
        
        # 第一次计算
        output = pid.compute(error=5.0)
        
        assert output == 10.0  # 2.0 * 5.0
        
        # 第二次计算
        output = pid.compute(error=3.0)
        
        assert output == 6.0  # 2.0 * 3.0
        
    def test_pid_integral_term(self):
        """测试积分项"""
        pid = PIDController(kp=0.0, ki=1.0, kd=0.0)
        
        # 模拟固定时间间隔
        with patch('time.time') as mock_time:
            mock_time.side_effect = [0.0, 0.1, 0.2, 0.3]
            
            # 第一次计算
            output1 = pid.compute(error=2.0)
            assert output1 == 0.0  # 第一次积分为0
            
            # 第二次计算
            output2 = pid.compute(error=2.0)
            assert abs(output2 - 0.2) < 0.001  # 1.0 * 2.0 * 0.1
            
            # 第三次计算
            output3 = pid.compute(error=2.0)
            assert abs(output3 - 0.4) < 0.001  # 1.0 * 2.0 * 0.2
            
    def test_pid_derivative_term(self):
        """测试微分项"""
        pid = PIDController(kp=0.0, ki=0.0, kd=1.0)
        
        with patch('time.time') as mock_time:
            mock_time.side_effect = [0.0, 0.1, 0.2]
            
            # 第一次计算
            output1 = pid.compute(error=0.0)
            assert output1 == 0.0  # 第一次微分为0
            
            # 第二次计算（误差变化）
            output2 = pid.compute(error=1.0)
            assert abs(output2 - 10.0) < 0.001  # 1.0 * (1.0-0.0) / 0.1
            
    def test_pid_full_controller(self):
        """测试完整PID控制器"""
        pid = PIDController(kp=1.0, ki=0.1, kd=0.05)
        
        with patch('time.time') as mock_time:
            mock_time.side_effect = [0.0, 0.1, 0.2, 0.3]
            
            # 模拟阶跃响应
            errors = [10.0, 8.0, 6.0]
            outputs = []
            
            for error in errors:
                output = pid.compute(error)
                outputs.append(output)
                
            # 验证输出合理性
            assert len(outputs) == 3
            assert all(isinstance(output, (int, float)) for output in outputs)
            
    def test_pid_output_limits(self):
        """测试输出限制"""
        pid = PIDController(kp=10.0, ki=0.0, kd=0.0, output_min=-5.0, output_max=5.0)
        
        # 测试正向限制
        output = pid.compute(error=2.0)
        assert output == 5.0  # 限制在最大值
        
        # 测试负向限制
        output = pid.compute(error=-2.0)
        assert output == -5.0  # 限制在最小值
        
    def test_pid_integral_windup_protection(self):
        """测试积分饱和保护"""
        pid = PIDController(kp=0.0, ki=1.0, kd=0.0, 
                          output_min=-10.0, output_max=10.0,
                          integral_max=5.0)
        
        with patch('time.time') as mock_time:
            mock_time.side_effect = [i * 0.1 for i in range(20)]
            
            # 持续大误差
            for _ in range(15):
                pid.compute(error=10.0)
                
            # 积分项应该被限制
            assert abs(pid.integral) <= 5.0
            
    def test_pid_reset(self):
        """测试PID重置"""
        pid = PIDController(kp=1.0, ki=0.1, kd=0.05)
        
        # 运行一些计算
        pid.compute(error=5.0)
        pid.compute(error=3.0)
        
        # 重置前状态
        assert pid.integral != 0.0
        assert pid.previous_error != 0.0
        
        # 重置
        pid.reset()
        
        # 重置后状态
        assert pid.integral == 0.0
        assert pid.previous_error == 0.0
        assert pid.previous_time is None
        
    def test_pid_parameter_update(self):
        """测试PID参数更新"""
        pid = PIDController(kp=1.0, ki=0.1, kd=0.05)
        
        # 更新参数
        pid.set_parameters(kp=2.0, ki=0.2, kd=0.1)
        
        assert pid.kp == 2.0
        assert pid.ki == 0.2
        assert pid.kd == 0.1
        
    def test_pid_performance_metrics(self):
        """测试PID性能指标"""
        pid = PIDController(kp=1.0, ki=0.1, kd=0.05)
        
        # 模拟控制过程
        errors = [10.0, 8.0, 6.0, 4.0, 2.0, 1.0, 0.5, 0.1]
        
        for error in errors:
            pid.compute(error)
            
        metrics = pid.get_performance_metrics()
        
        assert 'total_computations' in metrics
        assert 'avg_error' in metrics
        assert 'max_output' in metrics
        assert 'min_output' in metrics
        
    def test_pid_auto_tuning_simulation(self):
        """测试PID自动调参模拟"""
        # 模拟一个简单的系统
        class SimpleSystem:
            def __init__(self):
                self.position = 0.0
                self.velocity = 0.0
                
            def update(self, control_input, dt=0.1):
                # 简单的二阶系统
                acceleration = control_input - 0.1 * self.velocity
                self.velocity += acceleration * dt
                self.position += self.velocity * dt
                return self.position
                
        system = SimpleSystem()
        pid = PIDController(kp=1.0, ki=0.1, kd=0.05)
        
        target = 10.0
        positions = []
        
        # 模拟控制过程
        for _ in range(50):
            error = target - system.position
            control_input = pid.compute(error)
            position = system.update(control_input)
            positions.append(position)
            
        # 验证系统收敛
        final_error = abs(target - positions[-1])
        assert final_error < 1.0  # 最终误差应该小于1
        
        # 验证没有严重振荡
        last_10_positions = positions[-10:]
        position_variance = np.var(last_10_positions)
        assert position_variance < 2.0  # 最后10个位置的方差应该较小

class TestMotionCommand:
    """运动命令测试类"""
    
    def test_motion_command_creation(self):
        """测试运动命令创建"""
        cmd = MotionCommand(
            linear_velocity=1.5,
            angular_velocity=0.3,
            timestamp=time.time()
        )
        
        assert cmd.linear_velocity == 1.5
        assert cmd.angular_velocity == 0.3
        assert cmd.timestamp > 0
        
    def test_motion_command_validation(self):
        """测试运动命令验证"""
        # 有效命令
        valid_cmd = MotionCommand(linear_velocity=1.0, angular_velocity=0.5)
        assert valid_cmd.is_valid() == True
        
        # 无效命令（速度过大）
        invalid_cmd = MotionCommand(linear_velocity=10.0, angular_velocity=5.0)
        assert invalid_cmd.is_valid() == False
        
    def test_motion_command_clamping(self):
        """测试运动命令限制"""
        cmd = MotionCommand(linear_velocity=5.0, angular_velocity=3.0)
        
        # 限制速度
        clamped_cmd = cmd.clamp(max_linear=2.0, max_angular=1.0)
        
        assert clamped_cmd.linear_velocity == 2.0
        assert clamped_cmd.angular_velocity == 1.0
        
    def test_motion_command_interpolation(self):
        """测试运动命令插值"""
        cmd1 = MotionCommand(linear_velocity=0.0, angular_velocity=0.0)
        cmd2 = MotionCommand(linear_velocity=2.0, angular_velocity=1.0)
        
        # 50%插值
        interpolated = MotionCommand.interpolate(cmd1, cmd2, 0.5)
        
        assert interpolated.linear_velocity == 1.0
        assert interpolated.angular_velocity == 0.5
        
    def test_motion_command_smoothing(self):
        """测试运动命令平滑"""
        commands = [
            MotionCommand(linear_velocity=0.0, angular_velocity=0.0),
            MotionCommand(linear_velocity=2.0, angular_velocity=1.0),
            MotionCommand(linear_velocity=1.0, angular_velocity=0.5)
        ]
        
        smoothed = MotionCommand.smooth_commands(commands, window_size=3)
        
        assert len(smoothed) == len(commands)
        # 平滑后的命令应该在原始范围内
        assert all(0 <= cmd.linear_velocity <= 2.0 for cmd in smoothed)

class TestRobotState:
    """机器人状态测试类"""
    
    def test_robot_state_creation(self):
        """测试机器人状态创建"""
        pose = Pose2D(x=1.0, y=2.0, theta=0.5)
        state = RobotState(
            pose=pose,
            linear_velocity=1.5,
            angular_velocity=0.3,
            timestamp=time.time()
        )
        
        assert state.pose.x == 1.0
        assert state.pose.y == 2.0
        assert state.pose.theta == 0.5
        assert state.linear_velocity == 1.5
        assert state.angular_velocity == 0.3
        
    def test_robot_state_prediction(self):
        """测试机器人状态预测"""
        pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        state = RobotState(
            pose=pose,
            linear_velocity=1.0,
            angular_velocity=0.5
        )
        
        # 预测1秒后的状态
        predicted = state.predict(dt=1.0)
        
        # 验证预测结果
        assert abs(predicted.pose.x - 1.0) < 0.1  # 近似直线运动
        assert abs(predicted.pose.theta - 0.5) < 0.1  # 角度变化
        
    def test_robot_state_distance(self):
        """测试机器人状态距离计算"""
        pose1 = Pose2D(x=0.0, y=0.0, theta=0.0)
        state1 = RobotState(pose=pose1)
        
        pose2 = Pose2D(x=3.0, y=4.0, theta=0.5)
        state2 = RobotState(pose=pose2)
        
        distance = state1.distance_to(state2)
        
        assert abs(distance - 5.0) < 0.001  # 3-4-5三角形
        
    def test_robot_state_update(self):
        """测试机器人状态更新"""
        pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        state = RobotState(pose=pose)
        
        # 应用运动命令
        cmd = MotionCommand(linear_velocity=1.0, angular_velocity=0.5)
        updated_state = state.apply_command(cmd, dt=0.1)
        
        # 验证状态更新
        assert updated_state.pose.x > 0  # x位置应该增加
        assert updated_state.pose.theta > 0  # 角度应该增加
        assert updated_state.linear_velocity == 1.0
        assert updated_state.angular_velocity == 0.5

class TestMotionController:
    """运动控制器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'max_linear_velocity': 2.0,
            'max_angular_velocity': 1.0,
            'max_linear_acceleration': 1.0,
            'max_angular_acceleration': 0.5,
            'position_tolerance': 0.1,
            'orientation_tolerance': 0.05,
            'lookahead_distance': 1.0
        })()
        
    def test_motion_controller_initialization(self):
        """测试运动控制器初始化"""
        controller = MotionController(self.config)
        
        assert controller.config == self.config
        assert controller.position_pid is not None
        assert controller.orientation_pid is not None
        assert controller.current_state is None
        
    def test_point_to_point_control(self):
        """测试点到点控制"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        controller.set_current_state(current_state)
        
        # 设置目标点
        target_point = Point2D(x=5.0, y=3.0)
        
        # 计算控制命令
        cmd = controller.move_to_point(target_point)
        
        assert cmd is not None
        assert isinstance(cmd, MotionCommand)
        assert cmd.linear_velocity > 0  # 应该向前移动
        
    def test_path_following_control(self):
        """测试路径跟踪控制"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        controller.set_current_state(current_state)
        
        # 创建路径
        path_points = [
            Point2D(x=1.0, y=0.0),
            Point2D(x=2.0, y=1.0),
            Point2D(x=3.0, y=2.0),
            Point2D(x=4.0, y=3.0)
        ]
        
        # 跟踪路径
        cmd = controller.follow_path(path_points)
        
        assert cmd is not None
        assert isinstance(cmd, MotionCommand)
        
    def test_pure_pursuit_algorithm(self):
        """测试纯跟踪算法"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        controller.set_current_state(current_state)
        
        # 创建直线路径
        path_points = [
            Point2D(x=1.0, y=0.0),
            Point2D(x=2.0, y=0.0),
            Point2D(x=3.0, y=0.0)
        ]
        
        # 使用纯跟踪算法
        cmd = controller.pure_pursuit(path_points)
        
        assert cmd is not None
        assert cmd.linear_velocity > 0
        assert abs(cmd.angular_velocity) < 0.1  # 直线路径角速度应该很小
        
    def test_stanley_controller(self):
        """测试Stanley控制器"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.5, theta=0.1)  # 偏离路径
        current_state = RobotState(pose=current_pose, linear_velocity=1.0)
        controller.set_current_state(current_state)
        
        # 创建直线路径
        path_points = [
            Point2D(x=0.0, y=0.0),
            Point2D(x=5.0, y=0.0)
        ]
        
        # 使用Stanley控制器
        cmd = controller.stanley_control(path_points)
        
        assert cmd is not None
        assert cmd.angular_velocity < 0  # 应该向左转以纠正偏差
        
    def test_velocity_control(self):
        """测试速度控制"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose, linear_velocity=0.5)
        controller.set_current_state(current_state)
        
        # 设置目标速度
        target_linear = 1.5
        target_angular = 0.3
        
        cmd = controller.velocity_control(target_linear, target_angular)
        
        assert cmd is not None
        assert cmd.linear_velocity > current_state.linear_velocity  # 应该加速
        
    def test_acceleration_limits(self):
        """测试加速度限制"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose, linear_velocity=0.0)
        controller.set_current_state(current_state)
        
        # 请求大的速度变化
        target_linear = 5.0  # 超过最大速度
        
        cmd = controller.velocity_control(target_linear, 0.0)
        
        # 速度应该被限制
        assert cmd.linear_velocity <= self.config.max_linear_velocity
        
    def test_emergency_stop(self):
        """测试紧急停止"""
        controller = MotionController(self.config)
        
        # 设置运动状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose, linear_velocity=1.5, angular_velocity=0.5)
        controller.set_current_state(current_state)
        
        # 紧急停止
        cmd = controller.emergency_stop()
        
        assert cmd is not None
        assert cmd.linear_velocity == 0.0
        assert cmd.angular_velocity == 0.0
        
    def test_smooth_stop(self):
        """测试平滑停止"""
        controller = MotionController(self.config)
        
        # 设置运动状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose, linear_velocity=2.0)
        controller.set_current_state(current_state)
        
        # 平滑停止
        cmd = controller.smooth_stop(deceleration=0.5)
        
        assert cmd is not None
        assert 0 <= cmd.linear_velocity < current_state.linear_velocity
        
    def test_trajectory_tracking(self):
        """测试轨迹跟踪"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        controller.set_current_state(current_state)
        
        # 创建时间参数化轨迹
        trajectory = [
            {'time': 0.0, 'pose': Pose2D(x=0.0, y=0.0, theta=0.0), 'velocity': 1.0},
            {'time': 1.0, 'pose': Pose2D(x=1.0, y=0.0, theta=0.0), 'velocity': 1.0},
            {'time': 2.0, 'pose': Pose2D(x=2.0, y=1.0, theta=0.5), 'velocity': 1.0}
        ]
        
        # 跟踪轨迹
        cmd = controller.track_trajectory(trajectory, current_time=0.5)
        
        assert cmd is not None
        assert isinstance(cmd, MotionCommand)
        
    def test_obstacle_aware_control(self):
        """测试障碍物感知控制"""
        controller = MotionController(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        controller.set_current_state(current_state)
        
        # 设置目标和障碍物
        target = Point2D(x=5.0, y=0.0)
        obstacles = [
            {'x': 2.5, 'y': 0.0, 'radius': 0.5}
        ]
        
        # 计算避障控制命令
        cmd = controller.obstacle_aware_control(target, obstacles)
        
        assert cmd is not None
        # 应该有一定的角速度来避开障碍物
        assert abs(cmd.angular_velocity) > 0.01
        
    def test_control_performance_monitoring(self):
        """测试控制性能监控"""
        controller = MotionController(self.config)
        
        # 模拟一些控制操作
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        controller.set_current_state(current_state)
        
        # 执行多次控制
        for i in range(10):
            target = Point2D(x=float(i), y=0.0)
            controller.move_to_point(target)
            
        # 获取性能统计
        stats = controller.get_performance_stats()
        
        assert 'total_commands' in stats
        assert 'avg_computation_time' in stats
        assert 'max_velocity_error' in stats
        assert 'avg_position_error' in stats

class TestObstacleAvoidance:
    """障碍物避让测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'max_linear_velocity': 2.0,
            'max_angular_velocity': 1.0,
            'robot_radius': 0.3,
            'safety_distance': 0.5,
            'prediction_time': 2.0,
            'dwa_resolution': 0.1,
            'apf_attractive_gain': 1.0,
            'apf_repulsive_gain': 2.0,
            'apf_repulsive_range': 2.0
        })()
        
    def test_obstacle_creation(self):
        """测试障碍物创建"""
        obstacle = Obstacle(
            x=5.0, y=3.0, radius=0.5,
            velocity_x=1.0, velocity_y=0.0
        )
        
        assert obstacle.x == 5.0
        assert obstacle.y == 3.0
        assert obstacle.radius == 0.5
        assert obstacle.velocity_x == 1.0
        assert obstacle.velocity_y == 0.0
        
    def test_obstacle_prediction(self):
        """测试障碍物位置预测"""
        obstacle = Obstacle(
            x=0.0, y=0.0, radius=0.5,
            velocity_x=2.0, velocity_y=1.0
        )
        
        # 预测1秒后的位置
        future_pos = obstacle.predict_position(1.0)
        
        assert abs(future_pos[0] - 2.0) < 0.001
        assert abs(future_pos[1] - 1.0) < 0.001
        
    def test_obstacle_collision_detection(self):
        """测试障碍物碰撞检测"""
        obstacle = Obstacle(x=5.0, y=5.0, radius=1.0)
        
        # 内部点
        assert obstacle.is_collision(Point2D(x=5.0, y=5.0), robot_radius=0.5) == True
        
        # 边界点
        assert obstacle.is_collision(Point2D(x=6.0, y=5.0), robot_radius=0.5) == True
        
        # 外部点
        assert obstacle.is_collision(Point2D(x=8.0, y=5.0), robot_radius=0.5) == False
        
    def test_velocity_command_creation(self):
        """测试速度命令创建"""
        cmd = VelocityCommand(linear=1.5, angular=0.3)
        
        assert cmd.linear == 1.5
        assert cmd.angular == 0.3
        
    def test_velocity_command_validation(self):
        """测试速度命令验证"""
        # 有效命令
        valid_cmd = VelocityCommand(linear=1.0, angular=0.5)
        assert valid_cmd.is_valid(max_linear=2.0, max_angular=1.0) == True
        
        # 无效命令
        invalid_cmd = VelocityCommand(linear=3.0, angular=1.5)
        assert invalid_cmd.is_valid(max_linear=2.0, max_angular=1.0) == False
        
    def test_obstacle_avoidance_initialization(self):
        """测试障碍物避让初始化"""
        avoidance = ObstacleAvoidance(self.config)
        
        assert avoidance.config == self.config
        assert len(avoidance.obstacles) == 0
        assert avoidance.current_pose is None
        
    def test_obstacle_update(self):
        """测试障碍物更新"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 添加障碍物
        obstacles_data = [
            {'x': 5.0, 'y': 3.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0},
            {'x': 8.0, 'y': 6.0, 'radius': 0.8, 'velocity_x': 1.0, 'velocity_y': 0.5}
        ]
        
        avoidance.update_obstacles(obstacles_data)
        
        assert len(avoidance.obstacles) == 2
        assert avoidance.obstacles[0].x == 5.0
        assert avoidance.obstacles[1].velocity_x == 1.0
        
    def test_dwa_algorithm(self):
        """测试动态窗口法"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_velocity = VelocityCommand(linear=1.0, angular=0.0)
        avoidance.set_current_state(current_pose, current_velocity)
        
        # 添加障碍物
        obstacles_data = [
            {'x': 3.0, 'y': 0.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        # 设置目标
        goal = Point2D(x=10.0, y=0.0)
        
        # 计算DWA速度
        velocity_cmd = avoidance.compute_dwa_velocity(goal)
        
        assert velocity_cmd is not None
        assert isinstance(velocity_cmd, VelocityCommand)
        # 应该有避障行为
        assert abs(velocity_cmd.angular) > 0.01
        
    def test_apf_algorithm(self):
        """测试人工势场法"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(0, 0))
        
        # 添加障碍物
        obstacles_data = [
            {'x': 2.0, 'y': 0.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        # 设置目标
        goal = Point2D(x=10.0, y=0.0)
        
        # 计算APF速度
        velocity_cmd = avoidance.compute_apf_velocity(goal)
        
        assert velocity_cmd is not None
        assert isinstance(velocity_cmd, VelocityCommand)
        
    def test_emergency_stop_detection(self):
        """测试紧急停止检测"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(2.0, 0.0))
        
        # 添加非常近的障碍物
        obstacles_data = [
            {'x': 0.2, 'y': 0.0, 'radius': 0.1, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        # 检查是否需要紧急停止
        should_stop = avoidance.should_emergency_stop()
        
        assert should_stop == True
        
    def test_algorithm_switching(self):
        """测试算法切换"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(1.0, 0.0))
        
        # 添加障碍物
        obstacles_data = [
            {'x': 3.0, 'y': 0.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        goal = Point2D(x=10.0, y=0.0)
        
        # 测试DWA
        avoidance.set_algorithm('dwa')
        dwa_cmd = avoidance.compute_velocity(goal)
        
        # 测试APF
        avoidance.set_algorithm('apf')
        apf_cmd = avoidance.compute_velocity(goal)
        
        # 测试混合模式
        avoidance.set_algorithm('hybrid')
        hybrid_cmd = avoidance.compute_velocity(goal)
        
        assert all(cmd is not None for cmd in [dwa_cmd, apf_cmd, hybrid_cmd])
        
    def test_dynamic_obstacle_handling(self):
        """测试动态障碍物处理"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(1.0, 0.0))
        
        # 添加移动障碍物
        obstacles_data = [
            {'x': 5.0, 'y': 0.0, 'radius': 0.5, 'velocity_x': -1.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        goal = Point2D(x=10.0, y=0.0)
        
        # 计算避障速度
        velocity_cmd = avoidance.compute_velocity(goal)
        
        assert velocity_cmd is not None
        # 应该考虑障碍物的运动
        
    def test_multi_obstacle_avoidance(self):
        """测试多障碍物避让"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(1.0, 0.0))
        
        # 添加多个障碍物
        obstacles_data = [
            {'x': 3.0, 'y': 1.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0},
            {'x': 3.0, 'y': -1.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0},
            {'x': 6.0, 'y': 0.0, 'radius': 0.8, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        goal = Point2D(x=10.0, y=0.0)
        
        # 计算避障速度
        velocity_cmd = avoidance.compute_velocity(goal)
        
        assert velocity_cmd is not None
        assert isinstance(velocity_cmd, VelocityCommand)
        
    def test_performance_monitoring(self):
        """测试性能监控"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置状态并执行一些计算
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(1.0, 0.0))
        
        goal = Point2D(x=10.0, y=0.0)
        
        # 执行多次计算
        for _ in range(10):
            avoidance.compute_velocity(goal)
            
        stats = avoidance.get_performance_stats()
        
        assert 'total_computations' in stats
        assert 'avg_computation_time' in stats
        assert 'algorithm_usage' in stats
        
    def test_safety_validation(self):
        """测试安全性验证"""
        avoidance = ObstacleAvoidance(self.config)
        
        # 设置当前状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        avoidance.set_current_state(current_pose, VelocityCommand(1.0, 0.0))
        
        # 测试速度命令的安全性
        test_cmd = VelocityCommand(linear=1.5, angular=0.3)
        
        is_safe = avoidance.is_velocity_safe(test_cmd)
        
        # 在没有障碍物的情况下应该是安全的
        assert is_safe == True
        
        # 添加障碍物后重新测试
        obstacles_data = [
            {'x': 0.5, 'y': 0.0, 'radius': 0.3, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        avoidance.update_obstacles(obstacles_data)
        
        is_safe = avoidance.is_velocity_safe(test_cmd)
        
        # 现在应该不安全
        assert is_safe == False

# 集成测试
class TestControlIntegration:
    """控制模块集成测试"""
    
    def test_full_control_pipeline(self):
        """测试完整控制流水线"""
        # 配置
        config = type('Config', (), {
            'max_linear_velocity': 2.0,
            'max_angular_velocity': 1.0,
            'robot_radius': 0.3,
            'safety_distance': 0.5,
            'position_tolerance': 0.1,
            'lookahead_distance': 1.0
        })()
        
        # 创建控制器
        motion_controller = MotionController(config)
        obstacle_avoidance = ObstacleAvoidance(config)
        
        # 设置初始状态
        current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        current_state = RobotState(pose=current_pose)
        motion_controller.set_current_state(current_state)
        obstacle_avoidance.set_current_state(current_pose, VelocityCommand(0, 0))
        
        # 设置目标和障碍物
        target = Point2D(x=10.0, y=0.0)
        obstacles_data = [
            {'x': 5.0, 'y': 0.0, 'radius': 0.5, 'velocity_x': 0.0, 'velocity_y': 0.0}
        ]
        obstacle_avoidance.update_obstacles(obstacles_data)
        
        # 计算基础运动命令
        base_cmd = motion_controller.move_to_point(target)
        
        # 应用障碍物避让
        safe_cmd = obstacle_avoidance.compute_velocity(target)
        
        assert base_cmd is not None
        assert safe_cmd is not None
        
        # 避障命令应该与基础命令不同（因为有障碍物）
        assert abs(safe_cmd.angular - base_cmd.angular_velocity) > 0.01
        
    def test_real_time_control_simulation(self):
        """测试实时控制仿真"""
        config = type('Config', (), {
            'max_linear_velocity': 1.0,
            'max_angular_velocity': 0.5,
            'robot_radius': 0.2,
            'safety_distance': 0.3
        })()
        
        motion_controller = MotionController(config)
        obstacle_avoidance = ObstacleAvoidance(config)
        
        # 模拟机器人状态
        robot_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        robot_velocity = VelocityCommand(0, 0)
        
        target = Point2D(x=5.0, y=0.0)
        
        # 模拟控制循环
        dt = 0.1
        total_time = 0.0
        max_time = 10.0
        
        positions = []
        
        while total_time < max_time:
            # 更新控制器状态
            robot_state = RobotState(pose=robot_pose, 
                                   linear_velocity=robot_velocity.linear,
                                   angular_velocity=robot_velocity.angular)
            motion_controller.set_current_state(robot_state)
            obstacle_avoidance.set_current_state(robot_pose, robot_velocity)
            
            # 计算控制命令
            cmd = obstacle_avoidance.compute_velocity(target)
            
            if cmd is None:
                break
                
            # 更新机器人状态（简单的运动学模型）
            robot_pose.x += cmd.linear * math.cos(robot_pose.theta) * dt
            robot_pose.y += cmd.linear * math.sin(robot_pose.theta) * dt
            robot_pose.theta += cmd.angular * dt
            
            robot_velocity = cmd
            
            positions.append((robot_pose.x, robot_pose.y))
            
            # 检查是否到达目标
            distance_to_target = math.sqrt(
                (robot_pose.x - target.x)**2 + (robot_pose.y - target.y)**2
            )
            
            if distance_to_target < 0.2:
                break
                
            total_time += dt
            
        # 验证机器人朝目标移动
        assert len(positions) > 0
        final_distance = math.sqrt(
            (positions[-1][0] - target.x)**2 + (positions[-1][1] - target.y)**2
        )
        initial_distance = math.sqrt(
            (positions[0][0] - target.x)**2 + (positions[0][1] - target.y)**2
        )
        
        assert final_distance < initial_distance  # 应该更接近目标
        
    def test_adaptive_control_parameters(self):
        """测试自适应控制参数"""
        config = type('Config', (), {
            'max_linear_velocity': 2.0,
            'max_angular_velocity': 1.0,
            'robot_radius': 0.3
        })()
        
        motion_controller = MotionController(config)
        
        # 测试不同场景下的参数调整
        scenarios = [
            {'name': 'open_space', 'obstacles': []},
            {'name': 'crowded', 'obstacles': [{'x': 2, 'y': 0, 'radius': 0.5}]},
            {'name': 'narrow_passage', 'obstacles': [
                {'x': 3, 'y': 1, 'radius': 0.8},
                {'x': 3, 'y': -1, 'radius': 0.8}
            ]}
        ]
        
        for scenario in scenarios:
            # 根据场景调整控制参数
            if scenario['name'] == 'crowded':
                motion_controller.set_max_velocity(1.0, 0.5)
            elif scenario['name'] == 'narrow_passage':
                motion_controller.set_max_velocity(0.5, 0.3)
            else:
                motion_controller.set_max_velocity(2.0, 1.0)
                
            # 验证参数设置
            current_pose = Pose2D(x=0.0, y=0.0, theta=0.0)
            current_state = RobotState(pose=current_pose)
            motion_controller.set_current_state(current_state)
            
            target = Point2D(x=5.0, y=0.0)
            cmd = motion_controller.move_to_point(target)
            
            assert cmd is not None
            
            # 在拥挤或狭窄环境中速度应该更保守
            if scenario['name'] in ['crowded', 'narrow_passage']:
                assert cmd.linear_velocity <= 1.0

if __name__ == '__main__':
    # 运行测试
    pytest.main([__file__, '-v'])