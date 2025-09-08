#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据管理器
提供统一的数据存储和管理接口
"""

import os
import time
import json
import pickle
import hashlib
from typing import Dict, Any, Optional, List, Union, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
import threading
from loguru import logger

from .exceptions import (
    StorageError, DataValidationError, FileStorageError,
    ConfigurationError, DataIntegrityError
)


class StorageBackend(Enum):
    """存储后端类型"""
    FILE = "file"              # 文件存储
    DATABASE = "database"      # 数据库存储
    MEMORY = "memory"          # 内存存储
    HYBRID = "hybrid"          # 混合存储


class DataFormat(Enum):
    """数据格式"""
    JSON = "json"
    PICKLE = "pickle"
    CSV = "csv"
    BINARY = "binary"
    PARQUET = "parquet"


class CompressionType(Enum):
    """压缩类型"""
    NONE = "none"
    GZIP = "gzip"
    BZIP2 = "bzip2"
    LZMA = "lzma"


@dataclass
class DataManagerConfig:
    """数据管理器配置"""
    storage_backend: StorageBackend = StorageBackend.FILE
    storage_path: str = "./data"
    default_format: DataFormat = DataFormat.JSON
    compression: CompressionType = CompressionType.NONE
    enable_cache: bool = True
    cache_size: int = 1000
    enable_backup: bool = True
    backup_interval: int = 3600  # 秒
    enable_encryption: bool = False
    encryption_key: Optional[str] = None
    max_file_size: int = 100 * 1024 * 1024  # 100MB
    enable_versioning: bool = False
    max_versions: int = 10
    enable_integrity_check: bool = True
    auto_create_dirs: bool = True
    thread_safe: bool = True


@dataclass
class DataRecord:
    """数据记录"""
    key: str
    data: Any
    format: DataFormat
    timestamp: float
    size: int
    checksum: Optional[str] = None
    version: int = 1
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


@dataclass
class DataQuery:
    """数据查询"""
    key_pattern: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    format_filter: Optional[DataFormat] = None
    size_min: Optional[int] = None
    size_max: Optional[int] = None
    metadata_filter: Optional[Dict[str, Any]] = None
    limit: Optional[int] = None
    offset: int = 0
    sort_by: str = "timestamp"
    sort_desc: bool = True


@dataclass
class QueryResult:
    """查询结果"""
    records: List[DataRecord]
    total_count: int
    query_time: float
    has_more: bool


@dataclass
class StorageStats:
    """存储统计信息"""
    total_records: int
    total_size: int
    storage_backend: StorageBackend
    cache_hit_rate: float
    last_backup_time: Optional[float]
    last_cleanup_time: Optional[float]
    error_count: int
    uptime: float


class DataManager:
    """数据管理器主类"""
    
    def __init__(self, config: DataManagerConfig):
        """初始化数据管理器"""
        self.config = config
        self._lock = threading.RLock() if config.thread_safe else None
        self._cache: Dict[str, DataRecord] = {}
        self._stats = StorageStats(
            total_records=0,
            total_size=0,
            storage_backend=config.storage_backend,
            cache_hit_rate=0.0,
            last_backup_time=None,
            last_cleanup_time=None,
            error_count=0,
            uptime=time.time()
        )
        
        # 初始化存储后端
        self._initialize_storage()
        
        # 加载现有数据索引
        self._load_index()
        
        logger.info(f"数据管理器初始化完成: {config.storage_backend.value}")
    
    def _initialize_storage(self):
        """初始化存储后端"""
        try:
            if self.config.storage_backend == StorageBackend.FILE:
                self._initialize_file_storage()
            elif self.config.storage_backend == StorageBackend.DATABASE:
                self._initialize_database_storage()
            elif self.config.storage_backend == StorageBackend.MEMORY:
                self._initialize_memory_storage()
            elif self.config.storage_backend == StorageBackend.HYBRID:
                self._initialize_hybrid_storage()
            else:
                raise ConfigurationError(f"不支持的存储后端: {self.config.storage_backend}")
                
        except Exception as e:
            logger.error(f"存储后端初始化失败: {e}")
            raise StorageError(f"存储后端初始化失败: {e}")
    
    def _initialize_file_storage(self):
        """初始化文件存储"""
        if self.config.auto_create_dirs:
            Path(self.config.storage_path).mkdir(parents=True, exist_ok=True)
            
        # 创建子目录
        for subdir in ["data", "index", "backup", "temp"]:
            Path(self.config.storage_path, subdir).mkdir(exist_ok=True)
    
    def _initialize_database_storage(self):
        """初始化数据库存储"""
        # 这里可以集成数据库处理器
        logger.info("数据库存储初始化")
    
    def _initialize_memory_storage(self):
        """初始化内存存储"""
        self._memory_store: Dict[str, DataRecord] = {}
        logger.info("内存存储初始化")
    
    def _initialize_hybrid_storage(self):
        """初始化混合存储"""
        self._initialize_file_storage()
        self._initialize_memory_storage()
        logger.info("混合存储初始化")
    
    def _load_index(self):
        """加载数据索引"""
        try:
            index_path = Path(self.config.storage_path) / "index" / "data_index.json"
            
            if index_path.exists():
                with open(index_path, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                # 更新统计信息
                self._stats.total_records = index_data.get("total_records", 0)
                self._stats.total_size = index_data.get("total_size", 0)
                
                logger.info(f"加载数据索引: {self._stats.total_records} 条记录")
            
        except Exception as e:
            logger.warning(f"加载数据索引失败: {e}")
    
    def _save_index(self):
        """保存数据索引"""
        try:
            index_path = Path(self.config.storage_path) / "index" / "data_index.json"
            
            index_data = {
                "total_records": self._stats.total_records,
                "total_size": self._stats.total_size,
                "last_updated": time.time(),
                "version": "1.0"
            }
            
            with open(index_path, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"保存数据索引失败: {e}")
    
    def _with_lock(self, func):
        """线程安全装饰器"""
        def wrapper(*args, **kwargs):
            if self._lock:
                with self._lock:
                    return func(*args, **kwargs)
            else:
                return func(*args, **kwargs)
        return wrapper
    
    def save_data(self, key: str, data: Any, format: Optional[DataFormat] = None,
                  metadata: Optional[Dict[str, Any]] = None) -> bool:
        """保存数据"""
        return self._with_lock(self._save_data_impl)(key, data, format, metadata)
    
    def _save_data_impl(self, key: str, data: Any, format: Optional[DataFormat] = None,
                       metadata: Optional[Dict[str, Any]] = None) -> bool:
        """保存数据实现"""
        try:
            # 验证输入
            if not key or not isinstance(key, str):
                raise DataValidationError("数据键必须是非空字符串", field="key", value=key)
            
            # 确定数据格式
            if format is None:
                format = self.config.default_format
            
            # 序列化数据
            serialized_data, data_size = self._serialize_data(data, format)
            
            # 检查文件大小限制
            if data_size > self.config.max_file_size:
                raise StorageError(f"数据大小超过限制: {data_size} > {self.config.max_file_size}")
            
            # 计算校验和
            checksum = None
            if self.config.enable_integrity_check:
                checksum = self._calculate_checksum(serialized_data)
            
            # 创建数据记录
            record = DataRecord(
                key=key,
                data=data,
                format=format,
                timestamp=time.time(),
                size=data_size,
                checksum=checksum,
                metadata=metadata or {}
            )
            
            # 保存到存储后端
            success = self._save_to_backend(key, serialized_data, record)
            
            if success:
                # 更新缓存
                if self.config.enable_cache:
                    self._update_cache(key, record)
                
                # 更新统计信息
                self._update_stats_on_save(record)
                
                # 保存索引
                self._save_index()
                
                logger.debug(f"数据保存成功: {key}")
                return True
            else:
                logger.error(f"数据保存失败: {key}")
                return False
                
        except Exception as e:
            logger.error(f"保存数据失败 {key}: {e}")
            self._stats.error_count += 1
            return False
    
    def load_data(self, key: str, validate_checksum: bool = True) -> Any:
        """加载数据"""
        return self._with_lock(self._load_data_impl)(key, validate_checksum)
    
    def _load_data_impl(self, key: str, validate_checksum: bool = True) -> Any:
        """加载数据实现"""
        try:
            # 验证输入
            if not key or not isinstance(key, str):
                raise DataValidationError("数据键必须是非空字符串", field="key", value=key)
            
            # 检查缓存
            if self.config.enable_cache and key in self._cache:
                logger.debug(f"从缓存加载数据: {key}")
                return self._cache[key].data
            
            # 从存储后端加载
            serialized_data, record = self._load_from_backend(key)
            
            if serialized_data is None:
                logger.debug(f"数据不存在: {key}")
                return None
            
            # 验证校验和
            if validate_checksum and self.config.enable_integrity_check and record.checksum:
                actual_checksum = self._calculate_checksum(serialized_data)
                if actual_checksum != record.checksum:
                    raise DataIntegrityError(
                        f"数据校验和不匹配: {key}",
                        data_id=key,
                        checksum_expected=record.checksum,
                        checksum_actual=actual_checksum
                    )
            
            # 反序列化数据
            data = self._deserialize_data(serialized_data, record.format)
            
            # 更新缓存
            if self.config.enable_cache:
                record.data = data
                self._update_cache(key, record)
            
            logger.debug(f"数据加载成功: {key}")
            return data
            
        except Exception as e:
            logger.error(f"加载数据失败 {key}: {e}")
            self._stats.error_count += 1
            return None
    
    def delete_data(self, key: str) -> bool:
        """删除数据"""
        return self._with_lock(self._delete_data_impl)(key)
    
    def _delete_data_impl(self, key: str) -> bool:
        """删除数据实现"""
        try:
            # 验证输入
            if not key or not isinstance(key, str):
                raise DataValidationError("数据键必须是非空字符串", field="key", value=key)
            
            # 从存储后端删除
            success = self._delete_from_backend(key)
            
            if success:
                # 从缓存删除
                if key in self._cache:
                    del self._cache[key]
                
                # 更新统计信息
                self._stats.total_records = max(0, self._stats.total_records - 1)
                
                # 保存索引
                self._save_index()
                
                logger.debug(f"数据删除成功: {key}")
                return True
            else:
                logger.error(f"数据删除失败: {key}")
                return False
                
        except Exception as e:
            logger.error(f"删除数据失败 {key}: {e}")
            self._stats.error_count += 1
            return False
    
    def exists(self, key: str) -> bool:
        """检查数据是否存在"""
        try:
            # 检查缓存
            if self.config.enable_cache and key in self._cache:
                return True
            
            # 检查存储后端
            return self._exists_in_backend(key)
            
        except Exception as e:
            logger.error(f"检查数据存在性失败 {key}: {e}")
            return False
    
    def list_keys(self, pattern: Optional[str] = None) -> List[str]:
        """列出所有数据键"""
        try:
            return self._list_keys_from_backend(pattern)
            
        except Exception as e:
            logger.error(f"列出数据键失败: {e}")
            return []
    
    def query_data(self, query: DataQuery) -> QueryResult:
        """查询数据"""
        try:
            start_time = time.time()
            
            # 从存储后端查询
            records = self._query_from_backend(query)
            
            # 应用过滤器
            filtered_records = self._apply_query_filters(records, query)
            
            # 排序
            sorted_records = self._sort_records(filtered_records, query)
            
            # 分页
            total_count = len(sorted_records)
            start_idx = query.offset
            end_idx = start_idx + query.limit if query.limit else len(sorted_records)
            paged_records = sorted_records[start_idx:end_idx]
            
            query_time = time.time() - start_time
            has_more = end_idx < total_count
            
            return QueryResult(
                records=paged_records,
                total_count=total_count,
                query_time=query_time,
                has_more=has_more
            )
            
        except Exception as e:
            logger.error(f"查询数据失败: {e}")
            return QueryResult(records=[], total_count=0, query_time=0.0, has_more=False)
    
    def get_stats(self) -> StorageStats:
        """获取存储统计信息"""
        # 更新运行时间
        self._stats.uptime = time.time() - self._stats.uptime
        
        # 计算缓存命中率
        if self.config.enable_cache:
            cache_requests = getattr(self, '_cache_requests', 0)
            cache_hits = getattr(self, '_cache_hits', 0)
            if cache_requests > 0:
                self._stats.cache_hit_rate = cache_hits / cache_requests
        
        return self._stats
    
    def cleanup(self, max_age: Optional[float] = None) -> int:
        """清理过期数据"""
        try:
            cleaned_count = 0
            current_time = time.time()
            
            if max_age is None:
                max_age = 30 * 24 * 3600  # 30天
            
            # 获取所有键
            all_keys = self.list_keys()
            
            for key in all_keys:
                try:
                    # 检查数据年龄
                    _, record = self._load_from_backend(key)
                    if record and (current_time - record.timestamp) > max_age:
                        if self.delete_data(key):
                            cleaned_count += 1
                            
                except Exception as e:
                    logger.warning(f"清理数据失败 {key}: {e}")
            
            self._stats.last_cleanup_time = current_time
            logger.info(f"数据清理完成: {cleaned_count} 条记录")
            
            return cleaned_count
            
        except Exception as e:
            logger.error(f"数据清理失败: {e}")
            return 0
    
    def backup(self, backup_path: Optional[str] = None) -> bool:
        """备份数据"""
        try:
            if backup_path is None:
                timestamp = int(time.time())
                backup_path = str(Path(self.config.storage_path) / "backup" / f"backup_{timestamp}")
            
            # 创建备份目录
            Path(backup_path).mkdir(parents=True, exist_ok=True)
            
            # 备份数据文件
            success = self._backup_to_path(backup_path)
            
            if success:
                self._stats.last_backup_time = time.time()
                logger.info(f"数据备份完成: {backup_path}")
                return True
            else:
                logger.error(f"数据备份失败: {backup_path}")
                return False
                
        except Exception as e:
            logger.error(f"数据备份失败: {e}")
            return False
    
    def restore(self, backup_path: str) -> bool:
        """恢复数据"""
        try:
            if not Path(backup_path).exists():
                raise FileStorageError(f"备份路径不存在: {backup_path}")
            
            # 恢复数据
            success = self._restore_from_path(backup_path)
            
            if success:
                # 重新加载索引
                self._load_index()
                logger.info(f"数据恢复完成: {backup_path}")
                return True
            else:
                logger.error(f"数据恢复失败: {backup_path}")
                return False
                
        except Exception as e:
            logger.error(f"数据恢复失败: {e}")
            return False
    
    def close(self):
        """关闭数据管理器"""
        try:
            # 保存索引
            self._save_index()
            
            # 清理缓存
            if self.config.enable_cache:
                self._cache.clear()
            
            logger.info("数据管理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭数据管理器失败: {e}")
    
    # 存储后端相关方法
    def _save_to_backend(self, key: str, data: bytes, record: DataRecord) -> bool:
        """保存到存储后端"""
        if self.config.storage_backend == StorageBackend.FILE:
            return self._save_to_file(key, data, record)
        elif self.config.storage_backend == StorageBackend.MEMORY:
            return self._save_to_memory(key, data, record)
        elif self.config.storage_backend == StorageBackend.HYBRID:
            return self._save_to_hybrid(key, data, record)
        else:
            return False
    
    def _load_from_backend(self, key: str) -> Tuple[Optional[bytes], Optional[DataRecord]]:
        """从存储后端加载"""
        if self.config.storage_backend == StorageBackend.FILE:
            return self._load_from_file(key)
        elif self.config.storage_backend == StorageBackend.MEMORY:
            return self._load_from_memory(key)
        elif self.config.storage_backend == StorageBackend.HYBRID:
            return self._load_from_hybrid(key)
        else:
            return None, None
    
    def _delete_from_backend(self, key: str) -> bool:
        """从存储后端删除"""
        if self.config.storage_backend == StorageBackend.FILE:
            return self._delete_from_file(key)
        elif self.config.storage_backend == StorageBackend.MEMORY:
            return self._delete_from_memory(key)
        elif self.config.storage_backend == StorageBackend.HYBRID:
            return self._delete_from_hybrid(key)
        else:
            return False
    
    def _exists_in_backend(self, key: str) -> bool:
        """检查存储后端中是否存在"""
        if self.config.storage_backend == StorageBackend.FILE:
            return self._exists_in_file(key)
        elif self.config.storage_backend == StorageBackend.MEMORY:
            return self._exists_in_memory(key)
        elif self.config.storage_backend == StorageBackend.HYBRID:
            return self._exists_in_hybrid(key)
        else:
            return False
    
    def _list_keys_from_backend(self, pattern: Optional[str] = None) -> List[str]:
        """从存储后端列出键"""
        if self.config.storage_backend == StorageBackend.FILE:
            return self._list_keys_from_file(pattern)
        elif self.config.storage_backend == StorageBackend.MEMORY:
            return self._list_keys_from_memory(pattern)
        elif self.config.storage_backend == StorageBackend.HYBRID:
            return self._list_keys_from_hybrid(pattern)
        else:
            return []
    
    # 文件存储实现
    def _save_to_file(self, key: str, data: bytes, record: DataRecord) -> bool:
        """保存到文件"""
        try:
            # 创建文件路径
            file_path = self._get_file_path(key)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 写入数据文件
            with open(file_path, 'wb') as f:
                f.write(data)
            
            # 写入元数据文件
            meta_path = file_path.with_suffix('.meta')
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(record.to_dict(), f, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"保存到文件失败 {key}: {e}")
            return False
    
    def _load_from_file(self, key: str) -> Tuple[Optional[bytes], Optional[DataRecord]]:
        """从文件加载"""
        try:
            file_path = self._get_file_path(key)
            meta_path = file_path.with_suffix('.meta')
            
            if not file_path.exists() or not meta_path.exists():
                return None, None
            
            # 读取数据
            with open(file_path, 'rb') as f:
                data = f.read()
            
            # 读取元数据
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta_dict = json.load(f)
            
            # 重建记录对象
            record = DataRecord(**meta_dict)
            
            return data, record
            
        except Exception as e:
            logger.error(f"从文件加载失败 {key}: {e}")
            return None, None
    
    def _delete_from_file(self, key: str) -> bool:
        """从文件删除"""
        try:
            file_path = self._get_file_path(key)
            meta_path = file_path.with_suffix('.meta')
            
            success = True
            if file_path.exists():
                file_path.unlink()
            if meta_path.exists():
                meta_path.unlink()
            
            return success
            
        except Exception as e:
            logger.error(f"从文件删除失败 {key}: {e}")
            return False
    
    def _exists_in_file(self, key: str) -> bool:
        """检查文件是否存在"""
        file_path = self._get_file_path(key)
        return file_path.exists()
    
    def _list_keys_from_file(self, pattern: Optional[str] = None) -> List[str]:
        """从文件系统列出键"""
        try:
            data_dir = Path(self.config.storage_path) / "data"
            if not data_dir.exists():
                return []
            
            keys = []
            for file_path in data_dir.rglob("*.dat"):
                key = str(file_path.relative_to(data_dir)).replace(".dat", "").replace("\\", "/")
                if pattern is None or pattern in key:
                    keys.append(key)
            
            return keys
            
        except Exception as e:
            logger.error(f"列出文件键失败: {e}")
            return []
    
    def _get_file_path(self, key: str) -> Path:
        """获取文件路径"""
        # 将键转换为安全的文件路径
        safe_key = key.replace("/", "_").replace("\\", "_").replace(":", "_")
        return Path(self.config.storage_path) / "data" / f"{safe_key}.dat"
    
    # 内存存储实现
    def _save_to_memory(self, key: str, data: bytes, record: DataRecord) -> bool:
        """保存到内存"""
        try:
            self._memory_store[key] = record
            return True
        except Exception as e:
            logger.error(f"保存到内存失败 {key}: {e}")
            return False
    
    def _load_from_memory(self, key: str) -> Tuple[Optional[bytes], Optional[DataRecord]]:
        """从内存加载"""
        try:
            if key in self._memory_store:
                record = self._memory_store[key]
                # 重新序列化数据
                data, _ = self._serialize_data(record.data, record.format)
                return data, record
            return None, None
        except Exception as e:
            logger.error(f"从内存加载失败 {key}: {e}")
            return None, None
    
    def _delete_from_memory(self, key: str) -> bool:
        """从内存删除"""
        try:
            if key in self._memory_store:
                del self._memory_store[key]
            return True
        except Exception as e:
            logger.error(f"从内存删除失败 {key}: {e}")
            return False
    
    def _exists_in_memory(self, key: str) -> bool:
        """检查内存中是否存在"""
        return key in self._memory_store
    
    def _list_keys_from_memory(self, pattern: Optional[str] = None) -> List[str]:
        """从内存列出键"""
        keys = list(self._memory_store.keys())
        if pattern:
            keys = [k for k in keys if pattern in k]
        return keys
    
    # 混合存储实现
    def _save_to_hybrid(self, key: str, data: bytes, record: DataRecord) -> bool:
        """保存到混合存储"""
        # 小数据保存到内存，大数据保存到文件
        if record.size < 1024 * 1024:  # 1MB
            return self._save_to_memory(key, data, record)
        else:
            return self._save_to_file(key, data, record)
    
    def _load_from_hybrid(self, key: str) -> Tuple[Optional[bytes], Optional[DataRecord]]:
        """从混合存储加载"""
        # 先尝试内存，再尝试文件
        result = self._load_from_memory(key)
        if result[0] is not None:
            return result
        return self._load_from_file(key)
    
    def _delete_from_hybrid(self, key: str) -> bool:
        """从混合存储删除"""
        memory_success = self._delete_from_memory(key)
        file_success = self._delete_from_file(key)
        return memory_success or file_success
    
    def _exists_in_hybrid(self, key: str) -> bool:
        """检查混合存储中是否存在"""
        return self._exists_in_memory(key) or self._exists_in_file(key)
    
    def _list_keys_from_hybrid(self, pattern: Optional[str] = None) -> List[str]:
        """从混合存储列出键"""
        memory_keys = set(self._list_keys_from_memory(pattern))
        file_keys = set(self._list_keys_from_file(pattern))
        return list(memory_keys | file_keys)
    
    # 数据序列化/反序列化
    def _serialize_data(self, data: Any, format: DataFormat) -> Tuple[bytes, int]:
        """序列化数据"""
        try:
            if format == DataFormat.JSON:
                serialized = json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
            elif format == DataFormat.PICKLE:
                serialized = pickle.dumps(data)
            elif format == DataFormat.BINARY:
                if isinstance(data, bytes):
                    serialized = data
                else:
                    serialized = str(data).encode('utf-8')
            else:
                # 默认使用JSON
                serialized = json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
            
            return serialized, len(serialized)
            
        except Exception as e:
            raise StorageError(f"数据序列化失败: {e}")
    
    def _deserialize_data(self, data: bytes, format: DataFormat) -> Any:
        """反序列化数据"""
        try:
            if format == DataFormat.JSON:
                return json.loads(data.decode('utf-8'))
            elif format == DataFormat.PICKLE:
                return pickle.loads(data)
            elif format == DataFormat.BINARY:
                return data
            else:
                # 默认使用JSON
                return json.loads(data.decode('utf-8'))
                
        except Exception as e:
            raise StorageError(f"数据反序列化失败: {e}")
    
    # 辅助方法
    def _calculate_checksum(self, data: bytes) -> str:
        """计算校验和"""
        return hashlib.sha256(data).hexdigest()
    
    def _update_cache(self, key: str, record: DataRecord):
        """更新缓存"""
        if len(self._cache) >= self.config.cache_size:
            # 移除最旧的条目
            oldest_key = min(self._cache.keys(), key=lambda k: self._cache[k].timestamp)
            del self._cache[oldest_key]
        
        self._cache[key] = record
    
    def _update_stats_on_save(self, record: DataRecord):
        """保存时更新统计信息"""
        self._stats.total_records += 1
        self._stats.total_size += record.size
    
    def _apply_query_filters(self, records: List[DataRecord], query: DataQuery) -> List[DataRecord]:
        """应用查询过滤器"""
        filtered = records
        
        if query.key_pattern:
            filtered = [r for r in filtered if query.key_pattern in r.key]
        
        if query.start_time is not None:
            filtered = [r for r in filtered if r.timestamp >= query.start_time]
        
        if query.end_time is not None:
            filtered = [r for r in filtered if r.timestamp <= query.end_time]
        
        if query.format_filter:
            filtered = [r for r in filtered if r.format == query.format_filter]
        
        if query.size_min is not None:
            filtered = [r for r in filtered if r.size >= query.size_min]
        
        if query.size_max is not None:
            filtered = [r for r in filtered if r.size <= query.size_max]
        
        return filtered
    
    def _sort_records(self, records: List[DataRecord], query: DataQuery) -> List[DataRecord]:
        """排序记录"""
        try:
            if query.sort_by == "timestamp":
                key_func = lambda r: r.timestamp
            elif query.sort_by == "size":
                key_func = lambda r: r.size
            elif query.sort_by == "key":
                key_func = lambda r: r.key
            else:
                key_func = lambda r: r.timestamp
            
            return sorted(records, key=key_func, reverse=query.sort_desc)
            
        except Exception as e:
            logger.warning(f"排序记录失败: {e}")
            return records
    
    def _query_from_backend(self, query: DataQuery) -> List[DataRecord]:
        """从存储后端查询"""
        # 简单实现：获取所有记录
        records = []
        
        try:
            all_keys = self.list_keys(query.key_pattern)
            
            for key in all_keys:
                _, record = self._load_from_backend(key)
                if record:
                    records.append(record)
            
            return records
            
        except Exception as e:
            logger.error(f"从后端查询失败: {e}")
            return []
    
    def _backup_to_path(self, backup_path: str) -> bool:
        """备份到指定路径"""
        try:
            # 简单实现：复制所有数据文件
            import shutil
            
            source_path = Path(self.config.storage_path)
            target_path = Path(backup_path)
            
            if source_path.exists():
                shutil.copytree(source_path, target_path, dirs_exist_ok=True)
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"备份失败: {e}")
            return False
    
    def _restore_from_path(self, backup_path: str) -> bool:
        """从指定路径恢复"""
        try:
            # 简单实现：复制备份文件
            import shutil
            
            source_path = Path(backup_path)
            target_path = Path(self.config.storage_path)
            
            if source_path.exists():
                shutil.copytree(source_path, target_path, dirs_exist_ok=True)
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"恢复失败: {e}")
            return False
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()