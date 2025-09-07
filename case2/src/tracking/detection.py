import numpy as np
from typing import Optional

class Detection:
    """检测结果类"""
    
    def __init__(self, bbox: np.ndarray, confidence: float, class_id: int, feature: Optional[np.ndarray] = None):
        """
        初始化检测结果
        
        Args:
            bbox: 检测框 [x1, y1, x2, y2]
            confidence: 置信度
            class_id: 类别ID
            feature: 外观特征向量
        """
        self.bbox = np.array(bbox, dtype=np.float32)
        self.confidence = confidence
        self.class_id = class_id
        self.feature = feature
        
        # 计算中心点和尺寸
        self.center = np.array([
            (bbox[0] + bbox[2]) / 2,
            (bbox[1] + bbox[3]) / 2
        ])
        
        self.width = bbox[2] - bbox[0]
        self.height = bbox[3] - bbox[1]
        self.area = self.width * self.height
        
    def to_xyah(self) -> np.ndarray:
        """
        转换为 [center_x, center_y, aspect_ratio, height] 格式
        
        Returns:
            xyah格式的检测框
        """
        aspect_ratio = self.width / self.height if self.height > 0 else 1.0
        return np.array([self.center[0], self.center[1], aspect_ratio, self.height])
        
    def to_xywh(self) -> np.ndarray:
        """
        转换为 [center_x, center_y, width, height] 格式
        
        Returns:
            xywh格式的检测框
        """
        return np.array([self.center[0], self.center[1], self.width, self.height])
        
    def to_xyxy(self) -> np.ndarray:
        """
        转换为 [x1, y1, x2, y2] 格式
        
        Returns:
            xyxy格式的检测框
        """
        return self.bbox.copy()
        
    def compute_iou(self, other: 'Detection') -> float:
        """
        计算与另一个检测结果的IoU
        
        Args:
            other: 另一个检测结果
            
        Returns:
            IoU值
        """
        # 计算交集
        x1 = max(self.bbox[0], other.bbox[0])
        y1 = max(self.bbox[1], other.bbox[1])
        x2 = min(self.bbox[2], other.bbox[2])
        y2 = min(self.bbox[3], other.bbox[3])
        
        if x2 <= x1 or y2 <= y1:
            return 0.0
            
        intersection = (x2 - x1) * (y2 - y1)
        union = self.area + other.area - intersection
        
        return intersection / union if union > 0 else 0.0
        
    def compute_distance(self, other: 'Detection') -> float:
        """
        计算与另一个检测结果的中心点距离
        
        Args:
            other: 另一个检测结果
            
        Returns:
            欧氏距离
        """
        return np.linalg.norm(self.center - other.center)
        
    def is_valid(self) -> bool:
        """
        检查检测结果是否有效
        
        Returns:
            是否有效
        """
        return (self.width > 0 and 
                self.height > 0 and 
                0.0 <= self.confidence <= 1.0 and
                self.class_id >= 0)
                
    def scale(self, scale_factor: float):
        """
        缩放检测框
        
        Args:
            scale_factor: 缩放因子
        """
        self.bbox *= scale_factor
        self.center *= scale_factor
        self.width *= scale_factor
        self.height *= scale_factor
        self.area *= (scale_factor ** 2)
        
    def clip_to_image(self, image_width: int, image_height: int):
        """
        将检测框限制在图像范围内
        
        Args:
            image_width: 图像宽度
            image_height: 图像高度
        """
        self.bbox[0] = max(0, min(self.bbox[0], image_width))
        self.bbox[1] = max(0, min(self.bbox[1], image_height))
        self.bbox[2] = max(0, min(self.bbox[2], image_width))
        self.bbox[3] = max(0, min(self.bbox[3], image_height))
        
        # 重新计算中心点和尺寸
        self.center = np.array([
            (self.bbox[0] + self.bbox[2]) / 2,
            (self.bbox[1] + self.bbox[3]) / 2
        ])
        
        self.width = self.bbox[2] - self.bbox[0]
        self.height = self.bbox[3] - self.bbox[1]
        self.area = self.width * self.height
        
    def __repr__(self) -> str:
        return (f"Detection(bbox={self.bbox}, confidence={self.confidence:.3f}, "
                f"class_id={self.class_id}, area={self.area:.1f})")
        
    def __eq__(self, other) -> bool:
        if not isinstance(other, Detection):
            return False
        return (np.allclose(self.bbox, other.bbox) and 
                abs(self.confidence - other.confidence) < 1e-6 and
                self.class_id == other.class_id)
        
    def __hash__(self) -> int:
        return hash((tuple(self.bbox), self.confidence, self.class_id))