#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志管理器模块
提供统一的日志管理功能
"""

import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any
from loguru import logger
import time
from datetime import datetime
import threading
from collections import deque

class LogManager:
    """日志管理器类"""
    
    def __init__(self):
        self.initialized = False
        self.log_handlers = {}
        self.log_stats = {
            'total_logs': 0,
            'error_count': 0,
            'warning_count': 0,
            'info_count': 0,
            'debug_count': 0
        }
        self.recent_logs = deque(maxlen=1000)
        self.lock = threading.Lock()
        
    def setup_logging(self, config: Dict[str, Any]):
        """设置日志系统"""
        try:
            if self.initialized:
                logger.warning("日志系统已经初始化")
                return
                
            # 移除默认处理器
            logger.remove()
            
            # 获取配置
            log_level = config.get('log_level', 'INFO')
            log_file = config.get('log_file', 'logs/smart_car.log')
            log_rotation = config.get('log_rotation', '10 MB')
            log_retention = config.get('log_retention', '7 days')
            log_format = config.get('log_format', 
                '{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}')
            
            # 确保日志目录存在
            log_path = Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 添加控制台处理器
            console_handler_id = logger.add(
                sys.stderr,
                format=log_format,
                level=log_level,
                colorize=True,
                backtrace=True,
                diagnose=True,
                filter=self._log_filter
            )
            self.log_handlers['console'] = console_handler_id
            
            # 添加文件处理器
            file_handler_id = logger.add(
                log_file,
                format=log_format,
                level=log_level,
                rotation=log_rotation,
                retention=log_retention,
                compression="zip",
                backtrace=True,
                diagnose=True,
                filter=self._log_filter,
                encoding='utf-8'
            )
            self.log_handlers['file'] = file_handler_id
            
            # 添加错误日志文件处理器
            error_log_file = log_path.parent / f"{log_path.stem}_error{log_path.suffix}"
            error_handler_id = logger.add(
                str(error_log_file),
                format=log_format,
                level="ERROR",
                rotation=log_rotation,
                retention=log_retention,
                compression="zip",
                backtrace=True,
                diagnose=True,
                filter=self._log_filter,
                encoding='utf-8'
            )
            self.log_handlers['error'] = error_handler_id
            
            # 添加性能日志处理器（如果启用）
            if config.get('performance_logging', False):
                perf_log_file = log_path.parent / f"{log_path.stem}_performance{log_path.suffix}"
                perf_handler_id = logger.add(
                    str(perf_log_file),
                    format='{time:YYYY-MM-DD HH:mm:ss.SSS} | {message}',
                    level="INFO",
                    rotation="1 day",
                    retention="30 days",
                    filter=lambda record: record["extra"].get("performance", False),
                    encoding='utf-8'
                )
                self.log_handlers['performance'] = perf_handler_id
                
            self.initialized = True
            logger.info("日志系统初始化完成")
            
        except Exception as e:
            print(f"日志系统初始化失败: {e}")
            # 如果初始化失败，至少保证基本的控制台输出
            logger.add(sys.stderr, level="INFO")
            
    def _log_filter(self, record):
        """日志过滤器和统计"""
        with self.lock:
            # 更新统计
            self.log_stats['total_logs'] += 1
            level = record['level'].name.lower()
            if level in self.log_stats:
                self.log_stats[f'{level}_count'] += 1
                
            # 保存最近的日志
            log_entry = {
                'time': record['time'],
                'level': record['level'].name,
                'module': record['name'],
                'function': record['function'],
                'line': record['line'],
                'message': record['message']
            }
            self.recent_logs.append(log_entry)
            
        return True
        
    def add_custom_handler(self, name: str, sink, **kwargs):
        """添加自定义日志处理器"""
        try:
            if name in self.log_handlers:
                logger.warning(f"日志处理器 '{name}' 已存在")
                return False
                
            handler_id = logger.add(sink, **kwargs)
            self.log_handlers[name] = handler_id
            logger.info(f"添加自定义日志处理器: {name}")
            return True
            
        except Exception as e:
            logger.error(f"添加自定义日志处理器失败: {e}")
            return False
            
    def remove_handler(self, name: str):
        """移除日志处理器"""
        try:
            if name not in self.log_handlers:
                logger.warning(f"日志处理器 '{name}' 不存在")
                return False
                
            logger.remove(self.log_handlers[name])
            del self.log_handlers[name]
            logger.info(f"移除日志处理器: {name}")
            return True
            
        except Exception as e:
            logger.error(f"移除日志处理器失败: {e}")
            return False
            
    def set_level(self, level: str, handler_name: Optional[str] = None):
        """设置日志级别"""
        try:
            if handler_name:
                if handler_name in self.log_handlers:
                    # 重新配置特定处理器（需要移除后重新添加）
                    logger.warning(f"无法直接修改处理器 '{handler_name}' 的级别")
                else:
                    logger.error(f"日志处理器 '{handler_name}' 不存在")
            else:
                # 设置全局级别（影响新添加的处理器）
                logger.info(f"设置全局日志级别: {level}")
                
        except Exception as e:
            logger.error(f"设置日志级别失败: {e}")
            
    def get_log_stats(self) -> Dict[str, Any]:
        """获取日志统计信息"""
        with self.lock:
            stats = self.log_stats.copy()
            stats.update({
                'handlers': list(self.log_handlers.keys()),
                'recent_logs_count': len(self.recent_logs),
                'initialized': self.initialized
            })
            return stats
            
    def get_recent_logs(self, count: int = 100) -> list:
        """获取最近的日志记录"""
        with self.lock:
            recent_count = min(count, len(self.recent_logs))
            return list(self.recent_logs)[-recent_count:]
            
    def clear_stats(self):
        """清除统计信息"""
        with self.lock:
            self.log_stats = {
                'total_logs': 0,
                'error_count': 0,
                'warning_count': 0,
                'info_count': 0,
                'debug_count': 0
            }
            self.recent_logs.clear()
            logger.info("日志统计信息已清除")
            
    def log_performance(self, operation: str, duration: float, **kwargs):
        """记录性能日志"""
        try:
            perf_data = {
                'operation': operation,
                'duration_ms': duration * 1000,
                'timestamp': time.time(),
                **kwargs
            }
            
            message = f"PERF | {operation} | {duration*1000:.2f}ms"
            if kwargs:
                details = " | ".join([f"{k}={v}" for k, v in kwargs.items()])
                message += f" | {details}"
                
            logger.bind(performance=True).info(message)
            
        except Exception as e:
            logger.error(f"记录性能日志失败: {e}")
            
    def log_system_info(self, info: Dict[str, Any]):
        """记录系统信息"""
        try:
            logger.info("=== 系统信息 ===")
            for key, value in info.items():
                logger.info(f"{key}: {value}")
            logger.info("===============")
            
        except Exception as e:
            logger.error(f"记录系统信息失败: {e}")
            
    def log_module_status(self, module_name: str, status: str, details: Optional[Dict[str, Any]] = None):
        """记录模块状态"""
        try:
            message = f"模块状态 | {module_name} | {status}"
            if details:
                detail_str = " | ".join([f"{k}={v}" for k, v in details.items()])
                message += f" | {detail_str}"
                
            if status.lower() in ['error', 'failed', 'exception']:
                logger.error(message)
            elif status.lower() in ['warning', 'warn']:
                logger.warning(message)
            else:
                logger.info(message)
                
        except Exception as e:
            logger.error(f"记录模块状态失败: {e}")
            
    def create_context_logger(self, context: str):
        """创建带上下文的日志器"""
        return logger.bind(context=context)
        
    def shutdown(self):
        """关闭日志系统"""
        try:
            logger.info("关闭日志系统")
            
            # 移除所有处理器
            for handler_id in self.log_handlers.values():
                logger.remove(handler_id)
                
            self.log_handlers.clear()
            self.initialized = False
            
        except Exception as e:
            print(f"关闭日志系统失败: {e}")

class PerformanceLogger:
    """性能日志记录器"""
    
    def __init__(self, operation_name: str, log_manager: Optional[LogManager] = None):
        self.operation_name = operation_name
        self.log_manager = log_manager or get_log_manager()
        self.start_time = None
        self.context_data = {}
        
    def __enter__(self):
        self.start_time = time.time()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            
            # 添加异常信息
            if exc_type:
                self.context_data['exception'] = str(exc_val)
                self.context_data['success'] = False
            else:
                self.context_data['success'] = True
                
            self.log_manager.log_performance(
                self.operation_name, 
                duration, 
                **self.context_data
            )
            
    def add_context(self, **kwargs):
        """添加上下文数据"""
        self.context_data.update(kwargs)
        
    def set_result(self, result: Any):
        """设置操作结果"""
        if hasattr(result, '__len__'):
            self.context_data['result_size'] = len(result)
        self.context_data['result_type'] = type(result).__name__

class ModuleLogger:
    """模块日志记录器"""
    
    def __init__(self, module_name: str, log_manager: Optional[LogManager] = None):
        self.module_name = module_name
        self.log_manager = log_manager or get_log_manager()
        self.logger = logger.bind(module=module_name)
        
    def info(self, message: str, **kwargs):
        """记录信息日志"""
        self.logger.info(f"[{self.module_name}] {message}", **kwargs)
        
    def warning(self, message: str, **kwargs):
        """记录警告日志"""
        self.logger.warning(f"[{self.module_name}] {message}", **kwargs)
        
    def error(self, message: str, **kwargs):
        """记录错误日志"""
        self.logger.error(f"[{self.module_name}] {message}", **kwargs)
        
    def debug(self, message: str, **kwargs):
        """记录调试日志"""
        self.logger.debug(f"[{self.module_name}] {message}", **kwargs)
        
    def critical(self, message: str, **kwargs):
        """记录严重错误日志"""
        self.logger.critical(f"[{self.module_name}] {message}", **kwargs)
        
    def status(self, status: str, details: Optional[Dict[str, Any]] = None):
        """记录模块状态"""
        self.log_manager.log_module_status(self.module_name, status, details)
        
    def performance(self, operation: str) -> PerformanceLogger:
        """创建性能日志记录器"""
        return PerformanceLogger(f"{self.module_name}.{operation}", self.log_manager)

# 全局日志管理器实例
_log_manager = None

def get_log_manager() -> LogManager:
    """获取全局日志管理器实例"""
    global _log_manager
    if _log_manager is None:
        _log_manager = LogManager()
    return _log_manager

def setup_logging(config: Dict[str, Any]):
    """设置日志系统"""
    get_log_manager().setup_logging(config)

def get_module_logger(module_name: str) -> ModuleLogger:
    """获取模块日志记录器"""
    return ModuleLogger(module_name, get_log_manager())

def log_performance(operation: str, duration: float, **kwargs):
    """记录性能日志"""
    get_log_manager().log_performance(operation, duration, **kwargs)

def performance_logger(operation: str) -> PerformanceLogger:
    """创建性能日志记录器"""
    return PerformanceLogger(operation, get_log_manager())

def log_system_startup(system_info: Dict[str, Any]):
    """记录系统启动信息"""
    log_manager = get_log_manager()
    
    logger.info("="*50)
    logger.info("智能小车系统启动")
    logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*50)
    
    log_manager.log_system_info(system_info)
    
def log_system_shutdown():
    """记录系统关闭信息"""
    logger.info("="*50)
    logger.info("智能小车系统关闭")
    logger.info(f"关闭时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 输出统计信息
    stats = get_log_manager().get_log_stats()
    logger.info(f"运行期间日志统计: {stats}")
    logger.info("="*50)
    
    # 关闭日志系统
    get_log_manager().shutdown()