#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志管理器
提供统一的日志记录和管理功能
"""

import os
import sys
from typing import Optional, Dict, Any
from loguru import logger
import time
from pathlib import Path


class Logger:
    """
    日志管理器
    基于loguru提供统一的日志记录功能
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化日志管理器
        
        Args:
            config: 日志配置
        """
        self.config = config or {}
        self._setup_logger()
    
    def _setup_logger(self):
        """
        设置日志配置
        """
        # 移除默认处理器
        logger.remove()
        
        # 获取配置
        log_level = self.config.get("log_level", "INFO")
        log_dir = self.config.get("log_dir", "./logs")
        debug_mode = self.config.get("debug", False)
        
        # 确保日志目录存在
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        
        # 控制台输出格式
        console_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        )
        
        # 文件输出格式
        file_format = (
            "{time:YYYY-MM-DD HH:mm:ss} | "
            "{level: <8} | "
            "{name}:{function}:{line} | "
            "{message}"
        )
        
        # 添加控制台处理器
        logger.add(
            sys.stdout,
            format=console_format,
            level=log_level,
            colorize=True,
            backtrace=debug_mode,
            diagnose=debug_mode
        )
        
        # 添加文件处理器 - 所有日志
        logger.add(
            os.path.join(log_dir, "system_{time:YYYY-MM-DD}.log"),
            format=file_format,
            level="DEBUG",
            rotation="1 day",
            retention="30 days",
            compression="zip",
            encoding="utf-8"
        )
        
        # 添加错误日志文件处理器
        logger.add(
            os.path.join(log_dir, "error_{time:YYYY-MM-DD}.log"),
            format=file_format,
            level="ERROR",
            rotation="1 day",
            retention="30 days",
            compression="zip",
            encoding="utf-8"
        )
        
        # 添加性能日志文件处理器
        logger.add(
            os.path.join(log_dir, "performance_{time:YYYY-MM-DD}.log"),
            format=file_format,
            level="INFO",
            rotation="1 day",
            retention="7 days",
            filter=lambda record: "PERFORMANCE" in record["extra"],
            encoding="utf-8"
        )
        
        # 添加传感器数据日志文件处理器
        logger.add(
            os.path.join(log_dir, "sensor_data_{time:YYYY-MM-DD}.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
            level="INFO",
            rotation="1 day",
            retention="90 days",
            filter=lambda record: "SENSOR_DATA" in record["extra"],
            encoding="utf-8"
        )
        
        logger.info("日志管理器初始化完成")
    
    @staticmethod
    def get_logger(name: str = None):
        """
        获取日志记录器
        
        Args:
            name: 日志记录器名称
            
        Returns:
            logger: 日志记录器实例
        """
        if name:
            return logger.bind(name=name)
        return logger
    
    @staticmethod
    def log_performance(operation: str, duration: float, **kwargs):
        """
        记录性能日志
        
        Args:
            operation: 操作名称
            duration: 执行时间（秒）
            **kwargs: 额外参数
        """
        extra_info = ", ".join([f"{k}={v}" for k, v in kwargs.items()])
        message = f"PERFORMANCE | {operation} | {duration:.4f}s"
        if extra_info:
            message += f" | {extra_info}"
        
        logger.bind(PERFORMANCE=True).info(message)
    
    @staticmethod
    def log_sensor_data(sensor_type: str, data: Dict[str, Any]):
        """
        记录传感器数据
        
        Args:
            sensor_type: 传感器类型
            data: 传感器数据
        """
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        data_str = ", ".join([f"{k}={v}" for k, v in data.items()])
        message = f"SENSOR_DATA | {sensor_type} | {data_str}"
        
        logger.bind(SENSOR_DATA=True).info(message)
    
    @staticmethod
    def log_ai_inference(model_name: str, input_shape: tuple, 
                        output_shape: tuple, inference_time: float):
        """
        记录AI推理日志
        
        Args:
            model_name: 模型名称
            input_shape: 输入形状
            output_shape: 输出形状
            inference_time: 推理时间
        """
        logger.info(
            f"AI推理完成 | 模型: {model_name} | "
            f"输入形状: {input_shape} | 输出形状: {output_shape} | "
            f"推理时间: {inference_time:.4f}s"
        )
    
    @staticmethod
    def log_anomaly(anomaly_type: str, severity: str, details: Dict[str, Any]):
        """
        记录异常检测日志
        
        Args:
            anomaly_type: 异常类型
            severity: 严重程度
            details: 异常详情
        """
        details_str = ", ".join([f"{k}={v}" for k, v in details.items()])
        logger.warning(
            f"异常检测 | 类型: {anomaly_type} | "
            f"严重程度: {severity} | 详情: {details_str}"
        )
    
    @staticmethod
    def log_system_status(component: str, status: str, **kwargs):
        """
        记录系统状态日志
        
        Args:
            component: 组件名称
            status: 状态
            **kwargs: 额外信息
        """
        extra_info = ", ".join([f"{k}={v}" for k, v in kwargs.items()])
        message = f"系统状态 | {component} | {status}"
        if extra_info:
            message += f" | {extra_info}"
        
        logger.info(message)
    
    @staticmethod
    def log_error_with_context(error: Exception, context: Dict[str, Any]):
        """
        记录带上下文的错误日志
        
        Args:
            error: 异常对象
            context: 上下文信息
        """
        context_str = ", ".join([f"{k}={v}" for k, v in context.items()])
        logger.error(
            f"错误发生 | {type(error).__name__}: {str(error)} | "
            f"上下文: {context_str}"
        )
    
    @staticmethod
    def setup_structured_logging():
        """
        设置结构化日志记录
        """
        def serialize(record):
            subset = {
                "timestamp": record["time"].timestamp(),
                "level": record["level"].name,
                "message": record["message"],
                "module": record["name"],
                "function": record["function"],
                "line": record["line"]
            }
            return subset
        
        # 添加JSON格式的日志文件
        logger.add(
            "./logs/structured_{time:YYYY-MM-DD}.json",
            serialize=True,
            rotation="1 day",
            retention="30 days",
            level="INFO"
        )
    
    @staticmethod
    def create_context_logger(context: Dict[str, Any]):
        """
        创建带上下文的日志记录器
        
        Args:
            context: 上下文信息
            
        Returns:
            logger: 带上下文的日志记录器
        """
        return logger.bind(**context)
    
    @staticmethod
    def log_function_call(func_name: str, args: tuple = None, 
                         kwargs: Dict[str, Any] = None):
        """
        记录函数调用日志
        
        Args:
            func_name: 函数名称
            args: 位置参数
            kwargs: 关键字参数
        """
        args_str = str(args) if args else ""
        kwargs_str = str(kwargs) if kwargs else ""
        logger.debug(f"函数调用 | {func_name} | args: {args_str} | kwargs: {kwargs_str}")
    
    @staticmethod
    def performance_monitor(operation_name: str):
        """
        性能监控装饰器
        
        Args:
            operation_name: 操作名称
            
        Returns:
            decorator: 装饰器函数
        """
        def decorator(func):
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    duration = time.time() - start_time
                    Logger.log_performance(operation_name, duration)
                    return result
                except Exception as e:
                    duration = time.time() - start_time
                    Logger.log_performance(f"{operation_name}_ERROR", duration)
                    raise
            return wrapper
        return decorator
    
    @staticmethod
    def get_log_files(log_dir: str = "./logs") -> Dict[str, str]:
        """
        获取日志文件列表
        
        Args:
            log_dir: 日志目录
            
        Returns:
            Dict[str, str]: 日志文件字典
        """
        log_files = {}
        
        if os.path.exists(log_dir):
            for file in os.listdir(log_dir):
                if file.endswith('.log'):
                    file_path = os.path.join(log_dir, file)
                    log_files[file] = file_path
        
        return log_files
    
    @staticmethod
    def cleanup_old_logs(log_dir: str = "./logs", days: int = 30):
        """
        清理旧日志文件
        
        Args:
            log_dir: 日志目录
            days: 保留天数
        """
        if not os.path.exists(log_dir):
            return
        
        current_time = time.time()
        cutoff_time = current_time - (days * 24 * 60 * 60)
        
        for file in os.listdir(log_dir):
            file_path = os.path.join(log_dir, file)
            if os.path.isfile(file_path):
                file_time = os.path.getmtime(file_path)
                if file_time < cutoff_time:
                    try:
                        os.remove(file_path)
                        logger.info(f"删除旧日志文件: {file}")
                    except Exception as e:
                        logger.error(f"删除日志文件失败: {file}, 错误: {e}")


# 全局日志实例
_global_logger = None


def setup_global_logger(config: Optional[Dict[str, Any]] = None):
    """
    设置全局日志记录器
    
    Args:
        config: 日志配置
    """
    global _global_logger
    _global_logger = Logger(config)


def get_global_logger():
    """
    获取全局日志记录器
    
    Returns:
        Logger: 全局日志记录器
    """
    global _global_logger
    if _global_logger is None:
        _global_logger = Logger()
    return _global_logger