#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志管理模块

提供统一的日志配置和管理功能。
"""

import sys
import os
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger


def setup_logger(config: Dict[str, Any]):
    """设置日志配置
    
    Args:
        config: 日志配置字典
    """
    # 移除默认处理器
    logger.remove()
    
    # 获取配置参数
    log_level = config.get('level', 'INFO')
    log_format = config.get('format', 
        '<green>{time:YYYY-MM-DD HH:mm:ss}</green> | '
        '<level>{level: <8}</level> | '
        '<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | '
        '<level>{message}</level>'
    )
    log_file = config.get('file', './logs/chatbot.log')
    max_size = config.get('max_size', '100MB')
    backup_count = config.get('backup_count', 5)
    
    # 创建日志目录
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 添加控制台处理器
    logger.add(
        sys.stdout,
        format=log_format,
        level=log_level,
        colorize=True,
        backtrace=True,
        diagnose=True
    )
    
    # 添加文件处理器
    logger.add(
        log_file,
        format=log_format,
        level=log_level,
        rotation=max_size,
        retention=backup_count,
        compression="zip",
        backtrace=True,
        diagnose=True,
        encoding="utf-8"
    )
    
    # 添加错误文件处理器
    error_file = log_path.parent / f"{log_path.stem}_error{log_path.suffix}"
    logger.add(
        str(error_file),
        format=log_format,
        level="ERROR",
        rotation=max_size,
        retention=backup_count,
        compression="zip",
        backtrace=True,
        diagnose=True,
        encoding="utf-8"
    )
    
    logger.info(f"日志系统初始化完成，级别: {log_level}")


def get_logger(name: str):
    """获取指定名称的日志器
    
    Args:
        name: 日志器名称
        
    Returns:
        日志器实例
    """
    return logger.bind(name=name)


class PerformanceLogger:
    """性能日志记录器"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = get_logger(f"perf.{name}")
    
    def log_inference(self, 
                     input_tokens: int,
                     output_tokens: int, 
                     latency: float,
                     memory_usage: Optional[float] = None):
        """记录推理性能"""
        tokens_per_second = output_tokens / latency if latency > 0 else 0
        
        self.logger.info(
            f"推理完成 - 输入: {input_tokens} tokens, "
            f"输出: {output_tokens} tokens, "
            f"延迟: {latency:.3f}s, "
            f"速度: {tokens_per_second:.1f} tokens/s"
            + (f", 内存: {memory_usage:.1f}MB" if memory_usage else "")
        )
    
    def log_request(self, 
                   endpoint: str,
                   method: str,
                   status_code: int,
                   response_time: float,
                   user_id: Optional[str] = None):
        """记录API请求"""
        self.logger.info(
            f"API请求 - {method} {endpoint}, "
            f"状态: {status_code}, "
            f"耗时: {response_time:.3f}s"
            + (f", 用户: {user_id}" if user_id else "")
        )
    
    def log_error(self, 
                 operation: str,
                 error: Exception,
                 context: Optional[Dict[str, Any]] = None):
        """记录错误信息"""
        context_str = f", 上下文: {context}" if context else ""
        self.logger.error(
            f"操作失败 - {operation}: {str(error)}{context_str}",
            exc_info=error
        )


class MetricsLogger:
    """指标日志记录器"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = get_logger(f"metrics.{name}")
    
    def log_system_metrics(self, 
                          cpu_usage: float,
                          memory_usage: float,
                          gpu_usage: Optional[float] = None,
                          npu_usage: Optional[float] = None):
        """记录系统指标"""
        metrics = {
            'cpu_usage': cpu_usage,
            'memory_usage': memory_usage
        }
        
        if gpu_usage is not None:
            metrics['gpu_usage'] = gpu_usage
        
        if npu_usage is not None:
            metrics['npu_usage'] = npu_usage
        
        self.logger.info(f"系统指标: {metrics}")
    
    def log_model_metrics(self, 
                         model_name: str,
                         throughput: float,
                         latency: float,
                         accuracy: Optional[float] = None):
        """记录模型指标"""
        metrics = {
            'model': model_name,
            'throughput': throughput,
            'latency': latency
        }
        
        if accuracy is not None:
            metrics['accuracy'] = accuracy
        
        self.logger.info(f"模型指标: {metrics}")


class AuditLogger:
    """审计日志记录器"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = get_logger(f"audit.{name}")
    
    def log_user_action(self, 
                       user_id: str,
                       action: str,
                       resource: str,
                       result: str,
                       ip_address: Optional[str] = None):
        """记录用户操作"""
        self.logger.info(
            f"用户操作 - 用户: {user_id}, "
            f"操作: {action}, "
            f"资源: {resource}, "
            f"结果: {result}"
            + (f", IP: {ip_address}" if ip_address else "")
        )
    
    def log_security_event(self, 
                          event_type: str,
                          severity: str,
                          description: str,
                          source_ip: Optional[str] = None):
        """记录安全事件"""
        self.logger.warning(
            f"安全事件 - 类型: {event_type}, "
            f"严重性: {severity}, "
            f"描述: {description}"
            + (f", 来源IP: {source_ip}" if source_ip else "")
        )


def configure_third_party_loggers():
    """配置第三方库的日志级别"""
    import logging
    
    # 设置第三方库日志级别
    third_party_loggers = [
        'transformers',
        'torch',
        'uvicorn',
        'fastapi',
        'httpx',
        'asyncio'
    ]
    
    for logger_name in third_party_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)
    
    # 特别处理一些嘈杂的日志
    logging.getLogger('transformers.tokenization_utils_base').setLevel(logging.ERROR)
    logging.getLogger('transformers.configuration_utils').setLevel(logging.ERROR)


def setup_structured_logging():
    """设置结构化日志"""
    import json
    from datetime import datetime
    
    def json_formatter(record):
        """JSON格式化器"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record['level'].name,
            'logger': record['name'],
            'message': record['message'],
            'module': record['module'],
            'function': record['function'],
            'line': record['line']
        }
        
        # 添加额外字段
        if 'extra' in record:
            log_entry.update(record['extra'])
        
        return json.dumps(log_entry, ensure_ascii=False)
    
    # 添加JSON格式的文件处理器
    logger.add(
        "./logs/structured.jsonl",
        format=json_formatter,
        level="INFO",
        rotation="100MB",
        retention=10,
        compression="zip",
        serialize=True
    )


class LogContext:
    """日志上下文管理器"""
    
    def __init__(self, **context):
        self.context = context
        self.token = None
    
    def __enter__(self):
        self.token = logger.contextualize(**self.context)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.token:
            self.token.__exit__(exc_type, exc_val, exc_tb)


# 便捷函数
def log_with_context(**context):
    """带上下文的日志装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            with LogContext(**context):
                return func(*args, **kwargs)
        return wrapper
    return decorator