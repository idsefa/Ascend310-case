#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志管理模块
提供统一的日志记录、管理和分析功能
"""

import os
import sys
import logging
import logging.handlers
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from datetime import datetime, timedelta
import json
import threading
import queue
import time
from dataclasses import dataclass, asdict
from enum import Enum
import traceback

class LogLevel(Enum):
    """日志级别枚举"""
    DEBUG = logging.DEBUG
    INFO = logging.INFO
    WARNING = logging.WARNING
    ERROR = logging.ERROR
    CRITICAL = logging.CRITICAL

class LogCategory(Enum):
    """日志分类枚举"""
    SYSTEM = "system"
    INFERENCE = "inference"
    CONTROL = "control"
    DATA = "data"
    PERFORMANCE = "performance"
    USER = "user"
    ERROR = "error"

@dataclass
class LogEntry:
    """日志条目"""
    timestamp: str
    level: str
    category: str
    module: str
    message: str
    extra_data: Dict[str, Any] = None
    exception_info: str = None
    thread_id: int = None
    process_id: int = None
    
    def __post_init__(self):
        if self.extra_data is None:
            self.extra_data = {}
        if self.thread_id is None:
            self.thread_id = threading.get_ident()
        if self.process_id is None:
            self.process_id = os.getpid()

class PerformanceLogger:
    """性能日志记录器"""
    
    def __init__(self):
        self.start_times = {}
        self.performance_data = []
        self.lock = threading.Lock()
    
    def start_timer(self, operation: str) -> str:
        """开始计时"""
        timer_id = f"{operation}_{int(time.time() * 1000000)}"
        with self.lock:
            self.start_times[timer_id] = time.time()
        return timer_id
    
    def end_timer(self, timer_id: str, extra_data: Dict = None) -> float:
        """结束计时"""
        end_time = time.time()
        
        with self.lock:
            if timer_id not in self.start_times:
                return 0.0
            
            start_time = self.start_times.pop(timer_id)
            duration = end_time - start_time
            
            # 记录性能数据
            perf_entry = {
                'timer_id': timer_id,
                'operation': timer_id.split('_')[0],
                'start_time': start_time,
                'end_time': end_time,
                'duration': duration,
                'timestamp': datetime.now().isoformat(),
                'extra_data': extra_data or {}
            }
            
            self.performance_data.append(perf_entry)
            
            # 保持最近1000条记录
            if len(self.performance_data) > 1000:
                self.performance_data = self.performance_data[-1000:]
            
            return duration
    
    def get_statistics(self, operation: str = None, 
                      time_window: timedelta = None) -> Dict[str, Any]:
        """获取性能统计"""
        with self.lock:
            data = self.performance_data.copy()
        
        # 过滤数据
        if operation:
            data = [d for d in data if d['operation'] == operation]
        
        if time_window:
            cutoff_time = datetime.now() - time_window
            data = [d for d in data if 
                   datetime.fromisoformat(d['timestamp']) > cutoff_time]
        
        if not data:
            return {'count': 0}
        
        durations = [d['duration'] for d in data]
        
        return {
            'count': len(data),
            'total_duration': sum(durations),
            'avg_duration': sum(durations) / len(durations),
            'min_duration': min(durations),
            'max_duration': max(durations),
            'operations': list(set(d['operation'] for d in data))
        }

class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器"""
    
    def __init__(self, include_extra: bool = True):
        super().__init__()
        self.include_extra = include_extra
    
    def format(self, record: logging.LogRecord) -> str:
        # 基本信息
        log_entry = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'module': record.name,
            'message': record.getMessage(),
            'thread_id': record.thread,
            'process_id': record.process
        }
        
        # 添加分类信息
        if hasattr(record, 'category'):
            log_entry['category'] = record.category
        
        # 添加额外数据
        if self.include_extra and hasattr(record, 'extra_data'):
            log_entry['extra_data'] = record.extra_data
        
        # 添加异常信息
        if record.exc_info:
            log_entry['exception_info'] = self.formatException(record.exc_info)
        
        return json.dumps(log_entry, ensure_ascii=False)

class AsyncLogHandler(logging.Handler):
    """异步日志处理器"""
    
    def __init__(self, target_handler: logging.Handler, queue_size: int = 1000):
        super().__init__()
        self.target_handler = target_handler
        self.log_queue = queue.Queue(maxsize=queue_size)
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
        self.shutdown_event = threading.Event()
    
    def emit(self, record: logging.LogRecord):
        try:
            self.log_queue.put_nowait(record)
        except queue.Full:
            # 队列满时丢弃最旧的记录
            try:
                self.log_queue.get_nowait()
                self.log_queue.put_nowait(record)
            except queue.Empty:
                pass
    
    def _worker(self):
        """工作线程"""
        while not self.shutdown_event.is_set():
            try:
                record = self.log_queue.get(timeout=1.0)
                self.target_handler.emit(record)
                self.log_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                # 避免日志处理器本身的错误影响主程序
                print(f"日志处理器错误: {e}", file=sys.stderr)
    
    def close(self):
        """关闭处理器"""
        self.shutdown_event.set()
        self.worker_thread.join(timeout=5.0)
        self.target_handler.close()
        super().close()

class GestureLogger:
    """手势识别系统日志管理器"""
    
    def __init__(self, 
                 log_dir: str = "logs",
                 log_level: Union[str, LogLevel] = LogLevel.INFO,
                 max_file_size: int = 10 * 1024 * 1024,  # 10MB
                 backup_count: int = 5,
                 enable_console: bool = True,
                 enable_structured: bool = True,
                 enable_async: bool = True):
        """
        初始化日志管理器
        
        Args:
            log_dir: 日志目录
            log_level: 日志级别
            max_file_size: 最大文件大小
            backup_count: 备份文件数量
            enable_console: 启用控制台输出
            enable_structured: 启用结构化日志
            enable_async: 启用异步日志
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # 配置参数
        self.log_level = log_level if isinstance(log_level, LogLevel) else LogLevel[log_level.upper()]
        self.max_file_size = max_file_size
        self.backup_count = backup_count
        self.enable_console = enable_console
        self.enable_structured = enable_structured
        self.enable_async = enable_async
        
        # 日志记录器
        self.loggers = {}
        self.handlers = {}
        
        # 性能日志记录器
        self.performance_logger = PerformanceLogger()
        
        # 日志统计
        self.log_stats = {
            'total_logs': 0,
            'logs_by_level': {level.name: 0 for level in LogLevel},
            'logs_by_category': {cat.value: 0 for cat in LogCategory},
            'start_time': datetime.now()
        }
        
        # 初始化根日志记录器
        self._setup_root_logger()
        
        # 创建分类日志记录器
        self._setup_category_loggers()
    
    def _setup_root_logger(self):
        """设置根日志记录器"""
        root_logger = logging.getLogger('gesture_recognition')
        root_logger.setLevel(self.log_level.value)
        
        # 清除现有处理器
        root_logger.handlers.clear()
        
        # 文件处理器
        file_handler = logging.handlers.RotatingFileHandler(
            filename=self.log_dir / 'gesture_recognition.log',
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        
        if self.enable_structured:
            file_formatter = StructuredFormatter()
        else:
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        
        file_handler.setFormatter(file_formatter)
        
        # 异步包装
        if self.enable_async:
            file_handler = AsyncLogHandler(file_handler)
        
        root_logger.addHandler(file_handler)
        self.handlers['file'] = file_handler
        
        # 控制台处理器
        if self.enable_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_formatter = logging.Formatter(
                '%(asctime)s - %(levelname)s - %(message)s'
            )
            console_handler.setFormatter(console_formatter)
            
            if self.enable_async:
                console_handler = AsyncLogHandler(console_handler)
            
            root_logger.addHandler(console_handler)
            self.handlers['console'] = console_handler
        
        self.loggers['root'] = root_logger
    
    def _setup_category_loggers(self):
        """设置分类日志记录器"""
        for category in LogCategory:
            logger = logging.getLogger(f'gesture_recognition.{category.value}')
            logger.setLevel(self.log_level.value)
            
            # 分类文件处理器
            category_file = self.log_dir / f'{category.value}.log'
            category_handler = logging.handlers.RotatingFileHandler(
                filename=category_file,
                maxBytes=self.max_file_size,
                backupCount=self.backup_count,
                encoding='utf-8'
            )
            
            if self.enable_structured:
                category_formatter = StructuredFormatter()
            else:
                category_formatter = logging.Formatter(
                    '%(asctime)s - %(levelname)s - %(message)s'
                )
            
            category_handler.setFormatter(category_formatter)
            
            if self.enable_async:
                category_handler = AsyncLogHandler(category_handler)
            
            logger.addHandler(category_handler)
            logger.propagate = True  # 同时发送到根日志记录器
            
            self.loggers[category.value] = logger
            self.handlers[f'{category.value}_file'] = category_handler
    
    def get_logger(self, category: Union[str, LogCategory] = None) -> logging.Logger:
        """获取日志记录器"""
        if category is None:
            return self.loggers['root']
        
        if isinstance(category, LogCategory):
            category = category.value
        
        return self.loggers.get(category, self.loggers['root'])
    
    def log(self, 
            level: Union[str, LogLevel],
            message: str,
            category: Union[str, LogCategory] = None,
            extra_data: Dict[str, Any] = None,
            exc_info: bool = False):
        """记录日志"""
        # 转换日志级别
        if isinstance(level, str):
            level = LogLevel[level.upper()]
        
        # 获取日志记录器
        logger = self.get_logger(category)
        
        # 准备额外数据
        extra = {}
        if category:
            if isinstance(category, LogCategory):
                extra['category'] = category.value
            else:
                extra['category'] = category
        
        if extra_data:
            extra['extra_data'] = extra_data
        
        # 记录日志
        logger.log(level.value, message, extra=extra, exc_info=exc_info)
        
        # 更新统计
        self._update_stats(level, category)
    
    def debug(self, message: str, category: Union[str, LogCategory] = None, **kwargs):
        """记录调试日志"""
        self.log(LogLevel.DEBUG, message, category, **kwargs)
    
    def info(self, message: str, category: Union[str, LogCategory] = None, **kwargs):
        """记录信息日志"""
        self.log(LogLevel.INFO, message, category, **kwargs)
    
    def warning(self, message: str, category: Union[str, LogCategory] = None, **kwargs):
        """记录警告日志"""
        self.log(LogLevel.WARNING, message, category, **kwargs)
    
    def error(self, message: str, category: Union[str, LogCategory] = None, **kwargs):
        """记录错误日志"""
        self.log(LogLevel.ERROR, message, category, **kwargs)
    
    def critical(self, message: str, category: Union[str, LogCategory] = None, **kwargs):
        """记录严重错误日志"""
        self.log(LogLevel.CRITICAL, message, category, **kwargs)
    
    def log_exception(self, message: str, category: Union[str, LogCategory] = LogCategory.ERROR):
        """记录异常日志"""
        self.log(LogLevel.ERROR, message, category, exc_info=True)
    
    def log_performance(self, operation: str, duration: float, extra_data: Dict = None):
        """记录性能日志"""
        perf_data = {
            'operation': operation,
            'duration': duration,
            'unit': 'seconds'
        }
        
        if extra_data:
            perf_data.update(extra_data)
        
        self.log(LogLevel.INFO, f"性能: {operation} 耗时 {duration:.4f}秒", 
                LogCategory.PERFORMANCE, perf_data)
    
    def start_timer(self, operation: str) -> str:
        """开始性能计时"""
        return self.performance_logger.start_timer(operation)
    
    def end_timer(self, timer_id: str, extra_data: Dict = None) -> float:
        """结束性能计时"""
        duration = self.performance_logger.end_timer(timer_id, extra_data)
        
        if duration > 0:
            operation = timer_id.split('_')[0]
            self.log_performance(operation, duration, extra_data)
        
        return duration
    
    def _update_stats(self, level: LogLevel, category: Union[str, LogCategory]):
        """更新日志统计"""
        self.log_stats['total_logs'] += 1
        self.log_stats['logs_by_level'][level.name] += 1
        
        if category:
            if isinstance(category, LogCategory):
                category = category.value
            if category in self.log_stats['logs_by_category']:
                self.log_stats['logs_by_category'][category] += 1
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取日志统计"""
        stats = self.log_stats.copy()
        
        # 添加运行时间
        stats['runtime'] = (datetime.now() - stats['start_time']).total_seconds()
        
        # 添加性能统计
        stats['performance'] = self.performance_logger.get_statistics()
        
        # 添加文件信息
        stats['log_files'] = []
        for log_file in self.log_dir.glob('*.log'):
            stats['log_files'].append({
                'name': log_file.name,
                'size': log_file.stat().st_size,
                'modified': datetime.fromtimestamp(log_file.stat().st_mtime).isoformat()
            })
        
        return stats
    
    def cleanup_old_logs(self, days: int = 30):
        """清理旧日志文件"""
        cutoff_time = datetime.now() - timedelta(days=days)
        
        cleaned_files = []
        for log_file in self.log_dir.glob('*.log*'):
            if log_file.stat().st_mtime < cutoff_time.timestamp():
                try:
                    log_file.unlink()
                    cleaned_files.append(str(log_file))
                except Exception as e:
                    self.warning(f"清理日志文件失败 {log_file}: {e}")
        
        if cleaned_files:
            self.info(f"清理了 {len(cleaned_files)} 个旧日志文件", 
                     LogCategory.SYSTEM, {'cleaned_files': cleaned_files})
        
        return cleaned_files
    
    def export_logs(self, 
                   output_file: str,
                   start_time: datetime = None,
                   end_time: datetime = None,
                   level_filter: List[LogLevel] = None,
                   category_filter: List[LogCategory] = None) -> str:
        """导出日志"""
        # 这里简化实现，实际应该解析日志文件
        export_data = {
            'export_time': datetime.now().isoformat(),
            'filters': {
                'start_time': start_time.isoformat() if start_time else None,
                'end_time': end_time.isoformat() if end_time else None,
                'levels': [l.name for l in level_filter] if level_filter else None,
                'categories': [c.value for c in category_filter] if category_filter else None
            },
            'statistics': self.get_statistics()
        }
        
        output_path = Path(output_file)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        self.info(f"日志已导出到: {output_path}", LogCategory.SYSTEM)
        return str(output_path)
    
    def close(self):
        """关闭日志管理器"""
        self.info("关闭日志管理器", LogCategory.SYSTEM)
        
        # 关闭所有处理器
        for handler in self.handlers.values():
            handler.close()
        
        # 清理日志记录器
        for logger in self.loggers.values():
            logger.handlers.clear()

# 全局日志管理器实例
_global_logger = None

def get_logger(category: Union[str, LogCategory] = None) -> logging.Logger:
    """获取全局日志记录器"""
    global _global_logger
    
    if _global_logger is None:
        _global_logger = GestureLogger()
    
    return _global_logger.get_logger(category)

def setup_logging(log_dir: str = "logs", 
                 log_level: Union[str, LogLevel] = LogLevel.INFO,
                 **kwargs) -> GestureLogger:
    """设置全局日志"""
    global _global_logger
    
    _global_logger = GestureLogger(log_dir=log_dir, log_level=log_level, **kwargs)
    return _global_logger

def log_performance(func):
    """性能日志装饰器"""
    def wrapper(*args, **kwargs):
        global _global_logger
        
        if _global_logger is None:
            _global_logger = GestureLogger()
        
        timer_id = _global_logger.start_timer(func.__name__)
        try:
            result = func(*args, **kwargs)
            return result
        finally:
            _global_logger.end_timer(timer_id)
    
    return wrapper

def main():
    """主函数 - 演示日志功能"""
    import argparse
    
    parser = argparse.ArgumentParser(description='日志管理工具')
    parser.add_argument('--log-dir', default='logs', help='日志目录')
    parser.add_argument('--action', choices=['test', 'stats', 'cleanup', 'export'], 
                       default='test', help='操作类型')
    parser.add_argument('--days', type=int, default=30, help='清理天数')
    parser.add_argument('--output', help='导出文件路径')
    
    args = parser.parse_args()
    
    # 创建日志管理器
    logger_manager = GestureLogger(log_dir=args.log_dir)
    
    if args.action == 'test':
        # 测试日志功能
        print("测试日志功能...")
        
        logger_manager.info("系统启动", LogCategory.SYSTEM)
        logger_manager.debug("调试信息", LogCategory.SYSTEM, {'debug_data': 'test'})
        logger_manager.warning("警告信息", LogCategory.INFERENCE)
        logger_manager.error("错误信息", LogCategory.ERROR)
        
        # 测试性能日志
        timer_id = logger_manager.start_timer("test_operation")
        time.sleep(0.1)
        logger_manager.end_timer(timer_id)
        
        # 测试异常日志
        try:
            raise ValueError("测试异常")
        except Exception:
            logger_manager.log_exception("捕获到测试异常")
        
        print("日志测试完成")
    
    elif args.action == 'stats':
        # 显示统计信息
        stats = logger_manager.get_statistics()
        print("=== 日志统计 ===")
        for key, value in stats.items():
            print(f"{key}: {value}")
    
    elif args.action == 'cleanup':
        # 清理旧日志
        cleaned = logger_manager.cleanup_old_logs(args.days)
        print(f"清理了 {len(cleaned)} 个旧日志文件")
    
    elif args.action == 'export':
        # 导出日志
        if not args.output:
            args.output = f"logs_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        exported_file = logger_manager.export_logs(args.output)
        print(f"日志已导出到: {exported_file}")
    
    # 关闭日志管理器
    logger_manager.close()

if __name__ == "__main__":
    main()