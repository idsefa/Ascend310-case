#!/usr/bin/env python3
"""
数据库初始化脚本
用于创建数据库表和初始化基础数据
"""

import os
import sys
import logging
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.models import (
    init_database, 
    test_database_connection,
    get_database_info,
    get_db_session
)
from backend.models.photo_dao import TagDAO, AlbumDAO
from backend.utils.config_loader import get_config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_default_tags():
    """创建默认标签"""
    default_tags = [
        # 人物相关
        {'name': 'Family', 'category': 'person', 'color': '#FF6B6B'},
        {'name': 'Friends', 'category': 'person', 'color': '#4ECDC4'},
        {'name': 'Children', 'category': 'person', 'color': '#45B7D1'},
        {'name': 'Portrait', 'category': 'person', 'color': '#96CEB4'},
        
        # 场景相关
        {'name': 'Indoor', 'category': 'scene', 'color': '#FFEAA7'},
        {'name': 'Outdoor', 'category': 'scene', 'color': '#DDA0DD'},
        {'name': 'Nature', 'category': 'scene', 'color': '#98D8C8'},
        {'name': 'City', 'category': 'scene', 'color': '#F7DC6F'},
        {'name': 'Beach', 'category': 'scene', 'color': '#AED6F1'},
        {'name': 'Mountain', 'category': 'scene', 'color': '#A9DFBF'},
        {'name': 'Forest', 'category': 'scene', 'color': '#A3E4D7'},
        {'name': 'Building', 'category': 'scene', 'color': '#D7DBDD'},
        
        # 活动相关
        {'name': 'Travel', 'category': 'activity', 'color': '#F8C471'},
        {'name': 'Party', 'category': 'activity', 'color': '#BB8FCE'},
        {'name': 'Wedding', 'category': 'activity', 'color': '#F1948A'},
        {'name': 'Birthday', 'category': 'activity', 'color': '#85C1E9'},
        {'name': 'Holiday', 'category': 'activity', 'color': '#F9E79F'},
        {'name': 'Work', 'category': 'activity', 'color': '#D5A6BD'},
        {'name': 'Sports', 'category': 'activity', 'color': '#A9CCE3'},
        {'name': 'Food', 'category': 'activity', 'color': '#FADBD8'},
        
        # 时间相关
        {'name': 'Morning', 'category': 'time', 'color': '#FEF9E7'},
        {'name': 'Afternoon', 'category': 'time', 'color': '#FDF2E9'},
        {'name': 'Evening', 'category': 'time', 'color': '#EAEDED'},
        {'name': 'Night', 'category': 'time', 'color': '#D5DBDB'},
        
        # 季节相关
        {'name': 'Spring', 'category': 'season', 'color': '#D5F4E6'},
        {'name': 'Summer', 'category': 'season', 'color': '#FDEAA7'},
        {'name': 'Autumn', 'category': 'season', 'color': '#F8D7DA'},
        {'name': 'Winter', 'category': 'season', 'color': '#D1ECF1'},
        
        # 质量相关
        {'name': 'Favorite', 'category': 'quality', 'color': '#FF6B6B'},
        {'name': 'Best', 'category': 'quality', 'color': '#4ECDC4'},
        {'name': 'Good', 'category': 'quality', 'color': '#45B7D1'},
        {'name': 'Archive', 'category': 'quality', 'color': '#95A5A6'},
    ]
    
    try:
        with get_db_session() as session:
            created_count = 0
            for tag_data in default_tags:
                existing_tag = TagDAO.get_tag_by_name(session, tag_data['name'])
                if not existing_tag:
                    TagDAO.create_tag(session, tag_data)
                    created_count += 1
                    logger.info(f"Created tag: {tag_data['name']}")
            
            logger.info(f"Created {created_count} default tags")
            
    except Exception as e:
        logger.error(f"Failed to create default tags: {e}")
        raise

def create_default_albums():
    """创建默认相册"""
    default_albums = [
        {
            'name': 'All Photos',
            'description': 'All uploaded photos',
            'album_type': 'smart',
            'smart_rules': {'all': True}
        },
        {
            'name': 'Favorites',
            'description': 'Favorite photos',
            'album_type': 'smart',
            'smart_rules': {'tags': ['Favorite']}
        },
        {
            'name': 'People',
            'description': 'Photos with people',
            'album_type': 'smart',
            'smart_rules': {'has_faces': True}
        },
        {
            'name': 'Recent',
            'description': 'Recently uploaded photos',
            'album_type': 'smart',
            'smart_rules': {'recent_days': 30}
        },
        {
            'name': 'Travel',
            'description': 'Travel photos',
            'album_type': 'smart',
            'smart_rules': {'tags': ['Travel']}
        }
    ]
    
    try:
        with get_db_session() as session:
            created_count = 0
            for album_data in default_albums:
                # 检查是否已存在同名相册
                existing_album = session.query(Album).filter(
                    Album.name == album_data['name']
                ).first()
                
                if not existing_album:
                    AlbumDAO.create_album(session, album_data)
                    created_count += 1
                    logger.info(f"Created album: {album_data['name']}")
            
            logger.info(f"Created {created_count} default albums")
            
    except Exception as e:
        logger.error(f"Failed to create default albums: {e}")
        raise

def create_directories():
    """创建必要的目录"""
    config = get_config()
    
    directories = [
        config.get('storage', {}).get('photos_path', 'data/photos'),
        config.get('storage', {}).get('thumbnails_path', 'data/thumbnails'),
        config.get('storage', {}).get('features_path', 'data/features'),
        config.get('ai_models', {}).get('models_path', 'data/models'),
        config.get('logging', {}).get('log_dir', 'logs'),
        'temp',
        'uploads'
    ]
    
    for directory in directories:
        try:
            os.makedirs(directory, exist_ok=True)
            logger.info(f"Created directory: {directory}")
        except Exception as e:
            logger.error(f"Failed to create directory {directory}: {e}")
            raise

def verify_database():
    """验证数据库连接和表结构"""
    logger.info("Verifying database connection...")
    
    if not test_database_connection():
        raise Exception("Database connection test failed")
    
    logger.info("Database connection verified")
    
    # 获取数据库信息
    db_info = get_database_info()
    logger.info(f"Database info: {db_info}")
    
    # 验证表是否存在
    try:
        with get_db_session() as session:
            # 简单查询测试各个表
            from backend.models.photo_model import Photo, Person, Tag, Album
            
            session.query(Photo).count()
            session.query(Person).count()
            session.query(Tag).count()
            session.query(Album).count()
            
            logger.info("All database tables verified")
            
    except Exception as e:
        logger.error(f"Database table verification failed: {e}")
        raise

def main():
    """主函数"""
    logger.info("Starting database initialization...")
    
    try:
        # 1. 创建目录
        logger.info("Creating directories...")
        create_directories()
        
        # 2. 初始化数据库
        logger.info("Initializing database...")
        init_database()
        
        # 3. 验证数据库
        logger.info("Verifying database...")
        verify_database()
        
        # 4. 创建默认数据
        logger.info("Creating default tags...")
        create_default_tags()
        
        logger.info("Creating default albums...")
        create_default_albums()
        
        logger.info("Database initialization completed successfully!")
        
        # 显示统计信息
        with get_db_session() as session:
            from backend.models.photo_model import Photo, Person, Tag, Album
            
            stats = {
                'photos': session.query(Photo).count(),
                'persons': session.query(Person).count(),
                'tags': session.query(Tag).count(),
                'albums': session.query(Album).count()
            }
            
            logger.info(f"Database statistics: {stats}")
        
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()