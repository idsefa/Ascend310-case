#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
流处理器
实现实时数据流处理，支持滑动窗口、流式聚合等功能
"""

import asyncio
import time
import numpy as np
from typing import Dict, Any, List, Optional, Callable, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import deque
from loguru import logger
import threading
from concurrent.futures import ThreadPoolExecutor


class WindowType(Enum):
    """窗口类型"""
    TUMBLING = "tumbling"  # 翻滚窗口
    SLIDING = "sliding"    # 滑动窗口
    SESSION = "session"    # 会话窗口
    COUNT = "count"        # 计数窗口


class AggregationType(Enum):
    """聚合类型"""
    MEAN = "mean"
    SUM = "sum"
    MIN = "min"
    MAX = "max"
    STD = "std"
    VAR = "var"
    MEDIAN = "median"
    COUNT = "count"
    FIRST = "first"
    LAST = "last"
    RANGE = "range"
    PERCENTILE = "percentile"


@dataclass
class WindowConfig:
    """窗口配置"""
    window_type: WindowType = WindowType.SLIDING
    size: Union[int, float] = 100  # 窗口大小（时间窗口为秒，计数窗口为样本数）
    step: Union[int, float] = 10   # 步长
    timeout: float = 30.0          # 会话超时（仅用于会话窗口）
    overlap: float = 0.5           # 重叠比例（0-1）


@dataclass
class AggregationConfig:
    """聚合配置"""
    aggregations: List[AggregationType] = field(default_factory=lambda: [AggregationType.MEAN])
    percentiles: List[float] = field(default_factory=lambda: [0.25, 0.5, 0.75, 0.95])
    custom_functions: Dict[str, Callable] = field(default_factory=dict)


@dataclass
class StreamData:
    """流数据"""
    sensor_type: str
    data: np.ndarray
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WindowResult:
    """窗口结果"""
    sensor_type: str
    window_id: str
    start_time: float
    end_time: float
    data_count: int
    aggregated_data: Dict[str, Any]
    raw_data: Optional[List[StreamData]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class StreamWindow:
    """流窗口"""
    
    def __init__(self, window_id: str, config: WindowConfig, aggregation_config: AggregationConfig):
        self.window_id = window_id
        self.config = config
        self.aggregation_config = aggregation_config
        self.data_buffer: deque = deque()
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.last_update: float = time.time()
        self.is_closed = False
        self._lock = threading.Lock()
    
    def add_data(self, stream_data: StreamData) -> bool:
        """
        添加数据到窗口
        
        Args:
            stream_data: 流数据
            
        Returns:
            bool: 是否成功添加
        """
        with self._lock:
            if self.is_closed:
                return False
            
            # 设置窗口开始时间
            if self.start_time is None:
                self.start_time = stream_data.timestamp
            
            # 检查数据是否在窗口范围内
            if not self._is_data_in_window(stream_data):
                return False
            
            self.data_buffer.append(stream_data)
            self.end_time = stream_data.timestamp
            self.last_update = time.time()
            
            # 检查窗口是否应该关闭
            if self._should_close_window():
                self.is_closed = True
            
            return True
    
    def _is_data_in_window(self, stream_data: StreamData) -> bool:
        """
        检查数据是否在窗口范围内
        
        Args:
            stream_data: 流数据
            
        Returns:
            bool: 是否在窗口范围内
        """
        if self.config.window_type == WindowType.COUNT:
            return len(self.data_buffer) < self.config.size
        
        elif self.config.window_type in [WindowType.TUMBLING, WindowType.SLIDING]:
            if self.start_time is None:
                return True
            return (stream_data.timestamp - self.start_time) <= self.config.size
        
        elif self.config.window_type == WindowType.SESSION:
            if not self.data_buffer:
                return True
            last_data = self.data_buffer[-1]
            return (stream_data.timestamp - last_data.timestamp) <= self.config.timeout
        
        return True
    
    def _should_close_window(self) -> bool:
        """
        检查窗口是否应该关闭
        
        Returns:
            bool: 是否应该关闭
        """
        if self.config.window_type == WindowType.COUNT:
            return len(self.data_buffer) >= self.config.size
        
        elif self.config.window_type == WindowType.TUMBLING:
            if self.start_time is None:
                return False
            return (time.time() - self.start_time) >= self.config.size
        
        elif self.config.window_type == WindowType.SESSION:
            if not self.data_buffer:
                return False
            last_data = self.data_buffer[-1]
            return (time.time() - last_data.timestamp) > self.config.timeout
        
        return False
    
    def get_result(self, include_raw_data: bool = False) -> Optional[WindowResult]:
        """
        获取窗口结果
        
        Args:
            include_raw_data: 是否包含原始数据
            
        Returns:
            Optional[WindowResult]: 窗口结果
        """
        with self._lock:
            if not self.data_buffer:
                return None
            
            # 聚合数据
            aggregated_data = self._aggregate_data()
            
            # 创建结果
            result = WindowResult(
                sensor_type=self.data_buffer[0].sensor_type,
                window_id=self.window_id,
                start_time=self.start_time or 0,
                end_time=self.end_time or time.time(),
                data_count=len(self.data_buffer),
                aggregated_data=aggregated_data,
                raw_data=list(self.data_buffer) if include_raw_data else None,
                metadata={
                    "window_type": self.config.window_type.value,
                    "window_size": self.config.size,
                    "is_closed": self.is_closed
                }
            )
            
            return result
    
    def _aggregate_data(self) -> Dict[str, Any]:
        """
        聚合窗口数据
        
        Returns:
            Dict[str, Any]: 聚合结果
        """
        if not self.data_buffer:
            return {}
        
        # 提取数据数组
        data_arrays = [item.data for item in self.data_buffer]
        
        # 处理不同维度的数据
        try:
            # 尝试堆叠数据
            if all(arr.shape == data_arrays[0].shape for arr in data_arrays):
                stacked_data = np.stack(data_arrays, axis=0)
            else:
                # 如果形状不同，展平后处理
                flattened_data = [arr.flatten() for arr in data_arrays]
                max_len = max(len(arr) for arr in flattened_data)
                padded_data = []
                for arr in flattened_data:
                    if len(arr) < max_len:
                        padded = np.pad(arr, (0, max_len - len(arr)), mode='constant', constant_values=np.nan)
                        padded_data.append(padded)
                    else:
                        padded_data.append(arr)
                stacked_data = np.stack(padded_data, axis=0)
        except Exception as e:
            logger.warning(f"数据堆叠失败，使用展平处理: {e}")
            flattened_data = np.concatenate([arr.flatten() for arr in data_arrays])
            stacked_data = flattened_data.reshape(1, -1)
        
        aggregated = {}
        
        # 执行聚合操作
        for agg_type in self.aggregation_config.aggregations:
            try:
                if agg_type == AggregationType.MEAN:
                    aggregated['mean'] = np.nanmean(stacked_data, axis=0)
                elif agg_type == AggregationType.SUM:
                    aggregated['sum'] = np.nansum(stacked_data, axis=0)
                elif agg_type == AggregationType.MIN:
                    aggregated['min'] = np.nanmin(stacked_data, axis=0)
                elif agg_type == AggregationType.MAX:
                    aggregated['max'] = np.nanmax(stacked_data, axis=0)
                elif agg_type == AggregationType.STD:
                    aggregated['std'] = np.nanstd(stacked_data, axis=0)
                elif agg_type == AggregationType.VAR:
                    aggregated['var'] = np.nanvar(stacked_data, axis=0)
                elif agg_type == AggregationType.MEDIAN:
                    aggregated['median'] = np.nanmedian(stacked_data, axis=0)
                elif agg_type == AggregationType.COUNT:
                    aggregated['count'] = np.sum(~np.isnan(stacked_data), axis=0)
                elif agg_type == AggregationType.FIRST:
                    aggregated['first'] = stacked_data[0]
                elif agg_type == AggregationType.LAST:
                    aggregated['last'] = stacked_data[-1]
                elif agg_type == AggregationType.RANGE:
                    aggregated['range'] = np.nanmax(stacked_data, axis=0) - np.nanmin(stacked_data, axis=0)
                elif agg_type == AggregationType.PERCENTILE:
                    for p in self.aggregation_config.percentiles:
                        aggregated[f'p{int(p*100)}'] = np.nanpercentile(stacked_data, p*100, axis=0)
            except Exception as e:
                logger.error(f"聚合操作失败 {agg_type.value}: {e}")
        
        # 执行自定义聚合函数
        for name, func in self.aggregation_config.custom_functions.items():
            try:
                aggregated[name] = func(stacked_data)
            except Exception as e:
                logger.error(f"自定义聚合函数失败 {name}: {e}")
        
        # 转换numpy数组为Python原生类型（便于序列化）
        for key, value in aggregated.items():
            if isinstance(value, np.ndarray):
                if value.size == 1:
                    aggregated[key] = float(value.item())
                else:
                    aggregated[key] = value.tolist()
            elif isinstance(value, (np.integer, np.floating)):
                aggregated[key] = float(value)
        
        return aggregated


class StreamProcessor:
    """
    流处理器
    实现实时数据流处理，支持滑动窗口、流式聚合等功能
    """
    
    def __init__(self, window_config: WindowConfig, aggregation_config: AggregationConfig):
        """
        初始化流处理器
        
        Args:
            window_config: 窗口配置
            aggregation_config: 聚合配置
        """
        self.window_config = window_config
        self.aggregation_config = aggregation_config
        
        # 窗口管理
        self.active_windows: Dict[str, Dict[str, StreamWindow]] = {}  # sensor_type -> window_id -> window
        self.window_counter = 0
        self._lock = threading.Lock()
        
        # 回调函数
        self.window_callbacks: List[Callable] = []
        self.error_callbacks: List[Callable] = []
        
        # 处理任务
        self.is_running = False
        self.cleanup_task: Optional[asyncio.Task] = None
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        # 统计信息
        self.statistics = {
            "total_windows_created": 0,
            "total_windows_completed": 0,
            "total_data_processed": 0,
            "active_windows_count": 0,
            "average_window_size": 0.0,
            "processing_rate": 0.0,
            "last_processing_time": 0.0
        }
        
        logger.info(f"流处理器初始化完成，窗口类型: {window_config.window_type.value}")
    
    async def start(self):
        """
        启动流处理器
        """
        try:
            if self.is_running:
                logger.warning("流处理器已在运行")
                return
            
            self.is_running = True
            
            # 启动清理任务
            self.cleanup_task = asyncio.create_task(self._cleanup_windows_periodically())
            
            logger.info("流处理器已启动")
            
        except Exception as e:
            logger.error(f"启动流处理器失败: {e}")
            raise
    
    async def stop(self):
        """
        停止流处理器
        """
        try:
            if not self.is_running:
                logger.warning("流处理器未在运行")
                return
            
            self.is_running = False
            
            # 取消清理任务
            if self.cleanup_task and not self.cleanup_task.done():
                self.cleanup_task.cancel()
                try:
                    await self.cleanup_task
                except asyncio.CancelledError:
                    pass
            
            # 处理所有剩余窗口
            await self._process_remaining_windows()
            
            # 关闭线程池
            self.executor.shutdown(wait=True)
            
            logger.info("流处理器已停止")
            
        except Exception as e:
            logger.error(f"停止流处理器失败: {e}")
    
    async def process_data(self, stream_data: StreamData):
        """
        处理流数据
        
        Args:
            stream_data: 流数据
        """
        try:
            if not self.is_running:
                logger.warning("流处理器未运行，忽略数据")
                return
            
            sensor_type = stream_data.sensor_type
            
            # 确保传感器类型存在
            if sensor_type not in self.active_windows:
                self.active_windows[sensor_type] = {}
            
            # 获取或创建窗口
            windows_to_process = []
            
            with self._lock:
                # 尝试将数据添加到现有窗口
                added_to_existing = False
                for window in list(self.active_windows[sensor_type].values()):
                    if window.add_data(stream_data):
                        added_to_existing = True
                        if window.is_closed:
                            windows_to_process.append(window)
                
                # 如果没有添加到现有窗口，创建新窗口
                if not added_to_existing or self.window_config.window_type == WindowType.SLIDING:
                    new_window = self._create_new_window(sensor_type)
                    new_window.add_data(stream_data)
                    if new_window.is_closed:
                        windows_to_process.append(new_window)
                
                # 更新统计
                self.statistics["total_data_processed"] += 1
                self.statistics["last_processing_time"] = time.time()
            
            # 处理完成的窗口
            for window in windows_to_process:
                await self._process_completed_window(window)
            
        except Exception as e:
            logger.error(f"处理流数据失败: {e}")
            
            # 调用错误回调
            for callback in self.error_callbacks:
                try:
                    await callback(stream_data, e)
                except Exception as cb_e:
                    logger.error(f"错误回调失败: {cb_e}")
    
    def _create_new_window(self, sensor_type: str) -> StreamWindow:
        """
        创建新窗口
        
        Args:
            sensor_type: 传感器类型
            
        Returns:
            StreamWindow: 新窗口
        """
        self.window_counter += 1
        window_id = f"{sensor_type}_{self.window_counter}_{int(time.time() * 1000)}"
        
        window = StreamWindow(window_id, self.window_config, self.aggregation_config)
        self.active_windows[sensor_type][window_id] = window
        
        # 更新统计
        self.statistics["total_windows_created"] += 1
        self.statistics["active_windows_count"] = sum(
            len(windows) for windows in self.active_windows.values()
        )
        
        logger.debug(f"创建新窗口: {window_id}")
        return window
    
    async def _process_completed_window(self, window: StreamWindow):
        """
        处理完成的窗口
        
        Args:
            window: 完成的窗口
        """
        try:
            # 获取窗口结果
            result = window.get_result(include_raw_data=False)
            if result is None:
                return
            
            # 从活动窗口中移除
            sensor_type = result.sensor_type
            if (sensor_type in self.active_windows and 
                window.window_id in self.active_windows[sensor_type]):
                del self.active_windows[sensor_type][window.window_id]
            
            # 更新统计
            self.statistics["total_windows_completed"] += 1
            self.statistics["active_windows_count"] = sum(
                len(windows) for windows in self.active_windows.values()
            )
            
            # 计算平均窗口大小
            total_completed = self.statistics["total_windows_completed"]
            current_avg = self.statistics["average_window_size"]
            self.statistics["average_window_size"] = (
                (current_avg * (total_completed - 1) + result.data_count) / total_completed
            )
            
            logger.debug(f"窗口处理完成: {window.window_id}, 数据量: {result.data_count}")
            
            # 调用回调函数
            for callback in self.window_callbacks:
                try:
                    await callback(result)
                except Exception as e:
                    logger.error(f"窗口回调失败: {e}")
            
        except Exception as e:
            logger.error(f"处理完成窗口失败: {e}")
    
    async def _cleanup_windows_periodically(self):
        """
        定期清理窗口
        """
        try:
            while self.is_running:
                await asyncio.sleep(30)  # 每30秒清理一次
                await self._cleanup_expired_windows()
                
        except asyncio.CancelledError:
            logger.info("窗口清理任务已取消")
        except Exception as e:
            logger.error(f"窗口清理任务失败: {e}")
    
    async def _cleanup_expired_windows(self):
        """
        清理过期窗口
        """
        try:
            current_time = time.time()
            expired_windows = []
            
            with self._lock:
                for sensor_type, windows in self.active_windows.items():
                    for window_id, window in list(windows.items()):
                        # 检查窗口是否过期
                        if self._is_window_expired(window, current_time):
                            expired_windows.append(window)
                            del windows[window_id]
            
            # 处理过期窗口
            for window in expired_windows:
                await self._process_completed_window(window)
            
            if expired_windows:
                logger.debug(f"清理了 {len(expired_windows)} 个过期窗口")
                
        except Exception as e:
            logger.error(f"清理过期窗口失败: {e}")
    
    def _is_window_expired(self, window: StreamWindow, current_time: float) -> bool:
        """
        检查窗口是否过期
        
        Args:
            window: 窗口
            current_time: 当前时间
            
        Returns:
            bool: 是否过期
        """
        # 会话窗口：超过超时时间
        if self.window_config.window_type == WindowType.SESSION:
            return (current_time - window.last_update) > self.window_config.timeout
        
        # 时间窗口：超过窗口大小的2倍时间
        if self.window_config.window_type in [WindowType.TUMBLING, WindowType.SLIDING]:
            if window.start_time is None:
                return False
            return (current_time - window.start_time) > (self.window_config.size * 2)
        
        # 计数窗口：超过1小时未更新
        return (current_time - window.last_update) > 3600
    
    async def _process_remaining_windows(self):
        """
        处理所有剩余窗口
        """
        try:
            remaining_windows = []
            
            with self._lock:
                for sensor_type, windows in self.active_windows.items():
                    for window in windows.values():
                        remaining_windows.append(window)
                self.active_windows.clear()
            
            # 处理剩余窗口
            for window in remaining_windows:
                await self._process_completed_window(window)
            
            if remaining_windows:
                logger.info(f"处理了 {len(remaining_windows)} 个剩余窗口")
                
        except Exception as e:
            logger.error(f"处理剩余窗口失败: {e}")
    
    def add_window_callback(self, callback: Callable):
        """
        添加窗口完成回调
        
        Args:
            callback: 回调函数
        """
        self.window_callbacks.append(callback)
        logger.info("窗口回调已添加")
    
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
        # 计算处理速率
        current_time = time.time()
        if self.statistics["last_processing_time"] > 0:
            time_diff = current_time - self.statistics["last_processing_time"]
            if time_diff > 0:
                self.statistics["processing_rate"] = (
                    self.statistics["total_data_processed"] / 
                    (current_time - (self.statistics["last_processing_time"] - time_diff))
                )
        
        return {
            **self.statistics,
            "is_running": self.is_running,
            "window_config": {
                "type": self.window_config.window_type.value,
                "size": self.window_config.size,
                "step": self.window_config.step
            },
            "active_sensors": list(self.active_windows.keys()),
            "active_windows_by_sensor": {
                sensor_type: len(windows)
                for sensor_type, windows in self.active_windows.items()
            }
        }
    
    def get_active_windows_info(self) -> Dict[str, Any]:
        """
        获取活动窗口信息
        
        Returns:
            Dict[str, Any]: 活动窗口信息
        """
        with self._lock:
            windows_info = {}
            for sensor_type, windows in self.active_windows.items():
                windows_info[sensor_type] = []
                for window_id, window in windows.items():
                    windows_info[sensor_type].append({
                        "window_id": window_id,
                        "start_time": window.start_time,
                        "end_time": window.end_time,
                        "data_count": len(window.data_buffer),
                        "is_closed": window.is_closed,
                        "last_update": window.last_update
                    })
            return windows_info
    
    async def force_close_windows(self, sensor_type: Optional[str] = None):
        """
        强制关闭窗口
        
        Args:
            sensor_type: 传感器类型，None表示关闭所有
        """
        try:
            windows_to_close = []
            
            with self._lock:
                if sensor_type:
                    if sensor_type in self.active_windows:
                        for window in self.active_windows[sensor_type].values():
                            window.is_closed = True
                            windows_to_close.append(window)
                else:
                    for windows in self.active_windows.values():
                        for window in windows.values():
                            window.is_closed = True
                            windows_to_close.append(window)
            
            # 处理关闭的窗口
            for window in windows_to_close:
                await self._process_completed_window(window)
            
            logger.info(f"强制关闭了 {len(windows_to_close)} 个窗口")
            
        except Exception as e:
            logger.error(f"强制关闭窗口失败: {e}")