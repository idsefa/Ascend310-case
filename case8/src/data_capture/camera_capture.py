#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
摄像头数据采集模块
实现实时视频流捕获和基础图像预处理
"""

import cv2
import numpy as np
import threading
import queue
import time
from typing import Optional, Tuple, Callable
import logging

class CameraCapture:
    """摄像头捕获类"""
    
    def __init__(self, camera_id: int = 0, width: int = 640, height: int = 480, fps: int = 30):
        """
        初始化摄像头捕获器
        
        Args:
            camera_id: 摄像头设备ID
            width: 图像宽度
            height: 图像高度
            fps: 帧率
        """
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.fps = fps
        
        self.cap = None
        self.is_running = False
        self.frame_queue = queue.Queue(maxsize=10)
        self.capture_thread = None
        
        self.logger = logging.getLogger(__name__)
        
    def start(self) -> bool:
        """
        启动摄像头捕获
        
        Returns:
            bool: 启动是否成功
        """
        try:
            self.cap = cv2.VideoCapture(self.camera_id)
            if not self.cap.isOpened():
                self.logger.error(f"无法打开摄像头 {self.camera_id}")
                return False
                
            # 设置摄像头参数
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            self.is_running = True
            self.capture_thread = threading.Thread(target=self._capture_loop)
            self.capture_thread.daemon = True
            self.capture_thread.start()
            
            self.logger.info(f"摄像头 {self.camera_id} 启动成功")
            return True
            
        except Exception as e:
            self.logger.error(f"启动摄像头失败: {e}")
            return False
    
    def stop(self):
        """停止摄像头捕获"""
        self.is_running = False
        
        if self.capture_thread:
            self.capture_thread.join(timeout=2.0)
            
        if self.cap:
            self.cap.release()
            self.cap = None
            
        # 清空队列
        while not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except queue.Empty:
                break
                
        self.logger.info("摄像头已停止")
    
    def _capture_loop(self):
        """摄像头捕获循环"""
        while self.is_running and self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                self.logger.warning("读取帧失败")
                continue
                
            # 添加时间戳
            timestamp = time.time()
            frame_data = {
                'frame': frame,
                'timestamp': timestamp
            }
            
            # 如果队列满了，丢弃最旧的帧
            if self.frame_queue.full():
                try:
                    self.frame_queue.get_nowait()
                except queue.Empty:
                    pass
                    
            try:
                self.frame_queue.put_nowait(frame_data)
            except queue.Full:
                pass
                
            time.sleep(1.0 / self.fps)
    
    def get_frame(self, timeout: float = 1.0) -> Optional[dict]:
        """
        获取最新帧
        
        Args:
            timeout: 超时时间
            
        Returns:
            dict: 包含frame和timestamp的字典，失败返回None
        """
        try:
            return self.frame_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def is_active(self) -> bool:
        """检查摄像头是否活跃"""
        return self.is_running and self.cap and self.cap.isOpened()
    
    def get_camera_info(self) -> dict:
        """获取摄像头信息"""
        if not self.cap:
            return {}
            
        return {
            'width': int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': int(self.cap.get(cv2.CAP_PROP_FPS)),
            'backend': self.cap.getBackendName()
        }

class ImagePreprocessor:
    """图像预处理类"""
    
    def __init__(self, target_size: Tuple[int, int] = (224, 224)):
        """
        初始化图像预处理器
        
        Args:
            target_size: 目标图像尺寸 (width, height)
        """
        self.target_size = target_size
        self.logger = logging.getLogger(__name__)
    
    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        """
        预处理图像
        
        Args:
            frame: 输入图像
            
        Returns:
            np.ndarray: 预处理后的图像
        """
        try:
            # 调整尺寸
            resized = cv2.resize(frame, self.target_size)
            
            # 转换颜色空间 BGR -> RGB
            rgb_frame = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            
            # 归一化到 [0, 1]
            normalized = rgb_frame.astype(np.float32) / 255.0
            
            return normalized
            
        except Exception as e:
            self.logger.error(f"图像预处理失败: {e}")
            return frame
    
    def enhance_image(self, frame: np.ndarray) -> np.ndarray:
        """
        图像增强
        
        Args:
            frame: 输入图像
            
        Returns:
            np.ndarray: 增强后的图像
        """
        try:
            # 直方图均衡化
            if len(frame.shape) == 3:
                # 彩色图像
                yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV)
                yuv[:,:,0] = cv2.equalizeHist(yuv[:,:,0])
                enhanced = cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR)
            else:
                # 灰度图像
                enhanced = cv2.equalizeHist(frame)
                
            return enhanced
            
        except Exception as e:
            self.logger.error(f"图像增强失败: {e}")
            return frame
    
    def denoise(self, frame: np.ndarray) -> np.ndarray:
        """
        图像去噪
        
        Args:
            frame: 输入图像
            
        Returns:
            np.ndarray: 去噪后的图像
        """
        try:
            if len(frame.shape) == 3:
                # 彩色图像去噪
                denoised = cv2.fastNlMeansDenoisingColored(frame, None, 10, 10, 7, 21)
            else:
                # 灰度图像去噪
                denoised = cv2.fastNlMeansDenoising(frame, None, 10, 7, 21)
                
            return denoised
            
        except Exception as e:
            self.logger.error(f"图像去噪失败: {e}")
            return frame

class DataCaptureManager:
    """数据采集管理器"""
    
    def __init__(self, camera_id: int = 0, target_size: Tuple[int, int] = (224, 224)):
        """
        初始化数据采集管理器
        
        Args:
            camera_id: 摄像头设备ID
            target_size: 目标图像尺寸
        """
        self.camera = CameraCapture(camera_id)
        self.preprocessor = ImagePreprocessor(target_size)
        self.frame_callbacks = []
        
        self.logger = logging.getLogger(__name__)
    
    def add_frame_callback(self, callback: Callable[[np.ndarray, float], None]):
        """
        添加帧处理回调函数
        
        Args:
            callback: 回调函数，接收 (frame, timestamp) 参数
        """
        self.frame_callbacks.append(callback)
    
    def start_capture(self) -> bool:
        """
        开始数据采集
        
        Returns:
            bool: 启动是否成功
        """
        if not self.camera.start():
            return False
            
        # 启动处理线程
        self.processing_thread = threading.Thread(target=self._processing_loop)
        self.processing_thread.daemon = True
        self.processing_thread.start()
        
        return True
    
    def stop_capture(self):
        """停止数据采集"""
        self.camera.stop()
    
    def _processing_loop(self):
        """处理循环"""
        while self.camera.is_active():
            frame_data = self.camera.get_frame(timeout=0.1)
            if frame_data is None:
                continue
                
            frame = frame_data['frame']
            timestamp = frame_data['timestamp']
            
            # 预处理图像
            processed_frame = self.preprocessor.preprocess(frame)
            
            # 调用回调函数
            for callback in self.frame_callbacks:
                try:
                    callback(processed_frame, timestamp)
                except Exception as e:
                    self.logger.error(f"回调函数执行失败: {e}")
    
    def get_camera_info(self) -> dict:
        """获取摄像头信息"""
        return self.camera.get_camera_info()

if __name__ == "__main__":
    # 测试代码
    logging.basicConfig(level=logging.INFO)
    
    def frame_callback(frame, timestamp):
        print(f"收到帧: {frame.shape}, 时间戳: {timestamp}")
    
    manager = DataCaptureManager()
    manager.add_frame_callback(frame_callback)
    
    if manager.start_capture():
        print("数据采集已启动，按 Ctrl+C 停止")
        try:
            time.sleep(10)  # 运行10秒
        except KeyboardInterrupt:
            pass
        finally:
            manager.stop_capture()
            print("数据采集已停止")
    else:
        print("启动数据采集失败")