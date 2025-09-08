#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据处理器
负责协调各个数据处理组件，实现实时数据处理流水线
"""

import asyncio
import time
import numpy as np
from typing import Dict, Any, List, Optional, Callable, Union
from dataclasses import dataclass, asdict
from enum import Enum
from loguru import logger
from concurrent.futures import ThreadPoolExecutor

from ..ai.data_preprocessor import DataPreprocessor, PreprocessingConfig
from ..core.event_manager import EventManager


class ProcessingMode(Enum):
    """处理模式"""
    REAL_TIME = "real_time"
    BATCH = "batch"
    STREAMING = "streaming"
    HYBRID = "hybrid"


class ProcessingStatus(Enum):
    """处理状态"""
    IDLE = "idle"
    PROCESSING = "processing"
    PAUSED = "paused"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class ProcessingConfig:
    """数据处理配置"""
    mode: ProcessingMode = ProcessingMode.REAL_TIME
    batch_size: int = 100
    buffer_size: int = 1000
    processing_interval: float = 1.0
    max_workers: int = 4
    enable_quality_control: bool = True
    enable_feature_extraction: bool = True
    enable_aggregation: bool = True
    output_format: str = "numpy"  # numpy, pandas, json
    save_raw_data: bool = False
    save_processed_data: bool = True


@dataclass
class ProcessingResult:
    """处理结果"""
    sensor_type: str
    timestamp: float
    raw_data: Optional[np.ndarray]
    processed_data: np.ndarray
    features: Optional[np.ndarray]
    feature_names: Optional[List[str]]
    quality_score: float
    processing_time: float
    metadata: Dict[str, Any]


class DataProcessor:
    """
    数据处理器
    负责协调各个数据处理组件，实现实时数据处理流水线
    """
    
    def __init__(self, config: ProcessingConfig, event_manager: Optional[EventManager] = None):
        """
        初始化数据处理器
        
        Args:
            config: 处理配置
            event_manager: 事件管理器
        """
        self.config = config
        self.event_manager = event_manager
        self.status = ProcessingStatus.IDLE
        
        # 处理组件
        self.preprocessors: Dict[str, DataPreprocessor] = {}
        self.data_buffers: Dict[str, List] = {}
        self.processing_queues: Dict[str, asyncio.Queue] = {}
        
        # 线程池
        self.executor = ThreadPoolExecutor(max_workers=config.max_workers)
        
        # 回调函数
        self.data_callbacks: List[Callable] = []
        self.error_callbacks: List[Callable] = []
        
        # 统计信息
        self.statistics = {
            "total_processed": 0,
            "successful_processed": 0,
            "failed_processed": 0,
            "total_processing_time": 0.0,
            "average_processing_time": 0.0,
            "throughput": 0.0,
            "last_processing_time": 0.0,
            "sensor_statistics": {}
        }
        
        # 处理任务
        self.processing_tasks: Dict[str, asyncio.Task] = {}
        self.is_running = False
        
        logger.info(f"数据处理器初始化完成，模式: {config.mode.value}")
    
    async def initialize(self) -> bool:
        """
        初始化数据处理器
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            logger.info("正在初始化数据处理器...")
            
            # 初始化预处理器（将在注册传感器时创建）
            
            # 发送初始化事件
            if self.event_manager:
                await self.event_manager.publish("data_processor_initialized", {
                    "processor_id": id(self),
                    "config": asdict(self.config)
                })
            
            logger.info("数据处理器初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"数据处理器初始化失败: {e}")
            return False
    
    async def register_sensor(self, sensor_type: str, preprocessing_config: Optional[PreprocessingConfig] = None):
        """
        注册传感器
        
        Args:
            sensor_type: 传感器类型
            preprocessing_config: 预处理配置
        """
        try:
            if sensor_type in self.preprocessors:
                logger.warning(f"传感器类型已注册: {sensor_type}")
                return
            
            # 创建预处理器
            if preprocessing_config is None:
                preprocessing_config = PreprocessingConfig(
                    methods=[],
                    feature_types=[],
                    window_size=100,
                    sampling_rate=1.0
                )
            
            self.preprocessors[sensor_type] = DataPreprocessor(preprocessing_config)
            
            # 创建数据缓冲区
            self.data_buffers[sensor_type] = []
            
            # 创建处理队列
            self.processing_queues[sensor_type] = asyncio.Queue(maxsize=self.config.buffer_size)
            
            # 初始化传感器统计
            self.statistics["sensor_statistics"][sensor_type] = {
                "total_samples": 0,
                "processed_samples": 0,
                "failed_samples": 0,
                "average_quality": 0.0,
                "last_update": 0.0
            }
            
            logger.info(f"传感器已注册: {sensor_type}")
            
            # 发送注册事件
            if self.event_manager:
                await self.event_manager.publish("sensor_registered", {
                    "sensor_type": sensor_type,
                    "processor_id": id(self)
                })
                
        except Exception as e:
            logger.error(f"注册传感器失败 {sensor_type}: {e}")
            raise
    
    async def start_processing(self):
        """
        开始数据处理
        """
        try:
            if self.is_running:
                logger.warning("数据处理器已在运行")
                return
            
            self.is_running = True
            self.status = ProcessingStatus.PROCESSING
            
            # 启动各传感器的处理任务
            for sensor_type in self.preprocessors.keys():
                task_name = f"process_{sensor_type}"
                self.processing_tasks[task_name] = asyncio.create_task(
                    self._process_sensor_data(sensor_type)
                )
            
            # 启动统计更新任务
            self.processing_tasks["update_statistics"] = asyncio.create_task(
                self._update_statistics_periodically()
            )
            
            logger.info("数据处理器已启动")
            
            # 发送启动事件
            if self.event_manager:
                await self.event_manager.publish("data_processing_started", {
                    "processor_id": id(self),
                    "sensor_types": list(self.preprocessors.keys())
                })
                
        except Exception as e:
            logger.error(f"启动数据处理失败: {e}")
            self.status = ProcessingStatus.ERROR
            raise
    
    async def stop_processing(self):
        """
        停止数据处理
        """
        try:
            if not self.is_running:
                logger.warning("数据处理器未在运行")
                return
            
            self.is_running = False
            self.status = ProcessingStatus.STOPPED
            
            # 取消所有处理任务
            for task_name, task in self.processing_tasks.items():
                if not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
            
            self.processing_tasks.clear()
            
            logger.info("数据处理器已停止")
            
            # 发送停止事件
            if self.event_manager:
                await self.event_manager.publish("data_processing_stopped", {
                    "processor_id": id(self)
                })
                
        except Exception as e:
            logger.error(f"停止数据处理失败: {e}")
    
    async def pause_processing(self):
        """
        暂停数据处理
        """
        if self.status == ProcessingStatus.PROCESSING:
            self.status = ProcessingStatus.PAUSED
            logger.info("数据处理已暂停")
    
    async def resume_processing(self):
        """
        恢复数据处理
        """
        if self.status == ProcessingStatus.PAUSED:
            self.status = ProcessingStatus.PROCESSING
            logger.info("数据处理已恢复")
    
    async def process_data(self, sensor_type: str, data: Union[np.ndarray, List], 
                          timestamp: Optional[float] = None) -> Optional[ProcessingResult]:
        """
        处理单个数据样本
        
        Args:
            sensor_type: 传感器类型
            data: 数据
            timestamp: 时间戳
            
        Returns:
            Optional[ProcessingResult]: 处理结果
        """
        try:
            if sensor_type not in self.preprocessors:
                logger.error(f"未注册的传感器类型: {sensor_type}")
                return None
            
            if timestamp is None:
                timestamp = time.time()
            
            # 添加到处理队列
            if self.config.mode == ProcessingMode.REAL_TIME:
                # 实时模式：立即处理
                return await self._process_single_sample(sensor_type, data, timestamp)
            else:
                # 批处理模式：添加到队列
                try:
                    await self.processing_queues[sensor_type].put({
                        "data": data,
                        "timestamp": timestamp
                    })
                except asyncio.QueueFull:
                    logger.warning(f"处理队列已满，丢弃数据: {sensor_type}")
                    return None
            
        except Exception as e:
            logger.error(f"处理数据失败 {sensor_type}: {e}")
            return None
    
    async def _process_sensor_data(self, sensor_type: str):
        """
        处理特定传感器的数据
        
        Args:
            sensor_type: 传感器类型
        """
        try:
            while self.is_running:
                if self.status == ProcessingStatus.PAUSED:
                    await asyncio.sleep(0.1)
                    continue
                
                try:
                    # 从队列获取数据
                    data_item = await asyncio.wait_for(
                        self.processing_queues[sensor_type].get(),
                        timeout=self.config.processing_interval
                    )
                    
                    # 处理数据
                    result = await self._process_single_sample(
                        sensor_type, 
                        data_item["data"], 
                        data_item["timestamp"]
                    )
                    
                    if result:
                        # 调用回调函数
                        for callback in self.data_callbacks:
                            try:
                                await callback(result)
                            except Exception as e:
                                logger.error(f"数据回调失败: {e}")
                    
                except asyncio.TimeoutError:
                    # 超时，继续下一轮
                    continue
                except Exception as e:
                    logger.error(f"处理传感器数据失败 {sensor_type}: {e}")
                    
                    # 调用错误回调
                    for callback in self.error_callbacks:
                        try:
                            await callback(sensor_type, e)
                        except Exception as cb_e:
                            logger.error(f"错误回调失败: {cb_e}")
                    
                    await asyncio.sleep(1)  # 错误后等待
                    
        except asyncio.CancelledError:
            logger.info(f"传感器处理任务已取消: {sensor_type}")
        except Exception as e:
            logger.error(f"传感器处理任务异常 {sensor_type}: {e}")
    
    async def _process_single_sample(self, sensor_type: str, data: Union[np.ndarray, List], 
                                   timestamp: float) -> Optional[ProcessingResult]:
        """
        处理单个数据样本
        
        Args:
            sensor_type: 传感器类型
            data: 数据
            timestamp: 时间戳
            
        Returns:
            Optional[ProcessingResult]: 处理结果
        """
        start_time = time.time()
        
        try:
            # 转换数据格式
            if isinstance(data, list):
                data_array = np.array(data)
            else:
                data_array = np.array(data)
            
            # 数据质量检查
            quality_score = await self._calculate_quality_score(data_array)
            
            if self.config.enable_quality_control and quality_score < 0.5:
                logger.warning(f"数据质量过低，跳过处理: {sensor_type}, 质量分数: {quality_score}")
                return None
            
            # 预处理数据
            preprocessor = self.preprocessors[sensor_type]
            processed_data_obj = await preprocessor.preprocess(
                data_array, sensor_type, np.array([timestamp])
            )
            
            # 提取特征
            features = None
            feature_names = None
            if self.config.enable_feature_extraction:
                features = processed_data_obj.features
                feature_names = processed_data_obj.feature_names
            
            processing_time = time.time() - start_time
            
            # 创建处理结果
            result = ProcessingResult(
                sensor_type=sensor_type,
                timestamp=timestamp,
                raw_data=data_array if self.config.save_raw_data else None,
                processed_data=processed_data_obj.features,
                features=features,
                feature_names=feature_names,
                quality_score=quality_score,
                processing_time=processing_time,
                metadata={
                    "original_shape": data_array.shape,
                    "processed_shape": processed_data_obj.features.shape,
                    "preprocessing_methods": processed_data_obj.metadata.get("preprocessing_methods", []),
                    "feature_count": len(feature_names) if feature_names else 0
                }
            )
            
            # 更新统计信息
            await self._update_sensor_statistics(sensor_type, result)
            
            return result
            
        except Exception as e:
            logger.error(f"处理单个样本失败 {sensor_type}: {e}")
            
            # 更新失败统计
            self.statistics["failed_processed"] += 1
            self.statistics["sensor_statistics"][sensor_type]["failed_samples"] += 1
            
            return None
    
    async def _calculate_quality_score(self, data: np.ndarray) -> float:
        """
        计算数据质量分数
        
        Args:
            data: 数据数组
            
        Returns:
            float: 质量分数 (0-1)
        """
        try:
            score = 1.0
            
            # 检查缺失值
            if np.isnan(data).any():
                nan_ratio = np.isnan(data).sum() / data.size
                score *= (1 - nan_ratio)
            
            # 检查无穷值
            if np.isinf(data).any():
                inf_ratio = np.isinf(data).sum() / data.size
                score *= (1 - inf_ratio)
            
            # 检查数据变化
            if data.size > 1:
                variance = np.var(data)
                if variance == 0:
                    score *= 0.5  # 数据无变化，降低质量分数
            
            # 检查异常值
            if data.size > 2:
                z_scores = np.abs((data - np.mean(data)) / (np.std(data) + 1e-8))
                outlier_ratio = (z_scores > 3).sum() / data.size
                score *= (1 - outlier_ratio * 0.5)
            
            return max(0.0, min(1.0, score))
            
        except Exception as e:
            logger.error(f"计算质量分数失败: {e}")
            return 0.5  # 默认中等质量
    
    async def _update_sensor_statistics(self, sensor_type: str, result: ProcessingResult):
        """
        更新传感器统计信息
        
        Args:
            sensor_type: 传感器类型
            result: 处理结果
        """
        try:
            sensor_stats = self.statistics["sensor_statistics"][sensor_type]
            
            # 更新计数
            sensor_stats["total_samples"] += 1
            sensor_stats["processed_samples"] += 1
            
            # 更新质量分数
            total_samples = sensor_stats["processed_samples"]
            current_avg = sensor_stats["average_quality"]
            sensor_stats["average_quality"] = (
                (current_avg * (total_samples - 1) + result.quality_score) / total_samples
            )
            
            # 更新时间戳
            sensor_stats["last_update"] = result.timestamp
            
            # 更新全局统计
            self.statistics["total_processed"] += 1
            self.statistics["successful_processed"] += 1
            self.statistics["total_processing_time"] += result.processing_time
            self.statistics["average_processing_time"] = (
                self.statistics["total_processing_time"] / 
                self.statistics["total_processed"]
            )
            self.statistics["last_processing_time"] = result.timestamp
            
        except Exception as e:
            logger.error(f"更新传感器统计失败 {sensor_type}: {e}")
    
    async def _update_statistics_periodically(self):
        """
        定期更新统计信息
        """
        try:
            last_count = 0
            last_time = time.time()
            
            while self.is_running:
                await asyncio.sleep(10)  # 每10秒更新一次
                
                current_time = time.time()
                current_count = self.statistics["total_processed"]
                
                # 计算吞吐量
                time_diff = current_time - last_time
                count_diff = current_count - last_count
                
                if time_diff > 0:
                    self.statistics["throughput"] = count_diff / time_diff
                
                last_count = current_count
                last_time = current_time
                
        except asyncio.CancelledError:
            logger.info("统计更新任务已取消")
        except Exception as e:
            logger.error(f"更新统计信息失败: {e}")
    
    def add_data_callback(self, callback: Callable):
        """
        添加数据处理回调
        
        Args:
            callback: 回调函数
        """
        self.data_callbacks.append(callback)
        logger.info("数据回调已添加")
    
    def add_error_callback(self, callback: Callable):
        """
        添加错误处理回调
        
        Args:
            callback: 回调函数
        """
        self.error_callbacks.append(callback)
        logger.info("错误回调已添加")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            **self.statistics,
            "status": self.status.value,
            "is_running": self.is_running,
            "registered_sensors": list(self.preprocessors.keys()),
            "queue_sizes": {
                sensor_type: queue.qsize()
                for sensor_type, queue in self.processing_queues.items()
            }
        }
    
    def get_sensor_info(self, sensor_type: str) -> Optional[Dict[str, Any]]:
        """
        获取传感器信息
        
        Args:
            sensor_type: 传感器类型
            
        Returns:
            Optional[Dict[str, Any]]: 传感器信息
        """
        if sensor_type not in self.preprocessors:
            return None
        
        return {
            "sensor_type": sensor_type,
            "statistics": self.statistics["sensor_statistics"][sensor_type],
            "queue_size": self.processing_queues[sensor_type].qsize(),
            "buffer_size": len(self.data_buffers[sensor_type]),
            "preprocessor_stats": self.preprocessors[sensor_type].get_statistics()
        }
    
    async def clear_buffers(self, sensor_type: Optional[str] = None):
        """
        清空缓冲区
        
        Args:
            sensor_type: 传感器类型，None表示清空所有
        """
        try:
            if sensor_type:
                if sensor_type in self.data_buffers:
                    self.data_buffers[sensor_type].clear()
                    # 清空队列
                    while not self.processing_queues[sensor_type].empty():
                        try:
                            self.processing_queues[sensor_type].get_nowait()
                        except asyncio.QueueEmpty:
                            break
                    logger.info(f"已清空传感器缓冲区: {sensor_type}")
            else:
                for sensor_type in self.data_buffers.keys():
                    self.data_buffers[sensor_type].clear()
                    while not self.processing_queues[sensor_type].empty():
                        try:
                            self.processing_queues[sensor_type].get_nowait()
                        except asyncio.QueueEmpty:
                            break
                logger.info("已清空所有传感器缓冲区")
                
        except Exception as e:
            logger.error(f"清空缓冲区失败: {e}")
    
    async def shutdown(self):
        """
        关闭数据处理器
        """
        try:
            logger.info("正在关闭数据处理器...")
            
            # 停止处理
            await self.stop_processing()
            
            # 清空缓冲区
            await self.clear_buffers()
            
            # 关闭线程池
            self.executor.shutdown(wait=True)
            
            # 清理资源
            self.preprocessors.clear()
            self.data_buffers.clear()
            self.processing_queues.clear()
            
            self.status = ProcessingStatus.STOPPED
            
            # 发送关闭事件
            if self.event_manager:
                await self.event_manager.publish("data_processor_shutdown", {
                    "processor_id": id(self)
                })
            
            logger.info("数据处理器已关闭")
            
        except Exception as e:
            logger.error(f"关闭数据处理器失败: {e}")