#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
摄像头管理器模块
负责图像采集、预处理和缓存管理
"""

import cv2
import time
import threading
import numpy as np
from collections import deque
from loguru import logger

class CameraManager:
    """摄像头管理器类"""
    
    def __init__(self, config):
        self.config = config
        self.device_id = config.device_id
        self.resolution = config.resolution
        self.fps = config.fps
        
        # 摄像头对象
        self.camera = None
        
        # 图像缓存
        self.frame_buffer = deque(maxlen=5)
        self.current_frame = None
        
        # 线程控制
        self.capture_thread = None
        self.running = False
        self.lock = threading.Lock()
        
        # 性能统计
        self.frame_count = 0
        self.last_fps_time = time.time()
        self.actual_fps = 0
        
        # 图像处理参数
        self.auto_exposure = True
        self.brightness = 0
        self.contrast = 1.0
        self.saturation = 1.0
        
    def initialize(self):
        """初始化摄像头"""
        try:
            logger.info(f"初始化摄像头 (设备ID: {self.device_id})...")
            
            # 创建摄像头对象
            self.camera = cv2.VideoCapture(self.device_id)
            
            if not self.camera.isOpened():
                logger.error("无法打开摄像头")
                return False
                
            # 设置摄像头参数
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
            self.camera.set(cv2.CAP_PROP_FPS, self.fps)
            
            # 设置缓冲区大小
            self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            # 测试读取一帧
            ret, frame = self.camera.read()
            if not ret:
                logger.error("无法从摄像头读取图像")
                return False
                
            logger.info(f"摄像头初始化成功 - 分辨率: {frame.shape[1]}x{frame.shape[0]}")
            
            # 启动采集线程
            self.running = True
            self.capture_thread = threading.Thread(target=self._capture_loop)
            self.capture_thread.daemon = True
            self.capture_thread.start()
            
            return True
            
        except Exception as e:
            logger.error(f"摄像头初始化失败: {e}")
            return False
            
    def _capture_loop(self):
        """图像采集循环"""
        while self.running:
            try:
                ret, frame = self.camera.read()
                if ret:
                    # 图像预处理
                    processed_frame = self._preprocess_frame(frame)
                    
                    with self.lock:
                        self.current_frame = processed_frame
                        self.frame_buffer.append(processed_frame.copy())
                        
                    # 更新FPS统计
                    self._update_fps_stats()
                    
                else:
                    logger.warning("摄像头读取失败")
                    time.sleep(0.1)
                    
            except Exception as e:
                logger.error(f"图像采集异常: {e}")
                time.sleep(0.1)
                
    def _preprocess_frame(self, frame):
        """图像预处理"""
        try:
            # 调整亮度和对比度
            if self.brightness != 0 or self.contrast != 1.0:
                frame = cv2.convertScaleAbs(frame, alpha=self.contrast, beta=self.brightness)
                
            # 调整饱和度
            if self.saturation != 1.0:
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                hsv[:, :, 1] = hsv[:, :, 1] * self.saturation
                frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
                
            # 降噪
            frame = cv2.bilateralFilter(frame, 5, 50, 50)
            
            return frame
            
        except Exception as e:
            logger.error(f"图像预处理失败: {e}")
            return frame
            
    def _update_fps_stats(self):
        """更新FPS统计"""
        self.frame_count += 1
        current_time = time.time()
        
        if current_time - self.last_fps_time >= 1.0:
            self.actual_fps = self.frame_count / (current_time - self.last_fps_time)
            self.frame_count = 0
            self.last_fps_time = current_time
            
    def get_frame(self):
        """获取当前帧"""
        with self.lock:
            if self.current_frame is not None:
                return self.current_frame.copy()
            return None
            
    def get_latest_frames(self, count=1):
        """获取最新的多帧图像"""
        with self.lock:
            if count == 1:
                return [self.current_frame.copy()] if self.current_frame is not None else []
            else:
                frames = list(self.frame_buffer)[-count:]
                return [frame.copy() for frame in frames]
                
    def capture_image(self, filename=None):
        """捕获并保存图像"""
        frame = self.get_frame()
        if frame is None:
            logger.error("无法获取图像")
            return None
            
        if filename:
            try:
                cv2.imwrite(filename, frame)
                logger.info(f"图像已保存: {filename}")
            except Exception as e:
                logger.error(f"保存图像失败: {e}")
                
        return frame
        
    def set_resolution(self, width, height):
        """设置分辨率"""
        try:
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            self.resolution = [width, height]
            logger.info(f"分辨率已设置为: {width}x{height}")
            return True
        except Exception as e:
            logger.error(f"设置分辨率失败: {e}")
            return False
            
    def set_fps(self, fps):
        """设置帧率"""
        try:
            self.camera.set(cv2.CAP_PROP_FPS, fps)
            self.fps = fps
            logger.info(f"帧率已设置为: {fps}")
            return True
        except Exception as e:
            logger.error(f"设置帧率失败: {e}")
            return False
            
    def set_exposure(self, exposure):
        """设置曝光值"""
        try:
            self.camera.set(cv2.CAP_PROP_EXPOSURE, exposure)
            self.auto_exposure = False
            logger.info(f"曝光值已设置为: {exposure}")
            return True
        except Exception as e:
            logger.error(f"设置曝光失败: {e}")
            return False
            
    def set_auto_exposure(self, enabled):
        """设置自动曝光"""
        try:
            self.camera.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75 if enabled else 0.25)
            self.auto_exposure = enabled
            logger.info(f"自动曝光: {'启用' if enabled else '禁用'}")
            return True
        except Exception as e:
            logger.error(f"设置自动曝光失败: {e}")
            return False
            
    def set_brightness(self, brightness):
        """设置亮度 (-100 到 100)"""
        self.brightness = max(-100, min(100, brightness))
        logger.info(f"亮度已设置为: {self.brightness}")
        
    def set_contrast(self, contrast):
        """设置对比度 (0.0 到 3.0)"""
        self.contrast = max(0.0, min(3.0, contrast))
        logger.info(f"对比度已设置为: {self.contrast}")
        
    def set_saturation(self, saturation):
        """设置饱和度 (0.0 到 2.0)"""
        self.saturation = max(0.0, min(2.0, saturation))
        logger.info(f"饱和度已设置为: {self.saturation}")
        
    def get_camera_info(self):
        """获取摄像头信息"""
        if not self.camera:
            return None
            
        try:
            info = {
                'resolution': self.resolution,
                'fps': self.fps,
                'actual_fps': self.actual_fps,
                'auto_exposure': self.auto_exposure,
                'brightness': self.brightness,
                'contrast': self.contrast,
                'saturation': self.saturation,
                'backend': self.camera.getBackendName()
            }
            return info
        except Exception as e:
            logger.error(f"获取摄像头信息失败: {e}")
            return None
            
    def is_healthy(self):
        """检查摄像头健康状态"""
        if not self.running or not self.camera or not self.camera.isOpened():
            return False
            
        # 检查是否有新帧
        if self.current_frame is None:
            return False
            
        # 检查FPS是否正常
        if self.actual_fps < self.fps * 0.5:  # FPS低于设定值的50%
            return False
            
        return True
        
    def reset_camera(self):
        """重置摄像头"""
        logger.info("重置摄像头...")
        
        try:
            # 停止当前采集
            self.running = False
            if self.capture_thread and self.capture_thread.is_alive():
                self.capture_thread.join(timeout=2.0)
                
            # 释放摄像头
            if self.camera:
                self.camera.release()
                
            # 重新初始化
            time.sleep(1.0)
            return self.initialize()
            
        except Exception as e:
            logger.error(f"重置摄像头失败: {e}")
            return False
            
    def calibrate_camera(self):
        """摄像头标定"""
        logger.info("开始摄像头标定...")
        
        try:
            # 自动调整曝光和白平衡
            frames = []
            for _ in range(30):  # 采集30帧用于分析
                frame = self.get_frame()
                if frame is not None:
                    frames.append(frame)
                time.sleep(0.1)
                
            if not frames:
                logger.error("无法获取标定图像")
                return False
                
            # 分析图像亮度
            avg_brightness = np.mean([np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)) for frame in frames])
            
            # 调整亮度
            target_brightness = 128
            if avg_brightness < target_brightness - 20:
                self.set_brightness(self.brightness + 20)
            elif avg_brightness > target_brightness + 20:
                self.set_brightness(self.brightness - 20)
                
            logger.info(f"标定完成 - 平均亮度: {avg_brightness:.1f}")
            return True
            
        except Exception as e:
            logger.error(f"摄像头标定失败: {e}")
            return False
            
    def shutdown(self):
        """关闭摄像头"""
        logger.info("关闭摄像头")
        
        self.running = False
        
        # 等待采集线程结束
        if self.capture_thread and self.capture_thread.is_alive():
            self.capture_thread.join(timeout=2.0)
            
        # 释放摄像头资源
        if self.camera:
            try:
                self.camera.release()
            except Exception as e:
                logger.error(f"释放摄像头资源失败: {e}")
                
        # 清理OpenCV窗口
        cv2.destroyAllWindows()
        
    def start_preview(self, window_name="Camera Preview"):
        """启动预览窗口"""
        def preview_loop():
            while self.running:
                frame = self.get_frame()
                if frame is not None:
                    # 添加信息叠加
                    info_frame = self._add_info_overlay(frame)
                    cv2.imshow(window_name, info_frame)
                    
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                    
            cv2.destroyWindow(window_name)
            
        preview_thread = threading.Thread(target=preview_loop)
        preview_thread.daemon = True
        preview_thread.start()
        
    def _add_info_overlay(self, frame):
        """添加信息叠加"""
        info_frame = frame.copy()
        
        # 添加FPS信息
        fps_text = f"FPS: {self.actual_fps:.1f}"
        cv2.putText(info_frame, fps_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        # 添加分辨率信息
        res_text = f"Resolution: {self.resolution[0]}x{self.resolution[1]}"
        cv2.putText(info_frame, res_text, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        
        # 添加时间戳
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(info_frame, timestamp, (10, info_frame.shape[0] - 10), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        return info_frame