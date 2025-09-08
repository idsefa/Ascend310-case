#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实时推理模块
实现手势识别的实时处理和结果输出
"""

import numpy as np
import cv2
import time
import threading
import queue
from typing import Dict, List, Optional, Callable, Any
import logging
from collections import deque
import json
from pathlib import Path

from .ascend_engine import InferenceManager
from ..data_capture.camera_capture import CameraCapture
from ..data_capture.gesture_detector import GestureDetector

class FrameBuffer:
    """帧缓冲区"""
    
    def __init__(self, max_size: int = 30):
        """
        初始化帧缓冲区
        
        Args:
            max_size: 最大缓冲帧数
        """
        self.max_size = max_size
        self.buffer = deque(maxlen=max_size)
        self.lock = threading.Lock()
    
    def add_frame(self, frame_data: Dict):
        """添加帧数据"""
        with self.lock:
            self.buffer.append(frame_data)
    
    def get_sequence(self, length: int) -> Optional[List[Dict]]:
        """获取指定长度的序列"""
        with self.lock:
            if len(self.buffer) < length:
                return None
            return list(self.buffer)[-length:]
    
    def get_latest_frame(self) -> Optional[Dict]:
        """获取最新帧"""
        with self.lock:
            return self.buffer[-1] if self.buffer else None
    
    def clear(self):
        """清空缓冲区"""
        with self.lock:
            self.buffer.clear()
    
    def size(self) -> int:
        """获取缓冲区大小"""
        with self.lock:
            return len(self.buffer)

class GestureTracker:
    """手势跟踪器"""
    
    def __init__(self, 
                 confidence_threshold: float = 0.7,
                 stability_frames: int = 5):
        """
        初始化手势跟踪器
        
        Args:
            confidence_threshold: 置信度阈值
            stability_frames: 稳定性检查帧数
        """
        self.confidence_threshold = confidence_threshold
        self.stability_frames = stability_frames
        
        # 跟踪状态
        self.current_gesture = None
        self.gesture_history = deque(maxlen=stability_frames)
        self.gesture_start_time = None
        self.gesture_duration = 0
        
        self.logger = logging.getLogger(__name__)
    
    def update(self, prediction: Dict) -> Optional[Dict]:
        """
        更新手势跟踪状态
        
        Args:
            prediction: 预测结果
            
        Returns:
            Optional[Dict]: 稳定的手势结果
        """
        current_time = time.time()
        
        # 获取最终手势结果
        final_gesture = prediction.get('final_gesture')
        
        if not final_gesture or final_gesture['confidence'] < self.confidence_threshold:
            # 置信度不足，重置跟踪
            self._reset_tracking()
            return None
        
        gesture_name = final_gesture['name']
        
        # 添加到历史记录
        self.gesture_history.append({
            'name': gesture_name,
            'confidence': final_gesture['confidence'],
            'timestamp': current_time
        })
        
        # 检查手势稳定性
        if self._is_gesture_stable(gesture_name):
            if self.current_gesture != gesture_name:
                # 新手势开始
                self.current_gesture = gesture_name
                self.gesture_start_time = current_time
                self.gesture_duration = 0
                
                return {
                    'gesture': gesture_name,
                    'confidence': final_gesture['confidence'],
                    'status': 'start',
                    'duration': 0,
                    'timestamp': current_time
                }
            else:
                # 手势持续
                self.gesture_duration = current_time - self.gesture_start_time
                
                return {
                    'gesture': gesture_name,
                    'confidence': final_gesture['confidence'],
                    'status': 'continue',
                    'duration': self.gesture_duration,
                    'timestamp': current_time
                }
        
        return None
    
    def _is_gesture_stable(self, gesture_name: str) -> bool:
        """检查手势是否稳定"""
        if len(self.gesture_history) < self.stability_frames:
            return False
        
        # 检查最近几帧是否都是同一个手势
        recent_gestures = [item['name'] for item in list(self.gesture_history)[-self.stability_frames:]]
        return all(name == gesture_name for name in recent_gestures)
    
    def _reset_tracking(self):
        """重置跟踪状态"""
        if self.current_gesture is not None:
            self.logger.debug(f"手势 {self.current_gesture} 结束，持续时间: {self.gesture_duration:.2f}s")
        
        self.current_gesture = None
        self.gesture_start_time = None
        self.gesture_duration = 0
        self.gesture_history.clear()
    
    def get_current_gesture(self) -> Optional[Dict]:
        """获取当前手势状态"""
        if self.current_gesture is None:
            return None
        
        return {
            'gesture': self.current_gesture,
            'duration': time.time() - self.gesture_start_time if self.gesture_start_time else 0,
            'start_time': self.gesture_start_time
        }

class RealtimeInference:
    """实时推理系统"""
    
    def __init__(self,
                 model_path: str,
                 camera_id: int = 0,
                 sequence_length: int = 10,
                 fps_limit: int = 30,
                 confidence_threshold: float = 0.7):
        """
        初始化实时推理系统
        
        Args:
            model_path: 模型文件路径
            camera_id: 摄像头ID
            sequence_length: 序列长度
            fps_limit: FPS限制
            confidence_threshold: 置信度阈值
        """
        self.model_path = model_path
        self.camera_id = camera_id
        self.sequence_length = sequence_length
        self.fps_limit = fps_limit
        self.confidence_threshold = confidence_threshold
        
        self.logger = logging.getLogger(__name__)
        
        # 组件初始化
        self.camera = None
        self.gesture_detector = None
        self.inference_manager = None
        self.gesture_tracker = None
        
        # 缓冲区和队列
        self.frame_buffer = FrameBuffer(max_size=sequence_length * 2)
        self.result_queue = queue.Queue(maxsize=100)
        
        # 线程控制
        self.running = False
        self.capture_thread = None
        self.inference_thread = None
        
        # 性能统计
        self.fps_counter = 0
        self.fps_start_time = time.time()
        self.current_fps = 0
        
        # 回调函数
        self.result_callbacks = []
        
        self._initialize()
    
    def _initialize(self):
        """初始化系统组件"""
        try:
            # 初始化摄像头
            self.camera = CameraCapture(
                camera_id=self.camera_id,
                width=640,
                height=480,
                fps=self.fps_limit
            )
            
            # 初始化手势检测器
            self.gesture_detector = GestureDetector()
            
            # 初始化推理管理器
            self.inference_manager = InferenceManager(self.model_path)
            
            # 初始化手势跟踪器
            self.gesture_tracker = GestureTracker(
                confidence_threshold=self.confidence_threshold
            )
            
            self.logger.info("实时推理系统初始化成功")
            
        except Exception as e:
            self.logger.error(f"实时推理系统初始化失败: {e}")
            raise
    
    def add_result_callback(self, callback: Callable[[Dict], None]):
        """添加结果回调函数"""
        self.result_callbacks.append(callback)
    
    def remove_result_callback(self, callback: Callable[[Dict], None]):
        """移除结果回调函数"""
        if callback in self.result_callbacks:
            self.result_callbacks.remove(callback)
    
    def _capture_loop(self):
        """摄像头捕获循环"""
        frame_interval = 1.0 / self.fps_limit
        last_frame_time = 0
        
        while self.running:
            try:
                current_time = time.time()
                
                # 控制帧率
                if current_time - last_frame_time < frame_interval:
                    time.sleep(0.001)  # 短暂休眠
                    continue
                
                # 捕获帧
                frame = self.camera.capture_frame()
                if frame is None:
                    continue
                
                # 检测手势
                detection_result = self.gesture_detector.detect_gesture(frame)
                
                if detection_result['hands_detected']:
                    # 添加到缓冲区
                    frame_data = {
                        'timestamp': current_time,
                        'landmarks': detection_result['landmarks'][0],  # 使用第一只手
                        'frame': frame,
                        'hand_bbox': detection_result['hand_bboxes'][0] if detection_result['hand_bboxes'] else None
                    }
                    
                    self.frame_buffer.add_frame(frame_data)
                
                last_frame_time = current_time
                
                # 更新FPS计数
                self._update_fps()
                
            except Exception as e:
                self.logger.error(f"捕获循环错误: {e}")
                time.sleep(0.1)
    
    def _inference_loop(self):
        """推理循环"""
        while self.running:
            try:
                # 检查是否有足够的帧数据
                if self.frame_buffer.size() < self.sequence_length:
                    time.sleep(0.01)
                    continue
                
                # 获取序列数据
                sequence_data = self.frame_buffer.get_sequence(self.sequence_length)
                if sequence_data is None:
                    continue
                
                # 提取关键点序列
                landmarks_sequence = np.array([
                    frame['landmarks'] for frame in sequence_data
                ])
                
                # 执行推理
                prediction = self.inference_manager.predict_gesture(
                    landmarks_sequence,
                    sequence_length=self.sequence_length
                )
                
                # 更新手势跟踪
                tracked_result = self.gesture_tracker.update(prediction)
                
                # 准备结果数据
                result_data = {
                    'timestamp': time.time(),
                    'prediction': prediction,
                    'tracked_gesture': tracked_result,
                    'current_gesture': self.gesture_tracker.get_current_gesture(),
                    'fps': self.current_fps,
                    'frame': sequence_data[-1]['frame'],  # 最新帧
                    'hand_bbox': sequence_data[-1]['hand_bbox']
                }
                
                # 添加到结果队列
                try:
                    self.result_queue.put_nowait(result_data)
                except queue.Full:
                    # 队列满了，丢弃最旧的结果
                    try:
                        self.result_queue.get_nowait()
                        self.result_queue.put_nowait(result_data)
                    except queue.Empty:
                        pass
                
                # 调用回调函数
                for callback in self.result_callbacks:
                    try:
                        callback(result_data)
                    except Exception as e:
                        self.logger.error(f"回调函数执行失败: {e}")
                
                # 控制推理频率
                time.sleep(0.01)
                
            except Exception as e:
                self.logger.error(f"推理循环错误: {e}")
                time.sleep(0.1)
    
    def _update_fps(self):
        """更新FPS计数"""
        self.fps_counter += 1
        current_time = time.time()
        
        if current_time - self.fps_start_time >= 1.0:
            self.current_fps = self.fps_counter / (current_time - self.fps_start_time)
            self.fps_counter = 0
            self.fps_start_time = current_time
    
    def start(self):
        """启动实时推理"""
        if self.running:
            self.logger.warning("实时推理已在运行")
            return
        
        try:
            self.running = True
            
            # 启动摄像头
            self.camera.start()
            
            # 启动线程
            self.capture_thread = threading.Thread(
                target=self._capture_loop,
                name="CaptureThread"
            )
            self.inference_thread = threading.Thread(
                target=self._inference_loop,
                name="InferenceThread"
            )
            
            self.capture_thread.start()
            self.inference_thread.start()
            
            self.logger.info("实时推理系统已启动")
            
        except Exception as e:
            self.logger.error(f"启动实时推理失败: {e}")
            self.stop()
            raise
    
    def stop(self):
        """停止实时推理"""
        if not self.running:
            return
        
        self.logger.info("正在停止实时推理系统...")
        
        self.running = False
        
        # 等待线程结束
        if self.capture_thread and self.capture_thread.is_alive():
            self.capture_thread.join(timeout=2.0)
        
        if self.inference_thread and self.inference_thread.is_alive():
            self.inference_thread.join(timeout=2.0)
        
        # 停止摄像头
        if self.camera:
            self.camera.stop()
        
        # 清空缓冲区和队列
        self.frame_buffer.clear()
        while not self.result_queue.empty():
            try:
                self.result_queue.get_nowait()
            except queue.Empty:
                break
        
        self.logger.info("实时推理系统已停止")
    
    def get_latest_result(self) -> Optional[Dict]:
        """获取最新的推理结果"""
        try:
            return self.result_queue.get_nowait()
        except queue.Empty:
            return None
    
    def get_system_status(self) -> Dict:
        """获取系统状态"""
        return {
            'running': self.running,
            'fps': self.current_fps,
            'buffer_size': self.frame_buffer.size(),
            'result_queue_size': self.result_queue.qsize(),
            'current_gesture': self.gesture_tracker.get_current_gesture(),
            'model_info': self.inference_manager.get_model_info() if self.inference_manager else {},
            'camera_status': self.camera.is_running() if self.camera else False
        }
    
    def save_result_log(self, filepath: str, duration: float = 60.0):
        """保存结果日志"""
        results = []
        start_time = time.time()
        
        self.logger.info(f"开始记录结果日志，持续时间: {duration}秒")
        
        while time.time() - start_time < duration and self.running:
            result = self.get_latest_result()
            if result:
                # 移除不可序列化的数据
                log_result = {
                    'timestamp': result['timestamp'],
                    'prediction': result['prediction'],
                    'tracked_gesture': result['tracked_gesture'],
                    'current_gesture': result['current_gesture'],
                    'fps': result['fps']
                }
                results.append(log_result)
            
            time.sleep(0.1)
        
        # 保存到文件
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"结果日志已保存到: {filepath}")
            
        except Exception as e:
            self.logger.error(f"保存结果日志失败: {e}")
    
    def cleanup(self):
        """清理资源"""
        self.stop()
        
        if self.inference_manager:
            self.inference_manager.cleanup()
        
        if self.camera:
            self.camera.cleanup()
    
    def __del__(self):
        """析构函数"""
        self.cleanup()

class RealtimeVisualizer:
    """实时可视化器"""
    
    def __init__(self, window_name: str = "Gesture Recognition"):
        """
        初始化可视化器
        
        Args:
            window_name: 窗口名称
        """
        self.window_name = window_name
        self.logger = logging.getLogger(__name__)
        
        # 颜色定义
        self.colors = {
            'green': (0, 255, 0),
            'red': (0, 0, 255),
            'blue': (255, 0, 0),
            'yellow': (0, 255, 255),
            'white': (255, 255, 255),
            'black': (0, 0, 0)
        }
    
    def draw_landmarks(self, frame: np.ndarray, landmarks: np.ndarray, bbox: Optional[List] = None) -> np.ndarray:
        """绘制手部关键点"""
        if landmarks is None:
            return frame
        
        frame_copy = frame.copy()
        h, w = frame.shape[:2]
        
        # 绘制边界框
        if bbox is not None:
            x1, y1, x2, y2 = bbox
            cv2.rectangle(frame_copy, (x1, y1), (x2, y2), self.colors['green'], 2)
        
        # 绘制关键点
        if landmarks.shape == (21, 3):  # 确保是正确的形状
            for i, (x, y, z) in enumerate(landmarks):
                # 转换为像素坐标
                px, py = int(x * w), int(y * h)
                
                # 绘制关键点
                cv2.circle(frame_copy, (px, py), 3, self.colors['red'], -1)
                
                # 绘制关键点编号
                cv2.putText(frame_copy, str(i), (px + 5, py - 5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.3, self.colors['white'], 1)
        
        return frame_copy
    
    def draw_gesture_info(self, frame: np.ndarray, result_data: Dict) -> np.ndarray:
        """绘制手势信息"""
        frame_copy = frame.copy()
        h, w = frame.shape[:2]
        
        # 绘制背景
        overlay = frame_copy.copy()
        cv2.rectangle(overlay, (10, 10), (w - 10, 150), self.colors['black'], -1)
        cv2.addWeighted(overlay, 0.7, frame_copy, 0.3, 0, frame_copy)
        
        y_offset = 30
        
        # 绘制FPS
        fps_text = f"FPS: {result_data.get('fps', 0):.1f}"
        cv2.putText(frame_copy, fps_text, (20, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.colors['green'], 2)
        y_offset += 25
        
        # 绘制当前手势
        current_gesture = result_data.get('current_gesture')
        if current_gesture:
            gesture_text = f"Gesture: {current_gesture['gesture']}"
            duration_text = f"Duration: {current_gesture['duration']:.1f}s"
            
            cv2.putText(frame_copy, gesture_text, (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.colors['yellow'], 2)
            y_offset += 25
            
            cv2.putText(frame_copy, duration_text, (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.colors['yellow'], 2)
            y_offset += 25
        
        # 绘制预测结果
        prediction = result_data.get('prediction', {})
        if 'final_gesture' in prediction:
            final_gesture = prediction['final_gesture']
            pred_text = f"Prediction: {final_gesture['name']} ({final_gesture['confidence']:.2f})"
            
            cv2.putText(frame_copy, pred_text, (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.colors['blue'], 2)
        
        return frame_copy
    
    def show_result(self, result_data: Dict) -> bool:
        """
        显示推理结果
        
        Args:
            result_data: 结果数据
            
        Returns:
            bool: 是否继续显示（False表示用户要求退出）
        """
        try:
            frame = result_data.get('frame')
            if frame is None:
                return True
            
            # 获取最新帧数据
            landmarks = None
            bbox = result_data.get('hand_bbox')
            
            # 从预测结果中获取关键点（如果有的话）
            # 这里需要根据实际的数据结构调整
            
            # 绘制关键点
            if landmarks is not None:
                frame = self.draw_landmarks(frame, landmarks, bbox)
            
            # 绘制手势信息
            frame = self.draw_gesture_info(frame, result_data)
            
            # 显示帧
            cv2.imshow(self.window_name, frame)
            
            # 检查按键
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q') or key == 27:  # 'q' 或 ESC 键退出
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"显示结果失败: {e}")
            return True
    
    def cleanup(self):
        """清理资源"""
        cv2.destroyAllWindows()

if __name__ == "__main__":
    # 测试实时推理系统
    logging.basicConfig(level=logging.INFO)
    
    model_path = "models/gesture_model.onnx"
    
    if not Path(model_path).exists():
        print(f"模型文件不存在: {model_path}")
        print("请先训练模型并转换为ONNX格式")
        exit(1)
    
    # 创建实时推理系统
    realtime_system = RealtimeInference(
        model_path=model_path,
        camera_id=0,
        sequence_length=10,
        fps_limit=30,
        confidence_threshold=0.7
    )
    
    # 创建可视化器
    visualizer = RealtimeVisualizer()
    
    # 添加可视化回调
    def visualization_callback(result_data):
        if not visualizer.show_result(result_data):
            realtime_system.stop()
    
    realtime_system.add_result_callback(visualization_callback)
    
    try:
        print("启动实时手势识别系统...")
        print("按 'q' 或 ESC 键退出")
        
        realtime_system.start()
        
        # 主循环
        while realtime_system.running:
            time.sleep(0.1)
            
            # 打印系统状态
            status = realtime_system.get_system_status()
            if status['current_gesture']:
                print(f"当前手势: {status['current_gesture']['gesture']}, "
                      f"持续时间: {status['current_gesture']['duration']:.1f}s, "
                      f"FPS: {status['fps']:.1f}")
    
    except KeyboardInterrupt:
        print("\n用户中断")
    
    except Exception as e:
        print(f"运行错误: {e}")
    
    finally:
        print("正在清理资源...")
        realtime_system.cleanup()
        visualizer.cleanup()
        print("系统已退出")