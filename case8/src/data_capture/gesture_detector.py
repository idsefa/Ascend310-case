#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势检测模块
使用MediaPipe进行手部关键点检测和手势预处理
"""

import cv2
import numpy as np
import mediapipe as mp
from typing import List, Dict, Optional, Tuple
import logging
import math

class HandLandmarkDetector:
    """手部关键点检测器"""
    
    def __init__(self, 
                 static_image_mode: bool = False,
                 max_num_hands: int = 2,
                 model_complexity: int = 1,
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        """
        初始化手部关键点检测器
        
        Args:
            static_image_mode: 是否为静态图像模式
            max_num_hands: 最大检测手数
            model_complexity: 模型复杂度 (0, 1)
            min_detection_confidence: 最小检测置信度
            min_tracking_confidence: 最小跟踪置信度
        """
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        self.hands = self.mp_hands.Hands(
            static_image_mode=static_image_mode,
            max_num_hands=max_num_hands,
            model_complexity=model_complexity,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence
        )
        
        self.logger = logging.getLogger(__name__)
        
        # 手部关键点名称映射
        self.landmark_names = [
            'WRIST', 'THUMB_CMC', 'THUMB_MCP', 'THUMB_IP', 'THUMB_TIP',
            'INDEX_FINGER_MCP', 'INDEX_FINGER_PIP', 'INDEX_FINGER_DIP', 'INDEX_FINGER_TIP',
            'MIDDLE_FINGER_MCP', 'MIDDLE_FINGER_PIP', 'MIDDLE_FINGER_DIP', 'MIDDLE_FINGER_TIP',
            'RING_FINGER_MCP', 'RING_FINGER_PIP', 'RING_FINGER_DIP', 'RING_FINGER_TIP',
            'PINKY_MCP', 'PINKY_PIP', 'PINKY_DIP', 'PINKY_TIP'
        ]
    
    def detect_hands(self, image: np.ndarray) -> Dict:
        """
        检测手部关键点
        
        Args:
            image: 输入图像 (RGB格式)
            
        Returns:
            Dict: 检测结果，包含关键点坐标和置信度
        """
        try:
            # 转换为RGB格式
            if len(image.shape) == 3 and image.shape[2] == 3:
                rgb_image = image
            else:
                rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # 检测手部
            results = self.hands.process(rgb_image)
            
            hands_data = []
            if results.multi_hand_landmarks:
                for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                    # 获取手部标签 (Left/Right)
                    hand_label = results.multi_handedness[idx].classification[0].label
                    hand_score = results.multi_handedness[idx].classification[0].score
                    
                    # 提取关键点坐标
                    landmarks = []
                    for landmark in hand_landmarks.landmark:
                        landmarks.append({
                            'x': landmark.x,
                            'y': landmark.y,
                            'z': landmark.z
                        })
                    
                    hands_data.append({
                        'label': hand_label,
                        'score': hand_score,
                        'landmarks': landmarks,
                        'raw_landmarks': hand_landmarks
                    })
            
            return {
                'hands': hands_data,
                'image_shape': image.shape
            }
            
        except Exception as e:
            self.logger.error(f"手部检测失败: {e}")
            return {'hands': [], 'image_shape': image.shape}
    
    def draw_landmarks(self, image: np.ndarray, hands_data: Dict) -> np.ndarray:
        """
        在图像上绘制手部关键点
        
        Args:
            image: 输入图像
            hands_data: 手部检测数据
            
        Returns:
            np.ndarray: 绘制关键点后的图像
        """
        try:
            annotated_image = image.copy()
            
            for hand_data in hands_data['hands']:
                if 'raw_landmarks' in hand_data:
                    self.mp_drawing.draw_landmarks(
                        annotated_image,
                        hand_data['raw_landmarks'],
                        self.mp_hands.HAND_CONNECTIONS,
                        self.mp_drawing_styles.get_default_hand_landmarks_style(),
                        self.mp_drawing_styles.get_default_hand_connections_style()
                    )
            
            return annotated_image
            
        except Exception as e:
            self.logger.error(f"绘制关键点失败: {e}")
            return image
    
    def get_hand_bbox(self, landmarks: List[Dict]) -> Tuple[int, int, int, int]:
        """
        获取手部边界框
        
        Args:
            landmarks: 手部关键点列表
            
        Returns:
            Tuple: (x_min, y_min, x_max, y_max)
        """
        if not landmarks:
            return (0, 0, 0, 0)
        
        x_coords = [lm['x'] for lm in landmarks]
        y_coords = [lm['y'] for lm in landmarks]
        
        return (
            min(x_coords), min(y_coords),
            max(x_coords), max(y_coords)
        )
    
    def normalize_landmarks(self, landmarks: List[Dict]) -> np.ndarray:
        """
        归一化手部关键点
        
        Args:
            landmarks: 手部关键点列表
            
        Returns:
            np.ndarray: 归一化后的关键点数组 (21, 3)
        """
        if not landmarks or len(landmarks) != 21:
            return np.zeros((21, 3))
        
        # 转换为numpy数组
        points = np.array([[lm['x'], lm['y'], lm['z']] for lm in landmarks])
        
        # 以手腕为原点进行归一化
        wrist = points[0]  # 手腕关键点
        normalized_points = points - wrist
        
        # 计算手部尺度
        distances = np.linalg.norm(normalized_points[1:], axis=1)
        scale = np.max(distances)
        
        if scale > 0:
            normalized_points = normalized_points / scale
        
        return normalized_points

class GestureFeatureExtractor:
    """手势特征提取器"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def extract_finger_angles(self, landmarks: np.ndarray) -> Dict[str, float]:
        """
        提取手指角度特征
        
        Args:
            landmarks: 归一化的手部关键点 (21, 3)
            
        Returns:
            Dict: 各手指的角度特征
        """
        try:
            angles = {}
            
            # 定义手指关键点索引
            finger_indices = {
                'thumb': [1, 2, 3, 4],
                'index': [5, 6, 7, 8],
                'middle': [9, 10, 11, 12],
                'ring': [13, 14, 15, 16],
                'pinky': [17, 18, 19, 20]
            }
            
            for finger_name, indices in finger_indices.items():
                finger_angles = []
                
                # 计算相邻关节之间的角度
                for i in range(len(indices) - 2):
                    p1 = landmarks[indices[i]]
                    p2 = landmarks[indices[i + 1]]
                    p3 = landmarks[indices[i + 2]]
                    
                    # 计算向量
                    v1 = p1 - p2
                    v2 = p3 - p2
                    
                    # 计算角度
                    cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-8)
                    angle = np.arccos(np.clip(cos_angle, -1.0, 1.0))
                    finger_angles.append(np.degrees(angle))
                
                angles[finger_name] = finger_angles
            
            return angles
            
        except Exception as e:
            self.logger.error(f"提取手指角度失败: {e}")
            return {}
    
    def extract_finger_distances(self, landmarks: np.ndarray) -> Dict[str, float]:
        """
        提取手指间距离特征
        
        Args:
            landmarks: 归一化的手部关键点 (21, 3)
            
        Returns:
            Dict: 手指间距离特征
        """
        try:
            distances = {}
            
            # 手指尖端索引
            fingertips = {
                'thumb': 4,
                'index': 8,
                'middle': 12,
                'ring': 16,
                'pinky': 20
            }
            
            # 计算手指尖端之间的距离
            finger_names = list(fingertips.keys())
            for i in range(len(finger_names)):
                for j in range(i + 1, len(finger_names)):
                    name1, name2 = finger_names[i], finger_names[j]
                    idx1, idx2 = fingertips[name1], fingertips[name2]
                    
                    dist = np.linalg.norm(landmarks[idx1] - landmarks[idx2])
                    distances[f"{name1}_{name2}"] = dist
            
            # 计算手指到手腕的距离
            wrist = landmarks[0]
            for name, idx in fingertips.items():
                dist = np.linalg.norm(landmarks[idx] - wrist)
                distances[f"{name}_wrist"] = dist
            
            return distances
            
        except Exception as e:
            self.logger.error(f"提取手指距离失败: {e}")
            return {}
    
    def extract_hand_orientation(self, landmarks: np.ndarray) -> Dict[str, float]:
        """
        提取手部方向特征
        
        Args:
            landmarks: 归一化的手部关键点 (21, 3)
            
        Returns:
            Dict: 手部方向特征
        """
        try:
            # 计算手掌平面法向量
            wrist = landmarks[0]
            index_mcp = landmarks[5]
            pinky_mcp = landmarks[17]
            
            # 计算两个向量
            v1 = index_mcp - wrist
            v2 = pinky_mcp - wrist
            
            # 计算法向量
            normal = np.cross(v1, v2)
            normal = normal / (np.linalg.norm(normal) + 1e-8)
            
            # 计算手部倾斜角度
            pitch = np.arcsin(normal[1])  # 俯仰角
            yaw = np.arctan2(normal[0], normal[2])  # 偏航角
            
            return {
                'pitch': np.degrees(pitch),
                'yaw': np.degrees(yaw),
                'normal_x': normal[0],
                'normal_y': normal[1],
                'normal_z': normal[2]
            }
            
        except Exception as e:
            self.logger.error(f"提取手部方向失败: {e}")
            return {}
    
    def extract_all_features(self, landmarks: np.ndarray) -> Dict:
        """
        提取所有手势特征
        
        Args:
            landmarks: 归一化的手部关键点 (21, 3)
            
        Returns:
            Dict: 所有特征的字典
        """
        features = {
            'angles': self.extract_finger_angles(landmarks),
            'distances': self.extract_finger_distances(landmarks),
            'orientation': self.extract_hand_orientation(landmarks),
            'landmarks_flat': landmarks.flatten().tolist()
        }
        
        return features

class GestureDetector:
    """手势检测器主类"""
    
    def __init__(self):
        self.hand_detector = HandLandmarkDetector()
        self.feature_extractor = GestureFeatureExtractor()
        self.logger = logging.getLogger(__name__)
    
    def detect_gesture(self, image: np.ndarray) -> Dict:
        """
        检测手势
        
        Args:
            image: 输入图像
            
        Returns:
            Dict: 手势检测结果
        """
        try:
            # 检测手部关键点
            hands_data = self.hand_detector.detect_hands(image)
            
            gesture_results = []
            for hand_data in hands_data['hands']:
                # 归一化关键点
                normalized_landmarks = self.hand_detector.normalize_landmarks(
                    hand_data['landmarks']
                )
                
                # 提取特征
                features = self.feature_extractor.extract_all_features(
                    normalized_landmarks
                )
                
                gesture_results.append({
                    'hand_label': hand_data['label'],
                    'hand_score': hand_data['score'],
                    'landmarks': hand_data['landmarks'],
                    'normalized_landmarks': normalized_landmarks,
                    'features': features
                })
            
            return {
                'gestures': gesture_results,
                'hands_data': hands_data
            }
            
        except Exception as e:
            self.logger.error(f"手势检测失败: {e}")
            return {'gestures': [], 'hands_data': {'hands': []}}
    
    def draw_detection_results(self, image: np.ndarray, detection_results: Dict) -> np.ndarray:
        """
        绘制检测结果
        
        Args:
            image: 输入图像
            detection_results: 检测结果
            
        Returns:
            np.ndarray: 绘制结果后的图像
        """
        return self.hand_detector.draw_landmarks(
            image, detection_results['hands_data']
        )

if __name__ == "__main__":
    # 测试代码
    import time
    
    logging.basicConfig(level=logging.INFO)
    
    detector = GestureDetector()
    cap = cv2.VideoCapture(0)
    
    print("手势检测测试，按 'q' 退出")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        # 转换为RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # 检测手势
        results = detector.detect_gesture(rgb_frame)
        
        # 绘制结果
        annotated_frame = detector.draw_detection_results(frame, results)
        
        # 显示结果
        cv2.imshow('Gesture Detection', annotated_frame)
        
        # 打印检测到的手势数量
        if results['gestures']:
            print(f"检测到 {len(results['gestures'])} 个手势")
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()