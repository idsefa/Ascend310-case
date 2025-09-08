#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库处理器
提供数据库连接、查询、事务管理等功能
"""

import time
import threading
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass
from enum import Enum
from contextlib import contextmanager
from loguru import logger

from .exceptions import (
    DatabaseError, ConnectionError, QueryError, TransactionError,
    ConfigurationError
)


class DatabaseType(Enum):
    """数据库类型"""
    SQLITE = "sqlite"
    MYSQL = "mysql"
    POSTGRESQL = "postgresql"
    MONGODB = "mongodb"
    REDIS = "redis"


class IsolationLevel(Enum):
    """事务隔离级别"""
    READ_UNCOMMITTED = "READ_UNCOMMITTED"
    READ_COMMITTED = "READ_COMMITTED"
    REPEATABLE_READ = "REPEATABLE_READ"
    SERIALIZABLE = "SERIALIZABLE"


@dataclass
class DatabaseConfig:
    """数据库配置"""
    db_type: DatabaseType = DatabaseType.SQLITE
    host: str = "localhost"
    port: int = 5432
    database: str = "ascend_data"
    username: Optional[str] = None
    password: Optional[str] = None
    connection_timeout: int = 30
    query_timeout: int = 300
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600
    enable_ssl: bool = False
    ssl_cert_path: Optional[str] = None
    charset: str = "utf8mb4"
    autocommit: bool = False
    isolation_level: IsolationLevel = IsolationLevel.READ_COMMITTED
    enable_logging: bool = True
    log_slow_queries: bool = True
    slow_query_threshold: float = 1.0


@dataclass
class ConnectionInfo:
    """连接信息"""
    connection_id: str
    created_time: float
    last_used_time: float
    query_count: int
    is_active: bool
    transaction_active: bool


class ConnectionPool:
    """数据库连接池"""
    
    def __init__(self, config: DatabaseConfig):
        """初始化连接池"""
        self.config = config
        self._connections: Dict[str, Any] = {}
        self._connection_info: Dict[str, ConnectionInfo] = {}
        self._lock = threading.RLock()
        self._connection_counter = 0
        
        # 初始化连接池
        self._initialize_pool()
        
        logger.info(f"数据库连接池初始化完成: {config.db_type.value}")
    
    def _initialize_pool(self):
        """初始化连接池"""
        try:
            # 创建初始连接
            for i in range(min(2, self.config.pool_size)):
                conn = self._create_connection()
                if conn:
                    conn_id = f"conn_{self._connection_counter}"
                    self._connection_counter += 1
                    
                    self._connections[conn_id] = conn
                    self._connection_info[conn_id] = ConnectionInfo(
                        connection_id=conn_id,
                        created_time=time.time(),
                        last_used_time=time.time(),
                        query_count=0,
                        is_active=False,
                        transaction_active=False
                    )
                    
        except Exception as e:
            logger.error(f"初始化连接池失败: {e}")
            raise DatabaseError(f"初始化连接池失败: {e}")
    
    def _create_connection(self):
        """创建数据库连接"""
        try:
            if self.config.db_type == DatabaseType.SQLITE:
                return self._create_sqlite_connection()
            elif self.config.db_type == DatabaseType.MYSQL:
                return self._create_mysql_connection()
            elif self.config.db_type == DatabaseType.POSTGRESQL:
                return self._create_postgresql_connection()
            else:
                raise ConfigurationError(f"不支持的数据库类型: {self.config.db_type}")
                
        except Exception as e:
            logger.error(f"创建数据库连接失败: {e}")
            raise ConnectionError(
                f"创建数据库连接失败: {e}",
                host=self.config.host,
                port=self.config.port,
                database=self.config.database
            )
    
    def _create_sqlite_connection(self):
        """创建SQLite连接"""
        try:
            import sqlite3
            
            conn = sqlite3.connect(
                self.config.database,
                timeout=self.config.connection_timeout,
                check_same_thread=False
            )
            
            # 设置行工厂
            conn.row_factory = sqlite3.Row
            
            # 启用外键约束
            conn.execute("PRAGMA foreign_keys = ON")
            
            return conn
            
        except ImportError:
            raise DatabaseError("SQLite模块不可用")
        except Exception as e:
            raise ConnectionError(f"SQLite连接失败: {e}")
    
    def _create_mysql_connection(self):
        """创建MySQL连接"""
        try:
            import pymysql
            
            conn = pymysql.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.username,
                password=self.config.password,
                database=self.config.database,
                charset=self.config.charset,
                connect_timeout=self.config.connection_timeout,
                autocommit=self.config.autocommit,
                cursorclass=pymysql.cursors.DictCursor
            )
            
            return conn
            
        except ImportError:
            raise DatabaseError("PyMySQL模块不可用")
        except Exception as e:
            raise ConnectionError(f"MySQL连接失败: {e}")
    
    def _create_postgresql_connection(self):
        """创建PostgreSQL连接"""
        try:
            import psycopg2
            import psycopg2.extras
            
            conn = psycopg2.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.username,
                password=self.config.password,
                database=self.config.database,
                connect_timeout=self.config.connection_timeout
            )
            
            # 设置自动提交
            conn.autocommit = self.config.autocommit
            
            return conn
            
        except ImportError:
            raise DatabaseError("psycopg2模块不可用")
        except Exception as e:
            raise ConnectionError(f"PostgreSQL连接失败: {e}")
    
    @contextmanager
    def get_connection(self):
        """获取数据库连接"""
        conn_id = None
        try:
            with self._lock:
                # 查找可用连接
                for cid, info in self._connection_info.items():
                    if not info.is_active:
                        conn_id = cid
                        info.is_active = True
                        info.last_used_time = time.time()
                        break
                
                # 如果没有可用连接，创建新连接
                if conn_id is None and len(self._connections) < self.config.pool_size:
                    conn = self._create_connection()
                    if conn:
                        conn_id = f"conn_{self._connection_counter}"
                        self._connection_counter += 1
                        
                        self._connections[conn_id] = conn
                        self._connection_info[conn_id] = ConnectionInfo(
                            connection_id=conn_id,
                            created_time=time.time(),
                            last_used_time=time.time(),
                            query_count=0,
                            is_active=True,
                            transaction_active=False
                        )
                
                if conn_id is None:
                    raise DatabaseError("无法获取数据库连接")
            
            connection = self._connections[conn_id]
            yield connection
            
        except Exception as e:
            logger.error(f"获取数据库连接失败: {e}")
            raise
        finally:
            # 释放连接
            if conn_id and conn_id in self._connection_info:
                with self._lock:
                    self._connection_info[conn_id].is_active = False
    
    def close_all(self):
        """关闭所有连接"""
        try:
            with self._lock:
                for conn_id, conn in self._connections.items():
                    try:
                        conn.close()
                    except Exception as e:
                        logger.warning(f"关闭连接失败 {conn_id}: {e}")
                
                self._connections.clear()
                self._connection_info.clear()
                
            logger.info("所有数据库连接已关闭")
            
        except Exception as e:
            logger.error(f"关闭连接池失败: {e}")
    
    def get_pool_stats(self) -> Dict[str, Any]:
        """获取连接池统计信息"""
        with self._lock:
            active_count = sum(1 for info in self._connection_info.values() if info.is_active)
            total_count = len(self._connections)
            
            return {
                "total_connections": total_count,
                "active_connections": active_count,
                "idle_connections": total_count - active_count,
                "max_connections": self.config.pool_size,
                "connection_info": list(self._connection_info.values())
            }


class QueryBuilder:
    """SQL查询构建器"""
    
    def __init__(self, db_type: DatabaseType):
        """初始化查询构建器"""
        self.db_type = db_type
        self._reset()
    
    def _reset(self):
        """重置构建器状态"""
        self._select_fields = []
        self._from_table = None
        self._joins = []
        self._where_conditions = []
        self._group_by_fields = []
        self._having_conditions = []
        self._order_by_fields = []
        self._limit_count = None
        self._offset_count = None
        self._parameters = {}
    
    def select(self, *fields) -> 'QueryBuilder':
        """选择字段"""
        self._select_fields.extend(fields)
        return self
    
    def from_table(self, table: str) -> 'QueryBuilder':
        """指定表"""
        self._from_table = table
        return self
    
    def join(self, table: str, condition: str, join_type: str = "INNER") -> 'QueryBuilder':
        """添加连接"""
        self._joins.append(f"{join_type} JOIN {table} ON {condition}")
        return self
    
    def where(self, condition: str, **params) -> 'QueryBuilder':
        """添加WHERE条件"""
        self._where_conditions.append(condition)
        self._parameters.update(params)
        return self
    
    def group_by(self, *fields) -> 'QueryBuilder':
        """分组"""
        self._group_by_fields.extend(fields)
        return self
    
    def having(self, condition: str, **params) -> 'QueryBuilder':
        """HAVING条件"""
        self._having_conditions.append(condition)
        self._parameters.update(params)
        return self
    
    def order_by(self, field: str, desc: bool = False) -> 'QueryBuilder':
        """排序"""
        direction = "DESC" if desc else "ASC"
        self._order_by_fields.append(f"{field} {direction}")
        return self
    
    def limit(self, count: int) -> 'QueryBuilder':
        """限制结果数量"""
        self._limit_count = count
        return self
    
    def offset(self, count: int) -> 'QueryBuilder':
        """偏移量"""
        self._offset_count = count
        return self
    
    def build(self) -> Tuple[str, Dict[str, Any]]:
        """构建SQL查询"""
        try:
            # 构建SELECT部分
            if not self._select_fields:
                select_part = "SELECT *"
            else:
                select_part = f"SELECT {', '.join(self._select_fields)}"
            
            # 构建FROM部分
            if not self._from_table:
                raise QueryError("缺少FROM表名", "")
            
            from_part = f"FROM {self._from_table}"
            
            # 构建JOIN部分
            join_part = " ".join(self._joins) if self._joins else ""
            
            # 构建WHERE部分
            where_part = ""
            if self._where_conditions:
                where_part = f"WHERE {' AND '.join(self._where_conditions)}"
            
            # 构建GROUP BY部分
            group_by_part = ""
            if self._group_by_fields:
                group_by_part = f"GROUP BY {', '.join(self._group_by_fields)}"
            
            # 构建HAVING部分
            having_part = ""
            if self._having_conditions:
                having_part = f"HAVING {' AND '.join(self._having_conditions)}"
            
            # 构建ORDER BY部分
            order_by_part = ""
            if self._order_by_fields:
                order_by_part = f"ORDER BY {', '.join(self._order_by_fields)}"
            
            # 构建LIMIT部分
            limit_part = ""
            if self._limit_count is not None:
                if self.db_type == DatabaseType.MYSQL:
                    if self._offset_count is not None:
                        limit_part = f"LIMIT {self._offset_count}, {self._limit_count}"
                    else:
                        limit_part = f"LIMIT {self._limit_count}"
                elif self.db_type in [DatabaseType.POSTGRESQL, DatabaseType.SQLITE]:
                    limit_part = f"LIMIT {self._limit_count}"
                    if self._offset_count is not None:
                        limit_part += f" OFFSET {self._offset_count}"
            
            # 组合SQL
            sql_parts = [select_part, from_part]
            
            if join_part:
                sql_parts.append(join_part)
            if where_part:
                sql_parts.append(where_part)
            if group_by_part:
                sql_parts.append(group_by_part)
            if having_part:
                sql_parts.append(having_part)
            if order_by_part:
                sql_parts.append(order_by_part)
            if limit_part:
                sql_parts.append(limit_part)
            
            sql = " ".join(sql_parts)
            
            # 重置构建器
            parameters = self._parameters.copy()
            self._reset()
            
            return sql, parameters
            
        except Exception as e:
            raise QueryError(f"构建SQL查询失败: {e}", "")


class TransactionManager:
    """事务管理器"""
    
    def __init__(self, connection):
        """初始化事务管理器"""
        self.connection = connection
        self.transaction_id = f"txn_{int(time.time() * 1000000)}"
        self.is_active = False
        self.start_time = None
        self.savepoints = []
    
    def begin(self):
        """开始事务"""
        try:
            if self.is_active:
                raise TransactionError("事务已经开始", self.transaction_id)
            
            self.connection.begin()
            self.is_active = True
            self.start_time = time.time()
            
            logger.debug(f"事务开始: {self.transaction_id}")
            
        except Exception as e:
            raise TransactionError(f"开始事务失败: {e}", self.transaction_id)
    
    def commit(self):
        """提交事务"""
        try:
            if not self.is_active:
                raise TransactionError("没有活动事务", self.transaction_id)
            
            self.connection.commit()
            self.is_active = False
            
            duration = time.time() - self.start_time if self.start_time else 0
            logger.debug(f"事务提交: {self.transaction_id} (耗时: {duration:.3f}s)")
            
        except Exception as e:
            raise TransactionError(f"提交事务失败: {e}", self.transaction_id)
    
    def rollback(self):
        """回滚事务"""
        try:
            if not self.is_active:
                raise TransactionError("没有活动事务", self.transaction_id)
            
            self.connection.rollback()
            self.is_active = False
            
            logger.debug(f"事务回滚: {self.transaction_id}")
            
        except Exception as e:
            raise TransactionError(f"回滚事务失败: {e}", self.transaction_id)
    
    def savepoint(self, name: str):
        """创建保存点"""
        try:
            if not self.is_active:
                raise TransactionError("没有活动事务", self.transaction_id)
            
            cursor = self.connection.cursor()
            cursor.execute(f"SAVEPOINT {name}")
            self.savepoints.append(name)
            
            logger.debug(f"创建保存点: {name}")
            
        except Exception as e:
            raise TransactionError(f"创建保存点失败: {e}", self.transaction_id)
    
    def rollback_to_savepoint(self, name: str):
        """回滚到保存点"""
        try:
            if not self.is_active:
                raise TransactionError("没有活动事务", self.transaction_id)
            
            if name not in self.savepoints:
                raise TransactionError(f"保存点不存在: {name}", self.transaction_id)
            
            cursor = self.connection.cursor()
            cursor.execute(f"ROLLBACK TO SAVEPOINT {name}")
            
            logger.debug(f"回滚到保存点: {name}")
            
        except Exception as e:
            raise TransactionError(f"回滚到保存点失败: {e}", self.transaction_id)
    
    def __enter__(self):
        """上下文管理器入口"""
        self.begin()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        if exc_type is None:
            self.commit()
        else:
            self.rollback()


class DatabaseHandler:
    """数据库处理器主类"""
    
    def __init__(self, config: DatabaseConfig):
        """初始化数据库处理器"""
        self.config = config
        self.pool = ConnectionPool(config)
        self.query_builder = QueryBuilder(config.db_type)
        
        # 统计信息
        self.query_count = 0
        self.error_count = 0
        self.slow_query_count = 0
        
        logger.info(f"数据库处理器初始化完成: {config.db_type.value}")
    
    def execute_query(self, sql: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """执行查询"""
        start_time = time.time()
        
        try:
            with self.pool.get_connection() as conn:
                cursor = conn.cursor()
                
                # 执行查询
                if parameters:
                    cursor.execute(sql, parameters)
                else:
                    cursor.execute(sql)
                
                # 获取结果
                if self.config.db_type == DatabaseType.SQLITE:
                    results = [dict(row) for row in cursor.fetchall()]
                else:
                    results = cursor.fetchall()
                
                # 更新统计信息
                self.query_count += 1
                
                # 检查慢查询
                query_time = time.time() - start_time
                if query_time > self.config.slow_query_threshold:
                    self.slow_query_count += 1
                    if self.config.log_slow_queries:
                        logger.warning(f"慢查询检测: {query_time:.3f}s - {sql[:100]}...")
                
                logger.debug(f"查询执行成功: {len(results)} 行结果")
                return results
                
        except Exception as e:
            self.error_count += 1
            logger.error(f"执行查询失败: {e}")
            raise QueryError(f"执行查询失败: {e}", sql, parameters)
    
    def execute_update(self, sql: str, parameters: Optional[Dict[str, Any]] = None) -> int:
        """执行更新操作"""
        try:
            with self.pool.get_connection() as conn:
                cursor = conn.cursor()
                
                # 执行更新
                if parameters:
                    cursor.execute(sql, parameters)
                else:
                    cursor.execute(sql)
                
                # 提交更改
                if not self.config.autocommit:
                    conn.commit()
                
                affected_rows = cursor.rowcount
                self.query_count += 1
                
                logger.debug(f"更新执行成功: {affected_rows} 行受影响")
                return affected_rows
                
        except Exception as e:
            self.error_count += 1
            logger.error(f"执行更新失败: {e}")
            raise QueryError(f"执行更新失败: {e}", sql, parameters)
    
    def execute_batch(self, sql: str, parameters_list: List[Dict[str, Any]]) -> int:
        """批量执行"""
        try:
            total_affected = 0
            
            with self.pool.get_connection() as conn:
                cursor = conn.cursor()
                
                for parameters in parameters_list:
                    cursor.execute(sql, parameters)
                    total_affected += cursor.rowcount
                
                # 提交更改
                if not self.config.autocommit:
                    conn.commit()
                
                self.query_count += len(parameters_list)
                
                logger.debug(f"批量执行成功: {total_affected} 行受影响")
                return total_affected
                
        except Exception as e:
            self.error_count += 1
            logger.error(f"批量执行失败: {e}")
            raise QueryError(f"批量执行失败: {e}", sql)
    
    @contextmanager
    def transaction(self):
        """事务上下文管理器"""
        with self.pool.get_connection() as conn:
            transaction_manager = TransactionManager(conn)
            yield transaction_manager
    
    def create_query_builder(self) -> QueryBuilder:
        """创建查询构建器"""
        return QueryBuilder(self.config.db_type)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        pool_stats = self.pool.get_pool_stats()
        
        return {
            "query_count": self.query_count,
            "error_count": self.error_count,
            "slow_query_count": self.slow_query_count,
            "error_rate": self.error_count / max(self.query_count, 1),
            "slow_query_rate": self.slow_query_count / max(self.query_count, 1),
            "pool_stats": pool_stats
        }
    
    def close(self):
        """关闭数据库处理器"""
        try:
            self.pool.close_all()
            logger.info("数据库处理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭数据库处理器失败: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()