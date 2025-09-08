#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人脸识别模型模块
基于深度学习的人脸检测、识别和特征提取
"""

import cv2
import numpy as np
import torch
import torch.nn as nn
from typing import List, Tuple, Dict, Optional
from pathlib import Path
import face_recognition
from mtcnn import MTCNN
from loguru import logger
import pickle

class FaceRecognitionModel:
    """
    人脸识别模型类
    集成人脸检测、特征提取和识别功能
    """
    
    def __init__(self, config: Dict):
        """
        初始化人脸识别模型
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.face_config = config.get('ai_models', {}).get('face_recognition', {})
        self.threshold = self.face_config.get('threshold', 0.6)
        self.max_faces = self.face_config.get('max_faces', 50)
        
        # 初始化人脸检测器
        self.detector = MTCNN(
            min_face_size=20,
            thresholds=[0.6, 0.7, 0.7],
            factor=0.709,
            post_process=True,
            device='cuda' if torch.cuda.is_available() else 'cpu'
        )
        
        # 人脸编码数据库
        self.known_face_encodings = []
        self.known_face_names = []
        self.face_database_path = Path(self.face_config.get('model_path', './ai_models/face_recognition/')) / 'face_database.pkl'
        
        # 加载已知人脸数据库
        self._load_face_database()
        
        logger.info("人脸识别模型初始化完成")
    
    def detect_faces(self, image: np.ndarray) -> List[Dict]:
        """
        检测图像中的人脸
        
        Args:
            image: 输入图像 (BGR格式)
        
        Returns:
            人脸检测结果列表
        """
        try:
            # 转换为RGB格式
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # 使用MTCNN检测人脸
            detections = self.detector.detect_faces(rgb_image)
            
            faces = []
            for detection in detections:
                if detection['confidence'] > 0.9:  # 置信度阈值
                    box = detection['box']
                    keypoints = detection['keypoints']
                    
                    face_info = {
                        'bbox': [box[0], box[1], box[0] + box[2], box[1] + box[3]],  # [x1, y1, x2, y2]
                        'confidence': detection['confidence'],
                        'keypoints': keypoints,
                        'landmarks': [
                            keypoints['left_eye'],
                            keypoints['right_eye'],
                            keypoints['nose'],
                            keypoints['mouth_left'],
                            keypoints['mouth_right']
                        ]
                    }
                    faces.append(face_info)
            
            logger.debug(f"检测到 {len(faces)} 个人脸")
            return faces[:self.max_faces]  # 限制最大人脸数量
            
        except Exception as e:
            logger.error(f"人脸检测失败: {e}")
            return []
    
    def extract_face_encoding(self, image: np.ndarray, face_bbox: List[int]) -> Optional[np.ndarray]:
        """
        提取人脸特征编码
        
        Args:
            image: 输入图像
            face_bbox: 人脸边界框 [x1, y1, x2, y2]
        
        Returns:
            人脸特征编码向量
        """
        try:
            # 转换为RGB格式
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # 转换边界框格式为face_recognition库要求的格式 (top, right, bottom, left)
            x1, y1, x2, y2 = face_bbox
            face_location = (y1, x2, y2, x1)
            
            # 提取人脸编码
            encodings = face_recognition.face_encodings(rgb_image, [face_location])
            
            if encodings:
                return encodings[0]
            else:
                logger.warning("无法提取人脸编码")
                return None
                
        except Exception as e:
            logger.error(f"人脸编码提取失败: {e}")
            return None
    
    def recognize_face(self, face_encoding: np.ndarray) -> Tuple[str, float]:
        """
        识别人脸
        
        Args:
            face_encoding: 人脸特征编码
        
        Returns:
            (人脸标识, 相似度分数)
        """
        if not self.known_face_encodings:
            return "unknown", 0.0
        
        try:
            # 计算与已知人脸的距离
            distances = face_recognition.face_distance(self.known_face_encodings, face_encoding)
            
            # 找到最小距离
            min_distance_index = np.argmin(distances)
            min_distance = distances[min_distance_index]
            
            # 转换为相似度分数
            similarity = 1 - min_distance
            
            if similarity > self.threshold:
                return self.known_face_names[min_distance_index], similarity
            else:
                return "unknown", similarity
                
        except Exception as e:
            logger.error(f"人脸识别失败: {e}")
            return "unknown", 0.0
    
    def add_face_to_database(self, face_encoding: np.ndarray, person_name: str) -> bool:
        """
        添加人脸到数据库
        
        Args:
            face_encoding: 人脸特征编码
            person_name: 人员姓名
        
        Returns:
            是否添加成功
        """
        try:
            self.known_face_encodings.append(face_encoding)
            self.known_face_names.append(person_name)
            
            # 保存到文件
            self._save_face_database()
            
            logger.info(f"添加人脸到数据库: {person_name}")
            return True
            
        except Exception as e:
            logger.error(f"添加人脸到数据库失败: {e}")
            return False
    
    def process_image(self, image: np.ndarray) -> Dict:
        """
        处理图像，检测和识别所有人脸
        
        Args:
            image: 输入图像
        
        Returns:
            处理结果字典
        """
        result = {
            'faces': [],
            'face_count': 0,
            'recognized_faces': [],
            'unknown_faces': []
        }
        
        try:
            # 检测人脸
            faces = self.detect_faces(image)
            result['face_count'] = len(faces)
            
            for i, face in enumerate(faces):
                # 提取人脸编码
                encoding = self.extract_face_encoding(image, face['bbox'])
                
                if encoding is not None:
                    # 识别人脸
                    person_name, similarity = self.recognize_face(encoding)
                    
                    face_result = {
                        'face_id': i,
                        'bbox': face['bbox'],
                        'confidence': face['confidence'],
                        'keypoints': face['keypoints'],
                        'person_name': person_name,
                        'similarity': similarity,
                        'encoding': encoding.tolist()  # 转换为列表以便JSON序列化
                    }
                    
                    result['faces'].append(face_result)
                    
                    if person_name != "unknown":
                        result['recognized_faces'].append(face_result)
                    else:
                        result['unknown_faces'].append(face_result)
            
            logger.info(f"人脸处理完成: 检测到{result['face_count']}个人脸, 识别出{len(result['recognized_faces'])}个已知人脸")
            return result
            
        except Exception as e:
            logger.error(f"图像人脸处理失败: {e}")
            return result
    
    def _load_face_database(self):
        """
        加载人脸数据库
        """
        try:
            if self.face_database_path.exists():
                with open(self.face_database_path, 'rb') as f:
                    data = pickle.load(f)
                    self.known_face_encodings = data.get('encodings', [])
                    self.known_face_names = data.get('names', [])
                
                logger.info(f"加载人脸数据库: {len(self.known_face_encodings)} 个已知人脸")
            else:
                logger.info("人脸数据库文件不存在，创建新的数据库")
                self.face_database_path.parent.mkdir(parents=True, exist_ok=True)
                
        except Exception as e:
            logger.error(f"加载人脸数据库失败: {e}")
            self.known_face_encodings = []
            self.known_face_names = []
    
    def _save_face_database(self):
        """
        保存人脸数据库
        """
        try:
            data = {
                'encodings': self.known_face_encodings,
                'names': self.known_face_names
            }
            
            self.face_database_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.face_database_path, 'wb') as f:
                pickle.dump(data, f)
            
            logger.debug("人脸数据库保存成功")
            
        except Exception as e:
            logger.error(f"保存人脸数据库失败: {e}")
    
    def get_face_statistics(self) -> Dict:
        """
        获取人脸数据库统计信息
        
        Returns:
            统计信息字典
        """
        return {
            'total_known_faces': len(self.known_face_encodings),
            'known_persons': list(set(self.known_face_names)),
            'person_count': len(set(self.known_face_names)),
            'threshold': self.threshold,
            'max_faces': self.max_faces
        }