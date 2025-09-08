#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备份管理器
提供数据备份、恢复、版本管理和归档功能
"""

import os
import json
import shutil
import tarfile
import zipfile
import time
import hashlib
import threading
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
from datetime import datetime, timedelta
from loguru import logger

from .exceptions import BackupError, ConfigurationError, StorageQuotaError


class BackupType(Enum):
    """备份类型"""
    FULL = "full"  # 全量备份
    INCREMENTAL = "incremental"  # 增量备份
    DIFFERENTIAL = "differential"  # 差异备份
    SNAPSHOT = "snapshot"  # 快照备份


class CompressionFormat(Enum):
    """压缩格式"""
    NONE = "none"
    ZIP = "zip"
    TAR = "tar"
    TAR_GZ = "tar.gz"
    TAR_BZ2 = "tar.bz2"
    TAR_XZ = "tar.xz"


class BackupStatus(Enum):
    """备份状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RestoreStatus(Enum):
    """恢复状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class BackupConfig:
    """备份配置"""
    backup_dir: str = "./backups"
    max_backups: int = 10
    compression_format: CompressionFormat = CompressionFormat.TAR_GZ
    compression_level: int = 6
    enable_encryption: bool = False
    encryption_key: Optional[str] = None
    backup_schedule: Optional[str] = None  # cron表达式
    retention_days: int = 30
    max_backup_size: int = 10 * 1024 * 1024 * 1024  # 10GB
    enable_verification: bool = True
    enable_logging: bool = True
    parallel_workers: int = 4
    chunk_size: int = 64 * 1024  # 64KB
    exclude_patterns: List[str] = None
    include_patterns: List[str] = None
    
    def __post_init__(self):
        if self.exclude_patterns is None:
            self.exclude_patterns = ["*.tmp", "*.log", "__pycache__", ".git"]
        if self.include_patterns is None:
            self.include_patterns = ["*"]


@dataclass
class BackupInfo:
    """备份信息"""
    backup_id: str
    backup_type: BackupType
    source_path: str
    backup_path: str
    created_time: float
    completed_time: Optional[float]
    file_count: int
    total_size: int
    compressed_size: int
    compression_ratio: float
    checksum: str
    status: BackupStatus
    error_message: Optional[str]
    metadata: Dict[str, Any]
    parent_backup_id: Optional[str]  # 用于增量备份


@dataclass
class RestoreInfo:
    """恢复信息"""
    restore_id: str
    backup_id: str
    target_path: str
    created_time: float
    completed_time: Optional[float]
    file_count: int
    total_size: int
    status: RestoreStatus
    error_message: Optional[str]
    metadata: Dict[str, Any]


class BackupProgress:
    """备份进度跟踪"""
    
    def __init__(self, total_files: int = 0, total_size: int = 0):
        """初始化进度跟踪"""
        self.total_files = total_files
        self.total_size = total_size
        self.processed_files = 0
        self.processed_size = 0
        self.start_time = time.time()
        self.current_file = ""
        self.errors = []
        self._lock = threading.Lock()
    
    def update(self, file_path: str, file_size: int):
        """更新进度"""
        with self._lock:
            self.processed_files += 1
            self.processed_size += file_size
            self.current_file = file_path
    
    def add_error(self, error: str):
        """添加错误"""
        with self._lock:
            self.errors.append(error)
    
    def get_progress(self) -> Dict[str, Any]:
        """获取进度信息"""
        with self._lock:
            elapsed_time = time.time() - self.start_time
            
            file_progress = self.processed_files / max(self.total_files, 1)
            size_progress = self.processed_size / max(self.total_size, 1)
            
            # 计算速度
            files_per_second = self.processed_files / max(elapsed_time, 1)
            bytes_per_second = self.processed_size / max(elapsed_time, 1)
            
            # 估算剩余时间
            remaining_files = self.total_files - self.processed_files
            remaining_size = self.total_size - self.processed_size
            
            eta_by_files = remaining_files / max(files_per_second, 1)
            eta_by_size = remaining_size / max(bytes_per_second, 1)
            eta = max(eta_by_files, eta_by_size)
            
            return {
                'total_files': self.total_files,
                'processed_files': self.processed_files,
                'file_progress': file_progress,
                'total_size': self.total_size,
                'processed_size': self.processed_size,
                'size_progress': size_progress,
                'current_file': self.current_file,
                'elapsed_time': elapsed_time,
                'files_per_second': files_per_second,
                'bytes_per_second': bytes_per_second,
                'eta_seconds': eta,
                'error_count': len(self.errors),
                'errors': self.errors[-10:]  # 最近10个错误
            }


class FileFilter:
    """文件过滤器"""
    
    def __init__(self, include_patterns: List[str], exclude_patterns: List[str]):
        """初始化文件过滤器"""
        self.include_patterns = include_patterns
        self.exclude_patterns = exclude_patterns
    
    def should_include(self, file_path: str) -> bool:
        """检查文件是否应该包含"""
        import fnmatch
        
        # 检查排除模式
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(file_path, pattern) or fnmatch.fnmatch(os.path.basename(file_path), pattern):
                return False
        
        # 检查包含模式
        if not self.include_patterns or self.include_patterns == ["*"]:
            return True
        
        for pattern in self.include_patterns:
            if fnmatch.fnmatch(file_path, pattern) or fnmatch.fnmatch(os.path.basename(file_path), pattern):
                return True
        
        return False


class BackupCompressor:
    """备份压缩器"""
    
    def __init__(self, format: CompressionFormat, level: int = 6):
        """初始化压缩器"""
        self.format = format
        self.level = level
    
    def create_archive(self, source_path: str, archive_path: str, 
                      file_filter: Optional[FileFilter] = None,
                      progress: Optional[BackupProgress] = None) -> Dict[str, Any]:
        """创建压缩包"""
        try:
            if self.format == CompressionFormat.ZIP:
                return self._create_zip(source_path, archive_path, file_filter, progress)
            elif self.format in [CompressionFormat.TAR, CompressionFormat.TAR_GZ, 
                               CompressionFormat.TAR_BZ2, CompressionFormat.TAR_XZ]:
                return self._create_tar(source_path, archive_path, file_filter, progress)
            elif self.format == CompressionFormat.NONE:
                return self._create_copy(source_path, archive_path, file_filter, progress)
            else:
                raise BackupError(f"不支持的压缩格式: {self.format}")
                
        except Exception as e:
            raise BackupError(f"创建压缩包失败: {e}")
    
    def _create_zip(self, source_path: str, archive_path: str,
                   file_filter: Optional[FileFilter], progress: Optional[BackupProgress]) -> Dict[str, Any]:
        """创建ZIP压缩包"""
        file_count = 0
        total_size = 0
        
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=self.level) as zipf:
            for root, dirs, files in os.walk(source_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, source_path)
                    
                    # 应用文件过滤器
                    if file_filter and not file_filter.should_include(relative_path):
                        continue
                    
                    try:
                        file_size = os.path.getsize(file_path)
                        zipf.write(file_path, relative_path)
                        
                        file_count += 1
                        total_size += file_size
                        
                        if progress:
                            progress.update(relative_path, file_size)
                            
                    except Exception as e:
                        error_msg = f"添加文件失败 {relative_path}: {e}"
                        logger.warning(error_msg)
                        if progress:
                            progress.add_error(error_msg)
        
        compressed_size = os.path.getsize(archive_path)
        compression_ratio = compressed_size / max(total_size, 1)
        
        return {
            'file_count': file_count,
            'total_size': total_size,
            'compressed_size': compressed_size,
            'compression_ratio': compression_ratio
        }
    
    def _create_tar(self, source_path: str, archive_path: str,
                   file_filter: Optional[FileFilter], progress: Optional[BackupProgress]) -> Dict[str, Any]:
        """创建TAR压缩包"""
        # 确定压缩模式
        if self.format == CompressionFormat.TAR_GZ:
            mode = 'w:gz'
        elif self.format == CompressionFormat.TAR_BZ2:
            mode = 'w:bz2'
        elif self.format == CompressionFormat.TAR_XZ:
            mode = 'w:xz'
        else:
            mode = 'w'
        
        file_count = 0
        total_size = 0
        
        with tarfile.open(archive_path, mode) as tar:
            for root, dirs, files in os.walk(source_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, source_path)
                    
                    # 应用文件过滤器
                    if file_filter and not file_filter.should_include(relative_path):
                        continue
                    
                    try:
                        file_size = os.path.getsize(file_path)
                        tar.add(file_path, arcname=relative_path)
                        
                        file_count += 1
                        total_size += file_size
                        
                        if progress:
                            progress.update(relative_path, file_size)
                            
                    except Exception as e:
                        error_msg = f"添加文件失败 {relative_path}: {e}"
                        logger.warning(error_msg)
                        if progress:
                            progress.add_error(error_msg)
        
        compressed_size = os.path.getsize(archive_path)
        compression_ratio = compressed_size / max(total_size, 1)
        
        return {
            'file_count': file_count,
            'total_size': total_size,
            'compressed_size': compressed_size,
            'compression_ratio': compression_ratio
        }
    
    def _create_copy(self, source_path: str, archive_path: str,
                    file_filter: Optional[FileFilter], progress: Optional[BackupProgress]) -> Dict[str, Any]:
        """创建目录副本（无压缩）"""
        file_count = 0
        total_size = 0
        
        # 确保目标目录存在
        os.makedirs(archive_path, exist_ok=True)
        
        for root, dirs, files in os.walk(source_path):
            # 创建目录结构
            relative_root = os.path.relpath(root, source_path)
            if relative_root != '.':
                target_dir = os.path.join(archive_path, relative_root)
                os.makedirs(target_dir, exist_ok=True)
            
            for file in files:
                file_path = os.path.join(root, file)
                relative_path = os.path.relpath(file_path, source_path)
                
                # 应用文件过滤器
                if file_filter and not file_filter.should_include(relative_path):
                    continue
                
                try:
                    target_path = os.path.join(archive_path, relative_path)
                    
                    # 确保目标目录存在
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    
                    # 复制文件
                    shutil.copy2(file_path, target_path)
                    
                    file_size = os.path.getsize(file_path)
                    file_count += 1
                    total_size += file_size
                    
                    if progress:
                        progress.update(relative_path, file_size)
                        
                except Exception as e:
                    error_msg = f"复制文件失败 {relative_path}: {e}"
                    logger.warning(error_msg)
                    if progress:
                        progress.add_error(error_msg)
        
        return {
            'file_count': file_count,
            'total_size': total_size,
            'compressed_size': total_size,  # 无压缩
            'compression_ratio': 1.0
        }
    
    def extract_archive(self, archive_path: str, target_path: str,
                       progress: Optional[BackupProgress] = None) -> Dict[str, Any]:
        """解压缩包"""
        try:
            if self.format == CompressionFormat.ZIP:
                return self._extract_zip(archive_path, target_path, progress)
            elif self.format in [CompressionFormat.TAR, CompressionFormat.TAR_GZ,
                               CompressionFormat.TAR_BZ2, CompressionFormat.TAR_XZ]:
                return self._extract_tar(archive_path, target_path, progress)
            elif self.format == CompressionFormat.NONE:
                return self._extract_copy(archive_path, target_path, progress)
            else:
                raise BackupError(f"不支持的压缩格式: {self.format}")
                
        except Exception as e:
            raise BackupError(f"解压缩包失败: {e}")
    
    def _extract_zip(self, archive_path: str, target_path: str,
                    progress: Optional[BackupProgress]) -> Dict[str, Any]:
        """解压ZIP文件"""
        file_count = 0
        total_size = 0
        
        with zipfile.ZipFile(archive_path, 'r') as zipf:
            for member in zipf.infolist():
                try:
                    zipf.extract(member, target_path)
                    
                    file_count += 1
                    total_size += member.file_size
                    
                    if progress:
                        progress.update(member.filename, member.file_size)
                        
                except Exception as e:
                    error_msg = f"解压文件失败 {member.filename}: {e}"
                    logger.warning(error_msg)
                    if progress:
                        progress.add_error(error_msg)
        
        return {
            'file_count': file_count,
            'total_size': total_size
        }
    
    def _extract_tar(self, archive_path: str, target_path: str,
                    progress: Optional[BackupProgress]) -> Dict[str, Any]:
        """解压TAR文件"""
        file_count = 0
        total_size = 0
        
        with tarfile.open(archive_path, 'r:*') as tar:
            for member in tar.getmembers():
                if member.isfile():
                    try:
                        tar.extract(member, target_path)
                        
                        file_count += 1
                        total_size += member.size
                        
                        if progress:
                            progress.update(member.name, member.size)
                            
                    except Exception as e:
                        error_msg = f"解压文件失败 {member.name}: {e}"
                        logger.warning(error_msg)
                        if progress:
                            progress.add_error(error_msg)
        
        return {
            'file_count': file_count,
            'total_size': total_size
        }
    
    def _extract_copy(self, archive_path: str, target_path: str,
                     progress: Optional[BackupProgress]) -> Dict[str, Any]:
        """复制目录（无压缩）"""
        file_count = 0
        total_size = 0
        
        for root, dirs, files in os.walk(archive_path):
            # 创建目录结构
            relative_root = os.path.relpath(root, archive_path)
            if relative_root != '.':
                target_dir = os.path.join(target_path, relative_root)
                os.makedirs(target_dir, exist_ok=True)
            
            for file in files:
                file_path = os.path.join(root, file)
                relative_path = os.path.relpath(file_path, archive_path)
                target_file_path = os.path.join(target_path, relative_path)
                
                try:
                    # 确保目标目录存在
                    os.makedirs(os.path.dirname(target_file_path), exist_ok=True)
                    
                    # 复制文件
                    shutil.copy2(file_path, target_file_path)
                    
                    file_size = os.path.getsize(file_path)
                    file_count += 1
                    total_size += file_size
                    
                    if progress:
                        progress.update(relative_path, file_size)
                        
                except Exception as e:
                    error_msg = f"复制文件失败 {relative_path}: {e}"
                    logger.warning(error_msg)
                    if progress:
                        progress.add_error(error_msg)
        
        return {
            'file_count': file_count,
            'total_size': total_size
        }


class BackupManager:
    """备份管理器主类"""
    
    def __init__(self, config: BackupConfig):
        """初始化备份管理器"""
        self.config = config
        self.backup_dir = Path(config.backup_dir)
        self.compressor = BackupCompressor(config.compression_format, config.compression_level)
        self.file_filter = FileFilter(config.include_patterns, config.exclude_patterns)
        
        # 创建备份目录
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # 备份信息存储
        self.backup_info_file = self.backup_dir / "backup_info.json"
        self.restore_info_file = self.backup_dir / "restore_info.json"
        
        # 加载备份信息
        self.backup_infos: Dict[str, BackupInfo] = self._load_backup_infos()
        self.restore_infos: Dict[str, RestoreInfo] = self._load_restore_infos()
        
        # 当前操作跟踪
        self.current_backups: Dict[str, BackupProgress] = {}
        self.current_restores: Dict[str, BackupProgress] = {}
        
        self._lock = threading.RLock()
        
        logger.info(f"备份管理器初始化完成: {self.backup_dir}")
    
    def _load_backup_infos(self) -> Dict[str, BackupInfo]:
        """加载备份信息"""
        try:
            if self.backup_info_file.exists():
                with open(self.backup_info_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                backup_infos = {}
                for backup_id, info_dict in data.items():
                    # 转换枚举类型
                    info_dict['backup_type'] = BackupType(info_dict['backup_type'])
                    info_dict['status'] = BackupStatus(info_dict['status'])
                    backup_infos[backup_id] = BackupInfo(**info_dict)
                
                return backup_infos
            
            return {}
            
        except Exception as e:
            logger.warning(f"加载备份信息失败: {e}")
            return {}
    
    def _save_backup_infos(self):
        """保存备份信息"""
        try:
            data = {}
            for backup_id, backup_info in self.backup_infos.items():
                info_dict = asdict(backup_info)
                # 转换枚举类型为字符串
                info_dict['backup_type'] = backup_info.backup_type.value
                info_dict['status'] = backup_info.status.value
                data[backup_id] = info_dict
            
            with open(self.backup_info_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"保存备份信息失败: {e}")
    
    def _load_restore_infos(self) -> Dict[str, RestoreInfo]:
        """加载恢复信息"""
        try:
            if self.restore_info_file.exists():
                with open(self.restore_info_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                restore_infos = {}
                for restore_id, info_dict in data.items():
                    # 转换枚举类型
                    info_dict['status'] = RestoreStatus(info_dict['status'])
                    restore_infos[restore_id] = RestoreInfo(**info_dict)
                
                return restore_infos
            
            return {}
            
        except Exception as e:
            logger.warning(f"加载恢复信息失败: {e}")
            return {}
    
    def _save_restore_infos(self):
        """保存恢复信息"""
        try:
            data = {}
            for restore_id, restore_info in self.restore_infos.items():
                info_dict = asdict(restore_info)
                # 转换枚举类型为字符串
                info_dict['status'] = restore_info.status.value
                data[restore_id] = info_dict
            
            with open(self.restore_info_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"保存恢复信息失败: {e}")
    
    def _generate_backup_id(self) -> str:
        """生成备份ID"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"backup_{timestamp}_{int(time.time() * 1000) % 10000}"
    
    def _generate_restore_id(self) -> str:
        """生成恢复ID"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"restore_{timestamp}_{int(time.time() * 1000) % 10000}"
    
    def _calculate_checksum(self, file_path: str) -> str:
        """计算文件校验和"""
        try:
            hash_md5 = hashlib.md5()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(self.config.chunk_size), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception as e:
            logger.warning(f"计算校验和失败: {e}")
            return ""
    
    def _get_directory_info(self, path: str) -> Tuple[int, int]:
        """获取目录信息（文件数量和总大小）"""
        file_count = 0
        total_size = 0
        
        try:
            for root, dirs, files in os.walk(path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, path)
                    
                    if self.file_filter.should_include(relative_path):
                        try:
                            file_count += 1
                            total_size += os.path.getsize(file_path)
                        except Exception:
                            pass
        except Exception as e:
            logger.warning(f"获取目录信息失败: {e}")
        
        return file_count, total_size
    
    def create_backup(self, source_path: str, backup_type: BackupType = BackupType.FULL,
                     metadata: Optional[Dict[str, Any]] = None) -> str:
        """创建备份"""
        backup_id = self._generate_backup_id()
        
        try:
            with self._lock:
                # 检查源路径
                if not os.path.exists(source_path):
                    raise BackupError(f"源路径不存在: {source_path}")
                
                # 获取目录信息
                file_count, total_size = self._get_directory_info(source_path)
                
                # 检查备份大小限制
                if total_size > self.config.max_backup_size:
                    raise StorageQuotaError(
                        f"备份大小超出限制: {total_size} > {self.config.max_backup_size}",
                        current_size=total_size,
                        max_size=self.config.max_backup_size
                    )
                
                # 生成备份文件路径
                if self.config.compression_format == CompressionFormat.NONE:
                    backup_path = self.backup_dir / backup_id
                else:
                    extension = self.config.compression_format.value
                    backup_path = self.backup_dir / f"{backup_id}.{extension}"
                
                # 创建备份信息
                backup_info = BackupInfo(
                    backup_id=backup_id,
                    backup_type=backup_type,
                    source_path=source_path,
                    backup_path=str(backup_path),
                    created_time=time.time(),
                    completed_time=None,
                    file_count=0,
                    total_size=0,
                    compressed_size=0,
                    compression_ratio=0.0,
                    checksum="",
                    status=BackupStatus.PENDING,
                    error_message=None,
                    metadata=metadata or {},
                    parent_backup_id=None
                )
                
                # 保存备份信息
                self.backup_infos[backup_id] = backup_info
                self._save_backup_infos()
                
                # 创建进度跟踪
                progress = BackupProgress(file_count, total_size)
                self.current_backups[backup_id] = progress
                
                logger.info(f"开始创建备份: {backup_id} ({source_path})")
                
                # 更新状态为运行中
                backup_info.status = BackupStatus.RUNNING
                self._save_backup_infos()
                
                # 执行备份
                result = self.compressor.create_archive(
                    source_path, str(backup_path), self.file_filter, progress
                )
                
                # 计算校验和
                checksum = ""
                if self.config.enable_verification:
                    checksum = self._calculate_checksum(str(backup_path))
                
                # 更新备份信息
                backup_info.completed_time = time.time()
                backup_info.file_count = result['file_count']
                backup_info.total_size = result['total_size']
                backup_info.compressed_size = result['compressed_size']
                backup_info.compression_ratio = result['compression_ratio']
                backup_info.checksum = checksum
                backup_info.status = BackupStatus.COMPLETED
                
                # 保存备份信息
                self._save_backup_infos()
                
                # 清理进度跟踪
                self.current_backups.pop(backup_id, None)
                
                # 清理旧备份
                self._cleanup_old_backups()
                
                duration = backup_info.completed_time - backup_info.created_time
                logger.info(f"备份创建完成: {backup_id} (耗时: {duration:.2f}s)")
                
                return backup_id
                
        except Exception as e:
            # 更新备份状态为失败
            if backup_id in self.backup_infos:
                self.backup_infos[backup_id].status = BackupStatus.FAILED
                self.backup_infos[backup_id].error_message = str(e)
                self._save_backup_infos()
            
            # 清理进度跟踪
            self.current_backups.pop(backup_id, None)
            
            logger.error(f"创建备份失败: {e}")
            raise BackupError(f"创建备份失败: {e}")
    
    def restore_backup(self, backup_id: str, target_path: str,
                      metadata: Optional[Dict[str, Any]] = None) -> str:
        """恢复备份"""
        restore_id = self._generate_restore_id()
        
        try:
            with self._lock:
                # 检查备份是否存在
                if backup_id not in self.backup_infos:
                    raise BackupError(f"备份不存在: {backup_id}")
                
                backup_info = self.backup_infos[backup_id]
                
                # 检查备份状态
                if backup_info.status != BackupStatus.COMPLETED:
                    raise BackupError(f"备份状态不正确: {backup_info.status}")
                
                # 检查备份文件是否存在
                backup_path = Path(backup_info.backup_path)
                if not backup_path.exists():
                    raise BackupError(f"备份文件不存在: {backup_path}")
                
                # 验证校验和
                if self.config.enable_verification and backup_info.checksum:
                    current_checksum = self._calculate_checksum(str(backup_path))
                    if current_checksum != backup_info.checksum:
                        raise BackupError(f"备份文件校验和不匹配: {backup_id}")
                
                # 创建目标目录
                os.makedirs(target_path, exist_ok=True)
                
                # 创建恢复信息
                restore_info = RestoreInfo(
                    restore_id=restore_id,
                    backup_id=backup_id,
                    target_path=target_path,
                    created_time=time.time(),
                    completed_time=None,
                    file_count=0,
                    total_size=0,
                    status=RestoreStatus.PENDING,
                    error_message=None,
                    metadata=metadata or {}
                )
                
                # 保存恢复信息
                self.restore_infos[restore_id] = restore_info
                self._save_restore_infos()
                
                # 创建进度跟踪
                progress = BackupProgress(backup_info.file_count, backup_info.total_size)
                self.current_restores[restore_id] = progress
                
                logger.info(f"开始恢复备份: {restore_id} ({backup_id} -> {target_path})")
                
                # 更新状态为运行中
                restore_info.status = RestoreStatus.RUNNING
                self._save_restore_infos()
                
                # 执行恢复
                result = self.compressor.extract_archive(
                    str(backup_path), target_path, progress
                )
                
                # 更新恢复信息
                restore_info.completed_time = time.time()
                restore_info.file_count = result['file_count']
                restore_info.total_size = result['total_size']
                restore_info.status = RestoreStatus.COMPLETED
                
                # 保存恢复信息
                self._save_restore_infos()
                
                # 清理进度跟踪
                self.current_restores.pop(restore_id, None)
                
                duration = restore_info.completed_time - restore_info.created_time
                logger.info(f"备份恢复完成: {restore_id} (耗时: {duration:.2f}s)")
                
                return restore_id
                
        except Exception as e:
            # 更新恢复状态为失败
            if restore_id in self.restore_infos:
                self.restore_infos[restore_id].status = RestoreStatus.FAILED
                self.restore_infos[restore_id].error_message = str(e)
                self._save_restore_infos()
            
            # 清理进度跟踪
            self.current_restores.pop(restore_id, None)
            
            logger.error(f"恢复备份失败: {e}")
            raise BackupError(f"恢复备份失败: {e}")
    
    def delete_backup(self, backup_id: str) -> bool:
        """删除备份"""
        try:
            with self._lock:
                if backup_id not in self.backup_infos:
                    logger.warning(f"要删除的备份不存在: {backup_id}")
                    return False
                
                backup_info = self.backup_infos[backup_id]
                backup_path = Path(backup_info.backup_path)
                
                # 删除备份文件
                if backup_path.exists():
                    if backup_path.is_file():
                        backup_path.unlink()
                    else:
                        shutil.rmtree(backup_path)
                
                # 删除备份信息
                del self.backup_infos[backup_id]
                self._save_backup_infos()
                
                logger.info(f"备份删除成功: {backup_id}")
                return True
                
        except Exception as e:
            logger.error(f"删除备份失败: {e}")
            return False
    
    def list_backups(self, backup_type: Optional[BackupType] = None,
                    status: Optional[BackupStatus] = None) -> List[BackupInfo]:
        """列出备份"""
        try:
            backups = list(self.backup_infos.values())
            
            # 应用过滤器
            if backup_type:
                backups = [b for b in backups if b.backup_type == backup_type]
            
            if status:
                backups = [b for b in backups if b.status == status]
            
            # 按创建时间排序
            backups.sort(key=lambda x: x.created_time, reverse=True)
            
            return backups
            
        except Exception as e:
            logger.error(f"列出备份失败: {e}")
            return []
    
    def get_backup_info(self, backup_id: str) -> Optional[BackupInfo]:
        """获取备份信息"""
        return self.backup_infos.get(backup_id)
    
    def get_restore_info(self, restore_id: str) -> Optional[RestoreInfo]:
        """获取恢复信息"""
        return self.restore_infos.get(restore_id)
    
    def get_backup_progress(self, backup_id: str) -> Optional[Dict[str, Any]]:
        """获取备份进度"""
        progress = self.current_backups.get(backup_id)
        return progress.get_progress() if progress else None
    
    def get_restore_progress(self, restore_id: str) -> Optional[Dict[str, Any]]:
        """获取恢复进度"""
        progress = self.current_restores.get(restore_id)
        return progress.get_progress() if progress else None
    
    def _cleanup_old_backups(self):
        """清理旧备份"""
        try:
            # 按数量限制清理
            if len(self.backup_infos) > self.config.max_backups:
                # 获取已完成的备份，按时间排序
                completed_backups = [
                    (backup_id, info) for backup_id, info in self.backup_infos.items()
                    if info.status == BackupStatus.COMPLETED
                ]
                completed_backups.sort(key=lambda x: x[1].created_time)
                
                # 删除最旧的备份
                excess_count = len(completed_backups) - self.config.max_backups + 1
                for i in range(excess_count):
                    backup_id, _ = completed_backups[i]
                    self.delete_backup(backup_id)
                    logger.info(f"清理旧备份: {backup_id}")
            
            # 按时间限制清理
            if self.config.retention_days > 0:
                cutoff_time = time.time() - (self.config.retention_days * 24 * 3600)
                
                expired_backups = [
                    backup_id for backup_id, info in self.backup_infos.items()
                    if info.created_time < cutoff_time and info.status == BackupStatus.COMPLETED
                ]
                
                for backup_id in expired_backups:
                    self.delete_backup(backup_id)
                    logger.info(f"清理过期备份: {backup_id}")
                    
        except Exception as e:
            logger.error(f"清理旧备份失败: {e}")
    
    def get_storage_stats(self) -> Dict[str, Any]:
        """获取存储统计信息"""
        try:
            total_backups = len(self.backup_infos)
            completed_backups = sum(1 for info in self.backup_infos.values() 
                                  if info.status == BackupStatus.COMPLETED)
            failed_backups = sum(1 for info in self.backup_infos.values() 
                               if info.status == BackupStatus.FAILED)
            
            total_size = sum(info.compressed_size for info in self.backup_infos.values() 
                           if info.status == BackupStatus.COMPLETED)
            
            # 计算平均压缩率
            compression_ratios = [info.compression_ratio for info in self.backup_infos.values() 
                                if info.status == BackupStatus.COMPLETED and info.compression_ratio > 0]
            avg_compression_ratio = sum(compression_ratios) / len(compression_ratios) if compression_ratios else 0
            
            # 按类型统计
            backup_count_by_type = {}
            for info in self.backup_infos.values():
                backup_type = info.backup_type.value
                backup_count_by_type[backup_type] = backup_count_by_type.get(backup_type, 0) + 1
            
            return {
                'total_backups': total_backups,
                'completed_backups': completed_backups,
                'failed_backups': failed_backups,
                'success_rate': completed_backups / max(total_backups, 1),
                'total_size': total_size,
                'average_compression_ratio': avg_compression_ratio,
                'backup_count_by_type': backup_count_by_type,
                'storage_usage': total_size / max(self.config.max_backup_size, 1),
                'retention_days': self.config.retention_days,
                'max_backups': self.config.max_backups
            }
            
        except Exception as e:
            logger.error(f"获取存储统计失败: {e}")
            return {}
    
    def verify_backup(self, backup_id: str) -> Dict[str, Any]:
        """验证备份完整性"""
        try:
            if backup_id not in self.backup_infos:
                return {'valid': False, 'error': '备份不存在'}
            
            backup_info = self.backup_infos[backup_id]
            backup_path = Path(backup_info.backup_path)
            
            # 检查文件是否存在
            if not backup_path.exists():
                return {'valid': False, 'error': '备份文件不存在'}
            
            # 检查文件大小
            actual_size = backup_path.stat().st_size
            if actual_size != backup_info.compressed_size:
                return {
                    'valid': False, 
                    'error': f'文件大小不匹配: 期望 {backup_info.compressed_size}, 实际 {actual_size}'
                }
            
            # 验证校验和
            if backup_info.checksum:
                current_checksum = self._calculate_checksum(str(backup_path))
                if current_checksum != backup_info.checksum:
                    return {
                        'valid': False,
                        'error': f'校验和不匹配: 期望 {backup_info.checksum}, 实际 {current_checksum}'
                    }
            
            return {
                'valid': True,
                'backup_id': backup_id,
                'file_size': actual_size,
                'checksum_verified': bool(backup_info.checksum),
                'verification_time': time.time()
            }
            
        except Exception as e:
            return {'valid': False, 'error': f'验证失败: {e}'}
    
    def close(self):
        """关闭备份管理器"""
        try:
            # 保存所有信息
            self._save_backup_infos()
            self._save_restore_infos()
            
            logger.info("备份管理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭备份管理器失败: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()