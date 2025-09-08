#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
目标检测器模块
基于YOLO模型进行实时目标检测
"""

import cv2
import numpy as np
import time
from loguru import logger
from typing import List, Dict, Tuple

class DetectedObject:
    """检测到的目标对象"""
    
    def __init__(self, class_id, class_name, confidence, bbox, center=None):
        self.class_id = class_id
        self.class_name = class_name
        self.confidence = confidence
        self.bbox = bbox  # (x, y, width, height)
        self.center = center or (bbox[0] + bbox[2]//2, bbox[1] + bbox[3]//2)
        self.area = bbox[2] * bbox[3]
        self.timestamp = time.time()
        
    def get_distance_estimate(self, known_width=None, focal_length=None):
        """估算目标距离（需要已知目标实际宽度和相机焦距）"""
        if known_width and focal_length:
            return (known_width * focal_length) / self.bbox[2]
        return None
        
    def is_in_region(self, region):
        """检查目标是否在指定区域内"""
        x, y, w, h = self.bbox
        rx, ry, rw, rh = region
        
        return (x >= rx and y >= ry and 
                x + w <= rx + rw and y + h <= ry + rh)
                
    def overlaps_with(self, other_bbox, threshold=0.5):
        """检查与另一个边界框的重叠度"""
        x1, y1, w1, h1 = self.bbox
        x2, y2, w2, h2 = other_bbox
        
        # 计算交集
        xi = max(x1, x2)
        yi = max(y1, y2)
        wi = max(0, min(x1 + w1, x2 + w2) - xi)
        hi = max(0, min(y1 + h1, y2 + h2) - yi)
        
        intersection = wi * hi
        union = w1 * h1 + w2 * h2 - intersection
        
        iou = intersection / union if union > 0 else 0
        return iou >= threshold

class ObjectDetector:
    """目标检测器类"""
    
    def __init__(self, config, inference_engine=None):
        self.config = config
        self.inference_engine = inference_engine
        
        # 模型参数
        self.model_path = config.model_path
        self.confidence_threshold = config.confidence_threshold
        self.nms_threshold = config.nms_threshold
        self.input_size = config.input_size
        
        # YOLO类别名称
        self.class_names = self._load_class_names()
        
        # 模型相关
        self.net = None
        self.output_layers = None
        
        # 性能统计
        self.inference_times = []
        self.detection_count = 0
        
        # 目标跟踪
        self.tracked_objects = []
        self.next_object_id = 0
        
    def _load_class_names(self):
        """加载YOLO类别名称"""
        # COCO数据集的80个类别
        return [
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
        
    def initialize(self):
        """初始化目标检测器"""
        try:
            logger.info("初始化目标检测器...")
            
            if self.inference_engine:
                # 使用昇腾推理引擎
                logger.info("使用昇腾推理引擎")
                return self.inference_engine.load_model(self.model_path)
            else:
                # 使用OpenCV DNN
                logger.info("使用OpenCV DNN")
                return self._initialize_opencv_dnn()
                
        except Exception as e:
            logger.error(f"目标检测器初始化失败: {e}")
            return False
            
    def _initialize_opencv_dnn(self):
        """初始化OpenCV DNN"""
        try:
            # 加载YOLO模型
            if self.model_path.endswith('.onnx'):
                self.net = cv2.dnn.readNetFromONNX(self.model_path)
            elif self.model_path.endswith('.weights'):
                config_path = self.model_path.replace('.weights', '.cfg')
                self.net = cv2.dnn.readNetFromDarknet(config_path, self.model_path)
            else:
                logger.error(f"不支持的模型格式: {self.model_path}")
                return False
                
            # 获取输出层
            layer_names = self.net.getLayerNames()
            self.output_layers = [layer_names[i[0] - 1] for i in self.net.getUnconnectedOutLayers()]
            
            # 设置计算后端
            self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
            self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            
            logger.info("OpenCV DNN初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"OpenCV DNN初始化失败: {e}")
            return False
            
    def detect(self, image):
        """检测图像中的目标"""
        if image is None:
            return []
            
        start_time = time.time()
        
        try:
            if self.inference_engine:
                # 使用昇腾推理
                detections = self._detect_with_ascend(image)
            else:
                # 使用OpenCV DNN
                detections = self._detect_with_opencv(image)
                
            # 记录推理时间
            inference_time = time.time() - start_time
            self.inference_times.append(inference_time)
            if len(self.inference_times) > 100:
                self.inference_times.pop(0)
                
            self.detection_count += len(detections)
            
            return detections
            
        except Exception as e:
            logger.error(f"目标检测失败: {e}")
            return []
            
    def _detect_with_opencv(self, image):
        """使用OpenCV进行检测"""
        height, width = image.shape[:2]
        
        # 预处理图像
        blob = cv2.dnn.blobFromImage(image, 1/255.0, self.input_size, swapRB=True, crop=False)
        self.net.setInput(blob)
        
        # 前向推理
        outputs = self.net.forward(self.output_layers)
        
        # 解析检测结果
        boxes = []
        confidences = []
        class_ids = []
        
        for output in outputs:
            for detection in output:
                scores = detection[5:]
                class_id = np.argmax(scores)
                confidence = scores[class_id]
                
                if confidence > self.confidence_threshold:
                    # 获取边界框坐标
                    center_x = int(detection[0] * width)
                    center_y = int(detection[1] * height)
                    w = int(detection[2] * width)
                    h = int(detection[3] * height)
                    
                    x = int(center_x - w/2)
                    y = int(center_y - h/2)
                    
                    boxes.append([x, y, w, h])
                    confidences.append(float(confidence))
                    class_ids.append(class_id)
                    
        # 非极大值抑制
        indices = cv2.dnn.NMSBoxes(boxes, confidences, 
                                  self.confidence_threshold, self.nms_threshold)
        
        detections = []
        if len(indices) > 0:
            for i in indices.flatten():
                x, y, w, h = boxes[i]
                class_name = self.class_names[class_ids[i]] if class_ids[i] < len(self.class_names) else f"class_{class_ids[i]}"
                
                detection = DetectedObject(
                    class_id=class_ids[i],
                    class_name=class_name,
                    confidence=confidences[i],
                    bbox=(x, y, w, h)
                )
                detections.append(detection)
                
        return detections
        
    def _detect_with_ascend(self, image):
        """使用昇腾推理引擎进行检测"""
        try:
            # 预处理图像
            input_data = self._preprocess_for_ascend(image)
            
            # 推理
            outputs = self.inference_engine.infer(input_data)
            
            # 后处理
            detections = self._postprocess_ascend_output(outputs, image.shape)
            
            return detections
            
        except Exception as e:
            logger.error(f"昇腾推理失败: {e}")
            return []
            
    def _preprocess_for_ascend(self, image):
        """为昇腾推理预处理图像"""
        # 调整图像大小
        resized = cv2.resize(image, self.input_size)
        
        # 归一化
        normalized = resized.astype(np.float32) / 255.0
        
        # 转换为NCHW格式
        input_data = np.transpose(normalized, (2, 0, 1))
        input_data = np.expand_dims(input_data, axis=0)
        
        return input_data
        
    def _postprocess_ascend_output(self, outputs, original_shape):
        """后处理昇腾推理输出"""
        # 这里需要根据具体的模型输出格式进行解析
        # 暂时使用简化的处理方式
        detections = []
        
        # 假设输出格式为 [batch, num_detections, 85] (YOLO格式)
        if len(outputs) > 0:
            output = outputs[0]
            height, width = original_shape[:2]
            
            for detection in output[0]:  # 取第一个batch
                confidence = detection[4]
                if confidence > self.confidence_threshold:
                    scores = detection[5:]
                    class_id = np.argmax(scores)
                    class_confidence = scores[class_id]
                    
                    if class_confidence > self.confidence_threshold:
                        # 转换坐标
                        center_x = int(detection[0] * width)
                        center_y = int(detection[1] * height)
                        w = int(detection[2] * width)
                        h = int(detection[3] * height)
                        
                        x = int(center_x - w/2)
                        y = int(center_y - h/2)
                        
                        class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"
                        
                        det = DetectedObject(
                            class_id=class_id,
                            class_name=class_name,
                            confidence=class_confidence,
                            bbox=(x, y, w, h)
                        )
                        detections.append(det)
                        
        return detections
        
    def filter_detections(self, detections, target_classes=None, min_area=None, max_area=None):
        """过滤检测结果"""
        filtered = []
        
        for detection in detections:
            # 类别过滤
            if target_classes and detection.class_name not in target_classes:
                continue
                
            # 面积过滤
            if min_area and detection.area < min_area:
                continue
            if max_area and detection.area > max_area:
                continue
                
            filtered.append(detection)
            
        return filtered
        
    def get_objects_in_region(self, detections, region):
        """获取指定区域内的目标"""
        return [det for det in detections if det.is_in_region(region)]
        
    def get_closest_object(self, detections, reference_point=None):
        """获取最近的目标"""
        if not detections:
            return None
            
        if reference_point is None:
            # 使用图像中心作为参考点
            reference_point = (320, 240)  # 假设640x480分辨率
            
        min_distance = float('inf')
        closest_object = None
        
        for detection in detections:
            distance = np.sqrt((detection.center[0] - reference_point[0])**2 + 
                             (detection.center[1] - reference_point[1])**2)
            if distance < min_distance:
                min_distance = distance
                closest_object = detection
                
        return closest_object
        
    def draw_detections(self, image, detections, show_confidence=True):
        """在图像上绘制检测结果"""
        result_image = image.copy()
        
        for detection in detections:
            x, y, w, h = detection.bbox
            
            # 绘制边界框
            color = self._get_class_color(detection.class_id)
            cv2.rectangle(result_image, (x, y), (x + w, y + h), color, 2)
            
            # 绘制标签
            label = detection.class_name
            if show_confidence:
                label += f" {detection.confidence:.2f}"
                
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            cv2.rectangle(result_image, (x, y - label_size[1] - 10), 
                         (x + label_size[0], y), color, -1)
            cv2.putText(result_image, label, (x, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
            # 绘制中心点
            cv2.circle(result_image, detection.center, 3, color, -1)
            
        return result_image
        
    def _get_class_color(self, class_id):
        """获取类别对应的颜色"""
        colors = [
            (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255),
            (0, 255, 255), (128, 0, 0), (0, 128, 0), (0, 0, 128), (128, 128, 0)
        ]
        return colors[class_id % len(colors)]
        
    def get_performance_stats(self):
        """获取性能统计"""
        if not self.inference_times:
            return {}
            
        return {
            'avg_inference_time': np.mean(self.inference_times),
            'min_inference_time': np.min(self.inference_times),
            'max_inference_time': np.max(self.inference_times),
            'fps': 1.0 / np.mean(self.inference_times),
            'total_detections': self.detection_count
        }
        
    def reset_stats(self):
        """重置统计信息"""
        self.inference_times.clear()
        self.detection_count = 0
        
    def is_healthy(self):
        """检查检测器健康状态"""
        if self.inference_engine:
            return self.inference_engine.is_healthy()
        else:
            return self.net is not None
            
    def shutdown(self):
        """关闭目标检测器"""
        logger.info("关闭目标检测器")
        
        if self.inference_engine:
            self.inference_engine.unload_model()
            
        self.net = None
        self.output_layers = None