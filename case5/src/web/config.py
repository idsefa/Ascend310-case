#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web配置模块
定义Web应用和仪表板的配置类
"""

import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class ThemeType(Enum):
    """主题类型"""
    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"


class AuthType(Enum):
    """认证类型"""
    NONE = "none"
    BASIC = "basic"
    JWT = "jwt"
    OAUTH = "oauth"
    LDAP = "ldap"


class LogLevel(Enum):
    """日志级别"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class WebConfig:
    """Web应用配置"""
    # 服务器配置
    host: str = "0.0.0.0"
    port: int = 8080
    debug: bool = False
    threaded: bool = True
    processes: int = 1
    
    # 安全配置
    secret_key: str = "ascend310-web-secret-key"
    csrf_enabled: bool = True
    session_timeout: int = 3600  # 1小时
    max_content_length: int = 16 * 1024 * 1024  # 16MB
    
    # 认证配置
    enable_auth: bool = True
    auth_type: AuthType = AuthType.BASIC
    auth_config: Dict[str, Any] = field(default_factory=dict)
    
    # 功能开关
    enable_websocket: bool = True
    enable_api: bool = True
    enable_cors: bool = True
    enable_compression: bool = True
    enable_caching: bool = True
    
    # 文件路径配置
    static_folder: str = "static"
    template_folder: str = "templates"
    upload_folder: str = "uploads"
    log_folder: str = "logs"
    
    # 速率限制
    rate_limit: str = "100/hour"
    rate_limit_storage: str = "memory"
    
    # 日志配置
    log_level: LogLevel = LogLevel.INFO
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    log_max_bytes: int = 10 * 1024 * 1024  # 10MB
    log_backup_count: int = 5
    
    # 数据库配置
    database_url: str = "sqlite:///web.db"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    
    # 缓存配置
    cache_type: str = "simple"
    cache_redis_url: str = "redis://localhost:6379/0"
    cache_timeout: int = 300  # 5分钟
    
    # WebSocket配置
    websocket_ping_interval: int = 25
    websocket_ping_timeout: int = 60
    websocket_max_size: int = 1024 * 1024  # 1MB
    
    # CORS配置
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    cors_methods: List[str] = field(default_factory=lambda: ["GET", "POST", "PUT", "DELETE", "OPTIONS"])
    cors_headers: List[str] = field(default_factory=lambda: ["Content-Type", "Authorization"])
    
    # 性能配置
    worker_timeout: int = 30
    keep_alive: int = 2
    max_requests: int = 1000
    max_requests_jitter: int = 50
    
    # 自定义配置
    custom_config: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """初始化后处理"""
        # 从环境变量读取配置
        self.host = os.getenv("WEB_HOST", self.host)
        self.port = int(os.getenv("WEB_PORT", self.port))
        self.debug = os.getenv("WEB_DEBUG", str(self.debug)).lower() == "true"
        self.secret_key = os.getenv("WEB_SECRET_KEY", self.secret_key)
        self.database_url = os.getenv("DATABASE_URL", self.database_url)
        
        # 验证配置
        self._validate_config()
    
    def _validate_config(self):
        """验证配置"""
        if not self.secret_key or len(self.secret_key) < 16:
            raise ValueError("secret_key必须至少16个字符")
        
        if self.port < 1 or self.port > 65535:
            raise ValueError("端口号必须在1-65535之间")
        
        if self.session_timeout < 60:
            raise ValueError("会话超时时间不能少于60秒")
        
        if self.max_content_length < 1024:
            raise ValueError("最大内容长度不能少于1KB")
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, Enum):
                result[key] = value.value
            elif hasattr(value, '__dict__'):
                result[key] = value.__dict__
            else:
                result[key] = value
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WebConfig':
        """从字典创建配置"""
        # 处理枚举类型
        if 'auth_type' in data and isinstance(data['auth_type'], str):
            data['auth_type'] = AuthType(data['auth_type'])
        
        if 'log_level' in data and isinstance(data['log_level'], str):
            data['log_level'] = LogLevel(data['log_level'])
        
        return cls(**data)
    
    @classmethod
    def from_file(cls, config_file: str) -> 'WebConfig':
        """从配置文件创建配置"""
        import json
        import yaml
        
        if not os.path.exists(config_file):
            raise FileNotFoundError(f"配置文件不存在: {config_file}")
        
        with open(config_file, 'r', encoding='utf-8') as f:
            if config_file.endswith('.json'):
                data = json.load(f)
            elif config_file.endswith(('.yml', '.yaml')):
                data = yaml.safe_load(f)
            else:
                raise ValueError("不支持的配置文件格式，仅支持JSON和YAML")
        
        return cls.from_dict(data)


@dataclass
class DashboardConfig:
    """仪表板配置"""
    # 基本配置
    title: str = "Ascend310 监控系统"
    subtitle: str = "智能边缘计算监控平台"
    logo_url: str = "/static/images/logo.png"
    favicon_url: str = "/static/images/favicon.ico"
    
    # 主题配置
    theme: ThemeType = ThemeType.LIGHT
    primary_color: str = "#1890ff"
    secondary_color: str = "#52c41a"
    accent_color: str = "#fa541c"
    background_color: str = "#f0f2f5"
    
    # 布局配置
    layout: str = "grid"  # grid, flex, tabs
    sidebar_width: int = 250
    header_height: int = 64
    footer_height: int = 48
    content_padding: int = 24
    
    # 刷新配置
    auto_refresh: bool = True
    refresh_interval: int = 5000  # 毫秒
    enable_real_time: bool = True
    real_time_interval: int = 1000  # 毫秒
    
    # 功能开关
    enable_alerts: bool = True
    enable_export: bool = True
    enable_fullscreen: bool = True
    enable_search: bool = True
    enable_filters: bool = True
    enable_bookmarks: bool = True
    
    # 图表配置
    chart_height: int = 400
    chart_animation: bool = True
    chart_theme: str = "default"
    chart_color_palette: List[str] = field(default_factory=lambda: [
        "#1890ff", "#52c41a", "#fa541c", "#722ed1", 
        "#13c2c2", "#eb2f96", "#f5222d", "#fa8c16"
    ])
    
    # 表格配置
    table_page_size: int = 20
    table_show_pagination: bool = True
    table_show_size_changer: bool = True
    table_show_quick_jumper: bool = True
    
    # 数据配置
    data_cache_timeout: int = 300  # 5分钟
    max_data_points: int = 1000
    data_aggregation: str = "avg"  # avg, sum, max, min
    
    # 告警配置
    alert_sound: bool = True
    alert_popup: bool = True
    alert_auto_dismiss: int = 10000  # 10秒
    alert_max_count: int = 100
    
    # 导出配置
    export_formats: List[str] = field(default_factory=lambda: ["csv", "excel", "pdf", "png"])
    export_max_rows: int = 10000
    export_timeout: int = 30  # 秒
    
    # 用户偏好
    user_preferences: Dict[str, Any] = field(default_factory=dict)
    
    # 自定义配置
    custom_widgets: List[Dict[str, Any]] = field(default_factory=list)
    custom_css: str = ""
    custom_js: str = ""
    
    def __post_init__(self):
        """初始化后处理"""
        # 验证配置
        self._validate_config()
    
    def _validate_config(self):
        """验证配置"""
        if self.refresh_interval < 1000:
            raise ValueError("刷新间隔不能少于1秒")
        
        if self.real_time_interval < 100:
            raise ValueError("实时更新间隔不能少于100毫秒")
        
        if self.chart_height < 200:
            raise ValueError("图表高度不能少于200像素")
        
        if self.table_page_size < 5:
            raise ValueError("表格页面大小不能少于5")
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, Enum):
                result[key] = value.value
            elif hasattr(value, '__dict__'):
                result[key] = value.__dict__
            else:
                result[key] = value
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DashboardConfig':
        """从字典创建配置"""
        # 处理枚举类型
        if 'theme' in data and isinstance(data['theme'], str):
            data['theme'] = ThemeType(data['theme'])
        
        return cls(**data)
    
    def get_theme_config(self) -> Dict[str, Any]:
        """获取主题配置"""
        return {
            'theme': self.theme.value,
            'primaryColor': self.primary_color,
            'secondaryColor': self.secondary_color,
            'accentColor': self.accent_color,
            'backgroundColor': self.background_color,
            'chartColorPalette': self.chart_color_palette
        }
    
    def get_layout_config(self) -> Dict[str, Any]:
        """获取布局配置"""
        return {
            'layout': self.layout,
            'sidebarWidth': self.sidebar_width,
            'headerHeight': self.header_height,
            'footerHeight': self.footer_height,
            'contentPadding': self.content_padding
        }
    
    def get_chart_config(self) -> Dict[str, Any]:
        """获取图表配置"""
        return {
            'height': self.chart_height,
            'animation': self.chart_animation,
            'theme': self.chart_theme,
            'colorPalette': self.chart_color_palette
        }
    
    def get_table_config(self) -> Dict[str, Any]:
        """获取表格配置"""
        return {
            'pageSize': self.table_page_size,
            'showPagination': self.table_show_pagination,
            'showSizeChanger': self.table_show_size_changer,
            'showQuickJumper': self.table_show_quick_jumper
        }


@dataclass
class APIConfig:
    """API配置"""
    # 基本配置
    prefix: str = "/api/v1"
    title: str = "Ascend310 API"
    description: str = "智能边缘计算监控系统API"
    version: str = "1.0.0"
    
    # 文档配置
    enable_docs: bool = True
    docs_url: str = "/docs"
    redoc_url: str = "/redoc"
    openapi_url: str = "/openapi.json"
    
    # 认证配置
    enable_auth: bool = True
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"
    
    # 速率限制
    rate_limit: str = "1000/hour"
    rate_limit_per_endpoint: Dict[str, str] = field(default_factory=dict)
    
    # 响应配置
    default_page_size: int = 20
    max_page_size: int = 100
    response_timeout: int = 30
    
    # 错误处理
    include_error_details: bool = False
    log_errors: bool = True
    
    # CORS配置
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    cors_methods: List[str] = field(default_factory=lambda: ["GET", "POST", "PUT", "DELETE"])
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self.__dict__.copy()


@dataclass
class SecurityConfig:
    """安全配置"""
    # HTTPS配置
    ssl_cert: Optional[str] = None
    ssl_key: Optional[str] = None
    ssl_ca: Optional[str] = None
    force_https: bool = False
    
    # 安全头配置
    enable_security_headers: bool = True
    content_security_policy: str = "default-src 'self'"
    x_frame_options: str = "DENY"
    x_content_type_options: str = "nosniff"
    
    # 会话安全
    session_cookie_secure: bool = False
    session_cookie_httponly: bool = True
    session_cookie_samesite: str = "Lax"
    
    # 密码策略
    password_min_length: int = 8
    password_require_uppercase: bool = True
    password_require_lowercase: bool = True
    password_require_numbers: bool = True
    password_require_symbols: bool = False
    
    # 登录安全
    max_login_attempts: int = 5
    login_lockout_duration: int = 300  # 5分钟
    
    # IP白名单
    ip_whitelist: List[str] = field(default_factory=list)
    ip_blacklist: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self.__dict__.copy()


def create_default_web_config() -> WebConfig:
    """创建默认Web配置"""
    return WebConfig()


def create_default_dashboard_config() -> DashboardConfig:
    """创建默认仪表板配置"""
    return DashboardConfig()


def create_production_config() -> WebConfig:
    """创建生产环境配置"""
    return WebConfig(
        debug=False,
        log_level=LogLevel.WARNING,
        enable_auth=True,
        auth_type=AuthType.JWT,
        csrf_enabled=True,
        rate_limit="500/hour",
        session_timeout=1800,  # 30分钟
        max_content_length=8 * 1024 * 1024,  # 8MB
        enable_compression=True,
        enable_caching=True
    )


def create_development_config() -> WebConfig:
    """创建开发环境配置"""
    return WebConfig(
        debug=True,
        log_level=LogLevel.DEBUG,
        enable_auth=False,
        csrf_enabled=False,
        rate_limit="10000/hour",
        session_timeout=7200,  # 2小时
        enable_compression=False,
        enable_caching=False
    )