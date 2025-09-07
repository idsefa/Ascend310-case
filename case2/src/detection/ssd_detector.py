import cv2
import numpy as np
from typing import List, Tuple, Dict, Optional
import yaml
import os
from loguru import logger

from .ascend_inference import AscendInference
from .detection_utils import preprocess_image, postprocess_detections

class SSDDetector:
    """SSD MobileNet目标检测器"""
    
    def __init__(self, detection_config_path: str, ascend_config_path: str):
        """
        初始化SSD检测器
        
        Args:
            detection_config_path: 检测配置文件路径
            ascend_config_path: 昇腾配置文件路径
        """
        self.detection_config = self._load_config(detection_config_path)
        self.ascend_config = self._load_config(ascend_config_path)
        
        # 初始化昇腾推理引擎
        self.inference_engine = AscendInference(ascend_config_path)
        
        # 加载模型
        model_path = self.detection_config['model']['model_path']
        if not os.path.isabs(model_path):
            # 相对路径转绝对路径
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            model_path = os.path.join(base_dir, model_path)
            
        self.inference_engine.load_model(model_path)
        
        # 模型参数
        self.input_size = tuple(self.detection_config['model']['input_size'])
        self.confidence_threshold = self.detection_config['model']['confidence_threshold']
        self.nms_threshold = self.detection_config['model']['nms_threshold']
        self.target_classes = set(self.detection_config['target_classes'])
        
        # COCO类别名称
        self.class_names = self._get_coco_class_names()
        
        logger.info("SSD MobileNet检测器初始化完成")
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
            
    def _get_coco_class_names(self) -> List[str]:
        """获取COCO数据集类别名称"""
        return [
            'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus',
            'train', 'truck', 'boat', 'traffic light', 'fire hydrant',
            'stop sign', 'parking meter', 'bench', 'bird', 'cat', 'dog',
            'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe',
            'backpack', 'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee',
            'skis', 'snowboard', 'sports ball', 'kite', 'baseball bat',
            'baseball glove', 'skateboard', 'surfboard', 'tennis racket',
            'bottle', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl',
            'banana', 'apple', 'sandwich', 'orange', 'broccoli', 'carrot',
            'hot dog', 'pizza', 'donut', 'cake', 'chair', 'couch',
            'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop',
            'mouse', 'remote', 'keyboard', 'cell phone', 'microwave',
            'oven', 'toaster', 'sink', 'refrigerator', 'book', 'clock',
            'vase', 'scissors', 'teddy bear', 'hair drier', 'toothbrush'
        ]
        
    def detect(self, image: np.ndarray) -> List[Dict]:
        """
        检测图像中的目标
        
        Args:
            image: 输入图像 (BGR格式)
            
        Returns:
            检测结果列表，每个元素包含 {bbox, confidence, class_id, class_name}
        """
        try:
            # 预处理图像
            processed_image, scale_factor, pad_info = preprocess_image(
                image, self.input_size, self.detection_config['preprocessing']
            )
            
            # 转换为模型输入格式
            input_data = [processed_image]
            
            # 执行推理
            outputs = self.inference_engine.inference(input_data)
            
            # 后处理检测结果
            detections = postprocess_detections(
                outputs, 
                image.shape[:2], 
                scale_factor, 
                pad_info,
                self.confidence_threshold,
                self.nms_threshold,
                self.target_classes
            )
            
            # 添加类别名称
            for detection in detections:
                class_id = detection['class_id']
                if class_id < len(self.class_names):
                    detection['class_name'] = self.class_names[class_id]
                else:
                    detection['class_name'] = f'unknown_{class_id}'
                    
            return detections
            
        except Exception as e:
            logger.error(f"目标检测失败: {e}")
            return []
            
    def detect_batch(self, images: List[np.ndarray]) -> List[List[Dict]]:
        """
        批量检测图像中的目标
        
        Args:
            images: 输入图像列表
            
        Returns:
            每张图像的检测结果列表
        """
        results = []
        for image in images:
            detections = self.detect(image)
            results.append(detections)
        return results
        
    def detect_roi(self, image: np.ndarray, roi: Tuple[int, int, int, int]) -> List[Dict]:
        """
        在指定区域内检测目标
        
        Args:
            image: 输入图像
            roi: 感兴趣区域 (x, y, width, height)
            
        Returns:
            检测结果列表
        """
        x, y, w, h = roi
        
        # 裁剪ROI区域
        roi_image = image[y:y+h, x:x+w]
        
        # 检测ROI区域
        detections = self.detect(roi_image)
        
        # 调整检测框坐标到原图坐标系
        for detection in detections:
            bbox = detection['bbox']
            detection['bbox'] = [
                bbox[0] + x,  # x1
                bbox[1] + y,  # y1
                bbox[2] + x,  # x2
                bbox[3] + y   # y2
            ]
            
        return detections
        
    def filter_detections_by_size(self, detections: List[Dict], min_size: Tuple[int, int]) -> List[Dict]:
        """
        根据目标尺寸过滤检测结果
        
        Args:
            detections: 检测结果列表
            min_size: 最小目标尺寸 (width, height)
            
        Returns:
            过滤后的检测结果
        """
        min_width, min_height = min_size
        filtered_detections = []
        
        for detection in detections:
            bbox = detection['bbox']
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            
            if width >= min_width and height >= min_height:
                filtered_detections.append(detection)
                
        return filtered_detections
        
    def get_detection_statistics(self, detections: List[Dict]) -> Dict:
        """
        获取检测统计信息
        
        Args:
            detections: 检测结果列表
            
        Returns:
            统计信息字典
        """
        stats = {
            'total_detections': len(detections),
            'class_counts': {},
            'confidence_stats': {
                'mean': 0.0,
                'max': 0.0,
                'min': 1.0
            }
        }
        
        if not detections:
            return stats
            
        # 统计各类别数量
        for detection in detections:
            class_name = detection['class_name']
            stats['class_counts'][class_name] = stats['class_counts'].get(class_name, 0) + 1
            
        # 统计置信度
        confidences = [det['confidence'] for det in detections]
        stats['confidence_stats']['mean'] = np.mean(confidences)
        stats['confidence_stats']['max'] = np.max(confidences)
        stats['confidence_stats']['min'] = np.min(confidences)
        
        return stats
        
    def update_config(self, new_config: Dict):
        """
        更新检测配置
        
        Args:
            new_config: 新的配置参数
        """
        if 'confidence_threshold' in new_config:
            self.confidence_threshold = new_config['confidence_threshold']
            
        if 'nms_threshold' in new_config:
            self.nms_threshold = new_config['nms_threshold']
            
        if 'target_classes' in new_config:
            self.target_classes = set(new_config['target_classes'])
            
        logger.info("检测配置已更新")
        
    def __del__(self):
        """析构函数"""
        if hasattr(self, 'inference_engine'):
            self.inference_engine.cleanup()
            
    def cleanup(self):
        """清理资源"""
        if hasattr(self, 'inference_engine'):
            self.inference_engine.cleanup()
        logger.info("SSD检测器资源清理完成")