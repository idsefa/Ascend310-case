#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件存储模块
提供文件系统的数据存储、管理和操作功能
"""

import os
import json
import pickle
import gzip
import shutil
import hashlib
import time
import threading
from typing import Dict, Any, Optional, List, Union, BinaryIO, TextIO
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
from contextlib import contextmanager
from loguru import logger

from .exceptions import (
    FileStorageError, DataValidationError, StorageQuotaError,
    ConfigurationError
)


class FileFormat(Enum):
    """文件格式"""
    JSON = "json"
    PICKLE = "pickle"
    CSV = "csv"
    BINARY = "binary"
    TEXT = "text"
    PARQUET = "parquet"
    HDF5 = "hdf5"


class CompressionType(Enum):
    """压缩类型"""
    NONE = "none"
    GZIP = "gzip"
    BZIP2 = "bzip2"
    LZMA = "lzma"


class AccessMode(Enum):
    """访问模式"""
    READ_ONLY = "r"
    WRITE_ONLY = "w"
    READ_WRITE = "rw"
    APPEND = "a"


@dataclass
class FileStorageConfig:
    """文件存储配置"""
    base_path: str = "./data"
    max_file_size: int = 100 * 1024 * 1024  # 100MB
    max_total_size: int = 10 * 1024 * 1024 * 1024  # 10GB
    default_format: FileFormat = FileFormat.JSON
    default_compression: CompressionType = CompressionType.NONE
    enable_backup: bool = True
    backup_count: int = 5
    enable_checksum: bool = True
    enable_encryption: bool = False
    encryption_key: Optional[str] = None
    auto_create_dirs: bool = True
    file_permissions: int = 0o644
    dir_permissions: int = 0o755
    enable_logging: bool = True
    log_file_operations: bool = True
    cache_enabled: bool = True
    cache_size: int = 1000
    cache_ttl: int = 3600


@dataclass
class FileInfo:
    """文件信息"""
    file_path: str
    file_size: int
    created_time: float
    modified_time: float
    accessed_time: float
    checksum: Optional[str]
    format: FileFormat
    compression: CompressionType
    is_encrypted: bool
    metadata: Dict[str, Any]


@dataclass
class StorageStats:
    """存储统计信息"""
    total_files: int
    total_size: int
    available_space: int
    used_space_ratio: float
    file_count_by_format: Dict[str, int]
    size_by_format: Dict[str, int]
    recent_operations: List[Dict[str, Any]]


class FileCache:
    """文件缓存"""
    
    def __init__(self, max_size: int = 1000, ttl: int = 3600):
        """初始化文件缓存"""
        self.max_size = max_size
        self.ttl = ttl
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._access_times: Dict[str, float] = {}
        self._lock = threading.RLock()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存数据"""
        with self._lock:
            if key not in self._cache:
                return None
            
            # 检查TTL
            if time.time() - self._cache[key]['timestamp'] > self.ttl:
                self._remove(key)
                return None
            
            # 更新访问时间
            self._access_times[key] = time.time()
            return self._cache[key]['data']
    
    def put(self, key: str, data: Any):
        """存储缓存数据"""
        with self._lock:
            # 检查缓存大小
            if len(self._cache) >= self.max_size:
                self._evict_lru()
            
            self._cache[key] = {
                'data': data,
                'timestamp': time.time()
            }
            self._access_times[key] = time.time()
    
    def remove(self, key: str):
        """移除缓存数据"""
        with self._lock:
            self._remove(key)
    
    def _remove(self, key: str):
        """内部移除方法"""
        self._cache.pop(key, None)
        self._access_times.pop(key, None)
    
    def _evict_lru(self):
        """LRU淘汰"""
        if not self._access_times:
            return
        
        # 找到最久未访问的键
        lru_key = min(self._access_times.keys(), key=lambda k: self._access_times[k])
        self._remove(lru_key)
    
    def clear(self):
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self._access_times.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计"""
        with self._lock:
            return {
                'cache_size': len(self._cache),
                'max_size': self.max_size,
                'hit_ratio': 0.0,  # 需要额外跟踪
                'ttl': self.ttl
            }


class FileOperationLogger:
    """文件操作日志记录器"""
    
    def __init__(self, enabled: bool = True):
        """初始化操作日志记录器"""
        self.enabled = enabled
        self.operations: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
        self.max_operations = 1000
    
    def log_operation(self, operation: str, file_path: str, 
                     success: bool = True, error: Optional[str] = None,
                     metadata: Optional[Dict[str, Any]] = None):
        """记录文件操作"""
        if not self.enabled:
            return
        
        with self._lock:
            operation_record = {
                'timestamp': time.time(),
                'operation': operation,
                'file_path': file_path,
                'success': success,
                'error': error,
                'metadata': metadata or {}
            }
            
            self.operations.append(operation_record)
            
            # 保持操作记录数量在限制内
            if len(self.operations) > self.max_operations:
                self.operations = self.operations[-self.max_operations:]
    
    def get_recent_operations(self, count: int = 100) -> List[Dict[str, Any]]:
        """获取最近的操作记录"""
        with self._lock:
            return self.operations[-count:]
    
    def get_operation_stats(self) -> Dict[str, Any]:
        """获取操作统计"""
        with self._lock:
            if not self.operations:
                return {
                    'total_operations': 0,
                    'success_rate': 0.0,
                    'operations_by_type': {},
                    'recent_errors': []
                }
            
            total = len(self.operations)
            successful = sum(1 for op in self.operations if op['success'])
            
            operations_by_type = {}
            for op in self.operations:
                op_type = op['operation']
                operations_by_type[op_type] = operations_by_type.get(op_type, 0) + 1
            
            recent_errors = [
                op for op in self.operations[-50:] 
                if not op['success']
            ]
            
            return {
                'total_operations': total,
                'success_rate': successful / total,
                'operations_by_type': operations_by_type,
                'recent_errors': recent_errors
            }


class FileStorage:
    """文件存储主类"""
    
    def __init__(self, config: FileStorageConfig):
        """初始化文件存储"""
        self.config = config
        self.base_path = Path(config.base_path)
        self.cache = FileCache(config.cache_size, config.cache_ttl) if config.cache_enabled else None
        self.operation_logger = FileOperationLogger(config.log_file_operations)
        
        # 创建基础目录
        if config.auto_create_dirs:
            self._ensure_directory(self.base_path)
        
        # 统计信息
        self.read_count = 0
        self.write_count = 0
        self.delete_count = 0
        self.error_count = 0
        
        logger.info(f"文件存储初始化完成: {self.base_path}")
    
    def _ensure_directory(self, path: Path):
        """确保目录存在"""
        try:
            path.mkdir(parents=True, exist_ok=True)
            if hasattr(os, 'chmod'):
                os.chmod(path, self.config.dir_permissions)
        except Exception as e:
            raise FileStorageError(f"创建目录失败: {e}", str(path))
    
    def _get_file_path(self, key: str) -> Path:
        """获取文件路径"""
        # 清理键名，防止路径遍历攻击
        safe_key = key.replace('..', '').replace('/', '_').replace('\\', '_')
        return self.base_path / safe_key
    
    def _calculate_checksum(self, data: bytes) -> str:
        """计算数据校验和"""
        return hashlib.sha256(data).hexdigest()
    
    def _compress_data(self, data: bytes, compression: CompressionType) -> bytes:
        """压缩数据"""
        try:
            if compression == CompressionType.GZIP:
                return gzip.compress(data)
            elif compression == CompressionType.BZIP2:
                import bz2
                return bz2.compress(data)
            elif compression == CompressionType.LZMA:
                import lzma
                return lzma.compress(data)
            else:
                return data
        except Exception as e:
            raise FileStorageError(f"数据压缩失败: {e}")
    
    def _decompress_data(self, data: bytes, compression: CompressionType) -> bytes:
        """解压缩数据"""
        try:
            if compression == CompressionType.GZIP:
                return gzip.decompress(data)
            elif compression == CompressionType.BZIP2:
                import bz2
                return bz2.decompress(data)
            elif compression == CompressionType.LZMA:
                import lzma
                return lzma.decompress(data)
            else:
                return data
        except Exception as e:
            raise FileStorageError(f"数据解压缩失败: {e}")
    
    def _serialize_data(self, data: Any, format: FileFormat) -> bytes:
        """序列化数据"""
        try:
            if format == FileFormat.JSON:
                return json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8')
            elif format == FileFormat.PICKLE:
                return pickle.dumps(data)
            elif format == FileFormat.TEXT:
                if isinstance(data, str):
                    return data.encode('utf-8')
                else:
                    return str(data).encode('utf-8')
            elif format == FileFormat.BINARY:
                if isinstance(data, bytes):
                    return data
                else:
                    raise FileStorageError("二进制格式需要bytes类型数据")
            else:
                raise FileStorageError(f"不支持的序列化格式: {format}")
        except Exception as e:
            raise FileStorageError(f"数据序列化失败: {e}")
    
    def _deserialize_data(self, data: bytes, format: FileFormat) -> Any:
        """反序列化数据"""
        try:
            if format == FileFormat.JSON:
                return json.loads(data.decode('utf-8'))
            elif format == FileFormat.PICKLE:
                return pickle.loads(data)
            elif format == FileFormat.TEXT:
                return data.decode('utf-8')
            elif format == FileFormat.BINARY:
                return data
            else:
                raise FileStorageError(f"不支持的反序列化格式: {format}")
        except Exception as e:
            raise FileStorageError(f"数据反序列化失败: {e}")
    
    def _check_file_size(self, size: int):
        """检查文件大小限制"""
        if size > self.config.max_file_size:
            raise StorageQuotaError(
                f"文件大小超出限制: {size} > {self.config.max_file_size}",
                current_size=size,
                max_size=self.config.max_file_size
            )
    
    def _check_total_size(self):
        """检查总存储大小限制"""
        try:
            total_size = self._calculate_total_size()
            if total_size > self.config.max_total_size:
                raise StorageQuotaError(
                    f"总存储大小超出限制: {total_size} > {self.config.max_total_size}",
                    current_size=total_size,
                    max_size=self.config.max_total_size
                )
        except Exception as e:
            logger.warning(f"检查总存储大小失败: {e}")
    
    def _calculate_total_size(self) -> int:
        """计算总存储大小"""
        total_size = 0
        try:
            for root, dirs, files in os.walk(self.base_path):
                for file in files:
                    file_path = Path(root) / file
                    if file_path.exists():
                        total_size += file_path.stat().st_size
        except Exception as e:
            logger.warning(f"计算总存储大小失败: {e}")
        
        return total_size
    
    def save(self, key: str, data: Any, 
             format: Optional[FileFormat] = None,
             compression: Optional[CompressionType] = None,
             metadata: Optional[Dict[str, Any]] = None) -> bool:
        """保存数据到文件"""
        start_time = time.time()
        file_path = None
        
        try:
            # 使用默认配置
            format = format or self.config.default_format
            compression = compression or self.config.default_compression
            metadata = metadata or {}
            
            # 获取文件路径
            file_path = self._get_file_path(key)
            
            # 确保目录存在
            if self.config.auto_create_dirs:
                self._ensure_directory(file_path.parent)
            
            # 序列化数据
            serialized_data = self._serialize_data(data, format)
            
            # 检查文件大小
            self._check_file_size(len(serialized_data))
            
            # 压缩数据
            compressed_data = self._compress_data(serialized_data, compression)
            
            # 计算校验和
            checksum = None
            if self.config.enable_checksum:
                checksum = self._calculate_checksum(compressed_data)
            
            # 写入文件
            with open(file_path, 'wb') as f:
                f.write(compressed_data)
            
            # 设置文件权限
            if hasattr(os, 'chmod'):
                os.chmod(file_path, self.config.file_permissions)
            
            # 保存元数据
            file_info = FileInfo(
                file_path=str(file_path),
                file_size=len(compressed_data),
                created_time=time.time(),
                modified_time=time.time(),
                accessed_time=time.time(),
                checksum=checksum,
                format=format,
                compression=compression,
                is_encrypted=self.config.enable_encryption,
                metadata=metadata
            )
            
            self._save_file_info(key, file_info)
            
            # 更新缓存
            if self.cache:
                self.cache.put(key, data)
            
            # 检查总存储大小
            self._check_total_size()
            
            # 记录操作
            self.operation_logger.log_operation(
                'save', str(file_path), True,
                metadata={'format': format.value, 'compression': compression.value}
            )
            
            self.write_count += 1
            
            duration = time.time() - start_time
            logger.debug(f"文件保存成功: {key} (耗时: {duration:.3f}s)")
            
            return True
            
        except Exception as e:
            self.error_count += 1
            error_msg = f"保存文件失败: {e}"
            
            self.operation_logger.log_operation(
                'save', str(file_path) if file_path else key, False, error_msg
            )
            
            logger.error(error_msg)
            raise FileStorageError(error_msg, str(file_path) if file_path else key)
    
    def load(self, key: str) -> Any:
        """从文件加载数据"""
        start_time = time.time()
        file_path = None
        
        try:
            # 检查缓存
            if self.cache:
                cached_data = self.cache.get(key)
                if cached_data is not None:
                    logger.debug(f"从缓存加载数据: {key}")
                    return cached_data
            
            # 获取文件路径
            file_path = self._get_file_path(key)
            
            if not file_path.exists():
                raise FileStorageError(f"文件不存在: {key}", str(file_path))
            
            # 加载文件信息
            file_info = self._load_file_info(key)
            
            # 读取文件
            with open(file_path, 'rb') as f:
                compressed_data = f.read()
            
            # 验证校验和
            if self.config.enable_checksum and file_info and file_info.checksum:
                current_checksum = self._calculate_checksum(compressed_data)
                if current_checksum != file_info.checksum:
                    raise FileStorageError(f"文件校验和不匹配: {key}", str(file_path))
            
            # 解压缩数据
            compression = file_info.compression if file_info else self.config.default_compression
            serialized_data = self._decompress_data(compressed_data, compression)
            
            # 反序列化数据
            format = file_info.format if file_info else self.config.default_format
            data = self._deserialize_data(serialized_data, format)
            
            # 更新缓存
            if self.cache:
                self.cache.put(key, data)
            
            # 更新访问时间
            if file_info:
                file_info.accessed_time = time.time()
                self._save_file_info(key, file_info)
            
            # 记录操作
            self.operation_logger.log_operation('load', str(file_path), True)
            
            self.read_count += 1
            
            duration = time.time() - start_time
            logger.debug(f"文件加载成功: {key} (耗时: {duration:.3f}s)")
            
            return data
            
        except Exception as e:
            self.error_count += 1
            error_msg = f"加载文件失败: {e}"
            
            self.operation_logger.log_operation(
                'load', str(file_path) if file_path else key, False, error_msg
            )
            
            logger.error(error_msg)
            raise FileStorageError(error_msg, str(file_path) if file_path else key)
    
    def delete(self, key: str) -> bool:
        """删除文件"""
        file_path = None
        
        try:
            # 获取文件路径
            file_path = self._get_file_path(key)
            
            if not file_path.exists():
                logger.warning(f"要删除的文件不存在: {key}")
                return False
            
            # 备份文件（如果启用）
            if self.config.enable_backup:
                self._backup_file(file_path)
            
            # 删除文件
            file_path.unlink()
            
            # 删除文件信息
            self._delete_file_info(key)
            
            # 从缓存中移除
            if self.cache:
                self.cache.remove(key)
            
            # 记录操作
            self.operation_logger.log_operation('delete', str(file_path), True)
            
            self.delete_count += 1
            
            logger.debug(f"文件删除成功: {key}")
            return True
            
        except Exception as e:
            self.error_count += 1
            error_msg = f"删除文件失败: {e}"
            
            self.operation_logger.log_operation(
                'delete', str(file_path) if file_path else key, False, error_msg
            )
            
            logger.error(error_msg)
            raise FileStorageError(error_msg, str(file_path) if file_path else key)
    
    def exists(self, key: str) -> bool:
        """检查文件是否存在"""
        try:
            file_path = self._get_file_path(key)
            return file_path.exists()
        except Exception as e:
            logger.error(f"检查文件存在性失败: {e}")
            return False
    
    def list_files(self, pattern: Optional[str] = None) -> List[str]:
        """列出所有文件"""
        try:
            files = []
            
            for file_path in self.base_path.rglob('*'):
                if file_path.is_file():
                    # 计算相对路径作为键
                    relative_path = file_path.relative_to(self.base_path)
                    key = str(relative_path).replace('\\', '/')
                    
                    # 应用模式过滤
                    if pattern is None or pattern in key:
                        files.append(key)
            
            return sorted(files)
            
        except Exception as e:
            logger.error(f"列出文件失败: {e}")
            return []
    
    def get_file_info(self, key: str) -> Optional[FileInfo]:
        """获取文件信息"""
        try:
            return self._load_file_info(key)
        except Exception as e:
            logger.error(f"获取文件信息失败: {e}")
            return None
    
    def _save_file_info(self, key: str, file_info: FileInfo):
        """保存文件信息"""
        try:
            info_path = self.base_path / '.info' / f"{key}.info"
            
            # 确保信息目录存在
            if self.config.auto_create_dirs:
                self._ensure_directory(info_path.parent)
            
            # 保存文件信息
            with open(info_path, 'w', encoding='utf-8') as f:
                json.dump(asdict(file_info), f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.warning(f"保存文件信息失败: {e}")
    
    def _load_file_info(self, key: str) -> Optional[FileInfo]:
        """加载文件信息"""
        try:
            info_path = self.base_path / '.info' / f"{key}.info"
            
            if not info_path.exists():
                return None
            
            with open(info_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # 转换枚举类型
            data['format'] = FileFormat(data['format'])
            data['compression'] = CompressionType(data['compression'])
            
            return FileInfo(**data)
            
        except Exception as e:
            logger.warning(f"加载文件信息失败: {e}")
            return None
    
    def _delete_file_info(self, key: str):
        """删除文件信息"""
        try:
            info_path = self.base_path / '.info' / f"{key}.info"
            
            if info_path.exists():
                info_path.unlink()
                
        except Exception as e:
            logger.warning(f"删除文件信息失败: {e}")
    
    def _backup_file(self, file_path: Path):
        """备份文件"""
        try:
            backup_dir = self.base_path / '.backup'
            
            if self.config.auto_create_dirs:
                self._ensure_directory(backup_dir)
            
            # 生成备份文件名
            timestamp = int(time.time())
            backup_name = f"{file_path.name}.{timestamp}.bak"
            backup_path = backup_dir / backup_name
            
            # 复制文件
            shutil.copy2(file_path, backup_path)
            
            # 清理旧备份
            self._cleanup_old_backups(file_path.name)
            
            logger.debug(f"文件备份成功: {backup_path}")
            
        except Exception as e:
            logger.warning(f"文件备份失败: {e}")
    
    def _cleanup_old_backups(self, filename: str):
        """清理旧备份"""
        try:
            backup_dir = self.base_path / '.backup'
            
            if not backup_dir.exists():
                return
            
            # 查找相关备份文件
            backup_files = []
            for backup_file in backup_dir.glob(f"{filename}.*.bak"):
                backup_files.append(backup_file)
            
            # 按修改时间排序
            backup_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            
            # 删除超出数量限制的备份
            for backup_file in backup_files[self.config.backup_count:]:
                backup_file.unlink()
                logger.debug(f"删除旧备份: {backup_file}")
                
        except Exception as e:
            logger.warning(f"清理旧备份失败: {e}")
    
    def get_storage_stats(self) -> StorageStats:
        """获取存储统计信息"""
        try:
            total_files = 0
            total_size = 0
            file_count_by_format = {}
            size_by_format = {}
            
            # 遍历所有文件
            for file_path in self.base_path.rglob('*'):
                if file_path.is_file() and not file_path.name.startswith('.'):
                    total_files += 1
                    file_size = file_path.stat().st_size
                    total_size += file_size
                    
                    # 获取文件格式
                    relative_path = file_path.relative_to(self.base_path)
                    key = str(relative_path).replace('\\', '/')
                    file_info = self._load_file_info(key)
                    
                    if file_info:
                        format_name = file_info.format.value
                        file_count_by_format[format_name] = file_count_by_format.get(format_name, 0) + 1
                        size_by_format[format_name] = size_by_format.get(format_name, 0) + file_size
            
            # 计算可用空间
            available_space = max(0, self.config.max_total_size - total_size)
            used_space_ratio = total_size / self.config.max_total_size if self.config.max_total_size > 0 else 0
            
            # 获取最近操作
            recent_operations = self.operation_logger.get_recent_operations(50)
            
            return StorageStats(
                total_files=total_files,
                total_size=total_size,
                available_space=available_space,
                used_space_ratio=used_space_ratio,
                file_count_by_format=file_count_by_format,
                size_by_format=size_by_format,
                recent_operations=recent_operations
            )
            
        except Exception as e:
            logger.error(f"获取存储统计失败: {e}")
            return StorageStats(
                total_files=0,
                total_size=0,
                available_space=0,
                used_space_ratio=0,
                file_count_by_format={},
                size_by_format={},
                recent_operations=[]
            )
    
    def cleanup(self, max_age_days: Optional[int] = None):
        """清理存储"""
        try:
            cleanup_count = 0
            cleanup_size = 0
            
            if max_age_days is not None:
                cutoff_time = time.time() - (max_age_days * 24 * 3600)
                
                for file_path in self.base_path.rglob('*'):
                    if file_path.is_file() and not file_path.name.startswith('.'):
                        if file_path.stat().st_mtime < cutoff_time:
                            file_size = file_path.stat().st_size
                            
                            # 计算相对路径作为键
                            relative_path = file_path.relative_to(self.base_path)
                            key = str(relative_path).replace('\\', '/')
                            
                            # 删除文件
                            self.delete(key)
                            
                            cleanup_count += 1
                            cleanup_size += file_size
            
            # 清理缓存
            if self.cache:
                self.cache.clear()
            
            logger.info(f"存储清理完成: 删除 {cleanup_count} 个文件, 释放 {cleanup_size} 字节")
            
        except Exception as e:
            logger.error(f"存储清理失败: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        storage_stats = self.get_storage_stats()
        operation_stats = self.operation_logger.get_operation_stats()
        cache_stats = self.cache.get_stats() if self.cache else {}
        
        return {
            'read_count': self.read_count,
            'write_count': self.write_count,
            'delete_count': self.delete_count,
            'error_count': self.error_count,
            'error_rate': self.error_count / max(self.read_count + self.write_count + self.delete_count, 1),
            'storage_stats': asdict(storage_stats),
            'operation_stats': operation_stats,
            'cache_stats': cache_stats
        }
    
    def close(self):
        """关闭文件存储"""
        try:
            if self.cache:
                self.cache.clear()
            
            logger.info("文件存储已关闭")
            
        except Exception as e:
            logger.error(f"关闭文件存储失败: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()