from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from contextlib import contextmanager
import logging
import os
from typing import Generator

from .photo_model import Base
from ..utils.config_loader import get_config

logger = logging.getLogger(__name__)

class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self):
        self.engine = None
        self.SessionLocal = None
        self._initialized = False
    
    def initialize(self):
        """初始化数据库连接"""
        if self._initialized:
            return
        
        config = get_config()
        db_config = config.get('database', {})
        
        # 构建数据库URL
        db_type = db_config.get('type', 'sqlite')
        
        if db_type == 'sqlite':
            db_path = db_config.get('path', 'data/photos.db')
            # 确保数据库目录存在
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            database_url = f"sqlite:///{db_path}"
            
            # SQLite特定配置
            self.engine = create_engine(
                database_url,
                poolclass=StaticPool,
                connect_args={
                    "check_same_thread": False,
                    "timeout": 30
                },
                echo=db_config.get('echo', False)
            )
            
            # 启用SQLite外键约束
            @event.listens_for(self.engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.execute("PRAGMA cache_size=10000")
                cursor.execute("PRAGMA temp_store=MEMORY")
                cursor.close()
        
        elif db_type == 'mysql':
            host = db_config.get('host', 'localhost')
            port = db_config.get('port', 3306)
            username = db_config.get('username', 'root')
            password = db_config.get('password', '')
            database = db_config.get('database', 'photo_manager')
            
            database_url = f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}?charset=utf8mb4"
            
            self.engine = create_engine(
                database_url,
                pool_size=db_config.get('pool_size', 10),
                max_overflow=db_config.get('max_overflow', 20),
                pool_timeout=db_config.get('pool_timeout', 30),
                pool_recycle=db_config.get('pool_recycle', 3600),
                echo=db_config.get('echo', False)
            )
        
        elif db_type == 'postgresql':
            host = db_config.get('host', 'localhost')
            port = db_config.get('port', 5432)
            username = db_config.get('username', 'postgres')
            password = db_config.get('password', '')
            database = db_config.get('database', 'photo_manager')
            
            database_url = f"postgresql://{username}:{password}@{host}:{port}/{database}"
            
            self.engine = create_engine(
                database_url,
                pool_size=db_config.get('pool_size', 10),
                max_overflow=db_config.get('max_overflow', 20),
                pool_timeout=db_config.get('pool_timeout', 30),
                pool_recycle=db_config.get('pool_recycle', 3600),
                echo=db_config.get('echo', False)
            )
        
        else:
            raise ValueError(f"Unsupported database type: {db_type}")
        
        # 创建会话工厂
        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )
        
        self._initialized = True
        logger.info(f"Database initialized with {db_type} engine")
    
    def create_tables(self):
        """创建所有表"""
        if not self._initialized:
            self.initialize()
        
        try:
            Base.metadata.create_all(bind=self.engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    def drop_tables(self):
        """删除所有表（谨慎使用）"""
        if not self._initialized:
            self.initialize()
        
        try:
            Base.metadata.drop_all(bind=self.engine)
            logger.info("Database tables dropped successfully")
        except Exception as e:
            logger.error(f"Failed to drop database tables: {e}")
            raise
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """获取数据库会话（上下文管理器）"""
        if not self._initialized:
            self.initialize()
        
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()
    
    def get_session_direct(self) -> Session:
        """直接获取数据库会话（需要手动管理）"""
        if not self._initialized:
            self.initialize()
        
        return self.SessionLocal()
    
    def test_connection(self) -> bool:
        """测试数据库连接"""
        try:
            if not self._initialized:
                self.initialize()
            
            with self.get_session() as session:
                session.execute("SELECT 1")
            
            logger.info("Database connection test successful")
            return True
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            return False
    
    def get_engine_info(self) -> dict:
        """获取数据库引擎信息"""
        if not self._initialized:
            return {"status": "not_initialized"}
        
        return {
            "status": "initialized",
            "url": str(self.engine.url).replace(self.engine.url.password or '', '***'),
            "pool_size": getattr(self.engine.pool, 'size', None),
            "checked_out": getattr(self.engine.pool, 'checkedout', None),
            "overflow": getattr(self.engine.pool, 'overflow', None),
        }

# 全局数据库管理器实例
db_manager = DatabaseManager()

# 便捷函数
def get_db_session():
    """获取数据库会话的便捷函数"""
    return db_manager.get_session()

def get_db_session_direct():
    """直接获取数据库会话的便捷函数"""
    return db_manager.get_session_direct()

def init_database():
    """初始化数据库的便捷函数"""
    db_manager.initialize()
    db_manager.create_tables()

def test_database_connection():
    """测试数据库连接的便捷函数"""
    return db_manager.test_connection()

def get_database_info():
    """获取数据库信息的便捷函数"""
    return db_manager.get_engine_info()

# 数据库依赖注入（用于FastAPI等框架）
def get_db():
    """数据库依赖注入函数"""
    with db_manager.get_session() as session:
        yield session