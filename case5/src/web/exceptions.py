#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web界面异常类
定义Web应用相关的异常处理
"""

from typing import Optional, Dict, Any


class WebError(Exception):
    """Web界面基础异常类"""
    
    def __init__(self, message: str, error_code: str = None, 
                 status_code: int = 500, details: Dict[str, Any] = None):
        """初始化Web异常"""
        super().__init__(message)
        self.message = message
        self.error_code = error_code or "WEB_ERROR"
        self.status_code = status_code
        self.details = details or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'error': True,
            'error_code': self.error_code,
            'message': self.message,
            'status_code': self.status_code,
            'details': self.details
        }
    
    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"


class AuthenticationError(WebError):
    """认证异常"""
    
    def __init__(self, message: str = "认证失败", **kwargs):
        super().__init__(
            message=message,
            error_code="AUTH_FAILED",
            status_code=401,
            **kwargs
        )


class AuthorizationError(WebError):
    """授权异常"""
    
    def __init__(self, message: str = "权限不足", **kwargs):
        super().__init__(
            message=message,
            error_code="ACCESS_DENIED",
            status_code=403,
            **kwargs
        )


class ValidationError(WebError):
    """数据验证异常"""
    
    def __init__(self, message: str = "数据验证失败", field: str = None, **kwargs):
        details = kwargs.get('details', {})
        if field:
            details['field'] = field
        
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=400,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class ConfigurationError(WebError):
    """配置异常"""
    
    def __init__(self, message: str = "配置错误", config_key: str = None, **kwargs):
        details = kwargs.get('details', {})
        if config_key:
            details['config_key'] = config_key
        
        super().__init__(
            message=message,
            error_code="CONFIG_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class DashboardError(WebError):
    """仪表板异常"""
    
    def __init__(self, message: str = "仪表板错误", dashboard_id: str = None, **kwargs):
        details = kwargs.get('details', {})
        if dashboard_id:
            details['dashboard_id'] = dashboard_id
        
        super().__init__(
            message=message,
            error_code="DASHBOARD_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class APIError(WebError):
    """API异常"""
    
    def __init__(self, message: str = "API错误", endpoint: str = None, **kwargs):
        details = kwargs.get('details', {})
        if endpoint:
            details['endpoint'] = endpoint
        
        super().__init__(
            message=message,
            error_code="API_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class WebSocketError(WebError):
    """WebSocket异常"""
    
    def __init__(self, message: str = "WebSocket错误", connection_id: str = None, **kwargs):
        details = kwargs.get('details', {})
        if connection_id:
            details['connection_id'] = connection_id
        
        super().__init__(
            message=message,
            error_code="WEBSOCKET_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class TemplateError(WebError):
    """模板异常"""
    
    def __init__(self, message: str = "模板错误", template_name: str = None, **kwargs):
        details = kwargs.get('details', {})
        if template_name:
            details['template_name'] = template_name
        
        super().__init__(
            message=message,
            error_code="TEMPLATE_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class StaticFileError(WebError):
    """静态文件异常"""
    
    def __init__(self, message: str = "静态文件错误", file_path: str = None, **kwargs):
        details = kwargs.get('details', {})
        if file_path:
            details['file_path'] = file_path
        
        super().__init__(
            message=message,
            error_code="STATIC_FILE_ERROR",
            status_code=404,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class SessionError(WebError):
    """会话异常"""
    
    def __init__(self, message: str = "会话错误", session_id: str = None, **kwargs):
        details = kwargs.get('details', {})
        if session_id:
            details['session_id'] = session_id
        
        super().__init__(
            message=message,
            error_code="SESSION_ERROR",
            status_code=401,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class RateLimitError(WebError):
    """速率限制异常"""
    
    def __init__(self, message: str = "请求过于频繁", limit: str = None, **kwargs):
        details = kwargs.get('details', {})
        if limit:
            details['rate_limit'] = limit
        
        super().__init__(
            message=message,
            error_code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class FileUploadError(WebError):
    """文件上传异常"""
    
    def __init__(self, message: str = "文件上传失败", filename: str = None, **kwargs):
        details = kwargs.get('details', {})
        if filename:
            details['filename'] = filename
        
        super().__init__(
            message=message,
            error_code="FILE_UPLOAD_ERROR",
            status_code=400,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class DataExportError(WebError):
    """数据导出异常"""
    
    def __init__(self, message: str = "数据导出失败", export_format: str = None, **kwargs):
        details = kwargs.get('details', {})
        if export_format:
            details['export_format'] = export_format
        
        super().__init__(
            message=message,
            error_code="DATA_EXPORT_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class ChartRenderError(WebError):
    """图表渲染异常"""
    
    def __init__(self, message: str = "图表渲染失败", chart_type: str = None, **kwargs):
        details = kwargs.get('details', {})
        if chart_type:
            details['chart_type'] = chart_type
        
        super().__init__(
            message=message,
            error_code="CHART_RENDER_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class DatabaseConnectionError(WebError):
    """数据库连接异常"""
    
    def __init__(self, message: str = "数据库连接失败", database: str = None, **kwargs):
        details = kwargs.get('details', {})
        if database:
            details['database'] = database
        
        super().__init__(
            message=message,
            error_code="DB_CONNECTION_ERROR",
            status_code=503,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class CacheError(WebError):
    """缓存异常"""
    
    def __init__(self, message: str = "缓存操作失败", cache_key: str = None, **kwargs):
        details = kwargs.get('details', {})
        if cache_key:
            details['cache_key'] = cache_key
        
        super().__init__(
            message=message,
            error_code="CACHE_ERROR",
            status_code=500,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


class ServiceUnavailableError(WebError):
    """服务不可用异常"""
    
    def __init__(self, message: str = "服务暂时不可用", service: str = None, **kwargs):
        details = kwargs.get('details', {})
        if service:
            details['service'] = service
        
        super().__init__(
            message=message,
            error_code="SERVICE_UNAVAILABLE",
            status_code=503,
            details=details,
            **{k: v for k, v in kwargs.items() if k != 'details'}
        )


def create_web_error(error_type: str, message: str, **kwargs) -> WebError:
    """
    创建Web异常的工厂函数
    
    Args:
        error_type: 异常类型
        message: 错误消息
        **kwargs: 其他参数
    
    Returns:
        WebError: 对应的异常实例
    """
    error_classes = {
        'auth': AuthenticationError,
        'authorization': AuthorizationError,
        'validation': ValidationError,
        'config': ConfigurationError,
        'dashboard': DashboardError,
        'api': APIError,
        'websocket': WebSocketError,
        'template': TemplateError,
        'static': StaticFileError,
        'session': SessionError,
        'rate_limit': RateLimitError,
        'upload': FileUploadError,
        'export': DataExportError,
        'chart': ChartRenderError,
        'database': DatabaseConnectionError,
        'cache': CacheError,
        'service': ServiceUnavailableError
    }
    
    error_class = error_classes.get(error_type, WebError)
    return error_class(message, **kwargs)


def handle_web_error(error: Exception) -> Dict[str, Any]:
    """
    处理Web异常，返回标准化的错误响应
    
    Args:
        error: 异常对象
    
    Returns:
        Dict[str, Any]: 标准化的错误响应
    """
    if isinstance(error, WebError):
        return error.to_dict()
    else:
        # 处理其他类型的异常
        return {
            'error': True,
            'error_code': 'INTERNAL_ERROR',
            'message': str(error),
            'status_code': 500,
            'details': {
                'exception_type': type(error).__name__
            }
        }