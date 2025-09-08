#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能照片管理系统主入口文件
基于昇腾310B平台的AI照片管理和检索系统
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from flask import Flask
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from loguru import logger
import yaml

# 导入配置和模块
from backend.api import create_api_blueprint
from backend.models import db
from backend.services.ai_service import AIService
from backend.services.photo_service import PhotoService
from backend.services.auto_album_service import start_auto_album_service, stop_auto_album_service
from backend.tasks.model_training import start_model_training_service, stop_model_training_service
from backend.utils.config_loader import load_config

def create_app(config_path="config/config.yaml"):
    """
    创建Flask应用实例
    
    Args:
        config_path: 配置文件路径
    
    Returns:
        Flask应用实例
    """
    app = Flask(__name__)
    
    # 加载配置
    config = load_config(config_path)
    
    # 配置Flask应用
    app.config['SECRET_KEY'] = config['app']['secret_key']
    app.config['SQLALCHEMY_DATABASE_URI'] = (
        f"postgresql://{config['database']['username']}:"
        f"{config['database']['password']}@{config['database']['host']}:"
        f"{config['database']['port']}/{config['database']['name']}"
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['JWT_SECRET_KEY'] = config['security']['jwt_secret_key']
    app.config['MAX_CONTENT_LENGTH'] = config['image_processing']['max_file_size'] * 1024 * 1024
    
    # 初始化扩展
    CORS(app)
    db.init_app(app)
    migrate = Migrate(app, db)
    jwt = JWTManager(app)
    
    # 配置日志
    logger.add(
        config['logging']['log_file'],
        format=config['logging']['format'],
        level=config['logging']['level'],
        rotation=config['logging']['rotation'],
        retention=config['logging']['retention']
    )
    
    # 注册API蓝图
    api_bp = create_api_blueprint()
    app.register_blueprint(api_bp, url_prefix='/api')
    
    # 注册推荐API蓝图
    from backend.routes.recommendation import recommendation_bp
    app.register_blueprint(recommendation_bp, url_prefix='/api/recommendations')
    
    # 静态文件服务
    @app.route('/')
    def index():
        return app.send_static_file('index.html')
    
    # 错误处理
    @app.errorhandler(404)
    def not_found(error):
        return {'error': 'Resource not found'}, 404
    
    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {error}")
        return {'error': 'Internal server error'}, 500
    
    # 应用上下文处理器
    @app.before_first_request
    def initialize_services():
        """初始化AI服务和其他组件"""
        try:
            # 初始化AI服务
            ai_service = AIService(config)
            app.ai_service = ai_service
            
            # 初始化照片服务
            photo_service = PhotoService(config)
            app.photo_service = photo_service
            
            # 启动推荐和自动相册服务
            start_auto_album_service()
            start_model_training_service()
            
            logger.info("应用服务初始化完成")
        except Exception as e:
            logger.error(f"服务初始化失败: {e}")
            raise
    
    return app

def main():
    """
    主函数
    """
    # 创建必要的目录
    os.makedirs('logs', exist_ok=True)
    os.makedirs('data/photos', exist_ok=True)
    os.makedirs('data/thumbnails', exist_ok=True)
    os.makedirs('data/features', exist_ok=True)
    
    # 加载配置
    config = load_config()
    
    # 创建应用
    app = create_app()
    
    # 创建数据库表
    with app.app_context():
        db.create_all()
        logger.info("数据库表创建完成")
    
    # 注册关闭处理器
    import atexit
    def shutdown_handler():
        """应用关闭处理"""
        try:
            stop_auto_album_service()
            stop_model_training_service()
            logger.info("服务关闭完成")
        except Exception as e:
            logger.error(f"服务关闭失败: {e}")
    
    atexit.register(shutdown_handler)
    
    # 启动应用
    logger.info(f"启动智能照片管理系统 - {config['app']['name']} v{config['app']['version']}")
    logger.info(f"服务地址: http://{config['app']['host']}:{config['app']['port']}")
    
    try:
        app.run(
            host=config['app']['host'],
            port=config['app']['port'],
            debug=config['app']['debug']
        )
    except KeyboardInterrupt:
        logger.info("接收到中断信号，正在关闭服务...")
        shutdown_handler()
    except Exception as e:
        logger.error(f"应用运行错误: {e}")
        shutdown_handler()
        raise

if __name__ == '__main__':
    main()