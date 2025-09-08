#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
视频捕获模块
负责摄像头视频流的获取和预处理

Author: AI Assistant
Date: 2024
"""

import cv2
import numpy as np
from typing import Dict, Any, Optional, Tuple
import threading
import queue
import time
from loguru import logger

from ..utils.logger_setup import LoggerMixin, log_performance


class VideoCapture(LoggerMixin):
    """视频捕获类"""
    
    def __init__(self, config: Dict[str, Any]):
        """初始化视频捕获
        
        Args:
            config: 视频配置字典
        """
        self.config = config
        
        # 配置参数
        self.camera_id = config.get('camera_id', 0)
        self.width = config.get('width', 640)
        self.height = config.get('height', 480)
        self.fps = config.get('fps', 30)
        self.buffer_size = config.get('buffer_size', 1)
        self.flip_horizontal = config.get('flip_horizontal', True)
        
        # ROI配置
        roi_config = config.get('roi', {})
        self.roi_x = roi_config.get('x', 0)
        self.roi_y = roi_config.get('y', 0)
        self.roi_width = roi_config.get('width', self.width)
        self.roi_height = roi_config.get('height', self.height)
        
        # 摄像头对象
        self.cap = None
        self.is_opened = False
        
        # 帧缓冲
        self.frame_buffer = queue.Queue(maxsize=self.buffer_size)
        self.latest_frame = None
        self.frame_timestamp = 0.0
        
        # 线程控制
        self.capture_thread = None
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        
        # 性能统计
        self.frame_count = 0
        self.dropped_frames = 0
        self.capture_start_time = 0.0
        self.last_frame_time = 0.0
        
        # 初始化
        self._initialize_camera()
        
    def _initialize_camera(self):
        """初始化摄像头"""
        try:
            self.logger.info(f"初始化摄像头 ID: {self.camera_id}")
            
            # 创建VideoCapture对象
            self.cap = cv2.VideoCapture(self.camera_id)
            
            if not self.cap.isOpened():
                raise RuntimeError(f"无法打开摄像头 ID: {self.camera_id}")
            
            # 设置摄像头参数
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, self.buffer_size)
            
            # 验证设置
            actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            actual_fps = self.cap.get(cv2.CAP_PROP_FPS)
            
            self.logger.info(
                f"摄像头参数 - 分辨率: {actual_width}x{actual_height}, "
                f"FPS: {actual_fps:.1f}"
            )
            
            # 预热摄像头
            self._warmup_camera()
            
            self.is_opened = True
            self.logger.info("摄像头初始化完成")
            
        except Exception as e:
            self.logger.error(f"摄像头初始化失败: {e}")
            self._cleanup()
            raise
    
    def _warmup_camera(self, frames: int = 10):
        """预热摄像头
        
        Args:
            frames: 预热帧数
        """
        self.logger.info(f"预热摄像头，读取 {frames} 帧")
        
        for i in range(frames):
            ret, frame = self.cap.read()
            if not ret:
                self.logger.warning(f"预热第 {i+1} 帧读取失败")
                break
            time.sleep(0.01)  # 短暂延迟
        
        self.logger.info("摄像头预热完成")
    
    def start_capture(self):
        """开始视频捕获"""
        if not self.is_opened:
            raise RuntimeError("摄像头未初始化")
        
        if self.capture_thread and self.capture_thread.is_alive():
            self.logger.warning("视频捕获已在运行")
            return
        
        self.logger.info("启动视频捕获线程")
        
        self.stop_event.clear()
        self.capture_start_time = time.time()
        
        self.capture_thread = threading.Thread(
            target=self._capture_loop,
            name="VideoCapture",
            daemon=True
        )
        self.capture_thread.start()
    
    def _capture_loop(self):
        """视频捕获循环"""
        self.logger.info("视频捕获线程启动")
        
        frame_interval = 1.0 / self.fps
        last_capture_time = 0.0
        
        while not self.stop_event.is_set():
            try:
                current_time = time.time()
                
                # 控制帧率
                if current_time - last_capture_time < frame_interval:
                    time.sleep(0.001)  # 短暂休眠
                    continue
                
                # 读取帧
                ret, frame = self.cap.read()
                
                if not ret:
                    self.logger.warning("帧读取失败")
                    time.sleep(0.01)
                    continue
                
                # 处理帧
                processed_frame = self._process_frame(frame)
                
                # 更新最新帧
                with self._lock:
                    self.latest_frame = processed_frame.copy()
                    self.frame_timestamp = current_time
                    self.frame_count += 1
                    self.last_frame_time = current_time
                
                # 添加到缓冲区
                try:
                    self.frame_buffer.put_nowait(processed_frame)
                except queue.Full:
                    # 缓冲区满，丢弃最老的帧
                    try:
                        self.frame_buffer.get_nowait()
                        self.frame_buffer.put_nowait(processed_frame)
                        self.dropped_frames += 1
                    except queue.Empty:
                        pass
                
                last_capture_time = current_time
                
            except Exception as e:
                self.logger.error(f"视频捕获错误: {e}")
                time.sleep(0.1)
        
        self.logger.info("视频捕获线程结束")
    
    def _process_frame(self, frame: np.ndarray) -> np.ndarray:
        """处理单帧图像
        
        Args:
            frame: 原始帧
            
        Returns:
            处理后的帧
        """
        processed = frame.copy()
        
        # 水平翻转
        if self.flip_horizontal:
            processed = cv2.flip(processed, 1)
        
        # 应用ROI
        if (self.roi_width < self.width or self.roi_height < self.height):
            x1 = max(0, self.roi_x)
            y1 = max(0, self.roi_y)
            x2 = min(processed.shape[1], self.roi_x + self.roi_width)
            y2 = min(processed.shape[0], self.roi_y + self.roi_height)
            
            processed = processed[y1:y2, x1:x2]
        
        return processed
    
    def get_frame(self) -> Optional[np.ndarray]:
        """获取最新帧
        
        Returns:
            最新的视频帧，如果没有则返回None
        """
        with self._lock:
            if self.latest_frame is not None:
                return self.latest_frame.copy()
            return None
    
    def get_frame_from_buffer(self) -> Optional[np.ndarray]:
        """从缓冲区获取帧
        
        Returns:
            缓冲区中的帧，如果没有则返回None
        """
        try:
            return self.frame_buffer.get_nowait()
        except queue.Empty:
            return None
    
    def get_frame_info(self) -> Dict[str, Any]:
        """获取帧信息
        
        Returns:
            帧信息字典
        """
        with self._lock:
            return {
                'frame_count': self.frame_count,
                'timestamp': self.frame_timestamp,
                'has_frame': self.latest_frame is not None,
                'frame_shape': self.latest_frame.shape if self.latest_frame is not None else None
            }
    
    def get_camera_info(self) -> Dict[str, Any]:
        """获取摄像头信息
        
        Returns:
            摄像头信息字典
        """
        if not self.is_opened:
            return {'error': '摄像头未打开'}
        
        return {
            'camera_id': self.camera_id,
            'width': int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': self.cap.get(cv2.CAP_PROP_FPS),
            'backend': self.cap.getBackendName(),
            'is_opened': self.is_opened,
            'roi': {
                'x': self.roi_x,
                'y': self.roi_y,
                'width': self.roi_width,
                'height': self.roi_height
            }
        }
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息
        
        Returns:
            性能统计字典
        """
        current_time = time.time()
        runtime = current_time - self.capture_start_time if self.capture_start_time > 0 else 0
        
        actual_fps = self.frame_count / runtime if runtime > 0 else 0
        drop_rate = self.dropped_frames / self.frame_count if self.frame_count > 0 else 0
        
        return {
            'frame_count': self.frame_count,
            'dropped_frames': self.dropped_frames,
            'runtime': runtime,
            'actual_fps': actual_fps,
            'target_fps': self.fps,
            'drop_rate': drop_rate,
            'buffer_size': self.frame_buffer.qsize(),
            'last_frame_time': self.last_frame_time
        }
    
    def reset_performance_stats(self):
        """重置性能统计"""
        self.frame_count = 0
        self.dropped_frames = 0
        self.capture_start_time = time.time()
        self.last_frame_time = 0.0
        self.logger.info("视频捕获性能统计已重置")
    
    def set_roi(self, x: int, y: int, width: int, height: int):
        """设置感兴趣区域
        
        Args:
            x: 左上角x坐标
            y: 左上角y坐标
            width: 宽度
            height: 高度
        """
        self.roi_x = max(0, x)
        self.roi_y = max(0, y)
        self.roi_width = min(self.width - self.roi_x, width)
        self.roi_height = min(self.height - self.roi_y, height)
        
        self.logger.info(
            f"设置ROI: ({self.roi_x}, {self.roi_y}, "
            f"{self.roi_width}, {self.roi_height})"
        )
    
    def reset_roi(self):
        """重置ROI到全画面"""
        self.roi_x = 0
        self.roi_y = 0
        self.roi_width = self.width
        self.roi_height = self.height
        self.logger.info("ROI已重置为全画面")
    
    def set_camera_parameter(self, prop_id: int, value: float) -> bool:
        """设置摄像头参数
        
        Args:
            prop_id: 属性ID（cv2.CAP_PROP_*）
            value: 属性值
            
        Returns:
            设置是否成功
        """
        if not self.is_opened:
            self.logger.error("摄像头未打开，无法设置参数")
            return False
        
        try:
            success = self.cap.set(prop_id, value)
            if success:
                actual_value = self.cap.get(prop_id)
                self.logger.info(f"摄像头参数设置成功: {prop_id} = {actual_value}")
            else:
                self.logger.warning(f"摄像头参数设置失败: {prop_id} = {value}")
            return success
        except Exception as e:
            self.logger.error(f"设置摄像头参数异常: {e}")
            return False
    
    def get_camera_parameter(self, prop_id: int) -> Optional[float]:
        """获取摄像头参数
        
        Args:
            prop_id: 属性ID（cv2.CAP_PROP_*）
            
        Returns:
            属性值，失败返回None
        """
        if not self.is_opened:
            return None
        
        try:
            return self.cap.get(prop_id)
        except Exception as e:
            self.logger.error(f"获取摄像头参数异常: {e}")
            return None
    
    def save_frame(self, filename: str, frame: Optional[np.ndarray] = None) -> bool:
        """保存帧到文件
        
        Args:
            filename: 文件名
            frame: 要保存的帧，如果为None则保存最新帧
            
        Returns:
            保存是否成功
        """
        try:
            if frame is None:
                frame = self.get_frame()
            
            if frame is None:
                self.logger.error("没有可保存的帧")
                return False
            
            success = cv2.imwrite(filename, frame)
            if success:
                self.logger.info(f"帧已保存到: {filename}")
            else:
                self.logger.error(f"帧保存失败: {filename}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"保存帧异常: {e}")
            return False
    
    def stop_capture(self):
        """停止视频捕获"""
        if self.capture_thread and self.capture_thread.is_alive():
            self.logger.info("停止视频捕获")
            self.stop_event.set()
            self.capture_thread.join(timeout=2.0)
            
            if self.capture_thread.is_alive():
                self.logger.warning("视频捕获线程未能正常结束")
    
    def _cleanup(self):
        """清理资源"""
        # 停止捕获
        self.stop_capture()
        
        # 释放摄像头
        if self.cap:
            self.cap.release()
            self.cap = None
        
        # 清空缓冲区
        while not self.frame_buffer.empty():
            try:
                self.frame_buffer.get_nowait()
            except queue.Empty:
                break
        
        self.is_opened = False
        self.logger.info("视频捕获资源清理完成")
    
    def release(self):
        """释放资源（公共接口）"""
        self._cleanup()
    
    def __del__(self):
        """析构函数"""
        self._cleanup()
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start_capture()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self._cleanup()