import numpy as np
import cv2
from typing import List, Dict, Optional, Tuple, Any
import yaml
import logging
from collections import defaultdict

from .detection import Detection
from .track import Track
from .kalman_filter import KalmanFilter
from .feature_extractor import FeatureExtractor
from .tracking_utils import (
    associate_detections_to_tracks,
    cascade_matching,
    non_max_suppression_tracks
)

class DeepSORTTracker:
    """
    DeepSORT多目标跟踪器
    
    结合了卡尔曼滤波器进行运动预测和深度特征进行外观匹配的多目标跟踪算法
    """
    
    def __init__(self, config_path: Optional[str] = None, **kwargs):
        """
        初始化DeepSORT跟踪器
        
        Args:
            config_path: 配置文件路径
            **kwargs: 其他配置参数
        """
        # 加载配置
        self.config = self._load_config(config_path, **kwargs)
        
        # 初始化组件
        self.kf = KalmanFilter()
        self.feature_extractor = FeatureExtractor(self.config.get('feature_extractor', {}))
        
        # 跟踪状态
        self.tracks: List[Track] = []
        self.next_id = 1
        
        # 配置参数
        self.max_age = self.config.get('max_age', 30)
        self.min_hits = self.config.get('min_hits', 3)
        self.iou_threshold = self.config.get('iou_threshold', 0.3)
        self.distance_threshold = self.config.get('distance_threshold', 0.7)
        self.use_appearance = self.config.get('use_appearance', True)
        self.use_motion = self.config.get('use_motion', True)
        self.use_cascade = self.config.get('use_cascade', True)
        self.cascade_depth = self.config.get('cascade_depth', 4)
        self.nms_threshold = self.config.get('nms_threshold', 0.5)
        
        # 统计信息
        self.frame_count = 0
        self.total_tracks = 0
        self.active_tracks = 0
        self.confirmed_tracks = 0
        
        # 日志
        self.logger = logging.getLogger(__name__)
        
    def _load_config(self, config_path: Optional[str], **kwargs) -> Dict[str, Any]:
        """
        加载配置文件
        
        Args:
            config_path: 配置文件路径
            **kwargs: 额外配置参数
            
        Returns:
            配置字典
        """
        config = {
            'max_age': 30,
            'min_hits': 3,
            'iou_threshold': 0.3,
            'distance_threshold': 0.7,
            'use_appearance': True,
            'use_motion': True,
            'use_cascade': True,
            'cascade_depth': 4,
            'nms_threshold': 0.5,
            'feature_extractor': {}
        }
        
        # 从文件加载配置
        if config_path:
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    file_config = yaml.safe_load(f)
                    if 'tracker' in file_config:
                        config.update(file_config['tracker'])
                    else:
                        config.update(file_config)
            except Exception as e:
                self.logger.warning(f"无法加载配置文件 {config_path}: {e}")
                
        # 更新额外参数
        config.update(kwargs)
        
        return config
        
    def update(self, detections: List[Dict[str, Any]], frame: np.ndarray) -> List[Dict[str, Any]]:
        """
        更新跟踪器状态
        
        Args:
            detections: 检测结果列表，每个元素包含 {'bbox': [x1,y1,x2,y2], 'confidence': float, 'class_id': int}
            frame: 当前帧图像
            
        Returns:
            跟踪结果列表，每个元素包含 {'track_id': int, 'bbox': [x1,y1,x2,y2], 'confidence': float, 'class_id': int}
        """
        self.frame_count += 1
        
        # 转换检测结果格式
        detection_objects = self._convert_detections(detections, frame)
        
        # 预测所有跟踪目标的状态
        for track in self.tracks:
            track.predict(self.kf)
            
        # 数据关联
        if self.use_cascade:
            matches, unmatched_detections, unmatched_tracks = cascade_matching(
                self.tracks, detection_objects, 
                self.distance_threshold, self.cascade_depth
            )
        else:
            matches, unmatched_detections, unmatched_tracks = associate_detections_to_tracks(
                detection_objects, self.tracks,
                self.distance_threshold, self.use_appearance, self.use_motion
            )
            
        # 更新匹配的跟踪目标
        for detection_idx, track_idx in matches:
            self.tracks[track_idx].update(self.kf, detection_objects[detection_idx])
            
        # 处理未匹配的跟踪目标
        for track_idx in unmatched_tracks:
            self.tracks[track_idx].mark_missed()
            
        # 创建新的跟踪目标
        for detection_idx in unmatched_detections:
            self._initiate_track(detection_objects[detection_idx])
            
        # 删除过期的跟踪目标
        self.tracks = [track for track in self.tracks if not track.is_deleted()]
        
        # 应用NMS
        if self.nms_threshold > 0:
            confirmed_tracks = [track for track in self.tracks if track.is_confirmed()]
            confirmed_tracks = non_max_suppression_tracks(confirmed_tracks, self.nms_threshold)
            
            # 重建跟踪列表
            confirmed_ids = set(track.track_id for track in confirmed_tracks)
            self.tracks = [track for track in self.tracks 
                          if not track.is_confirmed() or track.track_id in confirmed_ids]
            
        # 更新统计信息
        self._update_statistics()
        
        # 返回跟踪结果
        return self._get_tracking_results()
        
    def _convert_detections(self, detections: List[Dict[str, Any]], frame: np.ndarray) -> List[Detection]:
        """
        转换检测结果为Detection对象
        
        Args:
            detections: 原始检测结果
            frame: 当前帧图像
            
        Returns:
            Detection对象列表
        """
        detection_objects = []
        
        for det in detections:
            bbox = det['bbox']  # [x1, y1, x2, y2]
            confidence = det['confidence']
            class_id = det.get('class_id', 0)
            
            # 提取外观特征
            feature = None
            if self.use_appearance and self.feature_extractor:
                try:
                    # 裁剪目标区域
                    x1, y1, x2, y2 = map(int, bbox)
                    x1, y1 = max(0, x1), max(0, y1)
                    x2 = min(frame.shape[1], x2)
                    y2 = min(frame.shape[0], y2)
                    
                    if x2 > x1 and y2 > y1:
                        crop = frame[y1:y2, x1:x2]
                        feature = self.feature_extractor.extract_single(crop)
                except Exception as e:
                    self.logger.warning(f"特征提取失败: {e}")
                    
            # 创建Detection对象
            detection_obj = Detection(
                bbox=bbox,
                confidence=confidence,
                class_id=class_id,
                feature=feature
            )
            
            detection_objects.append(detection_obj)
            
        return detection_objects
        
    def _initiate_track(self, detection: Detection) -> None:
        """
        初始化新的跟踪目标
        
        Args:
            detection: 检测结果
        """
        # 创建新的跟踪目标
        track = Track(
            detection.to_xyah(),
            self.next_id,
            detection.class_id,
            detection.confidence,
            feature=detection.feature,
            max_age=self.max_age,
            min_hits=self.min_hits
        )
        
        self.tracks.append(track)
        self.next_id += 1
        self.total_tracks += 1
        
    def _update_statistics(self) -> None:
        """
        更新统计信息
        """
        self.active_tracks = len([track for track in self.tracks if not track.is_deleted()])
        self.confirmed_tracks = len([track for track in self.tracks if track.is_confirmed()])
        
    def _get_tracking_results(self) -> List[Dict[str, Any]]:
        """
        获取跟踪结果
        
        Returns:
            跟踪结果列表
        """
        results = []
        
        for track in self.tracks:
            if track.is_confirmed() and track.time_since_update <= 1:
                bbox = track.to_xyxy()
                
                result = {
                    'track_id': track.track_id,
                    'bbox': bbox.tolist(),
                    'confidence': track.confidence,
                    'class_id': track.class_id,
                    'age': track.age,
                    'hits': track.hits,
                    'time_since_update': track.time_since_update,
                    'state': track.state.name,
                    'velocity': track.get_velocity().tolist() if track.get_velocity() is not None else None
                }
                
                results.append(result)
                
        return results
        
    def get_track_by_id(self, track_id: int) -> Optional[Track]:
        """
        根据ID获取跟踪目标
        
        Args:
            track_id: 跟踪目标ID
            
        Returns:
            跟踪目标对象或None
        """
        for track in self.tracks:
            if track.track_id == track_id:
                return track
        return None
        
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取跟踪统计信息
        
        Returns:
            统计信息字典
        """
        return {
            'frame_count': self.frame_count,
            'total_tracks': self.total_tracks,
            'active_tracks': self.active_tracks,
            'confirmed_tracks': self.confirmed_tracks,
            'next_id': self.next_id,
            'config': self.config
        }
        
    def reset(self) -> None:
        """
        重置跟踪器状态
        """
        self.tracks.clear()
        self.next_id = 1
        self.frame_count = 0
        self.total_tracks = 0
        self.active_tracks = 0
        self.confirmed_tracks = 0
        
        # 重置特征提取器
        if self.feature_extractor:
            self.feature_extractor.reset()
            
    def update_config(self, new_config: Dict[str, Any]) -> None:
        """
        更新配置参数
        
        Args:
            new_config: 新的配置参数
        """
        self.config.update(new_config)
        
        # 更新相关参数
        self.max_age = self.config.get('max_age', self.max_age)
        self.min_hits = self.config.get('min_hits', self.min_hits)
        self.iou_threshold = self.config.get('iou_threshold', self.iou_threshold)
        self.distance_threshold = self.config.get('distance_threshold', self.distance_threshold)
        self.use_appearance = self.config.get('use_appearance', self.use_appearance)
        self.use_motion = self.config.get('use_motion', self.use_motion)
        self.use_cascade = self.config.get('use_cascade', self.use_cascade)
        self.cascade_depth = self.config.get('cascade_depth', self.cascade_depth)
        self.nms_threshold = self.config.get('nms_threshold', self.nms_threshold)
        
        # 更新特征提取器配置
        if 'feature_extractor' in new_config and self.feature_extractor:
            self.feature_extractor.update_config(new_config['feature_extractor'])
            
    def visualize_tracks(self, frame: np.ndarray, 
                        show_trajectory: bool = True,
                        show_velocity: bool = True,
                        show_id: bool = True,
                        show_confidence: bool = True) -> np.ndarray:
        """
        在图像上可视化跟踪结果
        
        Args:
            frame: 输入图像
            show_trajectory: 是否显示轨迹
            show_velocity: 是否显示速度向量
            show_id: 是否显示跟踪ID
            show_confidence: 是否显示置信度
            
        Returns:
            可视化后的图像
        """
        vis_frame = frame.copy()
        
        # 定义颜色
        colors = [
            (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
            (255, 0, 255), (0, 255, 255), (128, 0, 128), (255, 165, 0),
            (0, 128, 0), (128, 128, 0), (0, 0, 128), (128, 0, 0)
        ]
        
        for track in self.tracks:
            if not track.is_confirmed() or track.time_since_update > 1:
                continue
                
            # 获取颜色
            color = colors[track.track_id % len(colors)]
            
            # 绘制边界框
            bbox = track.to_xyxy().astype(int)
            cv2.rectangle(vis_frame, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)
            
            # 显示跟踪ID
            if show_id:
                label = f"ID: {track.track_id}"
                if show_confidence:
                    label += f" ({track.confidence:.2f})"
                    
                cv2.putText(vis_frame, label, (bbox[0], bbox[1] - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                           
            # 显示轨迹
            if show_trajectory and len(track.trajectory) > 1:
                points = np.array(track.trajectory[-20:], dtype=np.int32)  # 最近20个点
                for i in range(1, len(points)):
                    cv2.line(vis_frame, tuple(points[i-1]), tuple(points[i]), color, 2)
                    
            # 显示速度向量
            if show_velocity:
                velocity = track.get_velocity()
                if velocity is not None and np.linalg.norm(velocity) > 1:
                    center = track.center.astype(int)
                    end_point = (center + velocity * 10).astype(int)  # 放大10倍显示
                    cv2.arrowedLine(vis_frame, tuple(center), tuple(end_point), color, 2)
                    
        return vis_frame
        
    def export_tracks(self, output_path: str) -> None:
        """
        导出跟踪结果
        
        Args:
            output_path: 输出文件路径
        """
        import json
        
        export_data = {
            'statistics': self.get_statistics(),
            'tracks': []
        }
        
        for track in self.tracks:
            if track.is_confirmed():
                track_data = {
                    'track_id': track.track_id,
                    'class_id': track.class_id,
                    'age': track.age,
                    'hits': track.hits,
                    'state': track.state.name,
                    'trajectory': [point.tolist() for point in track.trajectory],
                    'bbox_history': [bbox.tolist() for bbox in track.bbox_history]
                }
                export_data['tracks'].append(track_data)
                
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
            
        self.logger.info(f"跟踪结果已导出到: {output_path}")
        
    def __del__(self):
        """
        析构函数，清理资源
        """
        if hasattr(self, 'feature_extractor') and self.feature_extractor:
            del self.feature_extractor