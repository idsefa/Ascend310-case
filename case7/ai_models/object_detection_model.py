#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
物体检测模型模块
基于YOLO的物体检测和分类功能
"""

import cv2
import numpy as np
import torch
import torchvision.transforms as transforms
from typing import List, Dict, Tuple, Optional
from pathlib import Path
from loguru import logger
import json

try:
    import ultralytics
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    logger.warning("YOLOv8未安装，将使用备用检测方法")

class ObjectDetectionModel:
    """
    物体检测模型类
    支持多种物体检测算法
    """
    
    def __init__(self, config: Dict):
        """
        初始化物体检测模型
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.object_config = config.get('ai_models', {}).get('object_detection', {})
        self.confidence_threshold = self.object_config.get('confidence', 0.5)
        self.iou_threshold = self.object_config.get('iou_threshold', 0.45)
        self.max_objects = self.object_config.get('max_objects', 100)
        self.model_path = self.object_config.get('model_path', './ai_models/object_detection/')
        
        # 设备配置
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        
        # 初始化模型
        self.model = None
        self.class_names = []
        self._load_model()
        
        # 加载类别标签
        self._load_class_names()
        
        logger.info(f"物体检测模型初始化完成，使用设备: {self.device}")
    
    def _load_model(self):
        """
        加载物体检测模型
        """
        try:
            if YOLO_AVAILABLE:
                # 使用YOLOv8
                model_file = Path(self.model_path) / 'yolov8n.pt'
                if not model_file.exists():
                    # 如果本地模型不存在，下载预训练模型
                    logger.info("下载YOLOv8预训练模型...")
                    self.model = YOLO('yolov8n.pt')
                    # 保存模型到指定路径
                    model_file.parent.mkdir(parents=True, exist_ok=True)
                    self.model.save(str(model_file))
                else:
                    self.model = YOLO(str(model_file))
                
                logger.info("YOLOv8模型加载成功")
            else:
                # 备用方案：使用OpenCV DNN
                self._load_opencv_dnn_model()
                
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            self._load_opencv_dnn_model()
    
    def _load_opencv_dnn_model(self):
        """
        加载OpenCV DNN模型作为备用方案
        """
        try:
            # 这里可以加载ONNX格式的YOLO模型
            model_file = Path(self.model_path) / 'yolo.onnx'
            if model_file.exists():
                self.model = cv2.dnn.readNetFromONNX(str(model_file))
                logger.info("OpenCV DNN模型加载成功")
            else:
                logger.warning("未找到可用的物体检测模型")
                self.model = None
                
        except Exception as e:
            logger.error(f"OpenCV DNN模型加载失败: {e}")
            self.model = None
    
    def _load_class_names(self):
        """
        加载类别名称
        """
        try:
            # COCO数据集的80个类别
            self.class_names = [
                'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck',
                'boat', 'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bench',
                'bird', 'cat', 'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra',
                'giraffe', 'backpack', 'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee',
                'skis', 'snowboard', 'sports ball', 'kite', 'baseball bat', 'baseball glove',
                'skateboard', 'surfboard', 'tennis racket', 'bottle', 'wine glass', 'cup',
                'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple', 'sandwich', 'orange',
                'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake', 'chair', 'couch',
                'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop', 'mouse',
                'remote', 'keyboard', 'cell phone', 'microwave', 'oven', 'toaster', 'sink',
                'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy bear', 'hair drier',
                'toothbrush'
            ]
            
            # 尝试从文件加载自定义类别名称
            class_file = Path(self.model_path) / 'classes.json'
            if class_file.exists():
                with open(class_file, 'r', encoding='utf-8') as f:
                    custom_classes = json.load(f)
                    if custom_classes:
                        self.class_names = custom_classes
                        logger.info(f"加载自定义类别名称: {len(self.class_names)} 个类别")
            
        except Exception as e:
            logger.error(f"加载类别名称失败: {e}")
    
    def detect_objects(self, image: np.ndarray) -> List[Dict]:
        """
        检测图像中的物体
        
        Args:
            image: 输入图像 (BGR格式)
        
        Returns:
            物体检测结果列表
        """
        if self.model is None:
            logger.warning("模型未加载，无法进行物体检测")
            return []
        
        try:
            if YOLO_AVAILABLE and hasattr(self.model, 'predict'):
                return self._detect_with_yolo(image)
            else:
                return self._detect_with_opencv(image)
                
        except Exception as e:
            logger.error(f"物体检测失败: {e}")
            return []
    
    def _detect_with_yolo(self, image: np.ndarray) -> List[Dict]:
        """
        使用YOLO模型进行检测
        
        Args:
            image: 输入图像
        
        Returns:
            检测结果列表
        """
        results = self.model.predict(
            image,
            conf=self.confidence_threshold,
            iou=self.iou_threshold,
            max_det=self.max_objects,
            verbose=False
        )
        
        detections = []
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                for box in boxes:
                    # 获取边界框坐标
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    confidence = box.conf[0].cpu().numpy()
                    class_id = int(box.cls[0].cpu().numpy())
                    
                    # 获取类别名称
                    class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"
                    
                    detection = {
                        'bbox': [int(x1), int(y1), int(x2), int(y2)],
                        'confidence': float(confidence),
                        'class_id': class_id,
                        'class_name': class_name,
                        'area': (x2 - x1) * (y2 - y1)
                    }
                    detections.append(detection)
        
        logger.debug(f"YOLO检测到 {len(detections)} 个物体")
        return detections
    
    def _detect_with_opencv(self, image: np.ndarray) -> List[Dict]:
        """
        使用OpenCV DNN进行检测
        
        Args:
            image: 输入图像
        
        Returns:
            检测结果列表
        """
        height, width = image.shape[:2]
        
        # 预处理图像
        blob = cv2.dnn.blobFromImage(
            image, 1/255.0, (640, 640), swapRB=True, crop=False
        )
        
        # 设置输入
        self.model.setInput(blob)
        
        # 前向传播
        outputs = self.model.forward()
        
        # 解析输出
        detections = []
        for output in outputs:
            for detection in output:
                scores = detection[5:]
                class_id = np.argmax(scores)
                confidence = scores[class_id]
                
                if confidence > self.confidence_threshold:
                    # 获取边界框
                    center_x = int(detection[0] * width)
                    center_y = int(detection[1] * height)
                    w = int(detection[2] * width)
                    h = int(detection[3] * height)
                    
                    x1 = int(center_x - w/2)
                    y1 = int(center_y - h/2)
                    x2 = int(center_x + w/2)
                    y2 = int(center_y + h/2)
                    
                    class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"
                    
                    detection_result = {
                        'bbox': [x1, y1, x2, y2],
                        'confidence': float(confidence),
                        'class_id': int(class_id),
                        'class_name': class_name,
                        'area': w * h
                    }
                    detections.append(detection_result)
        
        # 非极大值抑制
        detections = self._apply_nms(detections)
        
        logger.debug(f"OpenCV检测到 {len(detections)} 个物体")
        return detections[:self.max_objects]
    
    def _apply_nms(self, detections: List[Dict]) -> List[Dict]:
        """
        应用非极大值抑制
        
        Args:
            detections: 检测结果列表
        
        Returns:
            NMS后的检测结果
        """
        if not detections:
            return []
        
        # 提取边界框和置信度
        boxes = []
        confidences = []
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            boxes.append([x1, y1, x2 - x1, y2 - y1])  # 转换为 [x, y, w, h] 格式
            confidences.append(det['confidence'])
        
        # 应用NMS
        indices = cv2.dnn.NMSBoxes(
            boxes, confidences, self.confidence_threshold, self.iou_threshold
        )
        
        # 返回保留的检测结果
        if len(indices) > 0:
            return [detections[i] for i in indices.flatten()]
        else:
            return []
    
    def process_image(self, image: np.ndarray) -> Dict:
        """
        处理图像，检测所有物体
        
        Args:
            image: 输入图像
        
        Returns:
            处理结果字典
        """
        result = {
            'objects': [],
            'object_count': 0,
            'categories': {},
            'dominant_objects': []
        }
        
        try:
            # 检测物体
            detections = self.detect_objects(image)
            result['object_count'] = len(detections)
            result['objects'] = detections
            
            # 统计类别
            category_counts = {}
            for detection in detections:
                class_name = detection['class_name']
                if class_name in category_counts:
                    category_counts[class_name] += 1
                else:
                    category_counts[class_name] = 1
            
            result['categories'] = category_counts
            
            # 找出主要物体（按面积和置信度排序）
            sorted_objects = sorted(
                detections,
                key=lambda x: x['area'] * x['confidence'],
                reverse=True
            )
            result['dominant_objects'] = sorted_objects[:5]  # 前5个主要物体
            
            logger.info(f"物体检测完成: 检测到{result['object_count']}个物体, {len(category_counts)}个类别")
            return result
            
        except Exception as e:
            logger.error(f"图像物体检测处理失败: {e}")
            return result
    
    def get_supported_classes(self) -> List[str]:
        """
        获取支持的物体类别
        
        Returns:
            类别名称列表
        """
        return self.class_names.copy()
    
    def get_model_info(self) -> Dict:
        """
        获取模型信息
        
        Returns:
            模型信息字典
        """
        return {
            'model_type': 'YOLOv8' if YOLO_AVAILABLE else 'OpenCV DNN',
            'confidence_threshold': self.confidence_threshold,
            'iou_threshold': self.iou_threshold,
            'max_objects': self.max_objects,
            'supported_classes': len(self.class_names),
            'device': self.device
        }