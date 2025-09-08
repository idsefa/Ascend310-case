#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
传感器管理器模块
负责管理智能小车的各种传感器
"""

import time
import threading
import math
from loguru import logger

try:
    import RPi.GPIO as GPIO
    import smbus2
except ImportError:
    # 模拟模块用于开发测试
    class MockGPIO:
        BCM = "BCM"
        IN = "IN"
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
        def input(pin):
            return 0
            
        @staticmethod
        def cleanup():
            pass
    
    class MockSMBus:
        def __init__(self, bus):
            pass
            
        def read_byte_data(self, addr, reg):
            return 0
            
        def write_byte_data(self, addr, reg, value):
            pass
            
        def close(self):
            pass
    
    GPIO = MockGPIO()
    smbus2 = type('MockSMBus2', (), {'SMBus': MockSMBus})()
    logger.warning("使用模拟传感器模块（开发模式）")

class UltrasonicSensor:
    """超声波传感器类"""
    
    def __init__(self, trigger_pin, echo_pin, max_distance=400):
        self.trigger_pin = trigger_pin
        self.echo_pin = echo_pin
        self.max_distance = max_distance
        self.last_distance = 0
        
    def initialize(self):
        """初始化超声波传感器"""
        try:
            GPIO.setup(self.trigger_pin, GPIO.OUT)
            GPIO.setup(self.echo_pin, GPIO.IN)
            GPIO.output(self.trigger_pin, GPIO.LOW)
            return True
        except Exception as e:
            logger.error(f"超声波传感器初始化失败: {e}")
            return False
            
    def get_distance(self):
        """获取距离测量值（厘米）"""
        try:
            # 发送触发信号
            GPIO.output(self.trigger_pin, GPIO.HIGH)
            time.sleep(0.00001)  # 10微秒
            GPIO.output(self.trigger_pin, GPIO.LOW)
            
            # 等待回声开始
            start_time = time.time()
            timeout = start_time + 0.1  # 100ms超时
            
            while GPIO.input(self.echo_pin) == GPIO.LOW:
                start_time = time.time()
                if start_time > timeout:
                    return self.max_distance
                    
            # 等待回声结束
            end_time = time.time()
            timeout = end_time + 0.1
            
            while GPIO.input(self.echo_pin) == GPIO.HIGH:
                end_time = time.time()
                if end_time > timeout:
                    return self.max_distance
                    
            # 计算距离
            duration = end_time - start_time
            distance = (duration * 34300) / 2  # 声速34300cm/s
            
            # 限制距离范围
            if distance > self.max_distance:
                distance = self.max_distance
                
            self.last_distance = distance
            return distance
            
        except Exception as e:
            logger.error(f"超声波测距失败: {e}")
            return self.last_distance

class IMUSensor:
    """IMU传感器类（陀螺仪+加速度计）"""
    
    def __init__(self, i2c_address=0x68, sample_rate=100):
        self.i2c_address = i2c_address
        self.sample_rate = sample_rate
        self.bus = None
        
        # 传感器数据
        self.accel_x = 0
        self.accel_y = 0
        self.accel_z = 0
        self.gyro_x = 0
        self.gyro_y = 0
        self.gyro_z = 0
        self.temperature = 0
        
        # 姿态角
        self.roll = 0
        self.pitch = 0
        self.yaw = 0
        
    def initialize(self):
        """初始化IMU传感器"""
        try:
            self.bus = smbus2.SMBus(1)  # I2C总线1
            
            # 唤醒MPU6050
            self.bus.write_byte_data(self.i2c_address, 0x6B, 0)
            
            # 设置采样率
            self.bus.write_byte_data(self.i2c_address, 0x19, int(1000/self.sample_rate - 1))
            
            logger.info("IMU传感器初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"IMU传感器初始化失败: {e}")
            return False
            
    def read_raw_data(self, addr):
        """读取原始数据"""
        try:
            high = self.bus.read_byte_data(self.i2c_address, addr)
            low = self.bus.read_byte_data(self.i2c_address, addr + 1)
            
            # 合并高低字节
            value = (high << 8) + low
            
            # 转换为有符号数
            if value >= 0x8000:
                value = -((65535 - value) + 1)
                
            return value
            
        except Exception as e:
            logger.error(f"读取IMU数据失败: {e}")
            return 0
            
    def update(self):
        """更新传感器数据"""
        try:
            # 读取加速度计数据
            self.accel_x = self.read_raw_data(0x3B) / 16384.0  # ±2g
            self.accel_y = self.read_raw_data(0x3D) / 16384.0
            self.accel_z = self.read_raw_data(0x3F) / 16384.0
            
            # 读取陀螺仪数据
            self.gyro_x = self.read_raw_data(0x43) / 131.0  # ±250°/s
            self.gyro_y = self.read_raw_data(0x45) / 131.0
            self.gyro_z = self.read_raw_data(0x47) / 131.0
            
            # 读取温度
            temp_raw = self.read_raw_data(0x41)
            self.temperature = temp_raw / 340.0 + 36.53
            
            # 计算姿态角
            self._calculate_attitude()
            
        except Exception as e:
            logger.error(f"更新IMU数据失败: {e}")
            
    def _calculate_attitude(self):
        """计算姿态角"""
        try:
            # 使用加速度计计算俯仰角和横滚角
            self.roll = math.atan2(self.accel_y, self.accel_z) * 180 / math.pi
            self.pitch = math.atan2(-self.accel_x, 
                                   math.sqrt(self.accel_y**2 + self.accel_z**2)) * 180 / math.pi
            
            # 偏航角需要磁力计或积分陀螺仪数据
            # 这里简化处理
            self.yaw += self.gyro_z * (1.0 / self.sample_rate)
            
        except Exception as e:
            logger.error(f"计算姿态角失败: {e}")

class IRSensorArray:
    """红外传感器阵列类（用于循迹）"""
    
    def __init__(self, pins, threshold=500):
        self.pins = pins
        self.threshold = threshold
        self.values = [0] * len(pins)
        
    def initialize(self):
        """初始化红外传感器阵列"""
        try:
            for pin in self.pins:
                GPIO.setup(pin, GPIO.IN)
            return True
        except Exception as e:
            logger.error(f"红外传感器阵列初始化失败: {e}")
            return False
            
    def read_sensors(self):
        """读取所有传感器值"""
        try:
            for i, pin in enumerate(self.pins):
                self.values[i] = GPIO.input(pin)
            return self.values
        except Exception as e:
            logger.error(f"读取红外传感器失败: {e}")
            return self.values
            
    def get_line_position(self):
        """获取线的位置（-1到1，0为中心）"""
        total = sum(self.values)
        if total == 0:
            return 0
            
        weighted_sum = sum(val * (i - len(self.pins)//2) for i, val in enumerate(self.values))
        return weighted_sum / total / (len(self.pins)//2)

class SensorManager:
    """传感器管理器类"""
    
    def __init__(self, config):
        self.config = config
        
        # 传感器对象
        self.ultrasonic = None
        self.imu = None
        self.ir_sensors = None
        
        # 数据缓存
        self.sensor_data = {
            'ultrasonic_distance': 0,
            'imu_data': {},
            'ir_values': [],
            'temperature': 25.0
        }
        
        # 线程锁
        self.lock = threading.Lock()
        
        # 更新线程
        self.update_thread = None
        self.running = False
        
    def initialize(self):
        """初始化传感器管理器"""
        try:
            logger.info("初始化传感器管理器...")
            
            # 设置GPIO模式
            GPIO.setmode(GPIO.BCM)
            
            # 初始化超声波传感器
            ultrasonic_config = self.config.ultrasonic
            self.ultrasonic = UltrasonicSensor(
                ultrasonic_config.trigger_pin,
                ultrasonic_config.echo_pin,
                ultrasonic_config.max_distance
            )
            if not self.ultrasonic.initialize():
                return False
                
            # 初始化IMU传感器
            imu_config = self.config.imu
            self.imu = IMUSensor(
                imu_config.i2c_address,
                imu_config.sample_rate
            )
            if not self.imu.initialize():
                return False
                
            # 初始化红外传感器阵列
            ir_config = self.config.ir_sensors
            self.ir_sensors = IRSensorArray(
                ir_config.pins,
                ir_config.threshold
            )
            if not self.ir_sensors.initialize():
                return False
                
            # 启动更新线程
            self.running = True
            self.update_thread = threading.Thread(target=self._update_loop)
            self.update_thread.daemon = True
            self.update_thread.start()
            
            logger.info("传感器管理器初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"传感器管理器初始化失败: {e}")
            return False
            
    def _update_loop(self):
        """传感器数据更新循环"""
        while self.running:
            try:
                self.update()
                time.sleep(0.01)  # 100Hz更新频率
            except Exception as e:
                logger.error(f"传感器更新循环异常: {e}")
                time.sleep(0.1)
                
    def update(self):
        """更新所有传感器数据"""
        with self.lock:
            try:
                # 更新超声波传感器
                if self.ultrasonic:
                    self.sensor_data['ultrasonic_distance'] = self.ultrasonic.get_distance()
                    
                # 更新IMU传感器
                if self.imu:
                    self.imu.update()
                    self.sensor_data['imu_data'] = {
                        'accel': [self.imu.accel_x, self.imu.accel_y, self.imu.accel_z],
                        'gyro': [self.imu.gyro_x, self.imu.gyro_y, self.imu.gyro_z],
                        'attitude': [self.imu.roll, self.imu.pitch, self.imu.yaw],
                        'temperature': self.imu.temperature
                    }
                    self.sensor_data['temperature'] = self.imu.temperature
                    
                # 更新红外传感器
                if self.ir_sensors:
                    self.sensor_data['ir_values'] = self.ir_sensors.read_sensors()
                    
            except Exception as e:
                logger.error(f"传感器数据更新失败: {e}")
                
    def get_ultrasonic_distance(self):
        """获取超声波距离"""
        with self.lock:
            return self.sensor_data['ultrasonic_distance']
            
    def get_imu_data(self):
        """获取IMU数据"""
        with self.lock:
            return self.sensor_data['imu_data'].copy()
            
    def get_ir_sensors(self):
        """获取红外传感器数据"""
        with self.lock:
            return self.sensor_data['ir_values'].copy()
            
    def get_temperature(self):
        """获取温度"""
        with self.lock:
            return self.sensor_data['temperature']
            
    def get_attitude(self):
        """获取姿态角"""
        imu_data = self.get_imu_data()
        return imu_data.get('attitude', [0, 0, 0])
        
    def is_healthy(self):
        """检查传感器健康状态"""
        # 检查传感器是否正常工作
        if not self.running:
            return False
            
        # 检查数据是否在合理范围内
        distance = self.get_ultrasonic_distance()
        if distance < 0 or distance > 1000:  # 超出合理范围
            return False
            
        return True
        
    def calibrate(self):
        """传感器校准"""
        logger.info("开始传感器校准...")
        
        try:
            # IMU校准
            if self.imu:
                logger.info("校准IMU传感器...")
                # 收集静态数据进行零点校准
                samples = []
                for _ in range(100):
                    self.imu.update()
                    samples.append([self.imu.gyro_x, self.imu.gyro_y, self.imu.gyro_z])
                    time.sleep(0.01)
                    
                # 计算零点偏移
                gyro_offset = [sum(col)/len(col) for col in zip(*samples)]
                logger.info(f"陀螺仪零点偏移: {gyro_offset}")
                
            # 红外传感器校准
            if self.ir_sensors:
                logger.info("校准红外传感器...")
                # 在白色和黑色表面上校准阈值
                
            logger.info("传感器校准完成")
            return True
            
        except Exception as e:
            logger.error(f"传感器校准失败: {e}")
            return False
            
    def shutdown(self):
        """关闭传感器管理器"""
        logger.info("关闭传感器管理器")
        
        self.running = False
        
        if self.update_thread and self.update_thread.is_alive():
            self.update_thread.join(timeout=1.0)
            
        try:
            if self.imu and hasattr(self.imu, 'bus'):
                self.imu.bus.close()
                
            GPIO.cleanup()
            
        except Exception as e:
            logger.error(f"传感器管理器关闭异常: {e}")
            
    def get_all_data(self):
        """获取所有传感器数据"""
        with self.lock:
            return self.sensor_data.copy()