#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志设置模块
配置系统的日志输出格式和级别

Author: AI Assistant
Date: 2024
"""

import sys
import os
from pathlib import Path
from loguru import logger
from typing import Optional


def setup_logger(
    level: str = "INFO",
    log_file: Optional[str] = None,
    debug: bool = False,
    rotation: str = "10 MB",
    retention: str = "7 days"
):
    """设置日志系统
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日志文件路径
        debug: 是否启用调试模式
        rotation: 日志轮转大小
        retention: 日志保留时间
    """
    
    # 移除默认的日志处理器
    logger.remove()
    
    # 设置日志级别
    if debug:
        level = "DEBUG"
    
    # 控制台输出格式
    console_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )
    
    # 文件输出格式
    file_format = (
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
        "{level: <8} | "
        "{name}:{function}:{line} | "
        "{message}"
    )
    
    # 添加控制台处理器
    logger.add(
        sys.stderr,
        format=console_format,
        level=level,
        colorize=True,
        backtrace=debug,
        diagnose=debug
    )
    
    # 添加文件处理器（如果指定了日志文件）
    if log_file:
        log_path = Path(log_file)
        
        # 确保日志目录存在
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.add(
            log_path,
            format=file_format,
            level=level,
            rotation=rotation,
            retention=retention,
            compression="zip",
            backtrace=debug,
            diagnose=debug,
            encoding="utf-8"
        )
        
        logger.info(f"日志文件设置: {log_path}")
    
    # 设置第三方库的日志级别
    import logging
    
    # 设置其他库的日志级别
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    
    if not debug:
        logging.getLogger("cv2").setLevel(logging.WARNING)
        logging.getLogger("torch").setLevel(logging.WARNING)
    
    logger.info(f"日志系统初始化完成 - 级别: {level}")


def get_logger(name: str):
    """获取指定名称的日志器
    
    Args:
        name: 日志器名称
        
    Returns:
        日志器实例
    """
    return logger.bind(name=name)


class LoggerMixin:
    """日志混入类，为其他类提供日志功能"""
    
    @property
    def logger(self):
        """获取当前类的日志器"""
        return logger.bind(name=self.__class__.__name__)


def log_function_call(func):
    """装饰器：记录函数调用
    
    Args:
        func: 被装饰的函数
        
    Returns:
        装饰后的函数
    """
    def wrapper(*args, **kwargs):
        func_name = func.__name__
        class_name = args[0].__class__.__name__ if args and hasattr(args[0], '__class__') else None
        
        if class_name:
            logger.debug(f"调用 {class_name}.{func_name}()")
        else:
            logger.debug(f"调用 {func_name}()")
        
        try:
            result = func(*args, **kwargs)
            logger.debug(f"{func_name}() 执行完成")
            return result
        except Exception as e:
            logger.error(f"{func_name}() 执行失败: {e}")
            raise
    
    return wrapper


def log_performance(func):
    """装饰器：记录函数执行时间
    
    Args:
        func: 被装饰的函数
        
    Returns:
        装饰后的函数
    """
    import time
    
    def wrapper(*args, **kwargs):
        start_time = time.time()
        func_name = func.__name__
        
        try:
            result = func(*args, **kwargs)
            execution_time = time.time() - start_time
            logger.debug(f"{func_name}() 执行时间: {execution_time:.4f}秒")
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"{func_name}() 执行失败 (耗时: {execution_time:.4f}秒): {e}")
            raise
    
    return wrapper


class PerformanceLogger:
    """性能日志记录器"""
    
    def __init__(self, name: str):
        self.name = name
        self.start_time = None
        self.logger = logger.bind(name=f"Performance.{name}")
    
    def start(self):
        """开始计时"""
        import time
        self.start_time = time.time()
        self.logger.debug(f"{self.name} 开始")
    
    def end(self, message: str = ""):
        """结束计时并记录"""
        if self.start_time is None:
            self.logger.warning(f"{self.name} 未开始计时")
            return
        
        import time
        execution_time = time.time() - self.start_time
        
        if message:
            self.logger.info(f"{self.name} {message} - 耗时: {execution_time:.4f}秒")
        else:
            self.logger.info(f"{self.name} 完成 - 耗时: {execution_time:.4f}秒")
        
        self.start_time = None
        return execution_time
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        if exc_type is not None:
            self.logger.error(f"{self.name} 执行异常: {exc_val}")
        self.end()


def create_performance_logger(name: str) -> PerformanceLogger:
    """创建性能日志记录器
    
    Args:
        name: 记录器名称
        
    Returns:
        性能日志记录器实例
    """
    return PerformanceLogger(name)


# 导出常用的日志函数
__all__ = [
    'setup_logger',
    'get_logger', 
    'LoggerMixin',
    'log_function_call',
    'log_performance',
    'PerformanceLogger',
    'create_performance_logger'
]