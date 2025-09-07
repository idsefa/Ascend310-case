import numpy as np
from typing import List, Optional
from enum import Enum

from .kalman_filter import KalmanFilter
from .detection import Detection

class TrackState(Enum):
    """跟踪状态枚举"""
    Tentative = 1  # 临时状态
    Confirmed = 2  # 确认状态
    Deleted = 3    # 删除状态

class Track:
    """单个目标跟踪类"""
    
    def __init__(self, detection: Detection, track_id: int, n_init: int = 3, max_age: int = 30):
        """
        初始化跟踪目标
        
        Args:
            detection: 初始检测结果
            track_id: 跟踪ID
            n_init: 确认跟踪所需的连续检测次数
            max_age: 最大丢失帧数
        """
        self.track_id = track_id
        self.class_id = detection.class_id
        self.n_init = n_init
        self.max_age = max_age
        
        # 卡尔曼滤波器
        self.kf = KalmanFilter()
        self.mean, self.covariance = self.kf.initiate(detection.to_xyah())
        
        # 跟踪状态
        self.state = TrackState.Tentative
        self.hits = 1  # 连续检测次数
        self.age = 1   # 总帧数
        self.time_since_update = 0  # 自上次更新以来的帧数
        
        # 特征历史
        self.features = []
        if detection.feature is not None:
            self.features.append(detection.feature)
            
        # 检测历史
        self.detections = [detection]
        
        # 轨迹平滑
        self.smooth_features = []
        self.feature_budget = 100  # 特征库大小
        
    def predict(self):
        """预测下一时刻的状态"""
        self.mean, self.covariance = self.kf.predict(self.mean, self.covariance)
        self.age += 1
        self.time_since_update += 1
        
    def update(self, detection: Detection):
        """
        使用检测结果更新跟踪状态
        
        Args:
            detection: 检测结果
        """
        # 更新卡尔曼滤波器
        self.mean, self.covariance = self.kf.update(self.mean, self.covariance, detection.to_xyah())
        
        # 更新特征
        if detection.feature is not None:
            self.features.append(detection.feature)
            # 限制特征库大小
            if len(self.features) > self.feature_budget:
                self.features.pop(0)
                
        # 更新检测历史
        self.detections.append(detection)
        if len(self.detections) > 10:  # 只保留最近10个检测
            self.detections.pop(0)
            
        # 更新状态
        self.hits += 1
        self.time_since_update = 0
        
        # 状态转换
        if self.state == TrackState.Tentative and self.hits >= self.n_init:
            self.state = TrackState.Confirmed
            
    def mark_missed(self):
        """标记为未检测到"""
        if self.state == TrackState.Tentative:
            self.state = TrackState.Deleted
        elif self.time_since_update > self.max_age:
            self.state = TrackState.Deleted
            
    def is_tentative(self) -> bool:
        """是否为临时状态"""
        return self.state == TrackState.Tentative
        
    def is_confirmed(self) -> bool:
        """是否为确认状态"""
        return self.state == TrackState.Confirmed
        
    def is_deleted(self) -> bool:
        """是否为删除状态"""
        return self.state == TrackState.Deleted
        
    def to_xyxy(self) -> np.ndarray:
        """
        获取当前预测的边界框 [x1, y1, x2, y2]
        
        Returns:
            边界框坐标
        """
        ret = self.mean[:4].copy()
        ret[2] *= ret[3]  # 宽度 = 宽高比 * 高度
        ret[:2] -= ret[2:] / 2  # 左上角坐标
        ret[2:] = ret[:2] + ret[2:]  # 右下角坐标
        return ret
        
    def to_xywh(self) -> np.ndarray:
        """
        获取当前预测的边界框 [center_x, center_y, width, height]
        
        Returns:
            边界框坐标
        """
        ret = self.mean[:4].copy()
        ret[2] *= ret[3]  # 宽度 = 宽高比 * 高度
        return ret
        
    def get_current_detection(self) -> Detection:
        """
        获取当前状态对应的检测结果
        
        Returns:
            当前检测结果
        """
        bbox = self.to_xyxy()
        confidence = 1.0  # 跟踪结果的置信度设为1
        feature = self.get_smooth_feature()
        
        return Detection(bbox, confidence, self.class_id, feature)
        
    def get_smooth_feature(self) -> Optional[np.ndarray]:
        """
        获取平滑后的特征向量
        
        Returns:
            平滑特征向量
        """
        if not self.features:
            return None
            
        # 使用最近几个特征的平均值
        recent_features = self.features[-5:]  # 最近5个特征
        smooth_feature = np.mean(recent_features, axis=0)
        
        # L2归一化
        norm = np.linalg.norm(smooth_feature)
        if norm > 0:
            smooth_feature = smooth_feature / norm
            
        return smooth_feature
        
    def compute_feature_distance(self, detection: Detection) -> float:
        """
        计算与检测结果的特征距离
        
        Args:
            detection: 检测结果
            
        Returns:
            特征距离（余弦距离）
        """
        if detection.feature is None or not self.features:
            return float('inf')
            
        track_feature = self.get_smooth_feature()
        if track_feature is None:
            return float('inf')
            
        # 计算余弦距离
        cosine_similarity = np.dot(track_feature, detection.feature)
        cosine_distance = 1.0 - cosine_similarity
        
        return cosine_distance
        
    def compute_iou_distance(self, detection: Detection) -> float:
        """
        计算与检测结果的IoU距离
        
        Args:
            detection: 检测结果
            
        Returns:
            IoU距离
        """
        track_bbox = self.to_xyxy()
        track_detection = Detection(track_bbox, 1.0, self.class_id)
        
        iou = track_detection.compute_iou(detection)
        return 1.0 - iou
        
    def get_velocity(self) -> np.ndarray:
        """
        获取当前速度
        
        Returns:
            速度向量 [vx, vy, va, vh]
        """
        return self.mean[4:8].copy()
        
    def get_position_variance(self) -> float:
        """
        获取位置不确定性
        
        Returns:
            位置方差
        """
        return np.trace(self.covariance[:2, :2])
        
    def is_occluded(self, threshold: float = 0.5) -> bool:
        """
        判断目标是否被遮挡
        
        Args:
            threshold: 遮挡判断阈值
            
        Returns:
            是否被遮挡
        """
        # 基于位置不确定性判断遮挡
        position_variance = self.get_position_variance()
        return position_variance > threshold
        
    def get_track_length(self) -> int:
        """
        获取轨迹长度
        
        Returns:
            轨迹长度（确认状态下的帧数）
        """
        if self.is_confirmed():
            return self.age - self.n_init + 1
        return 0
        
    def get_track_quality(self) -> float:
        """
        获取轨迹质量评分
        
        Returns:
            质量评分 [0, 1]
        """
        if not self.is_confirmed():
            return 0.0
            
        # 基于多个因素计算质量评分
        age_score = min(1.0, self.get_track_length() / 30.0)  # 轨迹长度评分
        update_score = max(0.0, 1.0 - self.time_since_update / 10.0)  # 更新频率评分
        variance_score = max(0.0, 1.0 - self.get_position_variance())  # 位置确定性评分
        
        # 加权平均
        quality = 0.4 * age_score + 0.4 * update_score + 0.2 * variance_score
        return np.clip(quality, 0.0, 1.0)
        
    def __repr__(self) -> str:
        return (f"Track(id={self.track_id}, state={self.state.name}, "
                f"hits={self.hits}, age={self.age}, "
                f"time_since_update={self.time_since_update})")
        
    def __eq__(self, other) -> bool:
        if not isinstance(other, Track):
            return False
        return self.track_id == other.track_id
        
    def __hash__(self) -> int:
        return hash(self.track_id)