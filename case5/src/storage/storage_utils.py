#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
存储工具函数
提供便捷的数据存储、管理和操作功能
"""

import os
import json
import pickle
import gzip
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Union, Callable, Tuple
from pathlib import Path
from datetime import datetime
from loguru import logger

from .data_manager import DataManager, DataManagerConfig, StorageBackend, DataFormat
from .database_handler import DatabaseHandler, DatabaseConfig, DatabaseType
from .file_storage import FileStorage, FileStorageConfig, FileFormat
from .cache_manager import CacheManager, CacheConfig, CacheType
from .backup_manager import BackupManager, BackupConfig, BackupType
from .exceptions import StorageError, DataValidationError


def quick_save(data: Any, path: str, format: str = "auto", 
               compress: bool = False, **kwargs) -> bool:
    """
    快速保存数据到文件
    
    Args:
        data: 要保存的数据
        path: 文件路径
        format: 数据格式 (auto, json, pickle, csv, txt)
        compress: 是否压缩
        **kwargs: 其他参数
    
    Returns:
        bool: 是否成功
    """
    try:
        # 自动检测格式
        if format == "auto":
            ext = Path(path).suffix.lower()
            if ext == ".json":
                format = "json"
            elif ext in [".pkl", ".pickle"]:
                format = "pickle"
            elif ext == ".csv":
                format = "csv"
            elif ext == ".txt":
                format = "txt"
            else:
                format = "pickle"  # 默认使用pickle
        
        # 确保目录存在
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        # 保存数据
        if compress:
            with gzip.open(path + ".gz", 'wb') as f:
                if format == "json":
                    json_str = json.dumps(data, ensure_ascii=False, indent=2, **kwargs)
                    f.write(json_str.encode('utf-8'))
                elif format == "pickle":
                    pickle.dump(data, f, **kwargs)
                elif format == "txt":
                    f.write(str(data).encode('utf-8'))
                else:
                    raise StorageError(f"压缩模式不支持格式: {format}")
        else:
            if format == "json":
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2, **kwargs)
            elif format == "pickle":
                with open(path, 'wb') as f:
                    pickle.dump(data, f, **kwargs)
            elif format == "csv":
                import pandas as pd
                if isinstance(data, pd.DataFrame):
                    data.to_csv(path, **kwargs)
                else:
                    pd.DataFrame(data).to_csv(path, **kwargs)
            elif format == "txt":
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(str(data))
            else:
                raise StorageError(f"不支持的格式: {format}")
        
        logger.debug(f"数据保存成功: {path}")
        return True
        
    except Exception as e:
        logger.error(f"保存数据失败: {e}")
        return False


def quick_load(path: str, format: str = "auto", 
               decompress: bool = False, **kwargs) -> Any:
    """
    快速从文件加载数据
    
    Args:
        path: 文件路径
        format: 数据格式 (auto, json, pickle, csv, txt)
        decompress: 是否解压缩
        **kwargs: 其他参数
    
    Returns:
        Any: 加载的数据
    """
    try:
        # 检查文件是否存在
        if decompress:
            actual_path = path + ".gz"
        else:
            actual_path = path
        
        if not os.path.exists(actual_path):
            raise StorageError(f"文件不存在: {actual_path}")
        
        # 自动检测格式
        if format == "auto":
            ext = Path(path).suffix.lower()
            if ext == ".json":
                format = "json"
            elif ext in [".pkl", ".pickle"]:
                format = "pickle"
            elif ext == ".csv":
                format = "csv"
            elif ext == ".txt":
                format = "txt"
            else:
                format = "pickle"  # 默认使用pickle
        
        # 加载数据
        if decompress:
            with gzip.open(actual_path, 'rb') as f:
                if format == "json":
                    json_str = f.read().decode('utf-8')
                    return json.loads(json_str, **kwargs)
                elif format == "pickle":
                    return pickle.load(f, **kwargs)
                elif format == "txt":
                    return f.read().decode('utf-8')
                else:
                    raise StorageError(f"压缩模式不支持格式: {format}")
        else:
            if format == "json":
                with open(actual_path, 'r', encoding='utf-8') as f:
                    return json.load(f, **kwargs)
            elif format == "pickle":
                with open(actual_path, 'rb') as f:
                    return pickle.load(f, **kwargs)
            elif format == "csv":
                import pandas as pd
                return pd.read_csv(actual_path, **kwargs)
            elif format == "txt":
                with open(actual_path, 'r', encoding='utf-8') as f:
                    return f.read()
            else:
                raise StorageError(f"不支持的格式: {format}")
        
    except Exception as e:
        logger.error(f"加载数据失败: {e}")
        raise StorageError(f"加载数据失败: {e}")


def create_default_storage(storage_dir: str = "./storage") -> DataManager:
    """
    创建默认的数据管理器
    
    Args:
        storage_dir: 存储目录
    
    Returns:
        DataManager: 数据管理器实例
    """
    try:
        config = DataManagerConfig(
            storage_backend=StorageBackend.FILE,
            storage_path=storage_dir,
            default_format=DataFormat.JSON,
            enable_compression=True,
            enable_cache=True,
            cache_size=1000,
            enable_backup=True,
            backup_interval=3600  # 1小时
        )
        
        return DataManager(config)
        
    except Exception as e:
        logger.error(f"创建默认存储失败: {e}")
        raise StorageError(f"创建默认存储失败: {e}")


def create_database_storage(db_url: str, db_type: DatabaseType = DatabaseType.SQLITE) -> DataManager:
    """
    创建数据库存储
    
    Args:
        db_url: 数据库连接URL
        db_type: 数据库类型
    
    Returns:
        DataManager: 数据管理器实例
    """
    try:
        config = DataManagerConfig(
            storage_backend=StorageBackend.DATABASE,
            database_config=DatabaseConfig(
                database_type=db_type,
                connection_string=db_url,
                pool_size=10,
                max_overflow=20,
                pool_timeout=30,
                enable_logging=True
            ),
            enable_cache=True,
            cache_size=2000
        )
        
        return DataManager(config)
        
    except Exception as e:
        logger.error(f"创建数据库存储失败: {e}")
        raise StorageError(f"创建数据库存储失败: {e}")


def create_memory_storage(cache_size: int = 10000) -> DataManager:
    """
    创建内存存储
    
    Args:
        cache_size: 缓存大小
    
    Returns:
        DataManager: 数据管理器实例
    """
    try:
        config = DataManagerConfig(
            storage_backend=StorageBackend.MEMORY,
            cache_size=cache_size,
            enable_cache=True
        )
        
        return DataManager(config)
        
    except Exception as e:
        logger.error(f"创建内存存储失败: {e}")
        raise StorageError(f"创建内存存储失败: {e}")


def backup_directory(source_dir: str, backup_dir: str = "./backups",
                    backup_type: BackupType = BackupType.FULL,
                    compress: bool = True) -> str:
    """
    备份目录
    
    Args:
        source_dir: 源目录
        backup_dir: 备份目录
        backup_type: 备份类型
        compress: 是否压缩
    
    Returns:
        str: 备份ID
    """
    try:
        from .backup_manager import CompressionFormat
        
        config = BackupConfig(
            backup_dir=backup_dir,
            compression_format=CompressionFormat.TAR_GZ if compress else CompressionFormat.NONE,
            max_backups=50,
            retention_days=30,
            enable_verification=True
        )
        
        with BackupManager(config) as backup_manager:
            backup_id = backup_manager.create_backup(source_dir, backup_type)
            logger.info(f"目录备份完成: {source_dir} -> {backup_id}")
            return backup_id
        
    except Exception as e:
        logger.error(f"备份目录失败: {e}")
        raise StorageError(f"备份目录失败: {e}")


def restore_backup(backup_id: str, target_dir: str, backup_dir: str = "./backups") -> bool:
    """
    恢复备份
    
    Args:
        backup_id: 备份ID
        target_dir: 目标目录
        backup_dir: 备份目录
    
    Returns:
        bool: 是否成功
    """
    try:
        config = BackupConfig(backup_dir=backup_dir)
        
        with BackupManager(config) as backup_manager:
            restore_id = backup_manager.restore_backup(backup_id, target_dir)
            logger.info(f"备份恢复完成: {backup_id} -> {target_dir}")
            return True
        
    except Exception as e:
        logger.error(f"恢复备份失败: {e}")
        return False


def sync_directories(source_dir: str, target_dir: str, 
                    delete_extra: bool = False) -> Dict[str, Any]:
    """
    同步目录
    
    Args:
        source_dir: 源目录
        target_dir: 目标目录
        delete_extra: 是否删除目标目录中多余的文件
    
    Returns:
        Dict[str, Any]: 同步结果
    """
    try:
        import filecmp
        
        # 确保目标目录存在
        os.makedirs(target_dir, exist_ok=True)
        
        copied_files = []
        updated_files = []
        deleted_files = []
        errors = []
        
        # 遍历源目录
        for root, dirs, files in os.walk(source_dir):
            # 创建对应的目标目录
            rel_root = os.path.relpath(root, source_dir)
            target_root = os.path.join(target_dir, rel_root) if rel_root != '.' else target_dir
            
            if not os.path.exists(target_root):
                os.makedirs(target_root, exist_ok=True)
            
            # 同步文件
            for file in files:
                source_file = os.path.join(root, file)
                rel_path = os.path.relpath(source_file, source_dir)
                target_file = os.path.join(target_dir, rel_path)
                
                try:
                    # 检查文件是否需要更新
                    if not os.path.exists(target_file):
                        # 新文件
                        os.makedirs(os.path.dirname(target_file), exist_ok=True)
                        shutil.copy2(source_file, target_file)
                        copied_files.append(rel_path)
                    elif not filecmp.cmp(source_file, target_file, shallow=False):
                        # 文件已更改
                        shutil.copy2(source_file, target_file)
                        updated_files.append(rel_path)
                        
                except Exception as e:
                    error_msg = f"同步文件失败 {rel_path}: {e}"
                    errors.append(error_msg)
                    logger.warning(error_msg)
        
        # 删除多余的文件
        if delete_extra:
            for root, dirs, files in os.walk(target_dir):
                for file in files:
                    target_file = os.path.join(root, file)
                    rel_path = os.path.relpath(target_file, target_dir)
                    source_file = os.path.join(source_dir, rel_path)
                    
                    if not os.path.exists(source_file):
                        try:
                            os.remove(target_file)
                            deleted_files.append(rel_path)
                        except Exception as e:
                            error_msg = f"删除文件失败 {rel_path}: {e}"
                            errors.append(error_msg)
                            logger.warning(error_msg)
        
        result = {
            'copied_files': copied_files,
            'updated_files': updated_files,
            'deleted_files': deleted_files,
            'total_copied': len(copied_files),
            'total_updated': len(updated_files),
            'total_deleted': len(deleted_files),
            'errors': errors,
            'success': len(errors) == 0
        }
        
        logger.info(f"目录同步完成: {source_dir} -> {target_dir} "
                   f"(复制: {len(copied_files)}, 更新: {len(updated_files)}, 删除: {len(deleted_files)})")
        
        return result
        
    except Exception as e:
        logger.error(f"同步目录失败: {e}")
        raise StorageError(f"同步目录失败: {e}")


def get_directory_size(directory: str) -> Dict[str, Any]:
    """
    获取目录大小信息
    
    Args:
        directory: 目录路径
    
    Returns:
        Dict[str, Any]: 大小信息
    """
    try:
        total_size = 0
        file_count = 0
        dir_count = 0
        largest_files = []
        
        for root, dirs, files in os.walk(directory):
            dir_count += len(dirs)
            
            for file in files:
                file_path = os.path.join(root, file)
                try:
                    file_size = os.path.getsize(file_path)
                    total_size += file_size
                    file_count += 1
                    
                    # 记录大文件
                    rel_path = os.path.relpath(file_path, directory)
                    largest_files.append((rel_path, file_size))
                    
                except Exception:
                    pass
        
        # 排序并保留前10个最大文件
        largest_files.sort(key=lambda x: x[1], reverse=True)
        largest_files = largest_files[:10]
        
        return {
            'total_size': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'total_size_gb': total_size / (1024 * 1024 * 1024),
            'file_count': file_count,
            'directory_count': dir_count,
            'average_file_size': total_size / max(file_count, 1),
            'largest_files': largest_files
        }
        
    except Exception as e:
        logger.error(f"获取目录大小失败: {e}")
        return {}


def clean_directory(directory: str, patterns: List[str] = None,
                   older_than_days: int = None, dry_run: bool = True) -> Dict[str, Any]:
    """
    清理目录
    
    Args:
        directory: 目录路径
        patterns: 要删除的文件模式列表
        older_than_days: 删除多少天前的文件
        dry_run: 是否只是预览，不实际删除
    
    Returns:
        Dict[str, Any]: 清理结果
    """
    try:
        import fnmatch
        import time
        
        if patterns is None:
            patterns = ["*.tmp", "*.log", "*.bak", "__pycache__", ".DS_Store"]
        
        cutoff_time = None
        if older_than_days is not None:
            cutoff_time = time.time() - (older_than_days * 24 * 3600)
        
        files_to_delete = []
        dirs_to_delete = []
        total_size = 0
        errors = []
        
        # 遍历目录
        for root, dirs, files in os.walk(directory, topdown=False):
            # 检查文件
            for file in files:
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, directory)
                
                should_delete = False
                
                # 检查模式匹配
                for pattern in patterns:
                    if fnmatch.fnmatch(file, pattern) or fnmatch.fnmatch(rel_path, pattern):
                        should_delete = True
                        break
                
                # 检查文件年龄
                if not should_delete and cutoff_time is not None:
                    try:
                        file_mtime = os.path.getmtime(file_path)
                        if file_mtime < cutoff_time:
                            should_delete = True
                    except Exception:
                        pass
                
                if should_delete:
                    try:
                        file_size = os.path.getsize(file_path)
                        files_to_delete.append((rel_path, file_size))
                        total_size += file_size
                        
                        if not dry_run:
                            os.remove(file_path)
                            
                    except Exception as e:
                        error_msg = f"删除文件失败 {rel_path}: {e}"
                        errors.append(error_msg)
                        logger.warning(error_msg)
            
            # 检查空目录
            for dir_name in dirs:
                dir_path = os.path.join(root, dir_name)
                rel_path = os.path.relpath(dir_path, directory)
                
                try:
                    if not os.listdir(dir_path):  # 空目录
                        dirs_to_delete.append(rel_path)
                        
                        if not dry_run:
                            os.rmdir(dir_path)
                            
                except Exception as e:
                    error_msg = f"删除目录失败 {rel_path}: {e}"
                    errors.append(error_msg)
                    logger.warning(error_msg)
        
        result = {
            'files_to_delete': [f[0] for f in files_to_delete],
            'dirs_to_delete': dirs_to_delete,
            'total_files': len(files_to_delete),
            'total_dirs': len(dirs_to_delete),
            'total_size': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'errors': errors,
            'dry_run': dry_run
        }
        
        action = "预览" if dry_run else "执行"
        logger.info(f"目录清理{action}完成: {directory} "
                   f"(文件: {len(files_to_delete)}, 目录: {len(dirs_to_delete)}, "
                   f"大小: {total_size / (1024 * 1024):.2f}MB)")
        
        return result
        
    except Exception as e:
        logger.error(f"清理目录失败: {e}")
        raise StorageError(f"清理目录失败: {e}")


def validate_data(data: Any, schema: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    验证数据格式
    
    Args:
        data: 要验证的数据
        schema: 验证模式
    
    Returns:
        Tuple[bool, List[str]]: (是否有效, 错误列表)
    """
    try:
        errors = []
        
        def validate_field(value, field_schema, field_path=""):
            """验证单个字段"""
            field_type = field_schema.get('type')
            required = field_schema.get('required', False)
            
            # 检查必填字段
            if required and value is None:
                errors.append(f"字段 {field_path} 是必填的")
                return
            
            if value is None:
                return
            
            # 检查类型
            if field_type == 'string' and not isinstance(value, str):
                errors.append(f"字段 {field_path} 应该是字符串类型")
            elif field_type == 'integer' and not isinstance(value, int):
                errors.append(f"字段 {field_path} 应该是整数类型")
            elif field_type == 'float' and not isinstance(value, (int, float)):
                errors.append(f"字段 {field_path} 应该是数字类型")
            elif field_type == 'boolean' and not isinstance(value, bool):
                errors.append(f"字段 {field_path} 应该是布尔类型")
            elif field_type == 'list' and not isinstance(value, list):
                errors.append(f"字段 {field_path} 应该是列表类型")
            elif field_type == 'dict' and not isinstance(value, dict):
                errors.append(f"字段 {field_path} 应该是字典类型")
            
            # 检查值范围
            min_value = field_schema.get('min')
            max_value = field_schema.get('max')
            
            if min_value is not None and isinstance(value, (int, float)) and value < min_value:
                errors.append(f"字段 {field_path} 的值应该大于等于 {min_value}")
            
            if max_value is not None and isinstance(value, (int, float)) and value > max_value:
                errors.append(f"字段 {field_path} 的值应该小于等于 {max_value}")
            
            # 检查字符串长度
            min_length = field_schema.get('min_length')
            max_length = field_schema.get('max_length')
            
            if isinstance(value, str):
                if min_length is not None and len(value) < min_length:
                    errors.append(f"字段 {field_path} 的长度应该大于等于 {min_length}")
                
                if max_length is not None and len(value) > max_length:
                    errors.append(f"字段 {field_path} 的长度应该小于等于 {max_length}")
            
            # 检查枚举值
            enum_values = field_schema.get('enum')
            if enum_values is not None and value not in enum_values:
                errors.append(f"字段 {field_path} 的值应该是 {enum_values} 中的一个")
            
            # 递归验证嵌套对象
            if field_type == 'dict' and isinstance(value, dict):
                properties = field_schema.get('properties', {})
                for prop_name, prop_schema in properties.items():
                    prop_path = f"{field_path}.{prop_name}" if field_path else prop_name
                    validate_field(value.get(prop_name), prop_schema, prop_path)
            
            # 验证列表元素
            if field_type == 'list' and isinstance(value, list):
                items_schema = field_schema.get('items')
                if items_schema:
                    for i, item in enumerate(value):
                        item_path = f"{field_path}[{i}]" if field_path else f"[{i}]"
                        validate_field(item, items_schema, item_path)
        
        # 验证根对象
        if isinstance(schema, dict) and 'properties' in schema:
            if not isinstance(data, dict):
                errors.append("数据应该是字典类型")
            else:
                for field_name, field_schema in schema['properties'].items():
                    validate_field(data.get(field_name), field_schema, field_name)
        else:
            validate_field(data, schema)
        
        return len(errors) == 0, errors
        
    except Exception as e:
        logger.error(f"数据验证失败: {e}")
        return False, [f"验证过程出错: {e}"]


def create_temp_storage(prefix: str = "temp_storage") -> Tuple[str, Callable]:
    """
    创建临时存储目录
    
    Args:
        prefix: 目录前缀
    
    Returns:
        Tuple[str, Callable]: (临时目录路径, 清理函数)
    """
    try:
        temp_dir = tempfile.mkdtemp(prefix=prefix)
        
        def cleanup():
            """清理临时目录"""
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                    logger.debug(f"临时目录已清理: {temp_dir}")
            except Exception as e:
                logger.warning(f"清理临时目录失败: {e}")
        
        logger.debug(f"临时存储目录已创建: {temp_dir}")
        return temp_dir, cleanup
        
    except Exception as e:
        logger.error(f"创建临时存储失败: {e}")
        raise StorageError(f"创建临时存储失败: {e}")


def monitor_storage_usage(directory: str, threshold_mb: float = 1000.0) -> Dict[str, Any]:
    """
    监控存储使用情况
    
    Args:
        directory: 监控目录
        threshold_mb: 警告阈值(MB)
    
    Returns:
        Dict[str, Any]: 监控结果
    """
    try:
        import psutil
        
        # 获取目录大小
        dir_info = get_directory_size(directory)
        
        # 获取磁盘使用情况
        disk_usage = psutil.disk_usage(directory)
        
        # 计算使用率
        usage_ratio = dir_info['total_size'] / disk_usage.total
        free_space_mb = disk_usage.free / (1024 * 1024)
        
        # 检查警告条件
        warnings = []
        if dir_info['total_size_mb'] > threshold_mb:
            warnings.append(f"目录大小超过阈值: {dir_info['total_size_mb']:.2f}MB > {threshold_mb}MB")
        
        if free_space_mb < 1000:  # 少于1GB
            warnings.append(f"磁盘剩余空间不足: {free_space_mb:.2f}MB")
        
        if usage_ratio > 0.9:  # 使用率超过90%
            warnings.append(f"磁盘使用率过高: {usage_ratio * 100:.1f}%")
        
        return {
            'directory': directory,
            'directory_size_mb': dir_info['total_size_mb'],
            'directory_size_gb': dir_info['total_size_gb'],
            'file_count': dir_info['file_count'],
            'disk_total_gb': disk_usage.total / (1024 * 1024 * 1024),
            'disk_used_gb': disk_usage.used / (1024 * 1024 * 1024),
            'disk_free_gb': disk_usage.free / (1024 * 1024 * 1024),
            'disk_usage_ratio': disk_usage.used / disk_usage.total,
            'directory_usage_ratio': usage_ratio,
            'warnings': warnings,
            'status': 'warning' if warnings else 'ok',
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"监控存储使用失败: {e}")
        return {
            'directory': directory,
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }


# 便捷函数别名
save = quick_save
load = quick_load
backup = backup_directory
restore = restore_backup
sync = sync_directories
clean = clean_directory
validate = validate_data
monitor = monitor_storage_usage