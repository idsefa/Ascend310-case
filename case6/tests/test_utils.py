#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
工具模块单元测试
测试配置管理器、日志管理器、性能监控器和数学工具的功能
"""

import pytest
import numpy as np
import time
import threading
import tempfile
import os
import json
import logging
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path
import math

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.config_manager import ConfigManager, get_config_manager
from src.utils.logger import LogManager, PerformanceLogger, ModuleLogger, get_logger
from src.utils.performance_monitor import (
    PerformanceMonitor, PerformanceMetric, SystemMetrics,
    PerformanceTimer, MetricCollector, SystemMetricCollector,
    ApplicationMetricCollector, get_performance_monitor
)
from src.utils.math_utils import (
    Point2D, Pose2D, AngleUtils, GeometryUtils, FilterUtils,
    InterpolationUtils, StatisticsUtils, KalmanFilter,
    MovingAverageFilter, LowPassFilter
)

class TestConfigManager:
    """配置管理器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'test_config.json')
        
    def teardown_method(self):
        """测试后的清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_config_manager_initialization(self):
        """测试配置管理器初始化"""
        manager = ConfigManager(self.config_file)
        
        assert manager.config_file == self.config_file
        assert isinstance(manager.config, dict)
        assert 'hardware' in manager.config
        assert 'ai' in manager.config
        assert 'navigation' in manager.config
        
    def test_default_config_structure(self):
        """测试默认配置结构"""
        manager = ConfigManager(self.config_file)
        
        # 检查硬件配置
        hardware_config = manager.config['hardware']
        assert 'motor' in hardware_config
        assert 'sensors' in hardware_config
        
        # 检查AI配置
        ai_config = manager.config['ai']
        assert 'model_path' in ai_config
        assert 'device_id' in ai_config
        
        # 检查导航配置
        nav_config = manager.config['navigation']
        assert 'algorithm' in nav_config
        assert 'map_resolution' in nav_config
        
    def test_config_loading_and_saving(self):
        """测试配置加载和保存"""
        # 创建测试配置
        test_config = {
            'test_section': {
                'test_key': 'test_value',
                'test_number': 42
            }
        }
        
        # 保存配置
        with open(self.config_file, 'w') as f:
            json.dump(test_config, f)
            
        # 加载配置
        manager = ConfigManager(self.config_file)
        
        assert 'test_section' in manager.config
        assert manager.config['test_section']['test_key'] == 'test_value'
        assert manager.config['test_section']['test_number'] == 42
        
    def test_config_get_methods(self):
        """测试配置获取方法"""
        manager = ConfigManager(self.config_file)
        
        # 测试get方法
        motor_config = manager.get('hardware.motor')
        assert motor_config is not None
        assert 'max_speed' in motor_config
        
        # 测试get_with_default
        non_existent = manager.get('non.existent.key', default='default_value')
        assert non_existent == 'default_value'
        
        # 测试get_hardware_config
        hardware_config = manager.get_hardware_config()
        assert 'motor' in hardware_config
        assert 'sensors' in hardware_config
        
        # 测试get_ai_config
        ai_config = manager.get_ai_config()
        assert 'model_path' in ai_config
        
    def test_config_set_methods(self):
        """测试配置设置方法"""
        manager = ConfigManager(self.config_file)
        
        # 测试set方法
        manager.set('test.new.key', 'new_value')
        assert manager.get('test.new.key') == 'new_value'
        
        # 测试update方法
        update_data = {
            'hardware': {
                'motor': {
                    'max_speed': 999
                }
            }
        }
        
        manager.update(update_data)
        assert manager.get('hardware.motor.max_speed') == 999
        
    def test_config_validation(self):
        """测试配置验证"""
        manager = ConfigManager(self.config_file)
        
        # 测试有效配置
        is_valid, errors = manager.validate_config()
        assert is_valid == True
        assert len(errors) == 0
        
        # 测试无效配置
        manager.config['hardware']['motor']['max_speed'] = -1  # 无效值
        is_valid, errors = manager.validate_config()
        assert is_valid == False
        assert len(errors) > 0
        
    def test_config_backup_and_restore(self):
        """测试配置备份和恢复"""
        manager = ConfigManager(self.config_file)
        
        # 修改配置
        original_value = manager.get('hardware.motor.max_speed')
        manager.set('hardware.motor.max_speed', 999)
        
        # 创建备份
        backup_file = manager.create_backup()
        assert os.path.exists(backup_file)
        
        # 进一步修改配置
        manager.set('hardware.motor.max_speed', 888)
        assert manager.get('hardware.motor.max_speed') == 888
        
        # 恢复备份
        manager.restore_backup(backup_file)
        assert manager.get('hardware.motor.max_speed') == 999
        
    def test_config_auto_repair(self):
        """测试配置自动修复"""
        manager = ConfigManager(self.config_file)
        
        # 破坏配置
        del manager.config['hardware']['motor']['max_speed']
        
        # 验证配置损坏
        is_valid, errors = manager.validate_config()
        assert is_valid == False
        
        # 自动修复
        repaired = manager.auto_repair()
        assert repaired == True
        
        # 验证修复后的配置
        is_valid, errors = manager.validate_config()
        assert is_valid == True
        assert 'max_speed' in manager.config['hardware']['motor']
        
    def test_config_environment_variables(self):
        """测试环境变量支持"""
        # 设置环境变量
        os.environ['SMART_CAR_MAX_SPEED'] = '123'
        
        manager = ConfigManager(self.config_file)
        
        # 测试环境变量覆盖
        manager.set('hardware.motor.max_speed', '${SMART_CAR_MAX_SPEED}')
        manager.resolve_environment_variables()
        
        assert manager.get('hardware.motor.max_speed') == '123'
        
        # 清理环境变量
        del os.environ['SMART_CAR_MAX_SPEED']
        
    def test_config_hot_reload(self):
        """测试配置热重载"""
        manager = ConfigManager(self.config_file)
        
        # 启用热重载
        manager.enable_hot_reload()
        
        original_value = manager.get('hardware.motor.max_speed')
        
        # 修改配置文件
        config_data = manager.config.copy()
        config_data['hardware']['motor']['max_speed'] = 777
        
        with open(self.config_file, 'w') as f:
            json.dump(config_data, f)
            
        # 等待热重载
        time.sleep(0.1)
        
        # 验证配置已更新
        assert manager.get('hardware.motor.max_speed') == 777
        
        # 禁用热重载
        manager.disable_hot_reload()
        
    def test_global_config_manager(self):
        """测试全局配置管理器"""
        # 获取全局实例
        manager1 = get_config_manager()
        manager2 = get_config_manager()
        
        # 应该是同一个实例
        assert manager1 is manager2
        
        # 测试配置访问
        assert manager1.get('hardware') is not None

class TestLogManager:
    """日志管理器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.temp_dir = tempfile.mkdtemp()
        self.log_file = os.path.join(self.temp_dir, 'test.log')
        
    def teardown_method(self):
        """测试后的清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_log_manager_initialization(self):
        """测试日志管理器初始化"""
        manager = LogManager(log_file=self.log_file)
        
        assert manager.log_file == self.log_file
        assert manager.logger is not None
        assert manager.logger.level == logging.INFO
        
    def test_log_levels(self):
        """测试日志级别"""
        manager = LogManager(log_file=self.log_file)
        
        # 测试不同级别的日志
        manager.debug('Debug message')
        manager.info('Info message')
        manager.warning('Warning message')
        manager.error('Error message')
        manager.critical('Critical message')
        
        # 验证日志文件存在
        assert os.path.exists(self.log_file)
        
        # 读取日志内容
        with open(self.log_file, 'r') as f:
            log_content = f.read()
            
        # 验证日志内容
        assert 'Info message' in log_content
        assert 'Warning message' in log_content
        assert 'Error message' in log_content
        
    def test_log_formatting(self):
        """测试日志格式化"""
        manager = LogManager(log_file=self.log_file)
        
        manager.info('Test message with data', extra={'key': 'value'})
        
        with open(self.log_file, 'r') as f:
            log_content = f.read()
            
        # 验证日志格式包含时间戳和级别
        assert 'INFO' in log_content
        assert 'Test message with data' in log_content
        
    def test_log_rotation(self):
        """测试日志轮转"""
        manager = LogManager(
            log_file=self.log_file,
            max_bytes=1024,  # 1KB
            backup_count=3
        )
        
        # 写入大量日志触发轮转
        for i in range(100):
            manager.info(f'Log message {i} with some additional content to make it longer')
            
        # 验证轮转文件存在
        rotated_files = [f for f in os.listdir(self.temp_dir) if f.startswith('test.log')]
        assert len(rotated_files) > 1
        
    def test_performance_logger(self):
        """测试性能日志记录器"""
        perf_logger = PerformanceLogger(log_file=self.log_file)
        
        # 测试性能计时
        with perf_logger.timer('test_operation'):
            time.sleep(0.1)
            
        # 测试性能指标记录
        perf_logger.log_metric('cpu_usage', 75.5)
        perf_logger.log_metric('memory_usage', 1024)
        
        # 获取性能统计
        stats = perf_logger.get_performance_stats()
        
        assert 'test_operation' in stats
        assert stats['test_operation']['count'] == 1
        assert stats['test_operation']['avg_time'] > 0.09
        
    def test_module_logger(self):
        """测试模块日志记录器"""
        module_logger = ModuleLogger('test_module', log_file=self.log_file)
        
        module_logger.info('Module specific message')
        module_logger.error('Module error message')
        
        with open(self.log_file, 'r') as f:
            log_content = f.read()
            
        assert 'test_module' in log_content
        assert 'Module specific message' in log_content
        
    def test_structured_logging(self):
        """测试结构化日志"""
        manager = LogManager(log_file=self.log_file)
        
        # 记录结构化数据
        manager.log_structured('user_action', {
            'user_id': 123,
            'action': 'navigation_start',
            'timestamp': time.time(),
            'data': {'target_x': 10.0, 'target_y': 5.0}
        })
        
        with open(self.log_file, 'r') as f:
            log_content = f.read()
            
        assert 'user_action' in log_content
        assert 'navigation_start' in log_content
        
    def test_log_filtering(self):
        """测试日志过滤"""
        manager = LogManager(log_file=self.log_file)
        
        # 添加过滤器
        def sensitive_filter(record):
            if 'password' in record.getMessage():
                return False
            return True
            
        manager.add_filter(sensitive_filter)
        
        # 测试过滤
        manager.info('Normal message')
        manager.info('Message with password: secret123')
        
        with open(self.log_file, 'r') as f:
            log_content = f.read()
            
        assert 'Normal message' in log_content
        assert 'password' not in log_content
        
    def test_global_logger(self):
        """测试全局日志记录器"""
        logger1 = get_logger('module1')
        logger2 = get_logger('module2')
        
        assert logger1 is not None
        assert logger2 is not None
        assert logger1 != logger2  # 不同模块应该有不同的logger
        
        # 测试日志记录
        logger1.info('Message from module1')
        logger2.info('Message from module2')

class TestPerformanceMonitor:
    """性能监控器测试类"""
    
    def test_performance_metric_creation(self):
        """测试性能指标创建"""
        metric = PerformanceMetric(
            name='cpu_usage',
            value=75.5,
            unit='%',
            timestamp=time.time()
        )
        
        assert metric.name == 'cpu_usage'
        assert metric.value == 75.5
        assert metric.unit == '%'
        assert metric.timestamp > 0
        
    def test_system_metrics_creation(self):
        """测试系统指标创建"""
        metrics = SystemMetrics(
            cpu_usage=80.0,
            memory_usage=1024,
            disk_usage=50.0,
            network_io={'bytes_sent': 1000, 'bytes_recv': 2000},
            timestamp=time.time()
        )
        
        assert metrics.cpu_usage == 80.0
        assert metrics.memory_usage == 1024
        assert metrics.network_io['bytes_sent'] == 1000
        
    def test_performance_timer(self):
        """测试性能计时器"""
        timer = PerformanceTimer('test_operation')
        
        # 测试上下文管理器
        with timer:
            time.sleep(0.1)
            
        assert timer.elapsed_time > 0.09
        assert timer.elapsed_time < 0.2
        
        # 测试手动计时
        timer.start()
        time.sleep(0.05)
        timer.stop()
        
        assert timer.elapsed_time > 0.04
        
    def test_metric_collector(self):
        """测试指标收集器"""
        collector = MetricCollector('test_collector')
        
        # 添加指标
        collector.add_metric('metric1', 100)
        collector.add_metric('metric2', 200, unit='MB')
        
        # 获取指标
        metrics = collector.get_metrics()
        
        assert len(metrics) == 2
        assert metrics[0].name == 'metric1'
        assert metrics[0].value == 100
        assert metrics[1].unit == 'MB'
        
    def test_system_metric_collector(self):
        """测试系统指标收集器"""
        collector = SystemMetricCollector()
        
        # 收集系统指标
        metrics = collector.collect()
        
        assert isinstance(metrics, SystemMetrics)
        assert metrics.cpu_usage >= 0
        assert metrics.memory_usage > 0
        assert metrics.disk_usage >= 0
        
    def test_application_metric_collector(self):
        """测试应用指标收集器"""
        collector = ApplicationMetricCollector()
        
        # 添加应用指标
        collector.add_counter('requests_total', 1)
        collector.add_gauge('active_connections', 10)
        collector.add_histogram('response_time', 0.5)
        
        # 收集指标
        metrics = collector.collect()
        
        assert len(metrics) >= 3
        
    def test_performance_monitor_initialization(self):
        """测试性能监控器初始化"""
        monitor = PerformanceMonitor()
        
        assert monitor.collectors == []
        assert monitor.metrics_history == []
        assert monitor.is_running == False
        
    def test_performance_monitor_collectors(self):
        """测试性能监控器收集器管理"""
        monitor = PerformanceMonitor()
        
        # 添加收集器
        system_collector = SystemMetricCollector()
        app_collector = ApplicationMetricCollector()
        
        monitor.add_collector(system_collector)
        monitor.add_collector(app_collector)
        
        assert len(monitor.collectors) == 2
        
        # 移除收集器
        monitor.remove_collector(system_collector)
        assert len(monitor.collectors) == 1
        
    def test_performance_monitor_collection(self):
        """测试性能监控器数据收集"""
        monitor = PerformanceMonitor()
        
        # 添加收集器
        system_collector = SystemMetricCollector()
        monitor.add_collector(system_collector)
        
        # 收集一次数据
        monitor.collect_once()
        
        assert len(monitor.metrics_history) > 0
        
    def test_performance_monitor_threading(self):
        """测试性能监控器线程运行"""
        monitor = PerformanceMonitor()
        
        # 添加收集器
        system_collector = SystemMetricCollector()
        monitor.add_collector(system_collector)
        
        # 启动监控
        monitor.start(interval=0.1)
        assert monitor.is_running == True
        
        # 等待收集一些数据
        time.sleep(0.3)
        
        # 停止监控
        monitor.stop()
        assert monitor.is_running == False
        
        # 验证收集了数据
        assert len(monitor.metrics_history) > 0
        
    def test_performance_monitor_alerts(self):
        """测试性能监控器报警"""
        monitor = PerformanceMonitor()
        
        # 设置报警规则
        monitor.add_alert_rule('cpu_usage', threshold=90.0, operator='>')
        monitor.add_alert_rule('memory_usage', threshold=1000, operator='>')
        
        # 模拟高CPU使用率
        high_cpu_metrics = SystemMetrics(
            cpu_usage=95.0,
            memory_usage=500,
            disk_usage=50.0,
            network_io={},
            timestamp=time.time()
        )
        
        alerts = monitor.check_alerts([high_cpu_metrics])
        
        assert len(alerts) == 1
        assert alerts[0]['metric'] == 'cpu_usage'
        assert alerts[0]['value'] == 95.0
        
    def test_performance_monitor_statistics(self):
        """测试性能监控器统计"""
        monitor = PerformanceMonitor()
        
        # 添加一些历史数据
        for i in range(10):
            metrics = SystemMetrics(
                cpu_usage=50.0 + i,
                memory_usage=1000 + i * 10,
                disk_usage=30.0,
                network_io={},
                timestamp=time.time()
            )
            monitor.metrics_history.append(metrics)
            
        # 获取统计信息
        stats = monitor.get_statistics()
        
        assert 'cpu_usage' in stats
        assert 'memory_usage' in stats
        assert stats['cpu_usage']['avg'] > 50.0
        assert stats['cpu_usage']['max'] == 59.0
        
    def test_performance_monitor_export(self):
        """测试性能监控器数据导出"""
        monitor = PerformanceMonitor()
        
        # 添加一些数据
        metrics = SystemMetrics(
            cpu_usage=75.0,
            memory_usage=1024,
            disk_usage=50.0,
            network_io={},
            timestamp=time.time()
        )
        monitor.metrics_history.append(metrics)
        
        # 导出数据
        exported_data = monitor.export_data()
        
        assert 'metrics_history' in exported_data
        assert 'statistics' in exported_data
        assert len(exported_data['metrics_history']) == 1
        
    def test_global_performance_monitor(self):
        """测试全局性能监控器"""
        monitor1 = get_performance_monitor()
        monitor2 = get_performance_monitor()
        
        # 应该是同一个实例
        assert monitor1 is monitor2

class TestMathUtils:
    """数学工具测试类"""
    
    def test_point2d_creation(self):
        """测试2D点创建"""
        point = Point2D(x=3.0, y=4.0)
        
        assert point.x == 3.0
        assert point.y == 4.0
        
    def test_point2d_operations(self):
        """测试2D点运算"""
        point1 = Point2D(x=1.0, y=2.0)
        point2 = Point2D(x=3.0, y=4.0)
        
        # 距离计算
        distance = point1.distance_to(point2)
        assert abs(distance - math.sqrt(8)) < 0.001
        
        # 向量运算
        vector = point2 - point1
        assert vector.x == 2.0
        assert vector.y == 2.0
        
        sum_point = point1 + point2
        assert sum_point.x == 4.0
        assert sum_point.y == 6.0
        
    def test_pose2d_creation(self):
        """测试2D位姿创建"""
        pose = Pose2D(x=1.0, y=2.0, theta=0.5)
        
        assert pose.x == 1.0
        assert pose.y == 2.0
        assert pose.theta == 0.5
        
    def test_pose2d_transformations(self):
        """测试2D位姿变换"""
        pose = Pose2D(x=1.0, y=2.0, theta=math.pi/2)
        
        # 局部到全局坐标变换
        local_point = Point2D(x=1.0, y=0.0)
        global_point = pose.transform_to_global(local_point)
        
        # 旋转90度后，局部x轴变成全局y轴
        assert abs(global_point.x - 1.0) < 0.001
        assert abs(global_point.y - 3.0) < 0.001
        
    def test_angle_utils(self):
        """测试角度工具"""
        # 角度归一化
        normalized = AngleUtils.normalize_angle(3 * math.pi)
        assert abs(normalized - math.pi) < 0.001
        
        # 角度差计算
        diff = AngleUtils.angle_difference(0.1, 2 * math.pi - 0.1)
        assert abs(diff - 0.2) < 0.001
        
        # 度数转弧度
        radians = AngleUtils.degrees_to_radians(180)
        assert abs(radians - math.pi) < 0.001
        
        # 弧度转度数
        degrees = AngleUtils.radians_to_degrees(math.pi)
        assert abs(degrees - 180) < 0.001
        
    def test_geometry_utils(self):
        """测试几何工具"""
        # 点到线段距离
        line_start = Point2D(x=0.0, y=0.0)
        line_end = Point2D(x=5.0, y=0.0)
        point = Point2D(x=2.5, y=3.0)
        
        distance = GeometryUtils.point_to_line_distance(point, line_start, line_end)
        assert abs(distance - 3.0) < 0.001
        
        # 线段交点
        line1_start = Point2D(x=0.0, y=0.0)
        line1_end = Point2D(x=2.0, y=2.0)
        line2_start = Point2D(x=0.0, y=2.0)
        line2_end = Point2D(x=2.0, y=0.0)
        
        intersection = GeometryUtils.line_intersection(line1_start, line1_end, line2_start, line2_end)
        assert intersection is not None
        assert abs(intersection.x - 1.0) < 0.001
        assert abs(intersection.y - 1.0) < 0.001
        
        # 多边形面积
        polygon = [
            Point2D(x=0.0, y=0.0),
            Point2D(x=2.0, y=0.0),
            Point2D(x=2.0, y=2.0),
            Point2D(x=0.0, y=2.0)
        ]
        
        area = GeometryUtils.polygon_area(polygon)
        assert abs(area - 4.0) < 0.001
        
    def test_filter_utils(self):
        """测试滤波工具"""
        # 低通滤波
        data = [1.0, 2.0, 3.0, 2.0, 1.0]
        filtered = FilterUtils.low_pass_filter(data, alpha=0.5)
        
        assert len(filtered) == len(data)
        assert filtered[0] == data[0]  # 第一个值不变
        
        # 中值滤波
        noisy_data = [1.0, 10.0, 2.0, 3.0, 15.0, 4.0]
        median_filtered = FilterUtils.median_filter(noisy_data, window_size=3)
        
        assert len(median_filtered) == len(noisy_data)
        
        # 高斯滤波
        gaussian_filtered = FilterUtils.gaussian_filter(data, sigma=1.0)
        assert len(gaussian_filtered) == len(data)
        
    def test_interpolation_utils(self):
        """测试插值工具"""
        # 线性插值
        result = InterpolationUtils.linear_interpolate(0.0, 10.0, 0.5)
        assert result == 5.0
        
        # 双线性插值
        result = InterpolationUtils.bilinear_interpolate(0.0, 1.0, 2.0, 3.0, 0.5, 0.5)
        assert result == 1.5
        
        # 样条插值
        x_points = [0.0, 1.0, 2.0, 3.0]
        y_points = [0.0, 1.0, 4.0, 9.0]
        
        interpolated = InterpolationUtils.spline_interpolate(x_points, y_points, [0.5, 1.5, 2.5])
        assert len(interpolated) == 3
        
    def test_statistics_utils(self):
        """测试统计工具"""
        data = [1.0, 2.0, 3.0, 4.0, 5.0]
        
        # 基本统计
        mean = StatisticsUtils.mean(data)
        assert mean == 3.0
        
        variance = StatisticsUtils.variance(data)
        assert abs(variance - 2.0) < 0.001
        
        std_dev = StatisticsUtils.standard_deviation(data)
        assert abs(std_dev - math.sqrt(2.0)) < 0.001
        
        # 移动平均
        moving_avg = StatisticsUtils.moving_average(data, window_size=3)
        assert len(moving_avg) == len(data) - 2
        
        # 异常值检测
        data_with_outlier = [1.0, 2.0, 3.0, 4.0, 100.0]
        outliers = StatisticsUtils.detect_outliers(data_with_outlier, threshold=2.0)
        assert 100.0 in outliers
        
    def test_kalman_filter(self):
        """测试卡尔曼滤波器"""
        # 创建1D卡尔曼滤波器
        kf = KalmanFilter(state_dim=2, measurement_dim=1)
        
        # 设置初始状态
        kf.set_initial_state([0.0, 0.0], [[1.0, 0.0], [0.0, 1.0]])
        
        # 设置系统模型
        kf.set_system_model(
            [[1.0, 1.0], [0.0, 1.0]],  # 状态转移矩阵
            [[0.1, 0.0], [0.0, 0.1]]   # 过程噪声协方差
        )
        
        # 设置观测模型
        kf.set_measurement_model(
            [[1.0, 0.0]],  # 观测矩阵
            [[0.5]]        # 观测噪声协方差
        )
        
        # 进行预测和更新
        kf.predict()
        kf.update([1.0])
        
        state = kf.get_state()
        assert len(state) == 2
        
    def test_moving_average_filter(self):
        """测试移动平均滤波器"""
        ma_filter = MovingAverageFilter(window_size=3)
        
        # 添加数据点
        results = []
        for value in [1.0, 2.0, 3.0, 4.0, 5.0]:
            result = ma_filter.update(value)
            results.append(result)
            
        # 前两个值应该是原值（窗口未满）
        assert results[0] == 1.0
        assert results[1] == 1.5  # (1+2)/2
        assert results[2] == 2.0  # (1+2+3)/3
        assert results[3] == 3.0  # (2+3+4)/3
        
    def test_low_pass_filter(self):
        """测试低通滤波器"""
        lp_filter = LowPassFilter(alpha=0.5)
        
        # 添加数据点
        results = []
        for value in [1.0, 2.0, 3.0, 4.0, 5.0]:
            result = lp_filter.update(value)
            results.append(result)
            
        # 第一个值应该是原值
        assert results[0] == 1.0
        
        # 后续值应该是滤波后的结果
        assert results[1] == 1.5  # 0.5*1 + 0.5*2
        
    def test_coordinate_transformations(self):
        """测试坐标变换"""
        # 极坐标到直角坐标
        x, y = GeometryUtils.polar_to_cartesian(5.0, math.pi/4)
        expected_x = 5.0 * math.cos(math.pi/4)
        expected_y = 5.0 * math.sin(math.pi/4)
        
        assert abs(x - expected_x) < 0.001
        assert abs(y - expected_y) < 0.001
        
        # 直角坐标到极坐标
        r, theta = GeometryUtils.cartesian_to_polar(x, y)
        
        assert abs(r - 5.0) < 0.001
        assert abs(theta - math.pi/4) < 0.001
        
    def test_curve_fitting(self):
        """测试曲线拟合"""
        # 生成测试数据
        x_data = [0.0, 1.0, 2.0, 3.0, 4.0]
        y_data = [0.0, 1.0, 4.0, 9.0, 16.0]  # y = x^2
        
        # 多项式拟合
        coefficients = GeometryUtils.polynomial_fit(x_data, y_data, degree=2)
        
        # 验证拟合结果
        assert len(coefficients) == 3
        assert abs(coefficients[2] - 1.0) < 0.1  # x^2的系数应该接近1
        
    def test_numerical_integration(self):
        """测试数值积分"""
        # 简单函数积分
        def f(x):
            return x * x
            
        # 使用梯形法则
        result = GeometryUtils.trapezoidal_integration(f, 0.0, 2.0, n=100)
        expected = 8.0 / 3.0  # x^2从0到2的积分
        
        assert abs(result - expected) < 0.01
        
    def test_optimization_algorithms(self):
        """测试优化算法"""
        # 简单的二次函数优化
        def objective(x):
            return (x - 2.0) ** 2 + 1.0
            
        # 梯度下降
        result = GeometryUtils.gradient_descent(objective, initial_x=0.0, learning_rate=0.1, iterations=100)
        
        # 最优解应该接近x=2
        assert abs(result - 2.0) < 0.1

# 集成测试
class TestUtilsIntegration:
    """工具模块集成测试"""
    
    def test_config_and_logging_integration(self):
        """测试配置和日志集成"""
        # 创建临时配置文件
        temp_dir = tempfile.mkdtemp()
        config_file = os.path.join(temp_dir, 'config.json')
        log_file = os.path.join(temp_dir, 'app.log')
        
        try:
            # 创建配置管理器
            config_manager = ConfigManager(config_file)
            
            # 设置日志配置
            config_manager.set('logging.level', 'INFO')
            config_manager.set('logging.file', log_file)
            
            # 创建日志管理器
            log_manager = LogManager(
                log_file=config_manager.get('logging.file'),
                level=config_manager.get('logging.level')
            )
            
            # 测试日志记录
            log_manager.info('Configuration loaded successfully')
            
            # 验证日志文件
            assert os.path.exists(log_file)
            
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
            
    def test_performance_monitoring_with_math_utils(self):
        """测试性能监控与数学工具集成"""
        monitor = PerformanceMonitor()
        
        # 监控数学运算性能
        with PerformanceTimer('math_operations') as timer:
            # 执行一些数学运算
            points = [Point2D(x=i, y=i*2) for i in range(1000)]
            
            # 计算距离
            distances = []
            for i in range(len(points)-1):
                distance = points[i].distance_to(points[i+1])
                distances.append(distance)
                
            # 统计分析
            mean_distance = StatisticsUtils.mean(distances)
            std_distance = StatisticsUtils.standard_deviation(distances)
            
        # 验证性能监控
        assert timer.elapsed_time > 0
        assert mean_distance > 0
        assert std_distance >= 0
        
    def test_full_utils_workflow(self):
        """测试完整工具流程"""
        temp_dir = tempfile.mkdtemp()
        
        try:
            # 1. 配置管理
            config_file = os.path.join(temp_dir, 'config.json')
            config_manager = ConfigManager(config_file)
            
            # 2. 日志管理
            log_file = os.path.join(temp_dir, 'workflow.log')
            log_manager = LogManager(log_file=log_file)
            
            # 3. 性能监控
            perf_monitor = PerformanceMonitor()
            system_collector = SystemMetricCollector()
            perf_monitor.add_collector(system_collector)
            
            # 4. 数学计算
            log_manager.info('Starting mathematical computations')
            
            with PerformanceTimer('computation_workflow') as timer:
                # 生成路径点
                path_points = []
                for i in range(100):
                    angle = 2 * math.pi * i / 100
                    x = 5 * math.cos(angle)
                    y = 5 * math.sin(angle)
                    path_points.append(Point2D(x=x, y=y))
                    
                # 计算路径长度
                total_length = 0.0
                for i in range(len(path_points)-1):
                    segment_length = path_points[i].distance_to(path_points[i+1])
                    total_length += segment_length
                    
                # 应用滤波
                x_coords = [p.x for p in path_points]
                y_coords = [p.y for p in path_points]
                
                filtered_x = FilterUtils.low_pass_filter(x_coords, alpha=0.8)
                filtered_y = FilterUtils.low_pass_filter(y_coords, alpha=0.8)
                
                # 统计分析
                x_stats = {
                    'mean': StatisticsUtils.mean(filtered_x),
                    'std': StatisticsUtils.standard_deviation(filtered_x)
                }
                
            # 5. 记录结果
            log_manager.info(f'Computation completed in {timer.elapsed_time:.3f}s')
            log_manager.info(f'Total path length: {total_length:.2f}')
            log_manager.info(f'X coordinate stats: {x_stats}')
            
            # 6. 收集性能数据
            perf_monitor.collect_once()
            
            # 7. 保存配置
            config_manager.set('workflow.last_run', time.time())
            config_manager.set('workflow.path_length', total_length)
            config_manager.save()
            
            # 验证工作流程
            assert timer.elapsed_time > 0
            assert total_length > 0
            assert len(perf_monitor.metrics_history) > 0
            assert os.path.exists(log_file)
            assert os.path.exists(config_file)
            
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == '__main__':
    # 运行测试
    pytest.main([__file__, '-v'])