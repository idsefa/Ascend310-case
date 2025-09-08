#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web界面模块
提供系统监控、配置管理和数据可视化的Web界面
"""

__version__ = "1.0.0"
__author__ = "Ascend310 Team"
__description__ = "Web界面模块，提供系统监控和配置管理功能"

# 核心组件导入
from .app import create_app, WebApp
from .config import WebConfig, DashboardConfig
from .dashboard import Dashboard, DashboardManager
from .api import APIManager, create_api_blueprint
from .auth import AuthManager, UserManager
from .websocket import WebSocketManager, SocketIOManager

# 视图组件导入
from .views.monitoring import MonitoringView
from .views.configuration import ConfigurationView
from .views.data_analysis import DataAnalysisView
from .views.system_status import SystemStatusView
from .views.alerts import AlertsView

# 工具函数导入
from .utils import (
    format_timestamp,
    format_file_size,
    format_duration,
    create_chart_data,
    generate_report,
    export_data
)

# 异常类导入
from .exceptions import (
    WebError,
    AuthenticationError,
    AuthorizationError,
    ConfigurationError,
    DashboardError
)

# 模块级配置
import logging
from loguru import logger

# 配置日志
logger.add(
    "logs/web.log",
    rotation="1 day",
    retention="30 days",
    level="INFO",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}"
)

# 默认配置
DEFAULT_WEB_CONFIG = WebConfig(
    host="0.0.0.0",
    port=8080,
    debug=False,
    secret_key="ascend310-web-secret",
    enable_auth=True,
    enable_websocket=True,
    enable_api=True,
    static_folder="static",
    template_folder="templates",
    max_content_length=16 * 1024 * 1024,  # 16MB
    session_timeout=3600,  # 1小时
    rate_limit="100/hour"
)

DEFAULT_DASHBOARD_CONFIG = DashboardConfig(
    title="Ascend310 监控系统",
    theme="light",
    auto_refresh=True,
    refresh_interval=5000,  # 5秒
    enable_real_time=True,
    enable_alerts=True,
    enable_export=True,
    chart_height=400,
    table_page_size=20
)


def create_default_app(config: WebConfig = None) -> WebApp:
    """
    创建默认的Web应用
    
    Args:
        config: Web配置
    
    Returns:
        WebApp: Web应用实例
    """
    if config is None:
        config = DEFAULT_WEB_CONFIG
    
    try:
        app = create_app(config)
        logger.info(f"Web应用创建成功: {config.host}:{config.port}")
        return app
    except Exception as e:
        logger.error(f"创建Web应用失败: {e}")
        raise WebError(f"创建Web应用失败: {e}")


def create_monitoring_dashboard(config: DashboardConfig = None) -> Dashboard:
    """
    创建监控仪表板
    
    Args:
        config: 仪表板配置
    
    Returns:
        Dashboard: 仪表板实例
    """
    if config is None:
        config = DEFAULT_DASHBOARD_CONFIG
    
    try:
        dashboard = Dashboard(config)
        logger.info("监控仪表板创建成功")
        return dashboard
    except Exception as e:
        logger.error(f"创建监控仪表板失败: {e}")
        raise DashboardError(f"创建监控仪表板失败: {e}")


def quick_start_web_server(host: str = "0.0.0.0", port: int = 8080, 
                          debug: bool = False) -> WebApp:
    """
    快速启动Web服务器
    
    Args:
        host: 主机地址
        port: 端口号
        debug: 是否开启调试模式
    
    Returns:
        WebApp: Web应用实例
    """
    try:
        config = WebConfig(
            host=host,
            port=port,
            debug=debug,
            secret_key="quick-start-secret",
            enable_auth=False,  # 快速启动模式禁用认证
            enable_websocket=True,
            enable_api=True
        )
        
        app = create_app(config)
        
        # 启动服务器
        logger.info(f"快速启动Web服务器: http://{host}:{port}")
        app.run()
        
        return app
        
    except Exception as e:
        logger.error(f"快速启动Web服务器失败: {e}")
        raise WebError(f"快速启动Web服务器失败: {e}")


# 导出的公共接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    "__description__",
    
    # 核心组件
    "create_app",
    "WebApp",
    "WebConfig",
    "DashboardConfig",
    "Dashboard",
    "DashboardManager",
    "APIManager",
    "create_api_blueprint",
    "AuthManager",
    "UserManager",
    "WebSocketManager",
    "SocketIOManager",
    
    # 视图组件
    "MonitoringView",
    "ConfigurationView",
    "DataAnalysisView",
    "SystemStatusView",
    "AlertsView",
    
    # 工具函数
    "format_timestamp",
    "format_file_size",
    "format_duration",
    "create_chart_data",
    "generate_report",
    "export_data",
    
    # 异常类
    "WebError",
    "AuthenticationError",
    "AuthorizationError",
    "ConfigurationError",
    "DashboardError",
    
    # 默认配置
    "DEFAULT_WEB_CONFIG",
    "DEFAULT_DASHBOARD_CONFIG",
    
    # 便捷函数
    "create_default_app",
    "create_monitoring_dashboard",
    "quick_start_web_server"
]

logger.info(f"Web界面模块加载完成 (版本: {__version__})")