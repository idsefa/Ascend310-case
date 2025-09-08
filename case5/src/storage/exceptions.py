#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
存储模块异常类
定义存储系统相关的异常
"""

from typing import Optional, Any, Dict


class StorageError(Exception):
    """
    存储系统基础异常
    """
    
    def __init__(self, message: str, error_code: Optional[str] = None, 
                 details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}
    
    def __str__(self) -> str:
        if self.error_code:
            return f"[{self.error_code}] {self.message}"
        return self.message
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "error_code": self.error_code,
            "details": self.details
        }


class DatabaseError(StorageError):
    """
    数据库相关异常
    """
    
    def __init__(self, message: str, query: Optional[str] = None, 
                 error_code: Optional[str] = None, 
                 details: Optional[Dict[str, Any]] = None):
        super().__init__(message, error_code, details)
        self.query = query
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        if self.query:
            result["query"] = self.query
        return result


class ConnectionError(DatabaseError):
    """
    数据库连接异常
    """
    
    def __init__(self, message: str, host: Optional[str] = None, 
                 port: Optional[int] = None, database: Optional[str] = None,
                 error_code: Optional[str] = None):
        super().__init__(message, error_code=error_code)
        self.host = host
        self.port = port
        self.database = database
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "host": self.host,
            "port": self.port,
            "database": self.database
        })
        return result


class QueryError(DatabaseError):
    """
    查询执行异常
    """
    
    def __init__(self, message: str, query: str, parameters: Optional[Dict] = None,
                 error_code: Optional[str] = None):
        super().__init__(message, query, error_code)
        self.parameters = parameters
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        if self.parameters:
            result["parameters"] = self.parameters
        return result


class TransactionError(DatabaseError):
    """
    事务处理异常
    """
    
    def __init__(self, message: str, transaction_id: Optional[str] = None,
                 error_code: Optional[str] = None):
        super().__init__(message, error_code=error_code)
        self.transaction_id = transaction_id
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        if self.transaction_id:
            result["transaction_id"] = self.transaction_id
        return result


class FileStorageError(StorageError):
    """
    文件存储异常
    """
    
    def __init__(self, message: str, file_path: Optional[str] = None,
                 operation: Optional[str] = None, error_code: Optional[str] = None,
                 details: Optional[Dict[str, Any]] = None):
        super().__init__(message, error_code, details)
        self.file_path = file_path
        self.operation = operation
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "file_path": self.file_path,
            "operation": self.operation
        })
        return result


class FileNotFoundError(FileStorageError):
    """
    文件未找到异常
    """
    
    def __init__(self, file_path: str, error_code: Optional[str] = None):
        message = f"文件未找到: {file_path}"
        super().__init__(message, file_path, "read", error_code)


class FilePermissionError(FileStorageError):
    """
    文件权限异常
    """
    
    def __init__(self, file_path: str, operation: str, error_code: Optional[str] = None):
        message = f"文件权限不足: {file_path} (操作: {operation})"
        super().__init__(message, file_path, operation, error_code)


class FileFormatError(FileStorageError):
    """
    文件格式异常
    """
    
    def __init__(self, file_path: str, expected_format: str, 
                 actual_format: Optional[str] = None, error_code: Optional[str] = None):
        if actual_format:
            message = f"文件格式错误: {file_path} (期望: {expected_format}, 实际: {actual_format})"
        else:
            message = f"文件格式错误: {file_path} (期望: {expected_format})"
        
        super().__init__(message, file_path, "parse", error_code)
        self.expected_format = expected_format
        self.actual_format = actual_format
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "expected_format": self.expected_format,
            "actual_format": self.actual_format
        })
        return result


class CacheError(StorageError):
    """
    缓存系统异常
    """
    
    def __init__(self, message: str, cache_key: Optional[str] = None,
                 operation: Optional[str] = None, error_code: Optional[str] = None,
                 details: Optional[Dict[str, Any]] = None):
        super().__init__(message, error_code, details)
        self.cache_key = cache_key
        self.operation = operation
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "cache_key": self.cache_key,
            "operation": self.operation
        })
        return result


class CacheFullError(CacheError):
    """
    缓存已满异常
    """
    
    def __init__(self, cache_size: int, max_size: int, error_code: Optional[str] = None):
        message = f"缓存已满: {cache_size}/{max_size}"
        super().__init__(message, operation="put", error_code=error_code)
        self.cache_size = cache_size
        self.max_size = max_size
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "cache_size": self.cache_size,
            "max_size": self.max_size
        })
        return result


class CacheExpiredError(CacheError):
    """
    缓存过期异常
    """
    
    def __init__(self, cache_key: str, expired_time: float, error_code: Optional[str] = None):
        message = f"缓存已过期: {cache_key} (过期时间: {expired_time})"
        super().__init__(message, cache_key, "get", error_code)
        self.expired_time = expired_time
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result["expired_time"] = self.expired_time
        return result


class BackupError(StorageError):
    """
    备份系统异常
    """
    
    def __init__(self, message: str, backup_path: Optional[str] = None,
                 operation: Optional[str] = None, error_code: Optional[str] = None,
                 details: Optional[Dict[str, Any]] = None):
        super().__init__(message, error_code, details)
        self.backup_path = backup_path
        self.operation = operation
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "backup_path": self.backup_path,
            "operation": self.operation
        })
        return result


class BackupNotFoundError(BackupError):
    """
    备份文件未找到异常
    """
    
    def __init__(self, backup_path: str, backup_id: Optional[str] = None,
                 error_code: Optional[str] = None):
        if backup_id:
            message = f"备份文件未找到: {backup_path} (ID: {backup_id})"
        else:
            message = f"备份文件未找到: {backup_path}"
        
        super().__init__(message, backup_path, "restore", error_code)
        self.backup_id = backup_id
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        if self.backup_id:
            result["backup_id"] = self.backup_id
        return result


class BackupCorruptedError(BackupError):
    """
    备份文件损坏异常
    """
    
    def __init__(self, backup_path: str, corruption_details: Optional[str] = None,
                 error_code: Optional[str] = None):
        message = f"备份文件损坏: {backup_path}"
        if corruption_details:
            message += f" ({corruption_details})"
        
        super().__init__(message, backup_path, "verify", error_code)
        self.corruption_details = corruption_details
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        if self.corruption_details:
            result["corruption_details"] = self.corruption_details
        return result


class DataValidationError(StorageError):
    """
    数据验证异常
    """
    
    def __init__(self, message: str, field: Optional[str] = None,
                 value: Optional[Any] = None, expected_type: Optional[str] = None,
                 error_code: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, error_code, details)
        self.field = field
        self.value = value
        self.expected_type = expected_type
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "field": self.field,
            "value": str(self.value) if self.value is not None else None,
            "expected_type": self.expected_type
        })
        return result


class SchemaValidationError(DataValidationError):
    """
    数据模式验证异常
    """
    
    def __init__(self, message: str, schema_name: str, validation_errors: List[str],
                 error_code: Optional[str] = None):
        super().__init__(message, error_code=error_code)
        self.schema_name = schema_name
        self.validation_errors = validation_errors
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "schema_name": self.schema_name,
            "validation_errors": self.validation_errors
        })
        return result


class DataIntegrityError(StorageError):
    """
    数据完整性异常
    """
    
    def __init__(self, message: str, data_id: Optional[str] = None,
                 checksum_expected: Optional[str] = None,
                 checksum_actual: Optional[str] = None,
                 error_code: Optional[str] = None):
        super().__init__(message, error_code)
        self.data_id = data_id
        self.checksum_expected = checksum_expected
        self.checksum_actual = checksum_actual
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "data_id": self.data_id,
            "checksum_expected": self.checksum_expected,
            "checksum_actual": self.checksum_actual
        })
        return result


class StorageQuotaExceededError(StorageError):
    """
    存储配额超限异常
    """
    
    def __init__(self, message: str, current_size: int, max_size: int,
                 storage_type: str = "unknown", error_code: Optional[str] = None):
        super().__init__(message, error_code)
        self.current_size = current_size
        self.max_size = max_size
        self.storage_type = storage_type
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "current_size": self.current_size,
            "max_size": self.max_size,
            "storage_type": self.storage_type
        })
        return result


class ConfigurationError(StorageError):
    """
    配置错误异常
    """
    
    def __init__(self, message: str, config_key: Optional[str] = None,
                 config_value: Optional[Any] = None, error_code: Optional[str] = None):
        super().__init__(message, error_code)
        self.config_key = config_key
        self.config_value = config_value
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result.update({
            "config_key": self.config_key,
            "config_value": str(self.config_value) if self.config_value is not None else None
        })
        return result


# 异常工厂函数
def create_storage_error(error_type: str, message: str, **kwargs) -> StorageError:
    """
    创建存储异常
    
    Args:
        error_type: 异常类型
        message: 错误消息
        **kwargs: 其他参数
        
    Returns:
        StorageError: 对应的异常实例
    """
    error_classes = {
        "storage": StorageError,
        "database": DatabaseError,
        "connection": ConnectionError,
        "query": QueryError,
        "transaction": TransactionError,
        "file_storage": FileStorageError,
        "file_not_found": FileNotFoundError,
        "file_permission": FilePermissionError,
        "file_format": FileFormatError,
        "cache": CacheError,
        "cache_full": CacheFullError,
        "cache_expired": CacheExpiredError,
        "backup": BackupError,
        "backup_not_found": BackupNotFoundError,
        "backup_corrupted": BackupCorruptedError,
        "data_validation": DataValidationError,
        "schema_validation": SchemaValidationError,
        "data_integrity": DataIntegrityError,
        "storage_quota": StorageQuotaExceededError,
        "configuration": ConfigurationError
    }
    
    error_class = error_classes.get(error_type, StorageError)
    
    try:
        return error_class(message, **kwargs)
    except TypeError:
        # 如果参数不匹配，回退到基础异常
        return StorageError(message, error_code=error_type)