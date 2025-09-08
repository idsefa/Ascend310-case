#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
硬件模块单元测试
测试电机控制器和传感器管理器的功能
"""

import pytest
import time
import threading
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.hardware.motor_controller import MotorController
from src.hardware.sensor_manager import SensorManager, UltrasonicSensor, IMUSensor, IRSensorArray

class TestMotorController:
    """电机控制器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = {
            'left_motor_pins': {'pwm': 18, 'dir1': 19, 'dir2': 20},
            'right_motor_pins': {'pwm': 21, 'dir1': 22, 'dir2': 23},
            'pwm_frequency': 1000,
            'max_speed': 100,
            'simulation_mode': True
        }
        
    def test_motor_controller_initialization(self):
        """测试电机控制器初始化"""
        controller = MotorController(self.config)
        assert controller.config == self.config
        assert controller.simulation_mode == True
        assert controller.initialized == False
        
    def test_motor_controller_initialize_success(self):
        """测试电机控制器初始化成功"""
        controller = MotorController(self.config)
        result = controller.initialize()
        
        assert result == True
        assert controller.initialized == True
        assert controller.left_motor is not None
        assert controller.right_motor is not None
        
    def test_motor_controller_initialize_failure(self):
        """测试电机控制器初始化失败"""
        # 测试无效配置
        invalid_config = {}
        controller = MotorController(invalid_config)
        result = controller.initialize()
        
        assert result == False
        assert controller.initialized == False
        
    def test_set_motor_speeds(self):
        """测试设置电机速度"""
        controller = MotorController(self.config)
        controller.initialize()
        
        # 测试正常速度设置
        result = controller.set_motor_speeds(50, 60)
        assert result == True
        
        # 测试速度限制
        result = controller.set_motor_speeds(150, -150)
        assert result == True  # 应该被限制在有效范围内
        
    def test_differential_drive(self):
        """测试差速驱动"""
        controller = MotorController(self.config)
        controller.initialize()
        
        # 测试直行
        result = controller.differential_drive(50, 0)
        assert result == True
        
        # 测试转弯
        result = controller.differential_drive(50, 30)
        assert result == True
        
        # 测试后退
        result = controller.differential_drive(-30, 0)
        assert result == True
        
    def test_emergency_stop(self):
        """测试紧急停车"""
        controller = MotorController(self.config)
        controller.initialize()
        
        # 先设置一些速度
        controller.set_motor_speeds(50, 50)
        
        # 执行紧急停车
        controller.emergency_stop()
        
        # 检查是否进入安全模式
        assert controller.safety_mode == True
        
    def test_stop(self):
        """测试停车"""
        controller = MotorController(self.config)
        controller.initialize()
        
        # 先设置一些速度
        controller.set_motor_speeds(50, 50)
        
        # 执行停车
        result = controller.stop()
        assert result == True
        
    def test_safety_mode(self):
        """测试安全模式"""
        controller = MotorController(self.config)
        controller.initialize()
        
        # 进入安全模式
        controller.enter_safety_mode()
        assert controller.safety_mode == True
        
        # 在安全模式下尝试设置速度
        result = controller.set_motor_speeds(50, 50)
        assert result == False
        
        # 退出安全模式
        controller.exit_safety_mode()
        assert controller.safety_mode == False
        
        # 现在应该可以设置速度
        result = controller.set_motor_speeds(50, 50)
        assert result == True
        
    def test_health_check(self):
        """测试健康检查"""
        controller = MotorController(self.config)
        
        # 未初始化时应该不健康
        assert controller.is_healthy() == False
        
        # 初始化后应该健康
        controller.initialize()
        assert controller.is_healthy() == True
        
        # 进入安全模式后仍然健康（只是功能受限）
        controller.enter_safety_mode()
        assert controller.is_healthy() == True
        
    def test_shutdown(self):
        """测试关闭"""
        controller = MotorController(self.config)
        controller.initialize()
        
        # 关闭控制器
        controller.shutdown()
        
        # 检查状态
        assert controller.initialized == False

class TestUltrasonicSensor:
    """超声波传感器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = {
            'trigger_pin': 24,
            'echo_pin': 25,
            'max_distance': 400,
            'simulation_mode': True
        }
        
    def test_ultrasonic_sensor_initialization(self):
        """测试超声波传感器初始化"""
        sensor = UltrasonicSensor(self.config)
        assert sensor.config == self.config
        assert sensor.simulation_mode == True
        
    def test_ultrasonic_sensor_read(self):
        """测试超声波传感器读取"""
        sensor = UltrasonicSensor(self.config)
        sensor.initialize()
        
        # 读取距离
        distance = sensor.read_distance()
        assert isinstance(distance, (int, float))
        assert 0 <= distance <= self.config['max_distance']
        
    def test_ultrasonic_sensor_calibration(self):
        """测试超声波传感器校准"""
        sensor = UltrasonicSensor(self.config)
        sensor.initialize()
        
        # 执行校准
        result = sensor.calibrate()
        assert result == True
        
    def test_ultrasonic_sensor_health(self):
        """测试超声波传感器健康检查"""
        sensor = UltrasonicSensor(self.config)
        
        # 未初始化时不健康
        assert sensor.is_healthy() == False
        
        # 初始化后健康
        sensor.initialize()
        assert sensor.is_healthy() == True

class TestIMUSensor:
    """IMU传感器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = {
            'i2c_address': 0x68,
            'sample_rate': 100,
            'simulation_mode': True
        }
        
    def test_imu_sensor_initialization(self):
        """测试IMU传感器初始化"""
        sensor = IMUSensor(self.config)
        assert sensor.config == self.config
        assert sensor.simulation_mode == True
        
    def test_imu_sensor_read(self):
        """测试IMU传感器读取"""
        sensor = IMUSensor(self.config)
        sensor.initialize()
        
        # 读取加速度
        accel = sensor.read_acceleration()
        assert isinstance(accel, dict)
        assert 'x' in accel and 'y' in accel and 'z' in accel
        
        # 读取陀螺仪
        gyro = sensor.read_gyroscope()
        assert isinstance(gyro, dict)
        assert 'x' in gyro and 'y' in gyro and 'z' in gyro
        
        # 读取磁力计
        mag = sensor.read_magnetometer()
        assert isinstance(mag, dict)
        assert 'x' in mag and 'y' in mag and 'z' in mag
        
    def test_imu_sensor_orientation(self):
        """测试IMU传感器方向计算"""
        sensor = IMUSensor(self.config)
        sensor.initialize()
        
        # 获取方向
        orientation = sensor.get_orientation()
        assert isinstance(orientation, dict)
        assert 'roll' in orientation
        assert 'pitch' in orientation
        assert 'yaw' in orientation
        
    def test_imu_sensor_calibration(self):
        """测试IMU传感器校准"""
        sensor = IMUSensor(self.config)
        sensor.initialize()
        
        # 执行校准
        result = sensor.calibrate()
        assert result == True

class TestIRSensorArray:
    """红外传感器阵列测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = {
            'pins': [26, 27, 28, 29, 30],
            'threshold': 500,
            'simulation_mode': True
        }
        
    def test_ir_sensor_array_initialization(self):
        """测试红外传感器阵列初始化"""
        sensor = IRSensorArray(self.config)
        assert sensor.config == self.config
        assert sensor.simulation_mode == True
        
    def test_ir_sensor_array_read(self):
        """测试红外传感器阵列读取"""
        sensor = IRSensorArray(self.config)
        sensor.initialize()
        
        # 读取原始值
        raw_values = sensor.read_raw_values()
        assert isinstance(raw_values, list)
        assert len(raw_values) == len(self.config['pins'])
        
        # 读取数字值
        digital_values = sensor.read_digital_values()
        assert isinstance(digital_values, list)
        assert len(digital_values) == len(self.config['pins'])
        assert all(v in [0, 1] for v in digital_values)
        
    def test_ir_sensor_array_line_position(self):
        """测试红外传感器阵列线位置计算"""
        sensor = IRSensorArray(self.config)
        sensor.initialize()
        
        # 获取线位置
        position = sensor.get_line_position()
        assert isinstance(position, (int, float, type(None)))
        
    def test_ir_sensor_array_calibration(self):
        """测试红外传感器阵列校准"""
        sensor = IRSensorArray(self.config)
        sensor.initialize()
        
        # 执行校准
        result = sensor.calibrate()
        assert result == True

class TestSensorManager:
    """传感器管理器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = {
            'ultrasonic': {
                'trigger_pin': 24,
                'echo_pin': 25,
                'max_distance': 400,
                'simulation_mode': True
            },
            'imu': {
                'i2c_address': 0x68,
                'sample_rate': 100,
                'simulation_mode': True
            },
            'ir_array': {
                'pins': [26, 27, 28, 29, 30],
                'threshold': 500,
                'simulation_mode': True
            },
            'update_rate': 20
        }
        
    def test_sensor_manager_initialization(self):
        """测试传感器管理器初始化"""
        manager = SensorManager(self.config)
        assert manager.config == self.config
        assert manager.initialized == False
        
    def test_sensor_manager_initialize_success(self):
        """测试传感器管理器初始化成功"""
        manager = SensorManager(self.config)
        result = manager.initialize()
        
        assert result == True
        assert manager.initialized == True
        assert manager.ultrasonic_sensor is not None
        assert manager.imu_sensor is not None
        assert manager.ir_sensor_array is not None
        
    def test_sensor_manager_update_sensors(self):
        """测试传感器数据更新"""
        manager = SensorManager(self.config)
        manager.initialize()
        
        # 更新所有传感器
        manager.update_all_sensors()
        
        # 检查数据是否更新
        data = manager.get_all_sensor_data()
        assert isinstance(data, dict)
        assert 'ultrasonic' in data
        assert 'imu' in data
        assert 'ir_array' in data
        assert 'timestamp' in data
        
    def test_sensor_manager_individual_sensors(self):
        """测试单个传感器数据获取"""
        manager = SensorManager(self.config)
        manager.initialize()
        manager.update_all_sensors()
        
        # 获取超声波数据
        ultrasonic_data = manager.get_ultrasonic_data()
        assert isinstance(ultrasonic_data, dict)
        
        # 获取IMU数据
        imu_data = manager.get_imu_data()
        assert isinstance(imu_data, dict)
        
        # 获取红外数据
        ir_data = manager.get_ir_array_data()
        assert isinstance(ir_data, dict)
        
    def test_sensor_manager_health_check(self):
        """测试传感器管理器健康检查"""
        manager = SensorManager(self.config)
        
        # 未初始化时不健康
        assert manager.is_healthy() == False
        
        # 初始化后健康
        manager.initialize()
        assert manager.is_healthy() == True
        
    def test_sensor_manager_calibration(self):
        """测试传感器管理器校准"""
        manager = SensorManager(self.config)
        manager.initialize()
        
        # 执行校准
        result = manager.calibrate_all_sensors()
        assert result == True
        
    def test_sensor_manager_shutdown(self):
        """测试传感器管理器关闭"""
        manager = SensorManager(self.config)
        manager.initialize()
        
        # 关闭管理器
        manager.shutdown()
        
        # 检查状态
        assert manager.initialized == False

# 集成测试
class TestHardwareIntegration:
    """硬件模块集成测试"""
    
    def test_motor_and_sensor_integration(self):
        """测试电机控制器和传感器管理器集成"""
        # 配置
        motor_config = {
            'left_motor_pins': {'pwm': 18, 'dir1': 19, 'dir2': 20},
            'right_motor_pins': {'pwm': 21, 'dir1': 22, 'dir2': 23},
            'simulation_mode': True
        }
        
        sensor_config = {
            'ultrasonic': {
                'trigger_pin': 24,
                'echo_pin': 25,
                'simulation_mode': True
            },
            'imu': {
                'i2c_address': 0x68,
                'simulation_mode': True
            }
        }
        
        # 初始化
        motor_controller = MotorController(motor_config)
        sensor_manager = SensorManager(sensor_config)
        
        assert motor_controller.initialize() == True
        assert sensor_manager.initialize() == True
        
        # 模拟运行循环
        for _ in range(5):
            # 更新传感器
            sensor_manager.update_all_sensors()
            sensor_data = sensor_manager.get_all_sensor_data()
            
            # 根据传感器数据控制电机（简单示例）
            if 'ultrasonic' in sensor_data:
                distance = sensor_data['ultrasonic'].get('distance', 100)
                if distance < 20:  # 障碍物太近，停车
                    motor_controller.stop()
                else:  # 正常前进
                    motor_controller.set_motor_speeds(50, 50)
                    
            time.sleep(0.1)
            
        # 清理
        motor_controller.shutdown()
        sensor_manager.shutdown()

if __name__ == '__main__':
    # 运行测试
    pytest.main([__file__, '-v'])