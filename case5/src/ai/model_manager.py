#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模型管理器
负责AI模型的生命周期管理、版本控制和性能优化
"""

import os
import json
import hashlib
import asyncio
import time
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
from loguru import logger


class ModelStatus(Enum):
    """模型状态"""
    UNKNOWN = "unknown"
    AVAILABLE = "available"
    LOADING = "loading"
    LOADED = "loaded"
    ERROR = "error"
    DEPRECATED = "deprecated"


class ModelType(Enum):
    """模型类型"""
    CLASSIFICATION = "classification"
    REGRESSION = "regression"
    DETECTION = "detection"
    SEGMENTATION = "segmentation"
    ANOMALY_DETECTION = "anomaly_detection"
    TIME_SERIES = "time_series"
    CUSTOM = "custom"


@dataclass
class ModelMetadata:
    """模型元数据"""
    name: str
    version: str
    model_type: ModelType
    description: str
    author: str
    created_at: float
    updated_at: float
    file_path: str
    file_size: int
    file_hash: str
    format: str
    input_shape: List[int]
    output_shape: List[int]
    accuracy: Optional[float] = None
    performance_metrics: Optional[Dict[str, float]] = None
    dependencies: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    status: ModelStatus = ModelStatus.AVAILABLE


class ModelManager:
    """
    模型管理器
    负责AI模型的生命周期管理、版本控制和性能优化
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化模型管理器
        
        Args:
            config: 模型管理器配置
        """
        self.config = config
        self.models_dir = Path(config.get("models_dir", "./models"))
        self.metadata_file = self.models_dir / "models_metadata.json"
        self.models_registry: Dict[str, ModelMetadata] = {}
        
        # 配置参数
        self.auto_cleanup = config.get("auto_cleanup", True)
        self.max_models = config.get("max_models", 10)
        self.max_versions_per_model = config.get("max_versions_per_model", 3)
        self.enable_model_validation = config.get("enable_model_validation", True)
        self.enable_performance_tracking = config.get("enable_performance_tracking", True)
        
        # 性能统计
        self.performance_stats = {
            "total_models": 0,
            "loaded_models": 0,
            "total_load_time": 0.0,
            "average_load_time": 0.0,
            "total_inference_time": 0.0,
            "total_inferences": 0,
            "average_inference_time": 0.0
        }
        
        # 确保目录存在
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"模型管理器初始化完成，模型目录: {self.models_dir}")
    
    async def initialize(self) -> bool:
        """
        初始化模型管理器
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            # 加载模型元数据
            await self._load_metadata()
            
            # 扫描模型目录
            await self._scan_models_directory()
            
            # 验证模型
            if self.enable_model_validation:
                await self._validate_models()
            
            # 清理过期模型
            if self.auto_cleanup:
                await self._cleanup_models()
            
            logger.info(f"模型管理器初始化成功，共发现 {len(self.models_registry)} 个模型")
            return True
            
        except Exception as e:
            logger.error(f"模型管理器初始化失败: {e}")
            return False
    
    async def _load_metadata(self):
        """
        加载模型元数据
        """
        try:
            if self.metadata_file.exists():
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    metadata_dict = json.load(f)
                
                for model_id, metadata in metadata_dict.items():
                    # 转换为ModelMetadata对象
                    metadata['model_type'] = ModelType(metadata['model_type'])
                    metadata['status'] = ModelStatus(metadata['status'])
                    self.models_registry[model_id] = ModelMetadata(**metadata)
                
                logger.info(f"加载了 {len(self.models_registry)} 个模型的元数据")
            else:
                logger.info("元数据文件不存在，将创建新的元数据")
                
        except Exception as e:
            logger.error(f"加载模型元数据失败: {e}")
            self.models_registry = {}
    
    async def _save_metadata(self):
        """
        保存模型元数据
        """
        try:
            metadata_dict = {}
            for model_id, metadata in self.models_registry.items():
                metadata_dict[model_id] = asdict(metadata)
                # 转换枚举为字符串
                metadata_dict[model_id]['model_type'] = metadata.model_type.value
                metadata_dict[model_id]['status'] = metadata.status.value
            
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(metadata_dict, f, indent=2, ensure_ascii=False)
            
            logger.debug("模型元数据已保存")
            
        except Exception as e:
            logger.error(f"保存模型元数据失败: {e}")
    
    async def _scan_models_directory(self):
        """
        扫描模型目录
        """
        try:
            model_extensions = ['.onnx', '.om', '.pth', '.pt', '.pb', '.h5']
            
            for model_file in self.models_dir.rglob('*'):
                if model_file.is_file() and model_file.suffix.lower() in model_extensions:
                    model_id = self._generate_model_id(model_file.name, "1.0.0")
                    
                    # 如果模型不在注册表中，添加它
                    if model_id not in self.models_registry:
                        metadata = await self._create_model_metadata(model_file)
                        self.models_registry[model_id] = metadata
                        logger.info(f"发现新模型: {model_file.name}")
            
            # 保存更新的元数据
            await self._save_metadata()
            
        except Exception as e:
            logger.error(f"扫描模型目录失败: {e}")
    
    async def _create_model_metadata(self, model_file: Path) -> ModelMetadata:
        """
        创建模型元数据
        
        Args:
            model_file: 模型文件路径
            
        Returns:
            ModelMetadata: 模型元数据
        """
        try:
            # 计算文件哈希
            file_hash = await self._calculate_file_hash(model_file)
            
            # 获取文件信息
            stat = model_file.stat()
            
            # 推断模型类型
            model_type = self._infer_model_type(model_file.name)
            
            # 推断输入输出形状（默认值）
            input_shape, output_shape = self._infer_model_shapes(model_file)
            
            metadata = ModelMetadata(
                name=model_file.stem,
                version="1.0.0",
                model_type=model_type,
                description=f"自动发现的模型: {model_file.name}",
                author="system",
                created_at=stat.st_ctime,
                updated_at=stat.st_mtime,
                file_path=str(model_file),
                file_size=stat.st_size,
                file_hash=file_hash,
                format=model_file.suffix.lower()[1:],  # 去掉点号
                input_shape=input_shape,
                output_shape=output_shape,
                tags=["auto-discovered"]
            )
            
            return metadata
            
        except Exception as e:
            logger.error(f"创建模型元数据失败 {model_file}: {e}")
            raise
    
    async def _calculate_file_hash(self, file_path: Path) -> str:
        """
        计算文件哈希
        
        Args:
            file_path: 文件路径
            
        Returns:
            str: 文件哈希值
        """
        try:
            hash_md5 = hashlib.md5()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
            
        except Exception as e:
            logger.error(f"计算文件哈希失败 {file_path}: {e}")
            return ""
    
    def _infer_model_type(self, filename: str) -> ModelType:
        """
        推断模型类型
        
        Args:
            filename: 文件名
            
        Returns:
            ModelType: 模型类型
        """
        filename_lower = filename.lower()
        
        if any(keyword in filename_lower for keyword in ['classify', 'classification', 'cls']):
            return ModelType.CLASSIFICATION
        elif any(keyword in filename_lower for keyword in ['detect', 'detection', 'yolo', 'rcnn']):
            return ModelType.DETECTION
        elif any(keyword in filename_lower for keyword in ['segment', 'segmentation', 'unet']):
            return ModelType.SEGMENTATION
        elif any(keyword in filename_lower for keyword in ['anomaly', 'outlier', 'abnormal']):
            return ModelType.ANOMALY_DETECTION
        elif any(keyword in filename_lower for keyword in ['time_series', 'timeseries', 'lstm', 'rnn']):
            return ModelType.TIME_SERIES
        elif any(keyword in filename_lower for keyword in ['regress', 'regression']):
            return ModelType.REGRESSION
        else:
            return ModelType.CUSTOM
    
    def _infer_model_shapes(self, model_file: Path) -> Tuple[List[int], List[int]]:
        """
        推断模型输入输出形状
        
        Args:
            model_file: 模型文件
            
        Returns:
            Tuple[List[int], List[int]]: 输入形状和输出形状
        """
        # 默认形状，实际应该通过解析模型文件获得
        default_input_shape = [1, 3, 224, 224]  # 常见的图像输入
        default_output_shape = [1, 1000]  # 常见的分类输出
        
        try:
            # 这里可以添加实际的模型解析逻辑
            # 根据模型格式解析输入输出形状
            if model_file.suffix.lower() == '.onnx':
                # 解析ONNX模型
                pass
            elif model_file.suffix.lower() == '.om':
                # 解析OM模型
                pass
            
            return default_input_shape, default_output_shape
            
        except Exception as e:
            logger.warning(f"推断模型形状失败 {model_file}: {e}")
            return default_input_shape, default_output_shape
    
    async def _validate_models(self):
        """
        验证模型
        """
        try:
            invalid_models = []
            
            for model_id, metadata in self.models_registry.items():
                # 检查文件是否存在
                if not Path(metadata.file_path).exists():
                    logger.warning(f"模型文件不存在: {metadata.file_path}")
                    metadata.status = ModelStatus.ERROR
                    invalid_models.append(model_id)
                    continue
                
                # 验证文件哈希
                current_hash = await self._calculate_file_hash(Path(metadata.file_path))
                if current_hash != metadata.file_hash:
                    logger.warning(f"模型文件哈希不匹配: {metadata.name}")
                    metadata.status = ModelStatus.ERROR
                    invalid_models.append(model_id)
                    continue
                
                # 模型有效
                metadata.status = ModelStatus.AVAILABLE
            
            # 移除无效模型
            for model_id in invalid_models:
                if self.auto_cleanup:
                    del self.models_registry[model_id]
                    logger.info(f"移除无效模型: {model_id}")
            
            if invalid_models:
                await self._save_metadata()
            
            logger.info(f"模型验证完成，移除了 {len(invalid_models)} 个无效模型")
            
        except Exception as e:
            logger.error(f"模型验证失败: {e}")
    
    async def _cleanup_models(self):
        """
        清理过期模型
        """
        try:
            # 按模型名称分组
            models_by_name = {}
            for model_id, metadata in self.models_registry.items():
                if metadata.name not in models_by_name:
                    models_by_name[metadata.name] = []
                models_by_name[metadata.name].append((model_id, metadata))
            
            removed_count = 0
            
            # 清理每个模型的旧版本
            for model_name, model_versions in models_by_name.items():
                if len(model_versions) > self.max_versions_per_model:
                    # 按创建时间排序，保留最新的版本
                    model_versions.sort(key=lambda x: x[1].created_at, reverse=True)
                    
                    # 移除旧版本
                    for model_id, metadata in model_versions[self.max_versions_per_model:]:
                        try:
                            # 删除文件
                            Path(metadata.file_path).unlink(missing_ok=True)
                            # 从注册表移除
                            del self.models_registry[model_id]
                            removed_count += 1
                            logger.info(f"清理旧版本模型: {model_name} v{metadata.version}")
                        except Exception as e:
                            logger.error(f"清理模型失败 {model_id}: {e}")
            
            # 检查总模型数量限制
            if len(self.models_registry) > self.max_models:
                # 按最后使用时间排序，移除最少使用的模型
                sorted_models = sorted(
                    self.models_registry.items(),
                    key=lambda x: x[1].updated_at
                )
                
                models_to_remove = len(self.models_registry) - self.max_models
                for i in range(models_to_remove):
                    model_id, metadata = sorted_models[i]
                    try:
                        Path(metadata.file_path).unlink(missing_ok=True)
                        del self.models_registry[model_id]
                        removed_count += 1
                        logger.info(f"清理最少使用模型: {metadata.name}")
                    except Exception as e:
                        logger.error(f"清理模型失败 {model_id}: {e}")
            
            if removed_count > 0:
                await self._save_metadata()
                logger.info(f"模型清理完成，移除了 {removed_count} 个模型")
            
        except Exception as e:
            logger.error(f"模型清理失败: {e}")
    
    def _generate_model_id(self, name: str, version: str) -> str:
        """
        生成模型ID
        
        Args:
            name: 模型名称
            version: 模型版本
            
        Returns:
            str: 模型ID
        """
        return f"{name}_{version}"
    
    async def register_model(self, model_path: str, metadata: Dict[str, Any]) -> str:
        """
        注册模型
        
        Args:
            model_path: 模型文件路径
            metadata: 模型元数据
            
        Returns:
            str: 模型ID
        """
        try:
            model_file = Path(model_path)
            if not model_file.exists():
                raise FileNotFoundError(f"模型文件不存在: {model_path}")
            
            # 生成模型ID
            model_id = self._generate_model_id(
                metadata.get("name", model_file.stem),
                metadata.get("version", "1.0.0")
            )
            
            # 如果模型已存在，更新版本号
            if model_id in self.models_registry:
                base_name = metadata.get("name", model_file.stem)
                version_num = 1
                while model_id in self.models_registry:
                    version_num += 1
                    model_id = self._generate_model_id(base_name, f"1.{version_num}.0")
            
            # 创建模型元数据
            file_hash = await self._calculate_file_hash(model_file)
            stat = model_file.stat()
            
            model_metadata = ModelMetadata(
                name=metadata.get("name", model_file.stem),
                version=metadata.get("version", "1.0.0"),
                model_type=ModelType(metadata.get("model_type", "custom")),
                description=metadata.get("description", ""),
                author=metadata.get("author", "unknown"),
                created_at=time.time(),
                updated_at=stat.st_mtime,
                file_path=str(model_file.absolute()),
                file_size=stat.st_size,
                file_hash=file_hash,
                format=model_file.suffix.lower()[1:],
                input_shape=metadata.get("input_shape", [1, 3, 224, 224]),
                output_shape=metadata.get("output_shape", [1, 1000]),
                accuracy=metadata.get("accuracy"),
                performance_metrics=metadata.get("performance_metrics"),
                dependencies=metadata.get("dependencies"),
                tags=metadata.get("tags", [])
            )
            
            # 注册模型
            self.models_registry[model_id] = model_metadata
            
            # 保存元数据
            await self._save_metadata()
            
            logger.info(f"模型注册成功: {model_id}")
            return model_id
            
        except Exception as e:
            logger.error(f"注册模型失败 {model_path}: {e}")
            raise
    
    async def unregister_model(self, model_id: str, delete_file: bool = False) -> bool:
        """
        注销模型
        
        Args:
            model_id: 模型ID
            delete_file: 是否删除模型文件
            
        Returns:
            bool: 注销是否成功
        """
        try:
            if model_id not in self.models_registry:
                logger.warning(f"模型不存在: {model_id}")
                return False
            
            metadata = self.models_registry[model_id]
            
            # 删除文件
            if delete_file:
                try:
                    Path(metadata.file_path).unlink(missing_ok=True)
                    logger.info(f"删除模型文件: {metadata.file_path}")
                except Exception as e:
                    logger.error(f"删除模型文件失败: {e}")
            
            # 从注册表移除
            del self.models_registry[model_id]
            
            # 保存元数据
            await self._save_metadata()
            
            logger.info(f"模型注销成功: {model_id}")
            return True
            
        except Exception as e:
            logger.error(f"注销模型失败 {model_id}: {e}")
            return False
    
    def get_model_metadata(self, model_id: str) -> Optional[ModelMetadata]:
        """
        获取模型元数据
        
        Args:
            model_id: 模型ID
            
        Returns:
            Optional[ModelMetadata]: 模型元数据
        """
        return self.models_registry.get(model_id)
    
    def list_models(self, model_type: Optional[ModelType] = None, 
                   status: Optional[ModelStatus] = None) -> List[ModelMetadata]:
        """
        列出模型
        
        Args:
            model_type: 模型类型过滤
            status: 状态过滤
            
        Returns:
            List[ModelMetadata]: 模型列表
        """
        models = list(self.models_registry.values())
        
        if model_type:
            models = [m for m in models if m.model_type == model_type]
        
        if status:
            models = [m for m in models if m.status == status]
        
        return models
    
    def search_models(self, query: str) -> List[ModelMetadata]:
        """
        搜索模型
        
        Args:
            query: 搜索查询
            
        Returns:
            List[ModelMetadata]: 匹配的模型列表
        """
        query_lower = query.lower()
        results = []
        
        for metadata in self.models_registry.values():
            # 搜索名称、描述、标签
            if (query_lower in metadata.name.lower() or
                query_lower in metadata.description.lower() or
                (metadata.tags and any(query_lower in tag.lower() for tag in metadata.tags))):
                results.append(metadata)
        
        return results
    
    async def update_model_performance(self, model_id: str, 
                                     inference_time: float, accuracy: Optional[float] = None):
        """
        更新模型性能指标
        
        Args:
            model_id: 模型ID
            inference_time: 推理时间
            accuracy: 准确率
        """
        try:
            if model_id not in self.models_registry:
                return
            
            metadata = self.models_registry[model_id]
            
            # 更新性能指标
            if not metadata.performance_metrics:
                metadata.performance_metrics = {}
            
            # 更新推理时间统计
            if "inference_times" not in metadata.performance_metrics:
                metadata.performance_metrics["inference_times"] = []
            
            metadata.performance_metrics["inference_times"].append(inference_time)
            
            # 保持最近100次记录
            if len(metadata.performance_metrics["inference_times"]) > 100:
                metadata.performance_metrics["inference_times"] = \
                    metadata.performance_metrics["inference_times"][-100:]
            
            # 计算平均推理时间
            metadata.performance_metrics["avg_inference_time"] = \
                sum(metadata.performance_metrics["inference_times"]) / \
                len(metadata.performance_metrics["inference_times"])
            
            # 更新准确率
            if accuracy is not None:
                metadata.accuracy = accuracy
                metadata.performance_metrics["accuracy"] = accuracy
            
            # 更新时间戳
            metadata.updated_at = time.time()
            
            # 更新全局统计
            self.performance_stats["total_inference_time"] += inference_time
            self.performance_stats["total_inferences"] += 1
            self.performance_stats["average_inference_time"] = (
                self.performance_stats["total_inference_time"] / 
                self.performance_stats["total_inferences"]
            )
            
        except Exception as e:
            logger.error(f"更新模型性能失败 {model_id}: {e}")
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """
        获取性能统计
        
        Returns:
            Dict[str, Any]: 性能统计
        """
        return {
            **self.performance_stats,
            "total_models": len(self.models_registry),
            "models_by_type": {
                model_type.value: len([m for m in self.models_registry.values() 
                                     if m.model_type == model_type])
                for model_type in ModelType
            },
            "models_by_status": {
                status.value: len([m for m in self.models_registry.values() 
                                 if m.status == status])
                for status in ModelStatus
            }
        }
    
    def get_model_recommendations(self, task_type: ModelType, 
                                 performance_priority: str = "accuracy") -> List[str]:
        """
        获取模型推荐
        
        Args:
            task_type: 任务类型
            performance_priority: 性能优先级 (accuracy, speed)
            
        Returns:
            List[str]: 推荐的模型ID列表
        """
        # 筛选相同类型的可用模型
        candidates = [
            (model_id, metadata) for model_id, metadata in self.models_registry.items()
            if metadata.model_type == task_type and metadata.status == ModelStatus.AVAILABLE
        ]
        
        if not candidates:
            return []
        
        # 根据优先级排序
        if performance_priority == "accuracy":
            # 按准确率排序
            candidates.sort(key=lambda x: x[1].accuracy or 0, reverse=True)
        elif performance_priority == "speed":
            # 按推理速度排序
            candidates.sort(key=lambda x: (
                x[1].performance_metrics.get("avg_inference_time", float('inf'))
                if x[1].performance_metrics else float('inf')
            ))
        
        return [model_id for model_id, _ in candidates[:5]]  # 返回前5个推荐
    
    async def export_model_info(self, output_path: str):
        """
        导出模型信息
        
        Args:
            output_path: 输出文件路径
        """
        try:
            export_data = {
                "export_time": time.time(),
                "total_models": len(self.models_registry),
                "performance_stats": self.get_performance_stats(),
                "models": {
                    model_id: asdict(metadata)
                    for model_id, metadata in self.models_registry.items()
                }
            }
            
            # 转换枚举为字符串
            for model_id, model_data in export_data["models"].items():
                model_data["model_type"] = model_data["model_type"].value
                model_data["status"] = model_data["status"].value
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"模型信息已导出到: {output_path}")
            
        except Exception as e:
            logger.error(f"导出模型信息失败: {e}")
            raise
    
    async def shutdown(self):
        """
        关闭模型管理器
        """
        try:
            logger.info("正在关闭模型管理器...")
            
            # 保存最终的元数据
            await self._save_metadata()
            
            logger.info("模型管理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭模型管理器失败: {e}")