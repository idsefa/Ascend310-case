#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web工具函数模块
提供便捷的Web应用创建和管理功能
"""

import os
import json
import logging
from typing import Dict, Any, List, Optional, Union, Callable
from datetime import datetime, timedelta
from functools import wraps
import threading
import time

from flask import Flask, request, jsonify, session
from flask_socketio import SocketIO

from .config import WebConfig, DashboardConfig, create_default_web_config, create_default_dashboard_config
from .app import WebApp, create_app
from .dashboard import Dashboard, create_dashboard
from .views import WebViews, create_web_views
from .exceptions import WebError
from ..monitoring import SystemMonitor
from ..storage import DataManager
from ..ai_engine import AIEngine


# 版本信息
__version__ = "1.0.0"
__author__ = "Ascend310 Team"


def quick_start_web_server(host: str = "0.0.0.0", 
                          port: int = 8080,
                          debug: bool = False,
                          **kwargs) -> WebApp:
    """快速启动Web服务器
    
    Args:
        host: 主机地址
        port: 端口号
        debug: 调试模式
        **kwargs: 其他配置参数
        
    Returns:
        WebApp: Web应用实例
    """
    config = create_default_web_config()
    config.host = host
    config.port = port
    config.debug = debug
    
    # 更新其他配置
    for key, value in kwargs.items():
        if hasattr(config, key):
            setattr(config, key, value)
    
    app = create_app(config)
    
    # 启动服务器
    app.run()
    
    return app


def create_monitoring_dashboard(system_monitor: Optional[SystemMonitor] = None,
                              data_manager: Optional[DataManager] = None,
                              ai_engine: Optional[AIEngine] = None,
                              config: Optional[DashboardConfig] = None) -> Dashboard:
    """创建监控仪表板
    
    Args:
        system_monitor: 系统监控器
        data_manager: 数据管理器
        ai_engine: AI引擎
        config: 仪表板配置
        
    Returns:
        Dashboard: 仪表板实例
    """
    dashboard = create_dashboard(config)
    
    if system_monitor:
        dashboard.set_system_monitor(system_monitor)
    
    if data_manager:
        dashboard.set_data_manager(data_manager)
    
    if ai_engine:
        dashboard.set_ai_engine(ai_engine)
    
    return dashboard


def create_default_app(enable_dashboard: bool = True,
                      enable_api: bool = True,
                      enable_websocket: bool = True) -> WebApp:
    """创建默认Web应用
    
    Args:
        enable_dashboard: 启用仪表板
        enable_api: 启用API
        enable_websocket: 启用WebSocket
        
    Returns:
        WebApp: Web应用实例
    """
    config = create_default_web_config()
    config.enable_api = enable_api
    config.enable_websocket = enable_websocket
    
    app = create_app(config)
    
    if enable_dashboard:
        dashboard = create_dashboard()
        app.app.register_blueprint(dashboard.get_blueprint())
    
    # 注册视图
    views = create_web_views(config)
    app.app.register_blueprint(views.get_blueprint())
    
    return app


def setup_web_logging(app: Flask, 
                     log_level: str = "INFO",
                     log_file: Optional[str] = None,
                     max_bytes: int = 10 * 1024 * 1024,
                     backup_count: int = 5) -> logging.Logger:
    """设置Web应用日志
    
    Args:
        app: Flask应用
        log_level: 日志级别
        log_file: 日志文件路径
        max_bytes: 日志文件最大大小
        backup_count: 备份文件数量
        
    Returns:
        logging.Logger: 日志记录器
    """
    logger = app.logger
    
    # 设置日志级别
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # 创建格式器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 文件处理器
    if log_file:
        from logging.handlers import RotatingFileHandler
        
        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def create_api_response(data: Any = None, 
                       message: str = "",
                       status: str = "success",
                       status_code: int = 200,
                       **kwargs) -> tuple:
    """创建标准API响应
    
    Args:
        data: 响应数据
        message: 响应消息
        status: 响应状态
        status_code: HTTP状态码
        **kwargs: 其他响应字段
        
    Returns:
        tuple: (响应数据, HTTP状态码)
    """
    response = {
        'status': status,
        'timestamp': datetime.now().isoformat(),
        'message': message
    }
    
    if data is not None:
        response['data'] = data
    
    # 添加其他字段
    response.update(kwargs)
    
    return jsonify(response), status_code


def create_error_response(error: Union[str, Exception],
                         status_code: int = 500,
                         include_details: bool = False) -> tuple:
    """创建错误响应
    
    Args:
        error: 错误信息或异常对象
        status_code: HTTP状态码
        include_details: 是否包含详细信息
        
    Returns:
        tuple: (响应数据, HTTP状态码)
    """
    if isinstance(error, Exception):
        error_message = str(error)
        error_type = type(error).__name__
    else:
        error_message = error
        error_type = "Error"
    
    response = {
        'status': 'error',
        'timestamp': datetime.now().isoformat(),
        'error': {
            'message': error_message,
            'type': error_type
        }
    }
    
    if include_details and isinstance(error, Exception):
        import traceback
        response['error']['details'] = traceback.format_exc()
    
    return jsonify(response), status_code


def validate_request_data(required_fields: List[str],
                         optional_fields: Optional[List[str]] = None,
                         data_types: Optional[Dict[str, type]] = None) -> Callable:
    """请求数据验证装饰器
    
    Args:
        required_fields: 必需字段列表
        optional_fields: 可选字段列表
        data_types: 字段类型映射
        
    Returns:
        Callable: 装饰器函数
    """
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                data = request.get_json()
                if not data:
                    return create_error_response("缺少请求数据", 400)
                
                # 检查必需字段
                missing_fields = []
                for field in required_fields:
                    if field not in data:
                        missing_fields.append(field)
                
                if missing_fields:
                    return create_error_response(
                        f"缺少必需字段: {', '.join(missing_fields)}", 400
                    )
                
                # 检查数据类型
                if data_types:
                    type_errors = []
                    for field, expected_type in data_types.items():
                        if field in data and not isinstance(data[field], expected_type):
                            type_errors.append(f"{field} 应为 {expected_type.__name__} 类型")
                    
                    if type_errors:
                        return create_error_response(
                            f"数据类型错误: {'; '.join(type_errors)}", 400
                        )
                
                return f(*args, **kwargs)
            
            except Exception as e:
                return create_error_response(e, 500)
        
        return decorated_function
    return decorator


def rate_limit_handler(limit: str = "100/hour") -> Callable:
    """速率限制装饰器
    
    Args:
        limit: 限制规则
        
    Returns:
        Callable: 装饰器函数
    """
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 这里应该实现实际的速率限制逻辑
            # 简化处理，直接调用原函数
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator


def cache_response(timeout: int = 300, key_prefix: str = "") -> Callable:
    """响应缓存装饰器
    
    Args:
        timeout: 缓存超时时间（秒）
        key_prefix: 缓存键前缀
        
    Returns:
        Callable: 装饰器函数
    """
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 这里应该实现实际的缓存逻辑
            # 简化处理，直接调用原函数
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator


def monitor_performance(f: Callable) -> Callable:
    """性能监控装饰器
    
    Args:
        f: 被装饰的函数
        
    Returns:
        Callable: 装饰后的函数
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = time.time()
        
        try:
            result = f(*args, **kwargs)
            
            # 记录成功请求
            duration = time.time() - start_time
            logging.getLogger(__name__).info(
                f"请求 {request.endpoint} 执行成功，耗时: {duration:.3f}s"
            )
            
            return result
        
        except Exception as e:
            # 记录失败请求
            duration = time.time() - start_time
            logging.getLogger(__name__).error(
                f"请求 {request.endpoint} 执行失败，耗时: {duration:.3f}s，错误: {e}"
            )
            raise
    
    return decorated_function


def websocket_auth_required(f: Callable) -> Callable:
    """WebSocket认证装饰器
    
    Args:
        f: 被装饰的函数
        
    Returns:
        Callable: 装饰后的函数
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 这里应该实现WebSocket认证逻辑
        # 简化处理，直接调用原函数
        return f(*args, **kwargs)
    
    return decorated_function


class WebSocketManager:
    """WebSocket连接管理器"""
    
    def __init__(self, socketio: SocketIO):
        """初始化WebSocket管理器
        
        Args:
            socketio: SocketIO实例
        """
        self.socketio = socketio
        self.connections = {}
        self.rooms = {}
        self.logger = logging.getLogger(__name__)
    
    def add_connection(self, sid: str, user_id: str = None):
        """添加连接
        
        Args:
            sid: 会话ID
            user_id: 用户ID
        """
        self.connections[sid] = {
            'user_id': user_id,
            'connected_at': datetime.now(),
            'last_activity': datetime.now()
        }
        
        self.logger.info(f"WebSocket连接已建立: {sid}")
    
    def remove_connection(self, sid: str):
        """移除连接
        
        Args:
            sid: 会话ID
        """
        if sid in self.connections:
            del self.connections[sid]
            self.logger.info(f"WebSocket连接已断开: {sid}")
    
    def join_room(self, sid: str, room: str):
        """加入房间
        
        Args:
            sid: 会话ID
            room: 房间名称
        """
        if room not in self.rooms:
            self.rooms[room] = set()
        
        self.rooms[room].add(sid)
        self.logger.info(f"用户 {sid} 加入房间 {room}")
    
    def leave_room(self, sid: str, room: str):
        """离开房间
        
        Args:
            sid: 会话ID
            room: 房间名称
        """
        if room in self.rooms and sid in self.rooms[room]:
            self.rooms[room].remove(sid)
            
            # 如果房间为空，删除房间
            if not self.rooms[room]:
                del self.rooms[room]
            
            self.logger.info(f"用户 {sid} 离开房间 {room}")
    
    def broadcast_to_room(self, room: str, event: str, data: Any):
        """向房间广播消息
        
        Args:
            room: 房间名称
            event: 事件名称
            data: 数据
        """
        if room in self.rooms:
            self.socketio.emit(event, data, room=room)
            self.logger.info(f"向房间 {room} 广播事件 {event}")
    
    def send_to_user(self, sid: str, event: str, data: Any):
        """向特定用户发送消息
        
        Args:
            sid: 会话ID
            event: 事件名称
            data: 数据
        """
        if sid in self.connections:
            self.socketio.emit(event, data, room=sid)
            self.logger.info(f"向用户 {sid} 发送事件 {event}")
    
    def get_connection_count(self) -> int:
        """获取连接数量
        
        Returns:
            int: 连接数量
        """
        return len(self.connections)
    
    def get_room_count(self) -> int:
        """获取房间数量
        
        Returns:
            int: 房间数量
        """
        return len(self.rooms)
    
    def cleanup_inactive_connections(self, timeout_minutes: int = 30):
        """清理非活跃连接
        
        Args:
            timeout_minutes: 超时时间（分钟）
        """
        timeout = timedelta(minutes=timeout_minutes)
        current_time = datetime.now()
        
        inactive_sids = []
        for sid, info in self.connections.items():
            if current_time - info['last_activity'] > timeout:
                inactive_sids.append(sid)
        
        for sid in inactive_sids:
            self.remove_connection(sid)
            self.socketio.disconnect(sid)
        
        if inactive_sids:
            self.logger.info(f"清理了 {len(inactive_sids)} 个非活跃连接")


class HealthChecker:
    """健康检查器"""
    
    def __init__(self):
        """初始化健康检查器"""
        self.checks = {}
        self.logger = logging.getLogger(__name__)
    
    def register_check(self, name: str, check_func: Callable[[], bool], 
                      description: str = ""):
        """注册健康检查
        
        Args:
            name: 检查名称
            check_func: 检查函数
            description: 检查描述
        """
        self.checks[name] = {
            'func': check_func,
            'description': description,
            'last_check': None,
            'last_result': None
        }
    
    def run_check(self, name: str) -> Dict[str, Any]:
        """运行单个检查
        
        Args:
            name: 检查名称
            
        Returns:
            Dict[str, Any]: 检查结果
        """
        if name not in self.checks:
            return {
                'name': name,
                'status': 'unknown',
                'message': '检查不存在'
            }
        
        check = self.checks[name]
        
        try:
            start_time = time.time()
            result = check['func']()
            duration = time.time() - start_time
            
            check['last_check'] = datetime.now()
            check['last_result'] = result
            
            return {
                'name': name,
                'status': 'healthy' if result else 'unhealthy',
                'duration': duration,
                'timestamp': check['last_check'].isoformat(),
                'description': check['description']
            }
        
        except Exception as e:
            check['last_check'] = datetime.now()
            check['last_result'] = False
            
            return {
                'name': name,
                'status': 'error',
                'message': str(e),
                'timestamp': check['last_check'].isoformat(),
                'description': check['description']
            }
    
    def run_all_checks(self) -> Dict[str, Any]:
        """运行所有检查
        
        Returns:
            Dict[str, Any]: 所有检查结果
        """
        results = []
        overall_status = 'healthy'
        
        for name in self.checks:
            result = self.run_check(name)
            results.append(result)
            
            if result['status'] != 'healthy':
                overall_status = 'unhealthy'
        
        return {
            'overall_status': overall_status,
            'timestamp': datetime.now().isoformat(),
            'checks': results,
            'total_checks': len(results),
            'healthy_checks': len([r for r in results if r['status'] == 'healthy'])
        }


def create_health_checker() -> HealthChecker:
    """创建健康检查器
    
    Returns:
        HealthChecker: 健康检查器实例
    """
    checker = HealthChecker()
    
    # 注册基本检查
    checker.register_check(
        'database',
        lambda: True,  # 这里应该实现实际的数据库检查
        '数据库连接检查'
    )
    
    checker.register_check(
        'disk_space',
        lambda: True,  # 这里应该实现实际的磁盘空间检查
        '磁盘空间检查'
    )
    
    checker.register_check(
        'memory',
        lambda: True,  # 这里应该实现实际的内存检查
        '内存使用检查'
    )
    
    return checker


# 便捷函数别名
start_web_server = quick_start_web_server
create_web_app = create_default_app
setup_logging = setup_web_logging


# 导出的公共接口
__all__ = [
    # 版本信息
    '__version__',
    '__author__',
    
    # 核心函数
    'quick_start_web_server',
    'create_monitoring_dashboard',
    'create_default_app',
    'setup_web_logging',
    
    # API工具
    'create_api_response',
    'create_error_response',
    'validate_request_data',
    'rate_limit_handler',
    'cache_response',
    'monitor_performance',
    
    # WebSocket工具
    'websocket_auth_required',
    'WebSocketManager',
    
    # 健康检查
    'HealthChecker',
    'create_health_checker',
    
    # 别名
    'start_web_server',
    'create_web_app',
    'setup_logging'
]