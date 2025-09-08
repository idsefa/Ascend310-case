#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能监控系统 - Web服务启动脚本
提供便捷的Web服务启动和管理功能
"""

import os
import sys
import click
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

try:
    from src.web import create_default_app, create_production_app, create_development_app
    from src.web.config import create_default_web_config, create_production_config
    from src.core.config import load_config
    from src.core.logger import setup_logger
except ImportError as e:
    print(f"导入模块失败: {e}")
    print("请确保已安装所有依赖包: pip install -r requirements.txt")
    sys.exit(1)

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@click.group()
@click.option('--config', '-c', default='config/config.yaml', help='配置文件路径')
@click.option('--log-level', default='INFO', help='日志级别')
@click.pass_context
def cli(ctx, config, log_level):
    """昇腾310B智能监控系统Web服务管理工具"""
    ctx.ensure_object(dict)
    ctx.obj['config_path'] = config
    ctx.obj['log_level'] = log_level
    
    # 设置日志级别
    logging.getLogger().setLevel(getattr(logging, log_level.upper()))

@cli.command()
@click.option('--host', '-h', default='0.0.0.0', help='服务器主机地址')
@click.option('--port', '-p', default=5000, type=int, help='服务器端口')
@click.option('--debug', is_flag=True, help='启用调试模式')
@click.option('--reload', is_flag=True, help='启用自动重载')
@click.pass_context
def dev(ctx, host, port, debug, reload):
    """启动开发服务器"""
    logger.info("启动开发服务器...")
    
    try:
        # 加载配置
        config_path = ctx.obj['config_path']
        if os.path.exists(config_path):
            config = load_config(config_path)
        else:
            logger.warning(f"配置文件 {config_path} 不存在，使用默认配置")
            config = None
        
        # 创建开发应用
        app = create_development_app(config)
        
        logger.info(f"开发服务器启动在 http://{host}:{port}")
        logger.info("按 Ctrl+C 停止服务器")
        
        # 启动服务器
        app.run(
            host=host,
            port=port,
            debug=debug,
            use_reloader=reload,
            threaded=True
        )
        
    except Exception as e:
        logger.error(f"启动开发服务器失败: {e}")
        sys.exit(1)

@cli.command()
@click.option('--host', '-h', default='0.0.0.0', help='服务器主机地址')
@click.option('--port', '-p', default=8000, type=int, help='服务器端口')
@click.option('--workers', '-w', default=4, type=int, help='工作进程数')
@click.pass_context
def prod(ctx, host, port, workers):
    """启动生产服务器"""
    logger.info("启动生产服务器...")
    
    try:
        # 检查是否安装了gunicorn
        try:
            import gunicorn
        except ImportError:
            logger.error("生产模式需要安装gunicorn: pip install gunicorn")
            sys.exit(1)
        
        # 加载配置
        config_path = ctx.obj['config_path']
        if os.path.exists(config_path):
            config = load_config(config_path)
        else:
            logger.warning(f"配置文件 {config_path} 不存在，使用默认配置")
            config = None
        
        # 创建生产应用
        app = create_production_app(config)
        
        # 使用gunicorn启动
        from gunicorn.app.base import BaseApplication
        
        class StandaloneApplication(BaseApplication):
            def __init__(self, app, options=None):
                self.options = options or {}
                self.application = app
                super().__init__()
            
            def load_config(self):
                config = {key: value for key, value in self.options.items()
                         if key in self.cfg.settings and value is not None}
                for key, value in config.items():
                    self.cfg.set(key.lower(), value)
            
            def load(self):
                return self.application
        
        options = {
            'bind': f'{host}:{port}',
            'workers': workers,
            'worker_class': 'eventlet',
            'worker_connections': 1000,
            'timeout': 30,
            'keepalive': 2,
            'max_requests': 1000,
            'max_requests_jitter': 100,
            'preload_app': True,
            'accesslog': 'logs/access.log',
            'errorlog': 'logs/error.log',
            'loglevel': 'info'
        }
        
        logger.info(f"生产服务器启动在 http://{host}:{port}")
        logger.info(f"工作进程数: {workers}")
        
        StandaloneApplication(app, options).run()
        
    except Exception as e:
        logger.error(f"启动生产服务器失败: {e}")
        sys.exit(1)

@cli.command()
@click.option('--host', '-h', default='127.0.0.1', help='服务器主机地址')
@click.option('--port', '-p', default=5000, type=int, help='服务器端口')
@click.pass_context
def start(ctx, host, port):
    """启动默认服务器"""
    logger.info("启动默认服务器...")
    
    try:
        # 加载配置
        config_path = ctx.obj['config_path']
        if os.path.exists(config_path):
            config = load_config(config_path)
        else:
            logger.warning(f"配置文件 {config_path} 不存在，使用默认配置")
            config = None
        
        # 创建默认应用
        app = create_default_app(config)
        
        logger.info(f"服务器启动在 http://{host}:{port}")
        logger.info("访问 http://{}:{} 查看系统监控界面".format(host, port))
        logger.info("按 Ctrl+C 停止服务器")
        
        # 启动服务器
        app.run(
            host=host,
            port=port,
            debug=False,
            threaded=True
        )
        
    except Exception as e:
        logger.error(f"启动服务器失败: {e}")
        sys.exit(1)

@cli.command()
@click.pass_context
def check(ctx):
    """检查系统环境和依赖"""
    logger.info("检查系统环境...")
    
    # 检查Python版本
    python_version = sys.version_info
    logger.info(f"Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    if python_version < (3, 7):
        logger.error("需要Python 3.7或更高版本")
        return False
    
    # 检查必要的依赖包
    required_packages = [
        'flask', 'flask_cors', 'flask_socketio', 'numpy', 'pandas',
        'scikit-learn', 'psutil', 'redis', 'pyyaml', 'loguru'
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
            logger.info(f"✓ {package}")
        except ImportError:
            logger.error(f"✗ {package} (未安装)")
            missing_packages.append(package)
    
    if missing_packages:
        logger.error(f"缺少依赖包: {', '.join(missing_packages)}")
        logger.error("请运行: pip install -r requirements.txt")
        return False
    
    # 检查配置文件
    config_path = ctx.obj['config_path']
    if os.path.exists(config_path):
        logger.info(f"✓ 配置文件: {config_path}")
    else:
        logger.warning(f"⚠ 配置文件不存在: {config_path}")
    
    # 检查日志目录
    log_dir = Path('logs')
    if not log_dir.exists():
        log_dir.mkdir(parents=True, exist_ok=True)
        logger.info("✓ 创建日志目录")
    else:
        logger.info("✓ 日志目录存在")
    
    # 检查静态文件目录
    static_dir = Path('src/web/static')
    if static_dir.exists():
        logger.info("✓ 静态文件目录存在")
    else:
        logger.warning("⚠ 静态文件目录不存在")
    
    # 检查模板目录
    template_dir = Path('src/web/templates')
    if template_dir.exists():
        logger.info("✓ 模板目录存在")
    else:
        logger.warning("⚠ 模板目录不存在")
    
    logger.info("环境检查完成")
    return True

@cli.command()
def init():
    """初始化项目环境"""
    logger.info("初始化项目环境...")
    
    # 创建必要的目录
    directories = [
        'logs',
        'data',
        'data/cache',
        'data/backup',
        'data/models',
        'config'
    ]
    
    for directory in directories:
        dir_path = Path(directory)
        if not dir_path.exists():
            dir_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"创建目录: {directory}")
        else:
            logger.info(f"目录已存在: {directory}")
    
    # 创建默认配置文件
    config_file = Path('config/config.yaml')
    if not config_file.exists():
        default_config = """
# 昇腾310B智能监控系统配置文件

# 系统配置
system:
  name: "昇腾310B智能监控系统"
  version: "1.0.0"
  debug: false

# Web服务配置
web:
  host: "0.0.0.0"
  port: 5000
  secret_key: "your-secret-key-here"
  
# 数据库配置
database:
  type: "sqlite"
  path: "data/monitoring.db"
  
# Redis配置
redis:
  host: "localhost"
  port: 6379
  db: 0
  
# 日志配置
logging:
  level: "INFO"
  file: "logs/app.log"
  max_size: "10MB"
  backup_count: 5
"""
        config_file.write_text(default_config, encoding='utf-8')
        logger.info(f"创建默认配置文件: {config_file}")
    else:
        logger.info(f"配置文件已存在: {config_file}")
    
    logger.info("项目环境初始化完成")

if __name__ == '__main__':
    cli()