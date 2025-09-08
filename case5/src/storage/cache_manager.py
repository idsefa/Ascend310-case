#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缓存管理器
提供内存缓存、分布式缓存和缓存策略管理功能
"""

import time
import json
import pickle
import threading
import hashlib
from typing import Dict, Any, Optional, List, Union, Callable, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from collections import OrderedDict
from loguru import logger

from .exceptions import CacheError, ConfigurationError


class CacheType(Enum):
    """缓存类型"""
    MEMORY = "memory"
    REDIS = "redis"
    MEMCACHED = "memcached"
    HYBRID = "hybrid"


class EvictionPolicy(Enum):
    """缓存淘汰策略"""
    LRU = "lru"  # 最近最少使用
    LFU = "lfu"  # 最少使用频率
    FIFO = "fifo"  # 先进先出
    TTL = "ttl"  # 基于TTL
    RANDOM = "random"  # 随机淘汰


class SerializationType(Enum):
    """序列化类型"""
    JSON = "json"
    PICKLE = "pickle"
    STRING = "string"
    BINARY = "binary"


@dataclass
class CacheConfig:
    """缓存配置"""
    cache_type: CacheType = CacheType.MEMORY
    max_size: int = 10000
    default_ttl: int = 3600  # 默认TTL（秒）
    eviction_policy: EvictionPolicy = EvictionPolicy.LRU
    serialization: SerializationType = SerializationType.PICKLE
    enable_compression: bool = False
    compression_threshold: int = 1024  # 压缩阈值（字节）
    enable_statistics: bool = True
    enable_logging: bool = True
    
    # Redis配置
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    redis_connection_pool_size: int = 10
    
    # Memcached配置
    memcached_servers: List[str] = None
    
    # 混合缓存配置
    l1_cache_size: int = 1000  # L1缓存大小
    l2_cache_size: int = 10000  # L2缓存大小
    
    def __post_init__(self):
        if self.memcached_servers is None:
            self.memcached_servers = ["localhost:11211"]


@dataclass
class CacheEntry:
    """缓存条目"""
    key: str
    value: Any
    created_time: float
    last_accessed_time: float
    access_count: int
    ttl: Optional[int]
    size: int
    
    def is_expired(self) -> bool:
        """检查是否过期"""
        if self.ttl is None:
            return False
        return time.time() - self.created_time > self.ttl
    
    def touch(self):
        """更新访问时间和次数"""
        self.last_accessed_time = time.time()
        self.access_count += 1


@dataclass
class CacheStats:
    """缓存统计信息"""
    total_requests: int
    cache_hits: int
    cache_misses: int
    hit_rate: float
    total_entries: int
    total_size: int
    evictions: int
    expired_entries: int
    average_access_time: float
    memory_usage: int


class MemoryCache:
    """内存缓存实现"""
    
    def __init__(self, config: CacheConfig):
        """初始化内存缓存"""
        self.config = config
        self._cache: Dict[str, CacheEntry] = {}
        self._access_order = OrderedDict()  # 用于LRU
        self._access_frequency: Dict[str, int] = {}  # 用于LFU
        self._lock = threading.RLock()
        
        # 统计信息
        self.total_requests = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.evictions = 0
        self.expired_entries = 0
        
        logger.info(f"内存缓存初始化完成: 最大大小={config.max_size}")
    
    def _calculate_size(self, value: Any) -> int:
        """计算值的大小"""
        try:
            if isinstance(value, str):
                return len(value.encode('utf-8'))
            elif isinstance(value, bytes):
                return len(value)
            elif isinstance(value, (int, float)):
                return 8
            else:
                # 使用pickle估算大小
                return len(pickle.dumps(value))
        except Exception:
            return 100  # 默认大小
    
    def _should_evict(self) -> bool:
        """检查是否需要淘汰"""
        return len(self._cache) >= self.config.max_size
    
    def _evict_entry(self):
        """淘汰缓存条目"""
        if not self._cache:
            return
        
        key_to_evict = None
        
        if self.config.eviction_policy == EvictionPolicy.LRU:
            # 淘汰最近最少使用的
            key_to_evict = next(iter(self._access_order))
        
        elif self.config.eviction_policy == EvictionPolicy.LFU:
            # 淘汰使用频率最低的
            if self._access_frequency:
                key_to_evict = min(self._access_frequency.keys(), 
                                 key=lambda k: self._access_frequency[k])
        
        elif self.config.eviction_policy == EvictionPolicy.FIFO:
            # 淘汰最早添加的
            key_to_evict = next(iter(self._cache))
        
        elif self.config.eviction_policy == EvictionPolicy.TTL:
            # 淘汰最早过期的
            expired_keys = [k for k, v in self._cache.items() if v.is_expired()]
            if expired_keys:
                key_to_evict = min(expired_keys, 
                                 key=lambda k: self._cache[k].created_time + (self._cache[k].ttl or 0))
        
        elif self.config.eviction_policy == EvictionPolicy.RANDOM:
            # 随机淘汰
            import random
            key_to_evict = random.choice(list(self._cache.keys()))
        
        if key_to_evict:
            self._remove_entry(key_to_evict)
            self.evictions += 1
            logger.debug(f"淘汰缓存条目: {key_to_evict}")
    
    def _remove_entry(self, key: str):
        """移除缓存条目"""
        self._cache.pop(key, None)
        self._access_order.pop(key, None)
        self._access_frequency.pop(key, None)
    
    def _cleanup_expired(self):
        """清理过期条目"""
        expired_keys = []
        
        for key, entry in self._cache.items():
            if entry.is_expired():
                expired_keys.append(key)
        
        for key in expired_keys:
            self._remove_entry(key)
            self.expired_entries += 1
        
        if expired_keys:
            logger.debug(f"清理过期条目: {len(expired_keys)} 个")
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        with self._lock:
            self.total_requests += 1
            
            # 清理过期条目
            self._cleanup_expired()
            
            if key not in self._cache:
                self.cache_misses += 1
                return None
            
            entry = self._cache[key]
            
            # 检查是否过期
            if entry.is_expired():
                self._remove_entry(key)
                self.cache_misses += 1
                self.expired_entries += 1
                return None
            
            # 更新访问信息
            entry.touch()
            
            # 更新访问顺序（LRU）
            self._access_order.move_to_end(key)
            
            # 更新访问频率（LFU）
            self._access_frequency[key] = self._access_frequency.get(key, 0) + 1
            
            self.cache_hits += 1
            return entry.value
    
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """存储缓存值"""
        with self._lock:
            try:
                # 使用默认TTL
                if ttl is None:
                    ttl = self.config.default_ttl
                
                # 计算值大小
                size = self._calculate_size(value)
                
                # 检查是否需要淘汰
                while self._should_evict() and key not in self._cache:
                    self._evict_entry()
                
                # 创建缓存条目
                entry = CacheEntry(
                    key=key,
                    value=value,
                    created_time=time.time(),
                    last_accessed_time=time.time(),
                    access_count=1,
                    ttl=ttl,
                    size=size
                )
                
                # 如果键已存在，先移除旧条目
                if key in self._cache:
                    self._remove_entry(key)
                
                # 添加新条目
                self._cache[key] = entry
                self._access_order[key] = True
                self._access_frequency[key] = 1
                
                logger.debug(f"缓存存储成功: {key}")
                return True
                
            except Exception as e:
                logger.error(f"缓存存储失败: {e}")
                return False
    
    def delete(self, key: str) -> bool:
        """删除缓存值"""
        with self._lock:
            if key in self._cache:
                self._remove_entry(key)
                logger.debug(f"缓存删除成功: {key}")
                return True
            return False
    
    def clear(self):
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self._access_order.clear()
            self._access_frequency.clear()
            logger.debug("缓存已清空")
    
    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        with self._lock:
            if key not in self._cache:
                return False
            
            entry = self._cache[key]
            if entry.is_expired():
                self._remove_entry(key)
                self.expired_entries += 1
                return False
            
            return True
    
    def keys(self) -> List[str]:
        """获取所有键"""
        with self._lock:
            # 清理过期条目
            self._cleanup_expired()
            return list(self._cache.keys())
    
    def size(self) -> int:
        """获取缓存大小"""
        with self._lock:
            return len(self._cache)
    
    def get_stats(self) -> CacheStats:
        """获取统计信息"""
        with self._lock:
            total_size = sum(entry.size for entry in self._cache.values())
            hit_rate = self.cache_hits / max(self.total_requests, 1)
            
            return CacheStats(
                total_requests=self.total_requests,
                cache_hits=self.cache_hits,
                cache_misses=self.cache_misses,
                hit_rate=hit_rate,
                total_entries=len(self._cache),
                total_size=total_size,
                evictions=self.evictions,
                expired_entries=self.expired_entries,
                average_access_time=0.0,  # 内存缓存访问时间很快
                memory_usage=total_size
            )


class RedisCache:
    """Redis缓存实现"""
    
    def __init__(self, config: CacheConfig):
        """初始化Redis缓存"""
        self.config = config
        self._redis = None
        
        # 统计信息
        self.total_requests = 0
        self.cache_hits = 0
        self.cache_misses = 0
        
        self._connect()
        
        logger.info(f"Redis缓存初始化完成: {config.redis_host}:{config.redis_port}")
    
    def _connect(self):
        """连接Redis"""
        try:
            import redis
            
            self._redis = redis.Redis(
                host=self.config.redis_host,
                port=self.config.redis_port,
                db=self.config.redis_db,
                password=self.config.redis_password,
                decode_responses=False,
                connection_pool_class_kwargs={
                    'max_connections': self.config.redis_connection_pool_size
                }
            )
            
            # 测试连接
            self._redis.ping()
            
        except ImportError:
            raise ConfigurationError("Redis模块不可用")
        except Exception as e:
            raise CacheError(f"Redis连接失败: {e}")
    
    def _serialize(self, value: Any) -> bytes:
        """序列化值"""
        try:
            if self.config.serialization == SerializationType.JSON:
                return json.dumps(value, ensure_ascii=False).encode('utf-8')
            elif self.config.serialization == SerializationType.PICKLE:
                return pickle.dumps(value)
            elif self.config.serialization == SerializationType.STRING:
                return str(value).encode('utf-8')
            elif self.config.serialization == SerializationType.BINARY:
                return value if isinstance(value, bytes) else bytes(value)
            else:
                return pickle.dumps(value)
        except Exception as e:
            raise CacheError(f"序列化失败: {e}")
    
    def _deserialize(self, data: bytes) -> Any:
        """反序列化值"""
        try:
            if self.config.serialization == SerializationType.JSON:
                return json.loads(data.decode('utf-8'))
            elif self.config.serialization == SerializationType.PICKLE:
                return pickle.loads(data)
            elif self.config.serialization == SerializationType.STRING:
                return data.decode('utf-8')
            elif self.config.serialization == SerializationType.BINARY:
                return data
            else:
                return pickle.loads(data)
        except Exception as e:
            raise CacheError(f"反序列化失败: {e}")
    
    def _compress(self, data: bytes) -> bytes:
        """压缩数据"""
        if not self.config.enable_compression or len(data) < self.config.compression_threshold:
            return data
        
        try:
            import gzip
            return gzip.compress(data)
        except Exception as e:
            logger.warning(f"压缩失败: {e}")
            return data
    
    def _decompress(self, data: bytes) -> bytes:
        """解压缩数据"""
        if not self.config.enable_compression:
            return data
        
        try:
            import gzip
            return gzip.decompress(data)
        except Exception:
            # 如果解压缩失败，可能是未压缩的数据
            return data
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        try:
            self.total_requests += 1
            
            data = self._redis.get(key)
            if data is None:
                self.cache_misses += 1
                return None
            
            # 解压缩和反序列化
            decompressed_data = self._decompress(data)
            value = self._deserialize(decompressed_data)
            
            self.cache_hits += 1
            return value
            
        except Exception as e:
            self.cache_misses += 1
            logger.error(f"Redis获取失败: {e}")
            return None
    
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """存储缓存值"""
        try:
            # 使用默认TTL
            if ttl is None:
                ttl = self.config.default_ttl
            
            # 序列化和压缩
            serialized_data = self._serialize(value)
            compressed_data = self._compress(serialized_data)
            
            # 存储到Redis
            if ttl and ttl > 0:
                self._redis.setex(key, ttl, compressed_data)
            else:
                self._redis.set(key, compressed_data)
            
            logger.debug(f"Redis缓存存储成功: {key}")
            return True
            
        except Exception as e:
            logger.error(f"Redis存储失败: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """删除缓存值"""
        try:
            result = self._redis.delete(key)
            logger.debug(f"Redis缓存删除: {key} (结果: {result})")
            return result > 0
        except Exception as e:
            logger.error(f"Redis删除失败: {e}")
            return False
    
    def clear(self):
        """清空缓存"""
        try:
            self._redis.flushdb()
            logger.debug("Redis缓存已清空")
        except Exception as e:
            logger.error(f"Redis清空失败: {e}")
    
    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        try:
            return self._redis.exists(key) > 0
        except Exception as e:
            logger.error(f"Redis检查存在性失败: {e}")
            return False
    
    def keys(self, pattern: str = "*") -> List[str]:
        """获取所有键"""
        try:
            keys = self._redis.keys(pattern)
            return [key.decode('utf-8') if isinstance(key, bytes) else key for key in keys]
        except Exception as e:
            logger.error(f"Redis获取键列表失败: {e}")
            return []
    
    def size(self) -> int:
        """获取缓存大小"""
        try:
            return self._redis.dbsize()
        except Exception as e:
            logger.error(f"Redis获取大小失败: {e}")
            return 0
    
    def get_stats(self) -> CacheStats:
        """获取统计信息"""
        try:
            info = self._redis.info()
            hit_rate = self.cache_hits / max(self.total_requests, 1)
            
            return CacheStats(
                total_requests=self.total_requests,
                cache_hits=self.cache_hits,
                cache_misses=self.cache_misses,
                hit_rate=hit_rate,
                total_entries=info.get('db0', {}).get('keys', 0),
                total_size=info.get('used_memory', 0),
                evictions=info.get('evicted_keys', 0),
                expired_entries=info.get('expired_keys', 0),
                average_access_time=0.001,  # Redis访问时间估算
                memory_usage=info.get('used_memory', 0)
            )
        except Exception as e:
            logger.error(f"Redis获取统计失败: {e}")
            return CacheStats(
                total_requests=self.total_requests,
                cache_hits=self.cache_hits,
                cache_misses=self.cache_misses,
                hit_rate=self.cache_hits / max(self.total_requests, 1),
                total_entries=0,
                total_size=0,
                evictions=0,
                expired_entries=0,
                average_access_time=0.001,
                memory_usage=0
            )


class HybridCache:
    """混合缓存实现（L1内存 + L2分布式）"""
    
    def __init__(self, config: CacheConfig):
        """初始化混合缓存"""
        self.config = config
        
        # L1缓存（内存）
        l1_config = CacheConfig(
            cache_type=CacheType.MEMORY,
            max_size=config.l1_cache_size,
            default_ttl=config.default_ttl,
            eviction_policy=config.eviction_policy
        )
        self.l1_cache = MemoryCache(l1_config)
        
        # L2缓存（Redis）
        l2_config = CacheConfig(
            cache_type=CacheType.REDIS,
            max_size=config.l2_cache_size,
            default_ttl=config.default_ttl,
            redis_host=config.redis_host,
            redis_port=config.redis_port,
            redis_db=config.redis_db,
            redis_password=config.redis_password
        )
        self.l2_cache = RedisCache(l2_config)
        
        logger.info(f"混合缓存初始化完成: L1={config.l1_cache_size}, L2={config.l2_cache_size}")
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        # 先从L1缓存获取
        value = self.l1_cache.get(key)
        if value is not None:
            return value
        
        # 从L2缓存获取
        value = self.l2_cache.get(key)
        if value is not None:
            # 回填到L1缓存
            self.l1_cache.put(key, value)
            return value
        
        return None
    
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """存储缓存值"""
        # 同时存储到L1和L2缓存
        l1_result = self.l1_cache.put(key, value, ttl)
        l2_result = self.l2_cache.put(key, value, ttl)
        
        return l1_result or l2_result
    
    def delete(self, key: str) -> bool:
        """删除缓存值"""
        l1_result = self.l1_cache.delete(key)
        l2_result = self.l2_cache.delete(key)
        
        return l1_result or l2_result
    
    def clear(self):
        """清空缓存"""
        self.l1_cache.clear()
        self.l2_cache.clear()
    
    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        return self.l1_cache.exists(key) or self.l2_cache.exists(key)
    
    def keys(self) -> List[str]:
        """获取所有键"""
        l1_keys = set(self.l1_cache.keys())
        l2_keys = set(self.l2_cache.keys())
        return list(l1_keys.union(l2_keys))
    
    def size(self) -> int:
        """获取缓存大小"""
        return self.l1_cache.size() + self.l2_cache.size()
    
    def get_stats(self) -> Dict[str, CacheStats]:
        """获取统计信息"""
        return {
            'l1_cache': self.l1_cache.get_stats(),
            'l2_cache': self.l2_cache.get_stats()
        }


class CacheManager:
    """缓存管理器主类"""
    
    def __init__(self, config: CacheConfig):
        """初始化缓存管理器"""
        self.config = config
        self._cache = None
        self._lock = threading.RLock()
        
        # 创建缓存实例
        self._create_cache()
        
        # 缓存装饰器注册
        self._decorators: Dict[str, Callable] = {}
        
        logger.info(f"缓存管理器初始化完成: {config.cache_type.value}")
    
    def _create_cache(self):
        """创建缓存实例"""
        try:
            if self.config.cache_type == CacheType.MEMORY:
                self._cache = MemoryCache(self.config)
            elif self.config.cache_type == CacheType.REDIS:
                self._cache = RedisCache(self.config)
            elif self.config.cache_type == CacheType.HYBRID:
                self._cache = HybridCache(self.config)
            else:
                raise ConfigurationError(f"不支持的缓存类型: {self.config.cache_type}")
                
        except Exception as e:
            logger.error(f"创建缓存实例失败: {e}")
            # 降级到内存缓存
            fallback_config = CacheConfig(cache_type=CacheType.MEMORY)
            self._cache = MemoryCache(fallback_config)
            logger.warning("已降级到内存缓存")
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取缓存值"""
        try:
            value = self._cache.get(key)
            return value if value is not None else default
        except Exception as e:
            logger.error(f"获取缓存失败: {e}")
            return default
    
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """存储缓存值"""
        try:
            return self._cache.put(key, value, ttl)
        except Exception as e:
            logger.error(f"存储缓存失败: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """删除缓存值"""
        try:
            return self._cache.delete(key)
        except Exception as e:
            logger.error(f"删除缓存失败: {e}")
            return False
    
    def clear(self):
        """清空缓存"""
        try:
            self._cache.clear()
        except Exception as e:
            logger.error(f"清空缓存失败: {e}")
    
    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        try:
            return self._cache.exists(key)
        except Exception as e:
            logger.error(f"检查缓存存在性失败: {e}")
            return False
    
    def keys(self, pattern: str = "*") -> List[str]:
        """获取所有键"""
        try:
            if hasattr(self._cache, 'keys'):
                if isinstance(self._cache, RedisCache):
                    return self._cache.keys(pattern)
                else:
                    all_keys = self._cache.keys()
                    if pattern == "*":
                        return all_keys
                    else:
                        # 简单的模式匹配
                        import fnmatch
                        return [key for key in all_keys if fnmatch.fnmatch(key, pattern)]
            return []
        except Exception as e:
            logger.error(f"获取缓存键列表失败: {e}")
            return []
    
    def size(self) -> int:
        """获取缓存大小"""
        try:
            return self._cache.size()
        except Exception as e:
            logger.error(f"获取缓存大小失败: {e}")
            return 0
    
    def get_or_set(self, key: str, factory: Callable[[], Any], ttl: Optional[int] = None) -> Any:
        """获取缓存值，如果不存在则通过工厂函数创建"""
        try:
            # 先尝试获取
            value = self.get(key)
            if value is not None:
                return value
            
            # 使用工厂函数创建值
            with self._lock:
                # 双重检查
                value = self.get(key)
                if value is not None:
                    return value
                
                # 创建新值
                value = factory()
                self.put(key, value, ttl)
                return value
                
        except Exception as e:
            logger.error(f"获取或设置缓存失败: {e}")
            # 直接调用工厂函数
            return factory()
    
    def mget(self, keys: List[str]) -> Dict[str, Any]:
        """批量获取缓存值"""
        result = {}
        for key in keys:
            value = self.get(key)
            if value is not None:
                result[key] = value
        return result
    
    def mput(self, data: Dict[str, Any], ttl: Optional[int] = None) -> Dict[str, bool]:
        """批量存储缓存值"""
        result = {}
        for key, value in data.items():
            result[key] = self.put(key, value, ttl)
        return result
    
    def mdelete(self, keys: List[str]) -> Dict[str, bool]:
        """批量删除缓存值"""
        result = {}
        for key in keys:
            result[key] = self.delete(key)
        return result
    
    def cached(self, ttl: Optional[int] = None, key_func: Optional[Callable] = None):
        """缓存装饰器"""
        def decorator(func: Callable):
            def wrapper(*args, **kwargs):
                # 生成缓存键
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                else:
                    # 默认键生成策略
                    key_parts = [func.__name__]
                    key_parts.extend(str(arg) for arg in args)
                    key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
                    cache_key = hashlib.md5("|".join(key_parts).encode()).hexdigest()
                
                # 尝试从缓存获取
                cached_result = self.get(cache_key)
                if cached_result is not None:
                    return cached_result
                
                # 执行函数并缓存结果
                result = func(*args, **kwargs)
                self.put(cache_key, result, ttl)
                return result
            
            return wrapper
        return decorator
    
    def invalidate_pattern(self, pattern: str) -> int:
        """根据模式删除缓存"""
        try:
            keys_to_delete = self.keys(pattern)
            deleted_count = 0
            
            for key in keys_to_delete:
                if self.delete(key):
                    deleted_count += 1
            
            logger.debug(f"模式删除完成: {pattern} ({deleted_count} 个键)")
            return deleted_count
            
        except Exception as e:
            logger.error(f"模式删除失败: {e}")
            return 0
    
    def get_stats(self) -> Union[CacheStats, Dict[str, CacheStats]]:
        """获取统计信息"""
        try:
            return self._cache.get_stats()
        except Exception as e:
            logger.error(f"获取缓存统计失败: {e}")
            return CacheStats(
                total_requests=0,
                cache_hits=0,
                cache_misses=0,
                hit_rate=0.0,
                total_entries=0,
                total_size=0,
                evictions=0,
                expired_entries=0,
                average_access_time=0.0,
                memory_usage=0
            )
    
    def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        try:
            # 测试基本操作
            test_key = "__health_check__"
            test_value = "test"
            
            # 测试写入
            put_success = self.put(test_key, test_value, 60)
            
            # 测试读取
            get_value = self.get(test_key)
            get_success = get_value == test_value
            
            # 测试删除
            delete_success = self.delete(test_key)
            
            # 获取统计信息
            stats = self.get_stats()
            
            return {
                'status': 'healthy' if (put_success and get_success and delete_success) else 'unhealthy',
                'cache_type': self.config.cache_type.value,
                'operations': {
                    'put': put_success,
                    'get': get_success,
                    'delete': delete_success
                },
                'stats': asdict(stats) if isinstance(stats, CacheStats) else stats,
                'timestamp': time.time()
            }
            
        except Exception as e:
            logger.error(f"缓存健康检查失败: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': time.time()
            }
    
    def close(self):
        """关闭缓存管理器"""
        try:
            if hasattr(self._cache, 'close'):
                self._cache.close()
            
            logger.info("缓存管理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭缓存管理器失败: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()