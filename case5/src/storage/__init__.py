#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据存储和管理系统
提供数据持久化、查询、备份等功能
"""

__version__ = "1.0.0"
__author__ = "Ascend310 Team"

# 核心组件
from .data_manager import (
    DataManager,
    DataManagerConfig,
    StorageBackend,
    DataQuery,
    QueryResult,
    DataRecord,
    StorageStats
)

from .database_handler import (
    DatabaseHandler,
    DatabaseConfig,
    ConnectionPool,
    QueryBuilder,
    TransactionManager
)

from .file_storage import (
    FileStorage,
    FileStorageConfig,
    FileFormat,
    CompressionType,
    FileMetadata
)

from .cache_manager import (
    CacheManager,
    CacheConfig,
    CacheStrategy,
    CacheEntry,
    CacheStats
)

from .backup_manager import (
    BackupManager,
    BackupConfig,
    BackupStrategy,
    BackupJob,
    RestoreJob
)

# 工具函数
from .storage_utils import (
    create_default_storage,
    quick_save,
    quick_load,
    validate_data_format,
    optimize_storage
)

# 异常类
from .exceptions import (
    StorageError,
    DatabaseError,
    FileStorageError,
    CacheError,
    BackupError,
    DataValidationError
)

# 配置模块级日志
import logging
from loguru import logger

# 设置模块日志
logging.getLogger(__name__).addHandler(logging.NullHandler())

# 导出的公共接口
__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    
    # 核心组件
    "DataManager",
    "DataManagerConfig",
    "StorageBackend",
    "DataQuery",
    "QueryResult",
    "DataRecord",
    "StorageStats",
    
    "DatabaseHandler",
    "DatabaseConfig",
    "ConnectionPool",
    "QueryBuilder",
    "TransactionManager",
    
    "FileStorage",
    "FileStorageConfig",
    "FileFormat",
    "CompressionType",
    "FileMetadata",
    
    "CacheManager",
    "CacheConfig",
    "CacheStrategy",
    "CacheEntry",
    "CacheStats",
    
    "BackupManager",
    "BackupConfig",
    "BackupStrategy",
    "BackupJob",
    "RestoreJob",
    
    # 工具函数
    "create_default_storage",
    "quick_save",
    "quick_load",
    "validate_data_format",
    "optimize_storage",
    
    # 异常类
    "StorageError",
    "DatabaseError",
    "FileStorageError",
    "CacheError",
    "BackupError",
    "DataValidationError"
]


def create_default_storage(storage_path: str = "./data", 
                          enable_cache: bool = True,
                          enable_backup: bool = True) -> DataManager:
    """
    创建默认的数据存储管理器
    
    Args:
        storage_path: 存储路径
        enable_cache: 是否启用缓存
        enable_backup: 是否启用备份
        
    Returns:
        DataManager: 数据管理器实例
    """
    try:
        config = DataManagerConfig(
            storage_backend=StorageBackend.FILE,
            storage_path=storage_path,
            enable_cache=enable_cache,
            enable_backup=enable_backup
        )
        
        manager = DataManager(config)
        logger.info(f"创建默认数据存储管理器: {storage_path}")
        
        return manager
        
    except Exception as e:
        logger.error(f"创建默认存储管理器失败: {e}")
        raise StorageError(f"创建默认存储管理器失败: {e}")


def quick_save(data, key: str, storage_path: str = "./data") -> bool:
    """
    快速保存数据
    
    Args:
        data: 要保存的数据
        key: 数据键
        storage_path: 存储路径
        
    Returns:
        bool: 是否成功
    """
    try:
        manager = create_default_storage(storage_path)
        return manager.save_data(key, data)
        
    except Exception as e:
        logger.error(f"快速保存数据失败: {e}")
        return False


def quick_load(key: str, storage_path: str = "./data"):
    """
    快速加载数据
    
    Args:
        key: 数据键
        storage_path: 存储路径
        
    Returns:
        数据或None
    """
    try:
        manager = create_default_storage(storage_path)
        return manager.load_data(key)
        
    except Exception as e:
        logger.error(f"快速加载数据失败: {e}")
        return None


# 模块初始化
logger.info(f"数据存储模块初始化完成 v{__version__}")