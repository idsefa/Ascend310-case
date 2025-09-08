#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B性能监控模块
提供系统资源监控、性能分析和优化建议
"""

import os
import sys
import time
import psutil
import threading
from typing import Dict, List, Optional, Callable, Any
from collections import deque, defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import json
from loguru import logger
import statistics

try:
    import acl
    ACL_AVAILABLE = True
except ImportError:
    ACL_AVAILABLE = False

@dataclass
class PerformanceMetrics:
    """
    性能指标数据类
    """
    timestamp: float
    cpu_usage: float
    memory_usage: float
    memory_total: int
    memory_available: int
    disk_usage: float
    disk_read_speed: float
    disk_write_speed: float
    network_sent: int
    network_recv: int
    gpu_usage: float = 0.0
    gpu_memory_usage: float = 0.0
    gpu_memory_total: int = 0
    ascend_device_usage: float = 0.0
    ascend_memory_usage: float = 0.0
    ascend_memory_total: int = 0
    inference_count: int = 0
    inference_latency: float = 0.0
    throughput: float = 0.0

class PerformanceMonitor:
    """
    性能监控器
    监控系统资源使用情况和AI推理性能
    """
    
    def __init__(self, config: Dict):
        """
        初始化性能监控器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.monitor_config = config.get('performance', {})
        self.ascend_config = config.get('ascend', {})
        
        # 监控参数
        self.monitor_interval = self.monitor_config.get('monitor_interval', 1.0)  # 监控间隔(秒)
        self.history_size = self.monitor_config.get('history_size', 1000)  # 历史数据大小
        self.alert_thresholds = self.monitor_config.get('alert_thresholds', {})
        
        # 数据存储
        self.metrics_history = deque(maxlen=self.history_size)
        self.alert_callbacks = []
        self.inference_stats = defaultdict(list)
        
        # 监控状态
        self.monitoring = False
        self.monitor_thread = None
        self.last_disk_io = None
        self.last_network_io = None
        
        # 昇腾设备信息
        self.device_id = self.ascend_config.get('device_id', 0)
        self.ascend_available = ACL_AVAILABLE
        
        # 性能统计
        self.performance_stats = {
            'total_inferences': 0,
            'total_inference_time': 0.0,
            'average_latency': 0.0,
            'peak_throughput': 0.0,
            'error_count': 0
        }
        
        logger.info(f"性能监控器初始化完成，监控间隔: {self.monitor_interval}秒")
    
    def start_monitoring(self):
        """
        开始性能监控
        """
        if self.monitoring:
            logger.warning("性能监控已在运行")
            return
        
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        
        logger.info("性能监控已启动")
    
    def stop_monitoring(self):
        """
        停止性能监控
        """
        self.monitoring = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5.0)
        
        logger.info("性能监控已停止")
    
    def _monitor_loop(self):
        """
        监控循环
        """
        while self.monitoring:
            try:
                metrics = self._collect_metrics()
                self.metrics_history.append(metrics)
                
                # 检查告警
                self._check_alerts(metrics)
                
                time.sleep(self.monitor_interval)
                
            except Exception as e:
                logger.error(f"性能监控错误: {e}")
                time.sleep(self.monitor_interval)
    
    def _collect_metrics(self) -> PerformanceMetrics:
        """
        收集性能指标
        
        Returns:
            性能指标对象
        """
        timestamp = time.time()
        
        # CPU和内存信息
        cpu_usage = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        
        # 磁盘信息
        disk_usage = psutil.disk_usage('/').percent
        disk_io = psutil.disk_io_counters()
        disk_read_speed, disk_write_speed = self._calculate_disk_speed(disk_io)
        
        # 网络信息
        network_io = psutil.net_io_counters()
        network_sent = network_io.bytes_sent
        network_recv = network_io.bytes_recv
        
        # GPU信息（如果可用）
        gpu_usage, gpu_memory_usage, gpu_memory_total = self._get_gpu_info()
        
        # 昇腾设备信息
        ascend_usage, ascend_memory_usage, ascend_memory_total = self._get_ascend_info()
        
        # 推理性能信息
        inference_count = self.performance_stats['total_inferences']
        inference_latency = self.performance_stats['average_latency']
        throughput = self._calculate_throughput()
        
        return PerformanceMetrics(
            timestamp=timestamp,
            cpu_usage=cpu_usage,
            memory_usage=memory.percent,
            memory_total=memory.total,
            memory_available=memory.available,
            disk_usage=disk_usage,
            disk_read_speed=disk_read_speed,
            disk_write_speed=disk_write_speed,
            network_sent=network_sent,
            network_recv=network_recv,
            gpu_usage=gpu_usage,
            gpu_memory_usage=gpu_memory_usage,
            gpu_memory_total=gpu_memory_total,
            ascend_device_usage=ascend_usage,
            ascend_memory_usage=ascend_memory_usage,
            ascend_memory_total=ascend_memory_total,
            inference_count=inference_count,
            inference_latency=inference_latency,
            throughput=throughput
        )
    
    def _calculate_disk_speed(self, current_io) -> tuple:
        """
        计算磁盘读写速度
        
        Args:
            current_io: 当前磁盘IO统计
        
        Returns:
            (读速度, 写速度) MB/s
        """
        if self.last_disk_io is None:
            self.last_disk_io = (current_io, time.time())
            return 0.0, 0.0
        
        last_io, last_time = self.last_disk_io
        current_time = time.time()
        time_diff = current_time - last_time
        
        if time_diff <= 0:
            return 0.0, 0.0
        
        read_speed = (current_io.read_bytes - last_io.read_bytes) / time_diff / 1024 / 1024
        write_speed = (current_io.write_bytes - last_io.write_bytes) / time_diff / 1024 / 1024
        
        self.last_disk_io = (current_io, current_time)
        
        return max(0, read_speed), max(0, write_speed)
    
    def _get_gpu_info(self) -> tuple:
        """
        获取GPU信息
        
        Returns:
            (GPU使用率, GPU内存使用率, GPU总内存)
        """
        try:
            import pynvml
            pynvml.nvmlInit()
            
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            
            # GPU使用率
            utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_usage = utilization.gpu
            
            # GPU内存信息
            memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpu_memory_usage = (memory_info.used / memory_info.total) * 100
            gpu_memory_total = memory_info.total
            
            return gpu_usage, gpu_memory_usage, gpu_memory_total
            
        except Exception:
            return 0.0, 0.0, 0
    
    def _get_ascend_info(self) -> tuple:
        """
        获取昇腾设备信息
        
        Returns:
            (设备使用率, 内存使用率, 总内存)
        """
        if not self.ascend_available:
            return 0.0, 0.0, 0
        
        try:
            # 获取设备内存信息
            free_memory, total_memory, ret = acl.rt.get_mem_info(acl.rt.ACL_HBM_MEM)
            if ret == 0:
                used_memory = total_memory - free_memory
                memory_usage = (used_memory / total_memory) * 100 if total_memory > 0 else 0
                return 0.0, memory_usage, total_memory  # 设备使用率暂时返回0
            
        except Exception as e:
            logger.debug(f"获取昇腾设备信息失败: {e}")
        
        return 0.0, 0.0, 0
    
    def _calculate_throughput(self) -> float:
        """
        计算推理吞吐量
        
        Returns:
            吞吐量 (推理次数/秒)
        """
        if len(self.metrics_history) < 2:
            return 0.0
        
        # 计算最近一段时间的吞吐量
        recent_metrics = list(self.metrics_history)[-10:]  # 最近10个数据点
        if len(recent_metrics) < 2:
            return 0.0
        
        time_span = recent_metrics[-1].timestamp - recent_metrics[0].timestamp
        inference_diff = recent_metrics[-1].inference_count - recent_metrics[0].inference_count
        
        if time_span > 0:
            return inference_diff / time_span
        
        return 0.0
    
    def _check_alerts(self, metrics: PerformanceMetrics):
        """
        检查告警条件
        
        Args:
            metrics: 性能指标
        """
        alerts = []
        
        # CPU使用率告警
        cpu_threshold = self.alert_thresholds.get('cpu_usage', 80)
        if metrics.cpu_usage > cpu_threshold:
            alerts.append({
                'type': 'cpu_high',
                'message': f'CPU使用率过高: {metrics.cpu_usage:.1f}%',
                'value': metrics.cpu_usage,
                'threshold': cpu_threshold
            })
        
        # 内存使用率告警
        memory_threshold = self.alert_thresholds.get('memory_usage', 85)
        if metrics.memory_usage > memory_threshold:
            alerts.append({
                'type': 'memory_high',
                'message': f'内存使用率过高: {metrics.memory_usage:.1f}%',
                'value': metrics.memory_usage,
                'threshold': memory_threshold
            })
        
        # 磁盘使用率告警
        disk_threshold = self.alert_thresholds.get('disk_usage', 90)
        if metrics.disk_usage > disk_threshold:
            alerts.append({
                'type': 'disk_high',
                'message': f'磁盘使用率过高: {metrics.disk_usage:.1f}%',
                'value': metrics.disk_usage,
                'threshold': disk_threshold
            })
        
        # 推理延迟告警
        latency_threshold = self.alert_thresholds.get('inference_latency', 1000)  # 毫秒
        if metrics.inference_latency > latency_threshold:
            alerts.append({
                'type': 'latency_high',
                'message': f'推理延迟过高: {metrics.inference_latency:.1f}ms',
                'value': metrics.inference_latency,
                'threshold': latency_threshold
            })
        
        # 触发告警回调
        for alert in alerts:
            self._trigger_alert(alert)
    
    def _trigger_alert(self, alert: Dict):
        """
        触发告警
        
        Args:
            alert: 告警信息
        """
        logger.warning(f"性能告警: {alert['message']}")
        
        # 调用注册的告警回调函数
        for callback in self.alert_callbacks:
            try:
                callback(alert)
            except Exception as e:
                logger.error(f"告警回调执行失败: {e}")
    
    def add_alert_callback(self, callback: Callable[[Dict], None]):
        """
        添加告警回调函数
        
        Args:
            callback: 回调函数
        """
        self.alert_callbacks.append(callback)
    
    def record_inference(self, model_name: str, latency: float, success: bool = True):
        """
        记录推理性能
        
        Args:
            model_name: 模型名称
            latency: 推理延迟(毫秒)
            success: 是否成功
        """
        self.inference_stats[model_name].append({
            'timestamp': time.time(),
            'latency': latency,
            'success': success
        })
        
        # 更新全局统计
        if success:
            self.performance_stats['total_inferences'] += 1
            self.performance_stats['total_inference_time'] += latency
            self.performance_stats['average_latency'] = (
                self.performance_stats['total_inference_time'] / 
                self.performance_stats['total_inferences']
            )
        else:
            self.performance_stats['error_count'] += 1
        
        # 更新峰值吞吐量
        current_throughput = self._calculate_throughput()
        if current_throughput > self.performance_stats['peak_throughput']:
            self.performance_stats['peak_throughput'] = current_throughput
    
    def get_current_metrics(self) -> Optional[PerformanceMetrics]:
        """
        获取当前性能指标
        
        Returns:
            当前性能指标
        """
        if self.metrics_history:
            return self.metrics_history[-1]
        return None
    
    def get_metrics_history(self, duration_minutes: int = 60) -> List[PerformanceMetrics]:
        """
        获取历史性能指标
        
        Args:
            duration_minutes: 时间范围(分钟)
        
        Returns:
            历史性能指标列表
        """
        if not self.metrics_history:
            return []
        
        cutoff_time = time.time() - (duration_minutes * 60)
        return [m for m in self.metrics_history if m.timestamp >= cutoff_time]
    
    def get_performance_summary(self) -> Dict:
        """
        获取性能摘要
        
        Returns:
            性能摘要字典
        """
        if not self.metrics_history:
            return {}
        
        recent_metrics = self.get_metrics_history(60)  # 最近1小时
        
        if not recent_metrics:
            return {}
        
        # 计算统计信息
        cpu_values = [m.cpu_usage for m in recent_metrics]
        memory_values = [m.memory_usage for m in recent_metrics]
        latency_values = [m.inference_latency for m in recent_metrics if m.inference_latency > 0]
        
        summary = {
            'monitoring_duration': len(recent_metrics) * self.monitor_interval / 60,  # 分钟
            'cpu_usage': {
                'average': statistics.mean(cpu_values) if cpu_values else 0,
                'max': max(cpu_values) if cpu_values else 0,
                'min': min(cpu_values) if cpu_values else 0
            },
            'memory_usage': {
                'average': statistics.mean(memory_values) if memory_values else 0,
                'max': max(memory_values) if memory_values else 0,
                'min': min(memory_values) if memory_values else 0
            },
            'inference_performance': {
                'total_inferences': self.performance_stats['total_inferences'],
                'average_latency': self.performance_stats['average_latency'],
                'peak_throughput': self.performance_stats['peak_throughput'],
                'error_rate': (
                    self.performance_stats['error_count'] / 
                    max(1, self.performance_stats['total_inferences'] + self.performance_stats['error_count'])
                ) * 100
            }
        }
        
        if latency_values:
            summary['inference_performance'].update({
                'latency_p50': statistics.median(latency_values),
                'latency_p95': self._percentile(latency_values, 95),
                'latency_p99': self._percentile(latency_values, 99)
            })
        
        return summary
    
    def _percentile(self, data: List[float], percentile: float) -> float:
        """
        计算百分位数
        
        Args:
            data: 数据列表
            percentile: 百分位数
        
        Returns:
            百分位数值
        """
        if not data:
            return 0.0
        
        sorted_data = sorted(data)
        index = (percentile / 100) * (len(sorted_data) - 1)
        
        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower = sorted_data[int(index)]
            upper = sorted_data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))
    
    def get_model_performance(self, model_name: str) -> Dict:
        """
        获取特定模型的性能统计
        
        Args:
            model_name: 模型名称
        
        Returns:
            模型性能统计
        """
        if model_name not in self.inference_stats:
            return {}
        
        stats = self.inference_stats[model_name]
        recent_stats = [s for s in stats if time.time() - s['timestamp'] <= 3600]  # 最近1小时
        
        if not recent_stats:
            return {}
        
        latencies = [s['latency'] for s in recent_stats if s['success']]
        success_count = sum(1 for s in recent_stats if s['success'])
        total_count = len(recent_stats)
        
        performance = {
            'model_name': model_name,
            'total_inferences': total_count,
            'success_count': success_count,
            'error_count': total_count - success_count,
            'success_rate': (success_count / total_count) * 100 if total_count > 0 else 0
        }
        
        if latencies:
            performance.update({
                'average_latency': statistics.mean(latencies),
                'min_latency': min(latencies),
                'max_latency': max(latencies),
                'median_latency': statistics.median(latencies)
            })
        
        return performance
    
    def export_metrics(self, file_path: str, format: str = 'json'):
        """
        导出性能指标
        
        Args:
            file_path: 文件路径
            format: 导出格式 ('json', 'csv')
        """
        try:
            if format.lower() == 'json':
                data = {
                    'export_time': datetime.now().isoformat(),
                    'performance_summary': self.get_performance_summary(),
                    'metrics_history': [asdict(m) for m in self.metrics_history]
                }
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            
            elif format.lower() == 'csv':
                import csv
                
                with open(file_path, 'w', newline='', encoding='utf-8') as f:
                    if self.metrics_history:
                        writer = csv.DictWriter(f, fieldnames=asdict(self.metrics_history[0]).keys())
                        writer.writeheader()
                        for metrics in self.metrics_history:
                            writer.writerow(asdict(metrics))
            
            logger.info(f"性能指标已导出到: {file_path}")
            
        except Exception as e:
            logger.error(f"导出性能指标失败: {e}")
    
    def reset_stats(self):
        """
        重置性能统计
        """
        self.performance_stats = {
            'total_inferences': 0,
            'total_inference_time': 0.0,
            'average_latency': 0.0,
            'peak_throughput': 0.0,
            'error_count': 0
        }
        self.inference_stats.clear()
        logger.info("性能统计已重置")

# 全局监控器实例
_monitor = None

def get_monitor(config: Dict = None) -> PerformanceMonitor:
    """
    获取全局监控器实例
    
    Args:
        config: 配置字典
    
    Returns:
        监控器实例
    """
    global _monitor
    if _monitor is None and config is not None:
        _monitor = PerformanceMonitor(config)
    return _monitor

def initialize_monitor(config: Dict) -> bool:
    """
    初始化全局监控器
    
    Args:
        config: 配置字典
    
    Returns:
        是否初始化成功
    """
    try:
        global _monitor
        _monitor = PerformanceMonitor(config)
        return True
    except Exception as e:
        logger.error(f"初始化监控器失败: {e}")
        return False