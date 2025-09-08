#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势识别器
基于昇腾310B AI推理引擎实现手势识别功能

Author: AI Assistant
Date: 2024
"""

import cv2
import numpy as np
from typing import Dict, Any, Optional, List, Tuple
import threading
import queue
import time
from collections import deque
from loguru import logger

try:
    import mediapipe as mp
except ImportError:
    logger.warning("MediaPipe未安装，手势检测功能受限")
    mp = None

from .ascend_inference import AscendInferenceEngine
from ..utils.logger_setup import LoggerMixin, log_performance


class GestureRecognizer(LoggerMixin):
    """手势识别器类"""
    
    def __init__(self, inference_engine: AscendInferenceEngine, config: Dict[str, Any]):
        """初始化手势识别器
        
        Args:
            inference_engine: 昇腾推理引擎实例
            config: 手势识别配置
        """
        self.inference_engine = inference_engine
        self.config = config
        
        # 配置参数
        self.confidence_threshold = config.get('confidence_threshold', 0.7)
        self.smoothing_factor = config.get('smoothing_factor', 0.3)
        self.gesture_classes = config.get('gesture_classes', [])
        
        # 手势历史记录
        self.gesture_history = deque(maxlen=10)
        self.confidence_history = deque(maxlen=10)
        
        # 当前状态
        self.current_gesture = None
        self.current_confidence = 0.0
        self.last_detection_time = 0.0
        
        # 线程安全
        self._lock = threading.Lock()
        self._frame_queue = queue.Queue(maxsize=5)
        self._result_queue = queue.Queue(maxsize=10)
        
        # MediaPipe手部检测
        self.mp_hands = None
        self.hands_detector = None
        self._init_mediapipe()
        
        # 图像预处理参数
        self.roi_coords = None
        self.background_subtractor = None
        self._init_preprocessing()
        
        # 性能统计
        self.detection_count = 0
        self.total_detection_time = 0.0
        
        self.logger.info("手势识别器初始化完成")
    
    def _init_mediapipe(self):
        """初始化MediaPipe手部检测"""
        if mp is None:
            self.logger.warning("MediaPipe不可用，跳过手部检测初始化")
            return
        
        try:
            self.mp_hands = mp.solutions.hands
            self.hands_detector = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            self.logger.info("MediaPipe手部检测初始化完成")
        except Exception as e:
            self.logger.error(f"MediaPipe初始化失败: {e}")
    
    def _init_preprocessing(self):
        """初始化图像预处理"""
        # 初始化背景减除器
        self.background_subtractor = cv2.createBackgroundSubtractorMOG2(
            detectShadows=True,
            varThreshold=50
        )
        
        self.logger.info("图像预处理初始化完成")
    
    @log_performance
    def process_frame(self, frame: np.ndarray) -> Optional[Dict[str, Any]]:
        """处理单帧图像并识别手势
        
        Args:
            frame: 输入图像帧
            
        Returns:
            手势识别结果字典
        """
        start_time = time.time()
        
        try:
            # 预处理图像
            processed_frame = self._preprocess_frame(frame)
            
            # 检测手部区域
            hand_regions = self._detect_hands(processed_frame)
            
            if not hand_regions:
                # 没有检测到手部，返回休止状态
                result = {
                    'gesture': 'rest',
                    'confidence': 1.0,
                    'timestamp': time.time(),
                    'hand_regions': [],
                    'processed_frame': processed_frame
                }
                self._update_state(result)
                return result
            
            # 对每个手部区域进行手势识别
            gesture_results = []
            for hand_region in hand_regions:
                gesture_result = self._recognize_gesture(hand_region)
                if gesture_result:
                    gesture_results.append(gesture_result)
            
            # 合并多个手部的识别结果
            final_result = self._merge_gesture_results(gesture_results, hand_regions, processed_frame)
            
            # 应用时间平滑
            smoothed_result = self._apply_temporal_smoothing(final_result)
            
            # 更新状态
            self._update_state(smoothed_result)
            
            # 更新性能统计
            detection_time = time.time() - start_time
            self.detection_count += 1
            self.total_detection_time += detection_time
            
            return smoothed_result
            
        except Exception as e:
            self.logger.error(f"手势识别处理失败: {e}")
            return None
    
    def _preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """预处理图像帧
        
        Args:
            frame: 原始图像帧
            
        Returns:
            预处理后的图像
        """
        # 转换为RGB
        if len(frame.shape) == 3 and frame.shape[2] == 3:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        else:
            rgb_frame = frame.copy()
        
        # 应用ROI（感兴趣区域）
        if self.roi_coords is not None:
            x, y, w, h = self.roi_coords
            rgb_frame = rgb_frame[y:y+h, x:x+w]
        
        # 图像增强
        enhanced_frame = self._enhance_image(rgb_frame)
        
        return enhanced_frame
    
    def _enhance_image(self, image: np.ndarray) -> np.ndarray:
        """图像增强
        
        Args:
            image: 输入图像
            
        Returns:
            增强后的图像
        """
        # 直方图均衡化
        if len(image.shape) == 3:
            # 转换到LAB色彩空间
            lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
            l, a, b = cv2.split(lab)
            
            # 对L通道进行CLAHE
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            l = clahe.apply(l)
            
            # 合并通道并转换回RGB
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
        else:
            # 灰度图像
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(image)
        
        return enhanced
    
    def _detect_hands(self, frame: np.ndarray) -> List[np.ndarray]:
        """检测手部区域
        
        Args:
            frame: 输入图像
            
        Returns:
            手部区域列表
        """
        hand_regions = []
        
        if self.hands_detector is None:
            # 如果没有MediaPipe，使用整个图像作为手部区域
            hand_regions.append(frame)
            return hand_regions
        
        try:
            # 使用MediaPipe检测手部
            results = self.hands_detector.process(frame)
            
            if results.multi_hand_landmarks:
                h, w = frame.shape[:2]
                
                for hand_landmarks in results.multi_hand_landmarks:
                    # 计算手部边界框
                    x_coords = [landmark.x * w for landmark in hand_landmarks.landmark]
                    y_coords = [landmark.y * h for landmark in hand_landmarks.landmark]
                    
                    x_min, x_max = int(min(x_coords)), int(max(x_coords))
                    y_min, y_max = int(min(y_coords)), int(max(y_coords))
                    
                    # 扩展边界框
                    margin = 20
                    x_min = max(0, x_min - margin)
                    y_min = max(0, y_min - margin)
                    x_max = min(w, x_max + margin)
                    y_max = min(h, y_max + margin)
                    
                    # 提取手部区域
                    hand_region = frame[y_min:y_max, x_min:x_max]
                    if hand_region.size > 0:
                        hand_regions.append(hand_region)
            
        except Exception as e:
            self.logger.error(f"手部检测失败: {e}")
            # 降级到使用整个图像
            hand_regions.append(frame)
        
        return hand_regions
    
    def _recognize_gesture(self, hand_region: np.ndarray) -> Optional[Dict[str, Any]]:
        """识别单个手部区域的手势
        
        Args:
            hand_region: 手部区域图像
            
        Returns:
            手势识别结果
        """
        try:
            # 使用昇腾推理引擎进行推理
            inference_result = self.inference_engine.inference(hand_region)
            
            # 解析推理结果
            if len(inference_result) != len(self.gesture_classes):
                self.logger.warning(f"推理结果维度不匹配: {len(inference_result)} vs {len(self.gesture_classes)}")
                return None
            
            # 找到最高置信度的手势
            max_confidence_idx = np.argmax(inference_result)
            max_confidence = float(inference_result[max_confidence_idx])
            predicted_gesture = self.gesture_classes[max_confidence_idx]
            
            return {
                'gesture': predicted_gesture,
                'confidence': max_confidence,
                'probabilities': inference_result.tolist(),
                'hand_region': hand_region
            }
            
        except Exception as e:
            self.logger.error(f"手势识别失败: {e}")
            return None
    
    def _merge_gesture_results(self, gesture_results: List[Dict[str, Any]], 
                              hand_regions: List[np.ndarray], 
                              processed_frame: np.ndarray) -> Dict[str, Any]:
        """合并多个手部的识别结果
        
        Args:
            gesture_results: 手势识别结果列表
            hand_regions: 手部区域列表
            processed_frame: 处理后的图像
            
        Returns:
            合并后的识别结果
        """
        if not gesture_results:
            return {
                'gesture': 'rest',
                'confidence': 1.0,
                'timestamp': time.time(),
                'hand_regions': hand_regions,
                'processed_frame': processed_frame
            }
        
        # 选择置信度最高的结果
        best_result = max(gesture_results, key=lambda x: x['confidence'])
        
        return {
            'gesture': best_result['gesture'],
            'confidence': best_result['confidence'],
            'timestamp': time.time(),
            'hand_regions': hand_regions,
            'processed_frame': processed_frame,
            'all_results': gesture_results
        }
    
    def _apply_temporal_smoothing(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """应用时间平滑
        
        Args:
            result: 当前识别结果
            
        Returns:
            平滑后的结果
        """
        current_gesture = result['gesture']
        current_confidence = result['confidence']
        
        # 添加到历史记录
        self.gesture_history.append(current_gesture)
        self.confidence_history.append(current_confidence)
        
        # 如果置信度低于阈值，使用历史信息
        if current_confidence < self.confidence_threshold:
            if len(self.gesture_history) > 1:
                # 使用最近的高置信度手势
                for i in range(len(self.gesture_history) - 2, -1, -1):
                    if self.confidence_history[i] >= self.confidence_threshold:
                        result['gesture'] = self.gesture_history[i]
                        result['confidence'] = self.confidence_history[i] * self.smoothing_factor
                        break
        
        # 手势稳定性检查
        if len(self.gesture_history) >= 3:
            recent_gestures = list(self.gesture_history)[-3:]
            if len(set(recent_gestures)) == 1:  # 连续3次相同手势
                result['confidence'] = min(1.0, result['confidence'] * 1.2)  # 提升置信度
        
        return result
    
    def _update_state(self, result: Dict[str, Any]):
        """更新当前状态
        
        Args:
            result: 识别结果
        """
        with self._lock:
            self.current_gesture = result['gesture']
            self.current_confidence = result['confidence']
            self.last_detection_time = result['timestamp']
            
            # 将结果放入队列
            try:
                self._result_queue.put_nowait(result)
            except queue.Full:
                # 队列满时移除最老的结果
                try:
                    self._result_queue.get_nowait()
                    self._result_queue.put_nowait(result)
                except queue.Empty:
                    pass
    
    def get_latest_result(self) -> Optional[Dict[str, Any]]:
        """获取最新的识别结果
        
        Returns:
            最新的识别结果，如果没有则返回None
        """
        try:
            return self._result_queue.get_nowait()
        except queue.Empty:
            return None
    
    def get_current_gesture(self) -> Tuple[str, float]:
        """获取当前手势和置信度
        
        Returns:
            (手势名称, 置信度)
        """
        with self._lock:
            return self.current_gesture, self.current_confidence
    
    def set_roi(self, x: int, y: int, width: int, height: int):
        """设置感兴趣区域
        
        Args:
            x: 左上角x坐标
            y: 左上角y坐标
            width: 宽度
            height: 高度
        """
        self.roi_coords = (x, y, width, height)
        self.logger.info(f"设置ROI: ({x}, {y}, {width}, {height})")
    
    def clear_roi(self):
        """清除感兴趣区域"""
        self.roi_coords = None
        self.logger.info("清除ROI")
    
    def reset_background(self):
        """重置背景模型"""
        if self.background_subtractor:
            self.background_subtractor = cv2.createBackgroundSubtractorMOG2(
                detectShadows=True,
                varThreshold=50
            )
            self.logger.info("背景模型已重置")
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息
        
        Returns:
            性能统计字典
        """
        avg_time = (self.total_detection_time / self.detection_count 
                   if self.detection_count > 0 else 0.0)
        
        return {
            'detection_count': self.detection_count,
            'total_time': self.total_detection_time,
            'average_time': avg_time,
            'fps': 1.0 / avg_time if avg_time > 0 else 0.0,
            'gesture_history': list(self.gesture_history),
            'confidence_history': list(self.confidence_history)
        }
    
    def reset_performance_stats(self):
        """重置性能统计"""
        self.detection_count = 0
        self.total_detection_time = 0.0
        self.gesture_history.clear()
        self.confidence_history.clear()
        self.logger.info("手势识别性能统计已重置")
    
    def cleanup(self):
        """清理资源"""
        if self.hands_detector:
            self.hands_detector.close()
        
        # 清空队列
        while not self._frame_queue.empty():
            try:
                self._frame_queue.get_nowait()
            except queue.Empty:
                break
        
        while not self._result_queue.empty():
            try:
                self._result_queue.get_nowait()
            except queue.Empty:
                break
        
        self.logger.info("手势识别器资源清理完成")
    
    def __del__(self):
        """析构函数"""
        self.cleanup()