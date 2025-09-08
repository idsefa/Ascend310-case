#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web应用主类
实现Flask应用的初始化、路由注册、中间件配置等核心功能
"""

import os
import logging
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, request, jsonify, session, g, render_template
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_compress import Compress
from flask_caching import Cache
from flask_socketio import SocketIO, emit
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash, check_password_hash

from .config import WebConfig, DashboardConfig, APIConfig, SecurityConfig
from .exceptions import WebError, AuthenticationError, AuthorizationError
from ..monitoring import SystemMonitor
from ..storage import DataManager
from ..ai_engine import AIEngine


class WebApp:
    """Web应用主类"""
    
    def __init__(self, config: Optional[WebConfig] = None):
        """初始化Web应用
        
        Args:
            config: Web配置对象
        """
        self.config = config or WebConfig()
        self.app = None
        self.socketio = None
        self.limiter = None
        self.cache = None
        self.compress = None
        
        # 组件实例
        self.system_monitor = None
        self.data_manager = None
        self.ai_engine = None
        
        # 用户会话管理
        self.active_sessions = {}
        self.failed_login_attempts = {}
        
        # 初始化应用
        self._create_app()
        self._setup_logging()
        self._setup_extensions()
        self._setup_routes()
        self._setup_error_handlers()
        self._setup_middleware()
    
    def _create_app(self) -> Flask:
        """创建Flask应用"""
        self.app = Flask(__name__,
                        static_folder=self.config.static_folder,
                        template_folder=self.config.template_folder)
        
        # 配置应用
        self.app.config.update({
            'SECRET_KEY': self.config.secret_key,
            'DEBUG': self.config.debug,
            'TESTING': False,
            'MAX_CONTENT_LENGTH': self.config.max_content_length,
            'SESSION_PERMANENT': False,
            'PERMANENT_SESSION_LIFETIME': timedelta(seconds=self.config.session_timeout),
            'WTF_CSRF_ENABLED': self.config.csrf_enabled,
            'SQLALCHEMY_DATABASE_URI': self.config.database_url,
            'SQLALCHEMY_TRACK_MODIFICATIONS': False,
            'CACHE_TYPE': self.config.cache_type,
            'CACHE_REDIS_URL': self.config.cache_redis_url,
            'CACHE_DEFAULT_TIMEOUT': self.config.cache_timeout
        })
        
        return self.app
    
    def _setup_logging(self):
        """设置日志"""
        # 创建日志目录
        log_dir = self.config.log_folder
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # 配置日志格式
        formatter = logging.Formatter(self.config.log_format)
        
        # 文件处理器
        from logging.handlers import RotatingFileHandler
        file_handler = RotatingFileHandler(
            os.path.join(log_dir, 'web.log'),
            maxBytes=self.config.log_max_bytes,
            backupCount=self.config.log_backup_count
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(getattr(logging, self.config.log_level.value))
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(logging.INFO)
        
        # 配置应用日志
        self.app.logger.addHandler(file_handler)
        self.app.logger.addHandler(console_handler)
        self.app.logger.setLevel(getattr(logging, self.config.log_level.value))
        
        # 禁用Werkzeug日志
        if not self.config.debug:
            logging.getLogger('werkzeug').setLevel(logging.WARNING)
    
    def _setup_extensions(self):
        """设置扩展"""
        # CORS
        if self.config.enable_cors:
            CORS(self.app,
                 origins=self.config.cors_origins,
                 methods=self.config.cors_methods,
                 allow_headers=self.config.cors_headers)
        
        # 速率限制
        self.limiter = Limiter(
            app=self.app,
            key_func=get_remote_address,
            default_limits=[self.config.rate_limit],
            storage_uri=self.config.rate_limit_storage
        )
        
        # 压缩
        if self.config.enable_compression:
            self.compress = Compress(self.app)
        
        # 缓存
        if self.config.enable_caching:
            self.cache = Cache(self.app)
        
        # WebSocket
        if self.config.enable_websocket:
            self.socketio = SocketIO(
                self.app,
                cors_allowed_origins=self.config.cors_origins,
                ping_interval=self.config.websocket_ping_interval,
                ping_timeout=self.config.websocket_ping_timeout,
                max_http_buffer_size=self.config.websocket_max_size
            )
            self._setup_websocket_handlers()
    
    def _setup_routes(self):
        """设置路由"""
        # 主页
        @self.app.route('/')
        def index():
            return render_template('index.html')
        
        # 仪表板
        @self.app.route('/dashboard')
        @self.require_auth
        def dashboard():
            return render_template('dashboard.html')
        
        # 登录
        @self.app.route('/login', methods=['GET', 'POST'])
        def login():
            if request.method == 'GET':
                return render_template('login.html')
            
            return self._handle_login()
        
        # 登出
        @self.app.route('/logout')
        def logout():
            return self._handle_logout()
        
        # API路由
        if self.config.enable_api:
            self._setup_api_routes()
    
    def _setup_api_routes(self):
        """设置API路由"""
        # 系统状态
        @self.app.route('/api/v1/system/status')
        @self.require_auth
        def get_system_status():
            try:
                if not self.system_monitor:
                    return jsonify({'error': '系统监控未初始化'}), 500
                
                status = self.system_monitor.get_system_status()
                return jsonify(status)
            except Exception as e:
                self.app.logger.error(f"获取系统状态失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        # 系统指标
        @self.app.route('/api/v1/system/metrics')
        @self.require_auth
        def get_system_metrics():
            try:
                if not self.system_monitor:
                    return jsonify({'error': '系统监控未初始化'}), 500
                
                metrics = self.system_monitor.get_metrics()
                return jsonify(metrics)
            except Exception as e:
                self.app.logger.error(f"获取系统指标失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        # AI引擎状态
        @self.app.route('/api/v1/ai/status')
        @self.require_auth
        def get_ai_status():
            try:
                if not self.ai_engine:
                    return jsonify({'error': 'AI引擎未初始化'}), 500
                
                status = self.ai_engine.get_status()
                return jsonify(status)
            except Exception as e:
                self.app.logger.error(f"获取AI引擎状态失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        # 数据查询
        @self.app.route('/api/v1/data/query', methods=['POST'])
        @self.require_auth
        def query_data():
            try:
                if not self.data_manager:
                    return jsonify({'error': '数据管理器未初始化'}), 500
                
                query_params = request.get_json()
                if not query_params:
                    return jsonify({'error': '缺少查询参数'}), 400
                
                result = self.data_manager.query_data(query_params)
                return jsonify(result)
            except Exception as e:
                self.app.logger.error(f"数据查询失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        # 配置管理
        @self.app.route('/api/v1/config', methods=['GET', 'POST'])
        @self.require_auth
        def manage_config():
            if request.method == 'GET':
                return jsonify(self.config.to_dict())
            
            try:
                new_config = request.get_json()
                if not new_config:
                    return jsonify({'error': '缺少配置数据'}), 400
                
                # 更新配置（这里简化处理）
                self.app.logger.info(f"配置更新请求: {new_config}")
                return jsonify({'message': '配置更新成功'})
            except Exception as e:
                self.app.logger.error(f"配置更新失败: {e}")
                return jsonify({'error': str(e)}), 500
    
    def _setup_websocket_handlers(self):
        """设置WebSocket处理器"""
        @self.socketio.on('connect')
        def handle_connect():
            self.app.logger.info(f"WebSocket连接: {request.sid}")
            emit('connected', {'message': '连接成功'})
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            self.app.logger.info(f"WebSocket断开: {request.sid}")
        
        @self.socketio.on('subscribe_metrics')
        def handle_subscribe_metrics():
            """订阅实时指标"""
            self.app.logger.info(f"订阅实时指标: {request.sid}")
            # 这里可以添加订阅逻辑
        
        @self.socketio.on('unsubscribe_metrics')
        def handle_unsubscribe_metrics():
            """取消订阅实时指标"""
            self.app.logger.info(f"取消订阅实时指标: {request.sid}")
            # 这里可以添加取消订阅逻辑
    
    def _setup_error_handlers(self):
        """设置错误处理器"""
        @self.app.errorhandler(404)
        def not_found(error):
            if request.path.startswith('/api/'):
                return jsonify({'error': '接口不存在'}), 404
            return render_template('404.html'), 404
        
        @self.app.errorhandler(500)
        def internal_error(error):
            self.app.logger.error(f"内部服务器错误: {error}")
            if request.path.startswith('/api/'):
                return jsonify({'error': '内部服务器错误'}), 500
            return render_template('500.html'), 500
        
        @self.app.errorhandler(WebError)
        def handle_web_error(error):
            self.app.logger.error(f"Web错误: {error}")
            if request.path.startswith('/api/'):
                return jsonify(error.to_dict()), error.status_code
            return render_template('error.html', error=error), error.status_code
    
    def _setup_middleware(self):
        """设置中间件"""
        # 代理修复
        self.app.wsgi_app = ProxyFix(self.app.wsgi_app, x_for=1, x_proto=1)
        
        # 请求前处理
        @self.app.before_request
        def before_request():
            g.start_time = datetime.now()
            
            # IP检查
            client_ip = request.remote_addr
            if self.config.custom_config.get('ip_whitelist'):
                if client_ip not in self.config.custom_config['ip_whitelist']:
                    return jsonify({'error': 'IP不在白名单中'}), 403
            
            if self.config.custom_config.get('ip_blacklist'):
                if client_ip in self.config.custom_config['ip_blacklist']:
                    return jsonify({'error': 'IP已被禁止'}), 403
        
        # 请求后处理
        @self.app.after_request
        def after_request(response):
            # 计算请求时间
            if hasattr(g, 'start_time'):
                duration = (datetime.now() - g.start_time).total_seconds()
                response.headers['X-Response-Time'] = f"{duration:.3f}s"
            
            # 安全头
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['X-Frame-Options'] = 'DENY'
            response.headers['X-XSS-Protection'] = '1; mode=block'
            
            return response
    
    def _handle_login(self):
        """处理登录"""
        try:
            data = request.get_json() or request.form
            username = data.get('username')
            password = data.get('password')
            
            if not username or not password:
                return jsonify({'error': '用户名和密码不能为空'}), 400
            
            # 检查登录尝试次数
            client_ip = request.remote_addr
            if self._is_login_blocked(client_ip):
                return jsonify({'error': '登录尝试次数过多，请稍后再试'}), 429
            
            # 验证用户（这里简化处理）
            if self._authenticate_user(username, password):
                session['user'] = username
                session['login_time'] = datetime.now().isoformat()
                self.active_sessions[session.sid] = {
                    'user': username,
                    'login_time': datetime.now(),
                    'ip': client_ip
                }
                
                # 清除失败尝试记录
                if client_ip in self.failed_login_attempts:
                    del self.failed_login_attempts[client_ip]
                
                return jsonify({'message': '登录成功', 'user': username})
            else:
                # 记录失败尝试
                self._record_failed_login(client_ip)
                return jsonify({'error': '用户名或密码错误'}), 401
        
        except Exception as e:
            self.app.logger.error(f"登录处理失败: {e}")
            return jsonify({'error': '登录失败'}), 500
    
    def _handle_logout(self):
        """处理登出"""
        try:
            if session.get('user'):
                user = session['user']
                session.clear()
                
                # 清除活动会话
                if hasattr(session, 'sid') and session.sid in self.active_sessions:
                    del self.active_sessions[session.sid]
                
                self.app.logger.info(f"用户登出: {user}")
                return jsonify({'message': '登出成功'})
            else:
                return jsonify({'error': '未登录'}), 401
        
        except Exception as e:
            self.app.logger.error(f"登出处理失败: {e}")
            return jsonify({'error': '登出失败'}), 500
    
    def _authenticate_user(self, username: str, password: str) -> bool:
        """验证用户
        
        Args:
            username: 用户名
            password: 密码
            
        Returns:
            bool: 验证结果
        """
        # 这里应该连接到实际的用户数据库
        # 简化处理：使用默认用户
        default_users = {
            'admin': 'admin123',
            'user': 'user123'
        }
        
        return username in default_users and default_users[username] == password
    
    def _is_login_blocked(self, ip: str) -> bool:
        """检查IP是否被阻止登录
        
        Args:
            ip: IP地址
            
        Returns:
            bool: 是否被阻止
        """
        if ip not in self.failed_login_attempts:
            return False
        
        attempts = self.failed_login_attempts[ip]
        if attempts['count'] >= 5:  # 最大尝试次数
            # 检查是否超过锁定时间
            if datetime.now() - attempts['last_attempt'] < timedelta(minutes=5):
                return True
            else:
                # 重置尝试次数
                del self.failed_login_attempts[ip]
        
        return False
    
    def _record_failed_login(self, ip: str):
        """记录失败的登录尝试
        
        Args:
            ip: IP地址
        """
        if ip not in self.failed_login_attempts:
            self.failed_login_attempts[ip] = {'count': 0, 'last_attempt': None}
        
        self.failed_login_attempts[ip]['count'] += 1
        self.failed_login_attempts[ip]['last_attempt'] = datetime.now()
    
    def require_auth(self, f: Callable) -> Callable:
        """认证装饰器
        
        Args:
            f: 被装饰的函数
            
        Returns:
            Callable: 装饰后的函数
        """
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not self.config.enable_auth:
                return f(*args, **kwargs)
            
            if 'user' not in session:
                if request.path.startswith('/api/'):
                    return jsonify({'error': '未授权访问'}), 401
                return render_template('login.html'), 401
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    def set_system_monitor(self, monitor: SystemMonitor):
        """设置系统监控器
        
        Args:
            monitor: 系统监控器实例
        """
        self.system_monitor = monitor
    
    def set_data_manager(self, manager: DataManager):
        """设置数据管理器
        
        Args:
            manager: 数据管理器实例
        """
        self.data_manager = manager
    
    def set_ai_engine(self, engine: AIEngine):
        """设置AI引擎
        
        Args:
            engine: AI引擎实例
        """
        self.ai_engine = engine
    
    def run(self, host: Optional[str] = None, port: Optional[int] = None, **kwargs):
        """运行应用
        
        Args:
            host: 主机地址
            port: 端口号
            **kwargs: 其他参数
        """
        host = host or self.config.host
        port = port or self.config.port
        
        if self.socketio:
            self.socketio.run(
                self.app,
                host=host,
                port=port,
                debug=self.config.debug,
                **kwargs
            )
        else:
            self.app.run(
                host=host,
                port=port,
                debug=self.config.debug,
                threaded=self.config.threaded,
                processes=self.config.processes,
                **kwargs
            )
    
    def get_app(self) -> Flask:
        """获取Flask应用实例
        
        Returns:
            Flask: Flask应用实例
        """
        return self.app
    
    def get_socketio(self) -> Optional[SocketIO]:
        """获取SocketIO实例
        
        Returns:
            Optional[SocketIO]: SocketIO实例
        """
        return self.socketio


def create_app(config: Optional[WebConfig] = None) -> WebApp:
    """创建Web应用
    
    Args:
        config: Web配置
        
    Returns:
        WebApp: Web应用实例
    """
    return WebApp(config)


def create_production_app() -> WebApp:
    """创建生产环境应用
    
    Returns:
        WebApp: Web应用实例
    """
    from .config import create_production_config
    return WebApp(create_production_config())


def create_development_app() -> WebApp:
    """创建开发环境应用
    
    Returns:
        WebApp: Web应用实例
    """
    from .config import create_development_config
    return WebApp(create_development_config())