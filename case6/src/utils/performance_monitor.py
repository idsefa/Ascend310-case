#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能监控模块
监控系统性能指标，包括CPU、内存、处理时间等
"""

import time
import psutil
import threading
import numpy as np
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from collections import deque, defaultdict
from loguru import logger
import json
from pathlib import Path

@dataclass
class PerformanceMetric:
    """性能指标类"""
    name: str
    value: float
    unit: str
    timestamp: float = field(default_factory=time.time)
    category: str = "general"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'value': self.value,
            'unit': self.unit,
            'timestamp': self.timestamp,
            'category': self.category
        }

@dataclass
class SystemMetrics:
    """系统指标类"""
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_used_mb: float = 0.0
    memory_available_mb: float = 0.0
    disk_usage_percent: float = 0.0
    network_bytes_sent: int = 0
    network_bytes_recv: int = 0
    process_count: int = 0
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'cpu_percent': self.cpu_percent,
            'memory_percent': self.memory_percent,
            'memory_used_mb': self.memory_used_mb,
            'memory_available_mb': self.memory_available_mb,
            'disk_usage_percent': self.disk_usage_percent,
            'network_bytes_sent': self.network_bytes_sent,
            'network_bytes_recv': self.network_bytes_recv,
            'process_count': self.process_count,
            'timestamp': self.timestamp
        }

class PerformanceTimer:
    """性能计时器"""
    
    def __init__(self, name: str, monitor: Optional['PerformanceMonitor'] = None):
        self.name = name
        self.monitor = monitor
        self.start_time = None
        self.end_time = None
        self.context_data = {}
        
    def __enter__(self):
        self.start_time = time.time()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
        duration = self.end_time - self.start_time
        
        if self.monitor:
            self.monitor.record_timing(self.name, duration, **self.context_data)
            
        # 记录异常信息
        if exc_type:
            self.context_data['exception'] = str(exc_val)
            if self.monitor:
                self.monitor.record_error(self.name, str(exc_val))
                
    def add_context(self, **kwargs):
        """添加上下文数据"""
        self.context_data.update(kwargs)
        
    def get_duration(self) -> Optional[float]:
        """获取持续时间"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return None

class MetricCollector:
    """指标收集器基类"""
    
    def __init__(self, name: str):
        self.name = name
        self.enabled = True
        
    def collect(self) -> List[PerformanceMetric]:
        """收集指标"""
        raise NotImplementedError
        
    def enable(self):
        """启用收集器"""
        self.enabled = True
        
    def disable(self):
        """禁用收集器"""
        self.enabled = False

class SystemMetricCollector(MetricCollector):
    """系统指标收集器"""
    
    def __init__(self):
        super().__init__("system")
        self.last_network_stats = None
        
    def collect(self) -> List[PerformanceMetric]:
        """收集系统指标"""
        if not self.enabled:
            return []
            
        metrics = []
        current_time = time.time()
        
        try:
            # CPU使用率
            cpu_percent = psutil.cpu_percent(interval=None)
            metrics.append(PerformanceMetric(
                "cpu_usage", cpu_percent, "%", current_time, "system"
            ))
            
            # 内存使用情况
            memory = psutil.virtual_memory()
            metrics.extend([
                PerformanceMetric(
                    "memory_usage", memory.percent, "%", current_time, "system"
                ),
                PerformanceMetric(
                    "memory_used", memory.used / 1024 / 1024, "MB", current_time, "system"
                ),
                PerformanceMetric(
                    "memory_available", memory.available / 1024 / 1024, "MB", current_time, "system"
                )
            ])
            
            # 磁盘使用情况
            disk = psutil.disk_usage('/')
            metrics.append(PerformanceMetric(
                "disk_usage", (disk.used / disk.total) * 100, "%", current_time, "system"
            ))
            
            # 网络统计
            network = psutil.net_io_counters()
            if self.last_network_stats:
                bytes_sent_rate = (network.bytes_sent - self.last_network_stats.bytes_sent)
                bytes_recv_rate = (network.bytes_recv - self.last_network_stats.bytes_recv)
                
                metrics.extend([
                    PerformanceMetric(
                        "network_sent_rate", bytes_sent_rate, "bytes/s", current_time, "network"
                    ),
                    PerformanceMetric(
                        "network_recv_rate", bytes_recv_rate, "bytes/s", current_time, "network"
                    )
                ])
                
            self.last_network_stats = network
            
            # 进程数量
            process_count = len(psutil.pids())
            metrics.append(PerformanceMetric(
                "process_count", process_count, "count", current_time, "system"
            ))
            
        except Exception as e:
            logger.error(f"收集系统指标失败: {e}")
            
        return metrics

class ApplicationMetricCollector(MetricCollector):
    """应用程序指标收集器"""
    
    def __init__(self):
        super().__init__("application")
        self.process = psutil.Process()
        
    def collect(self) -> List[PerformanceMetric]:
        """收集应用程序指标"""
        if not self.enabled:
            return []
            
        metrics = []
        current_time = time.time()
        
        try:
            # 应用程序CPU使用率
            cpu_percent = self.process.cpu_percent()
            metrics.append(PerformanceMetric(
                "app_cpu_usage", cpu_percent, "%", current_time, "application"
            ))
            
            # 应用程序内存使用
            memory_info = self.process.memory_info()
            metrics.extend([
                PerformanceMetric(
                    "app_memory_rss", memory_info.rss / 1024 / 1024, "MB", current_time, "application"
                ),
                PerformanceMetric(
                    "app_memory_vms", memory_info.vms / 1024 / 1024, "MB", current_time, "application"
                )
            ])
            
            # 线程数量
            thread_count = self.process.num_threads()
            metrics.append(PerformanceMetric(
                "app_thread_count", thread_count, "count", current_time, "application"
            ))
            
            # 文件描述符数量（Linux/Unix）
            try:
                fd_count = self.process.num_fds()
                metrics.append(PerformanceMetric(
                    "app_fd_count", fd_count, "count", current_time, "application"
                ))
            except (AttributeError, psutil.AccessDenied):
                pass  # Windows不支持或权限不足
                
        except Exception as e:
            logger.error(f"收集应用程序指标失败: {e}")
            
        return metrics

class PerformanceMonitor:
    """性能监控器主类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.enabled = config.get('enabled', True)
        self.collection_interval = config.get('collection_interval', 1.0)
        self.max_history_size = config.get('max_history_size', 10000)
        
        # 数据存储
        self.metrics_history = deque(maxlen=self.max_history_size)
        self.timing_data = defaultdict(lambda: deque(maxlen=1000))
        self.error_counts = defaultdict(int)
        self.custom_metrics = defaultdict(lambda: deque(maxlen=1000))
        
        # 指标收集器
        self.collectors = {
            'system': SystemMetricCollector(),
            'application': ApplicationMetricCollector()
        }
        
        # 监控线程
        self.monitoring_thread = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        
        # 统计信息
        self.stats = {
            'start_time': time.time(),
            'total_metrics_collected': 0,
            'total_timings_recorded': 0,
            'total_errors_recorded': 0
        }
        
        # 报警阈值
        self.alert_thresholds = config.get('alert_thresholds', {
            'cpu_usage': 80.0,
            'memory_usage': 85.0,
            'disk_usage': 90.0,
            'response_time': 1.0
        })
        
        # 报警回调
        self.alert_callbacks = []
        
    def start_monitoring(self):
        """开始监控"""
        if not self.enabled:
            logger.info("性能监控已禁用")
            return
            
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            logger.warning("性能监控已在运行")
            return
            
        self.stop_event.clear()
        self.monitoring_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.monitoring_thread.start()
        
        logger.info("性能监控已启动")
        
    def stop_monitoring(self):
        """停止监控"""
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.stop_event.set()
            self.monitoring_thread.join(timeout=5.0)
            
        logger.info("性能监控已停止")
        
    def _monitoring_loop(self):
        """监控循环"""
        logger.info("性能监控循环开始")
        
        while not self.stop_event.is_set():
            try:
                start_time = time.time()
                
                # 收集所有指标
                all_metrics = []
                for collector in self.collectors.values():
                    metrics = collector.collect()
                    all_metrics.extend(metrics)
                    
                # 存储指标
                with self.lock:
                    self.metrics_history.extend(all_metrics)
                    self.stats['total_metrics_collected'] += len(all_metrics)
                    
                # 检查报警
                self._check_alerts(all_metrics)
                
                # 计算睡眠时间
                collection_time = time.time() - start_time
                sleep_time = max(0, self.collection_interval - collection_time)
                
                if sleep_time > 0:
                    self.stop_event.wait(sleep_time)
                    
            except Exception as e:
                logger.error(f"性能监控循环异常: {e}")
                self.stop_event.wait(1.0)
                
        logger.info("性能监控循环结束")
        
    def _check_alerts(self, metrics: List[PerformanceMetric]):
        """检查报警条件"""
        for metric in metrics:
            threshold = self.alert_thresholds.get(metric.name)
            if threshold and metric.value > threshold:
                alert_data = {
                    'metric_name': metric.name,
                    'current_value': metric.value,
                    'threshold': threshold,
                    'unit': metric.unit,
                    'timestamp': metric.timestamp
                }
                
                # 调用报警回调
                for callback in self.alert_callbacks:
                    try:
                        callback(alert_data)
                    except Exception as e:
                        logger.error(f"报警回调执行失败: {e}")
                        
                logger.warning(f"性能报警: {metric.name} = {metric.value}{metric.unit} (阈值: {threshold}{metric.unit})")
                
    def record_timing(self, operation: str, duration: float, **context):
        """记录操作耗时"""
        with self.lock:
            timing_data = {
                'duration': duration,
                'timestamp': time.time(),
                'context': context
            }
            self.timing_data[operation].append(timing_data)
            self.stats['total_timings_recorded'] += 1
            
        # 检查响应时间报警
        threshold = self.alert_thresholds.get('response_time')
        if threshold and duration > threshold:
            alert_data = {
                'metric_name': f'{operation}_response_time',
                'current_value': duration,
                'threshold': threshold,
                'unit': 's',
                'timestamp': time.time(),
                'context': context
            }
            
            for callback in self.alert_callbacks:
                try:
                    callback(alert_data)
                except Exception as e:
                    logger.error(f"报警回调执行失败: {e}")
                    
    def record_error(self, operation: str, error_message: str):
        """记录错误"""
        with self.lock:
            self.error_counts[operation] += 1
            self.stats['total_errors_recorded'] += 1
            
        logger.error(f"操作错误: {operation} - {error_message}")
        
    def record_custom_metric(self, name: str, value: float, unit: str = "", category: str = "custom"):
        """记录自定义指标"""
        metric = PerformanceMetric(name, value, unit, time.time(), category)
        
        with self.lock:
            self.custom_metrics[name].append(metric)
            
    def get_timer(self, operation: str) -> PerformanceTimer:
        """获取性能计时器"""
        return PerformanceTimer(operation, self)
        
    def get_current_metrics(self) -> Dict[str, Any]:
        """获取当前指标"""
        with self.lock:
            if not self.metrics_history:
                return {}
                
            # 获取最新的指标
            latest_metrics = {}
            current_time = time.time()
            
            # 从最新的指标中提取
            for metric in reversed(self.metrics_history):
                if current_time - metric.timestamp > 10:  # 只考虑10秒内的指标
                    break
                if metric.name not in latest_metrics:
                    latest_metrics[metric.name] = metric.to_dict()
                    
            return latest_metrics
            
    def get_timing_stats(self, operation: str = None) -> Dict[str, Any]:
        """获取耗时统计"""
        with self.lock:
            if operation:
                if operation not in self.timing_data:
                    return {}
                    
                timings = [t['duration'] for t in self.timing_data[operation]]
                if not timings:
                    return {}
                    
                return {
                    'operation': operation,
                    'count': len(timings),
                    'avg_duration': np.mean(timings),
                    'min_duration': np.min(timings),
                    'max_duration': np.max(timings),
                    'std_duration': np.std(timings),
                    'p95_duration': np.percentile(timings, 95),
                    'p99_duration': np.percentile(timings, 99)
                }
            else:
                # 返回所有操作的统计
                stats = {}
                for op_name, op_timings in self.timing_data.items():
                    timings = [t['duration'] for t in op_timings]
                    if timings:
                        stats[op_name] = {
                            'count': len(timings),
                            'avg_duration': np.mean(timings),
                            'max_duration': np.max(timings),
                            'p95_duration': np.percentile(timings, 95)
                        }
                return stats
                
    def get_error_stats(self) -> Dict[str, int]:
        """获取错误统计"""
        with self.lock:
            return dict(self.error_counts)
            
    def get_system_summary(self) -> Dict[str, Any]:
        """获取系统摘要"""
        current_metrics = self.get_current_metrics()
        timing_stats = self.get_timing_stats()
        error_stats = self.get_error_stats()
        
        summary = {
            'monitoring_enabled': self.enabled,
            'uptime': time.time() - self.stats['start_time'],
            'total_metrics_collected': self.stats['total_metrics_collected'],
            'total_timings_recorded': self.stats['total_timings_recorded'],
            'total_errors_recorded': self.stats['total_errors_recorded'],
            'current_metrics': current_metrics,
            'timing_summary': timing_stats,
            'error_summary': error_stats
        }
        
        return summary
        
    def export_metrics(self, file_path: str, format: str = 'json') -> bool:
        """导出指标数据"""
        try:
            with self.lock:
                data = {
                    'export_time': time.time(),
                    'metrics_history': [m.to_dict() for m in self.metrics_history],
                    'timing_data': dict(self.timing_data),
                    'error_counts': dict(self.error_counts),
                    'custom_metrics': {k: [m.to_dict() for m in v] for k, v in self.custom_metrics.items()},
                    'stats': self.stats
                }
                
            file_path = Path(file_path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            if format.lower() == 'json':
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            else:
                logger.error(f"不支持的导出格式: {format}")
                return False
                
            logger.info(f"指标数据已导出到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"导出指标数据失败: {e}")
            return False
            
    def add_alert_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """添加报警回调函数"""
        self.alert_callbacks.append(callback)
        
    def remove_alert_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """移除报警回调函数"""
        if callback in self.alert_callbacks:
            self.alert_callbacks.remove(callback)
            
    def set_alert_threshold(self, metric_name: str, threshold: float):
        """设置报警阈值"""
        self.alert_thresholds[metric_name] = threshold
        logger.info(f"设置报警阈值: {metric_name} = {threshold}")
        
    def add_collector(self, name: str, collector: MetricCollector):
        """添加自定义指标收集器"""
        self.collectors[name] = collector
        logger.info(f"添加指标收集器: {name}")
        
    def remove_collector(self, name: str):
        """移除指标收集器"""
        if name in self.collectors:
            del self.collectors[name]
            logger.info(f"移除指标收集器: {name}")
            
    def clear_history(self):
        """清除历史数据"""
        with self.lock:
            self.metrics_history.clear()
            self.timing_data.clear()
            self.error_counts.clear()
            self.custom_metrics.clear()
            
        logger.info("性能监控历史数据已清除")
        
    def is_healthy(self) -> bool:
        """检查监控器健康状态"""
        if not self.enabled:
            return True
            
        # 检查监控线程是否运行
        if not self.monitoring_thread or not self.monitoring_thread.is_alive():
            return False
            
        # 检查最近是否有数据收集
        with self.lock:
            if self.metrics_history:
                last_metric_time = self.metrics_history[-1].timestamp
                if time.time() - last_metric_time > self.collection_interval * 3:
                    return False
                    
        return True
        
    def shutdown(self):
        """关闭性能监控器"""
        logger.info("关闭性能监控器")
        self.stop_monitoring()
        
        # 导出最终统计
        summary = self.get_system_summary()
        logger.info(f"性能监控最终统计: {summary}")

# 全局性能监控器实例
_performance_monitor = None

def get_performance_monitor(config: Optional[Dict[str, Any]] = None) -> PerformanceMonitor:
    """获取全局性能监控器实例"""
    global _performance_monitor
    
    if _performance_monitor is None:
        if config is None:
            config = {'enabled': True}
        _performance_monitor = PerformanceMonitor(config)
        
    return _performance_monitor

def start_performance_monitoring(config: Optional[Dict[str, Any]] = None):
    """启动性能监控"""
    monitor = get_performance_monitor(config)
    monitor.start_monitoring()
    
def stop_performance_monitoring():
    """停止性能监控"""
    global _performance_monitor
    if _performance_monitor:
        _performance_monitor.stop_monitoring()
        
def performance_timer(operation: str) -> PerformanceTimer:
    """创建性能计时器"""
    return get_performance_monitor().get_timer(operation)
    
def record_custom_metric(name: str, value: float, unit: str = "", category: str = "custom"):
    """记录自定义指标"""
    get_performance_monitor().record_custom_metric(name, value, unit, category)