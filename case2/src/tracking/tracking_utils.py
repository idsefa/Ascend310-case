import numpy as np
from typing import List, Tuple, Dict, Optional
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from .detection import Detection
from .track import Track

def associate_detections_to_tracks(detections: List[Detection], 
                                  tracks: List[Track],
                                  distance_threshold: float = 0.7,
                                  use_appearance: bool = True,
                                  use_motion: bool = True) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
    """
    将检测结果关联到跟踪目标
    
    Args:
        detections: 检测结果列表
        tracks: 跟踪目标列表
        distance_threshold: 距离阈值
        use_appearance: 是否使用外观特征
        use_motion: 是否使用运动信息
        
    Returns:
        matches: 匹配对列表 [(detection_idx, track_idx), ...]
        unmatched_detections: 未匹配的检测索引
        unmatched_tracks: 未匹配的跟踪索引
    """
    if len(detections) == 0 or len(tracks) == 0:
        return [], list(range(len(detections))), list(range(len(tracks)))
        
    # 计算距离矩阵
    distance_matrix = compute_distance_matrix(
        detections, tracks, use_appearance, use_motion
    )
    
    # 应用距离阈值
    distance_matrix[distance_matrix > distance_threshold] = distance_threshold + 1e-5
    
    # 匈牙利算法求解最优匹配
    row_indices, col_indices = linear_sum_assignment(distance_matrix)
    
    # 提取有效匹配
    matches = []
    for row, col in zip(row_indices, col_indices):
        if distance_matrix[row, col] <= distance_threshold:
            matches.append((row, col))
            
    # 找出未匹配的检测和跟踪
    matched_detection_indices = set([m[0] for m in matches])
    matched_track_indices = set([m[1] for m in matches])
    
    unmatched_detections = [i for i in range(len(detections)) 
                           if i not in matched_detection_indices]
    unmatched_tracks = [i for i in range(len(tracks)) 
                       if i not in matched_track_indices]
                       
    return matches, unmatched_detections, unmatched_tracks

def compute_distance_matrix(detections: List[Detection], 
                           tracks: List[Track],
                           use_appearance: bool = True,
                           use_motion: bool = True) -> np.ndarray:
    """
    计算检测结果和跟踪目标之间的距离矩阵
    
    Args:
        detections: 检测结果列表
        tracks: 跟踪目标列表
        use_appearance: 是否使用外观特征
        use_motion: 是否使用运动信息
        
    Returns:
        距离矩阵 [num_detections, num_tracks]
    """
    if len(detections) == 0 or len(tracks) == 0:
        return np.empty((len(detections), len(tracks)))
        
    # 初始化距离矩阵
    distance_matrix = np.zeros((len(detections), len(tracks)))
    
    # 计算IoU距离
    iou_matrix = compute_iou_distance_matrix(detections, tracks)
    
    # 计算外观特征距离
    if use_appearance:
        appearance_matrix = compute_appearance_distance_matrix(detections, tracks)
    else:
        appearance_matrix = np.zeros_like(iou_matrix)
        
    # 计算运动距离
    if use_motion:
        motion_matrix = compute_motion_distance_matrix(detections, tracks)
    else:
        motion_matrix = np.zeros_like(iou_matrix)
        
    # 加权融合不同距离
    w_iou = 0.5
    w_appearance = 0.3
    w_motion = 0.2
    
    distance_matrix = (w_iou * iou_matrix + 
                      w_appearance * appearance_matrix + 
                      w_motion * motion_matrix)
                      
    return distance_matrix

def compute_iou_distance_matrix(detections: List[Detection], 
                               tracks: List[Track]) -> np.ndarray:
    """
    计算IoU距离矩阵
    
    Args:
        detections: 检测结果列表
        tracks: 跟踪目标列表
        
    Returns:
        IoU距离矩阵
    """
    if len(detections) == 0 or len(tracks) == 0:
        return np.empty((len(detections), len(tracks)))
        
    # 获取检测框
    detection_boxes = np.array([det.to_xyxy() for det in detections])
    track_boxes = np.array([track.to_xyxy() for track in tracks])
    
    # 计算IoU矩阵
    iou_matrix = compute_iou_matrix_vectorized(detection_boxes, track_boxes)
    
    # 转换为距离（1 - IoU）
    iou_distance_matrix = 1.0 - iou_matrix
    
    return iou_distance_matrix

def compute_appearance_distance_matrix(detections: List[Detection], 
                                     tracks: List[Track]) -> np.ndarray:
    """
    计算外观特征距离矩阵
    
    Args:
        detections: 检测结果列表
        tracks: 跟踪目标列表
        
    Returns:
        外观特征距离矩阵
    """
    if len(detections) == 0 or len(tracks) == 0:
        return np.empty((len(detections), len(tracks)))
        
    distance_matrix = np.full((len(detections), len(tracks)), 2.0)  # 最大余弦距离
    
    for i, detection in enumerate(detections):
        for j, track in enumerate(tracks):
            if detection.feature is not None and track.features:
                # 计算与跟踪目标特征库的最小距离
                track_feature = track.get_smooth_feature()
                if track_feature is not None:
                    # 计算余弦距离
                    cosine_sim = np.dot(detection.feature, track_feature)
                    cosine_dist = 1.0 - cosine_sim
                    distance_matrix[i, j] = np.clip(cosine_dist, 0.0, 2.0)
                    
    return distance_matrix

def compute_motion_distance_matrix(detections: List[Detection], 
                                  tracks: List[Track]) -> np.ndarray:
    """
    计算运动距离矩阵
    
    Args:
        detections: 检测结果列表
        tracks: 跟踪目标列表
        
    Returns:
        运动距离矩阵
    """
    if len(detections) == 0 or len(tracks) == 0:
        return np.empty((len(detections), len(tracks)))
        
    distance_matrix = np.zeros((len(detections), len(tracks)))
    
    for i, detection in enumerate(detections):
        for j, track in enumerate(tracks):
            # 预测位置与检测位置的距离
            predicted_center = track.mean[:2]  # 预测的中心点
            detection_center = detection.center
            
            # 计算欧氏距离
            euclidean_dist = np.linalg.norm(predicted_center - detection_center)
            
            # 归一化距离（基于目标尺寸）
            target_size = max(detection.width, detection.height)
            normalized_dist = euclidean_dist / max(target_size, 1.0)
            
            distance_matrix[i, j] = min(normalized_dist, 2.0)  # 限制最大距离
            
    return distance_matrix

def compute_iou_matrix_vectorized(boxes1: np.ndarray, boxes2: np.ndarray) -> np.ndarray:
    """
    向量化计算IoU矩阵
    
    Args:
        boxes1: 第一组边界框 [N, 4] (x1, y1, x2, y2)
        boxes2: 第二组边界框 [M, 4] (x1, y1, x2, y2)
        
    Returns:
        IoU矩阵 [N, M]
    """
    if len(boxes1) == 0 or len(boxes2) == 0:
        return np.empty((len(boxes1), len(boxes2)))
        
    # 扩展维度用于广播
    boxes1 = boxes1[:, None, :]  # [N, 1, 4]
    boxes2 = boxes2[None, :, :]  # [1, M, 4]
    
    # 计算交集
    x1 = np.maximum(boxes1[:, :, 0], boxes2[:, :, 0])
    y1 = np.maximum(boxes1[:, :, 1], boxes2[:, :, 1])
    x2 = np.minimum(boxes1[:, :, 2], boxes2[:, :, 2])
    y2 = np.minimum(boxes1[:, :, 3], boxes2[:, :, 3])
    
    # 交集面积
    intersection = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
    
    # 计算各自面积
    area1 = (boxes1[:, :, 2] - boxes1[:, :, 0]) * (boxes1[:, :, 3] - boxes1[:, :, 1])
    area2 = (boxes2[:, :, 2] - boxes2[:, :, 0]) * (boxes2[:, :, 3] - boxes2[:, :, 1])
    
    # 并集面积
    union = area1 + area2 - intersection
    
    # IoU
    iou = intersection / np.maximum(union, 1e-8)
    
    return iou

def gate_cost_matrix(cost_matrix: np.ndarray, 
                    tracks: List[Track], 
                    detections: List[Detection],
                    gating_threshold: float = 9.4877) -> np.ndarray:
    """
    使用卡尔曼滤波器的门控机制过滤代价矩阵
    
    Args:
        cost_matrix: 代价矩阵
        tracks: 跟踪目标列表
        detections: 检测结果列表
        gating_threshold: 门控阈值（卡方分布95%置信度）
        
    Returns:
        门控后的代价矩阵
    """
    gated_cost = cost_matrix.copy()
    
    for i, track in enumerate(tracks):
        # 获取检测的观测值
        measurements = np.array([det.to_xyah() for det in detections])
        
        if len(measurements) == 0:
            continue
            
        # 计算门控距离
        gating_distance = track.kf.gating_distance(
            track.mean, track.covariance, measurements, only_position=False
        )
        
        # 应用门控
        gated_cost[gating_distance > gating_threshold, i] = 1e5  # 设置为很大的值
        
    return gated_cost

def cascade_matching(tracks: List[Track], 
                    detections: List[Detection],
                    distance_threshold: float = 0.7,
                    cascade_depth: int = 4) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
    """
    级联匹配算法
    
    Args:
        tracks: 跟踪目标列表
        detections: 检测结果列表
        distance_threshold: 距离阈值
        cascade_depth: 级联深度
        
    Returns:
        matches: 匹配对列表
        unmatched_detections: 未匹配的检测索引
        unmatched_tracks: 未匹配的跟踪索引
    """
    matches = []
    unmatched_detections = list(range(len(detections)))
    
    # 按照time_since_update分组跟踪目标
    track_indices_by_age = {}
    for i, track in enumerate(tracks):
        age = min(track.time_since_update, cascade_depth - 1)
        if age not in track_indices_by_age:
            track_indices_by_age[age] = []
        track_indices_by_age[age].append(i)
        
    # 级联匹配
    for age in range(cascade_depth):
        if age not in track_indices_by_age:
            continue
            
        track_indices = track_indices_by_age[age]
        
        if len(unmatched_detections) == 0 or len(track_indices) == 0:
            continue
            
        # 构建子问题
        sub_detections = [detections[i] for i in unmatched_detections]
        sub_tracks = [tracks[i] for i in track_indices]
        
        # 计算距离矩阵
        distance_matrix = compute_distance_matrix(sub_detections, sub_tracks)
        
        # 门控
        distance_matrix = gate_cost_matrix(distance_matrix, sub_tracks, sub_detections)
        
        # 匹配
        sub_matches, sub_unmatched_detections, sub_unmatched_tracks = linear_assignment(
            distance_matrix, distance_threshold
        )
        
        # 转换索引
        for det_idx, track_idx in sub_matches:
            matches.append((unmatched_detections[det_idx], track_indices[track_idx]))
            
        # 更新未匹配的检测
        unmatched_detections = [unmatched_detections[i] for i in sub_unmatched_detections]
        
    # 未匹配的跟踪
    matched_track_indices = set([m[1] for m in matches])
    unmatched_tracks = [i for i in range(len(tracks)) if i not in matched_track_indices]
    
    return matches, unmatched_detections, unmatched_tracks

def linear_assignment(cost_matrix: np.ndarray, 
                     threshold: float) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
    """
    线性分配算法（匈牙利算法）
    
    Args:
        cost_matrix: 代价矩阵
        threshold: 阈值
        
    Returns:
        matches: 匹配对列表
        unmatched_rows: 未匹配的行索引
        unmatched_cols: 未匹配的列索引
    """
    if cost_matrix.size == 0:
        return [], list(range(cost_matrix.shape[0])), list(range(cost_matrix.shape[1]))
        
    # 应用阈值
    cost_matrix = cost_matrix.copy()
    cost_matrix[cost_matrix > threshold] = threshold + 1e-4
    
    # 匈牙利算法
    row_indices, col_indices = linear_sum_assignment(cost_matrix)
    
    # 提取有效匹配
    matches = []
    for row, col in zip(row_indices, col_indices):
        if cost_matrix[row, col] <= threshold:
            matches.append((row, col))
            
    # 未匹配的行和列
    matched_rows = set([m[0] for m in matches])
    matched_cols = set([m[1] for m in matches])
    
    unmatched_rows = [i for i in range(cost_matrix.shape[0]) if i not in matched_rows]
    unmatched_cols = [i for i in range(cost_matrix.shape[1]) if i not in matched_cols]
    
    return matches, unmatched_rows, unmatched_cols

def non_max_suppression_tracks(tracks: List[Track], 
                              overlap_threshold: float = 0.5) -> List[Track]:
    """
    对跟踪结果应用非极大值抑制
    
    Args:
        tracks: 跟踪目标列表
        overlap_threshold: 重叠阈值
        
    Returns:
        NMS后的跟踪目标列表
    """
    if len(tracks) <= 1:
        return tracks
        
    # 按照跟踪质量排序
    tracks_with_quality = [(track, track.get_track_quality()) for track in tracks]
    tracks_with_quality.sort(key=lambda x: x[1], reverse=True)
    
    # NMS
    keep_tracks = []
    used = set()
    
    for i, (track, quality) in enumerate(tracks_with_quality):
        if i in used:
            continue
            
        keep_tracks.append(track)
        
        # 计算与其他跟踪的重叠
        track_bbox = track.to_xyxy()
        
        for j, (other_track, _) in enumerate(tracks_with_quality[i+1:], i+1):
            if j in used:
                continue
                
            other_bbox = other_track.to_xyxy()
            
            # 计算IoU
            iou = compute_bbox_iou(track_bbox, other_bbox)
            
            if iou > overlap_threshold:
                used.add(j)
                
    return keep_tracks

def compute_bbox_iou(bbox1: np.ndarray, bbox2: np.ndarray) -> float:
    """
    计算两个边界框的IoU
    
    Args:
        bbox1: 边界框1 [x1, y1, x2, y2]
        bbox2: 边界框2 [x1, y1, x2, y2]
        
    Returns:
        IoU值
    """
    # 计算交集
    x1 = max(bbox1[0], bbox2[0])
    y1 = max(bbox1[1], bbox2[1])
    x2 = min(bbox1[2], bbox2[2])
    y2 = min(bbox1[3], bbox2[3])
    
    if x2 <= x1 or y2 <= y1:
        return 0.0
        
    intersection = (x2 - x1) * (y2 - y1)
    
    # 计算并集
    area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
    area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
    union = area1 + area2 - intersection
    
    return intersection / union if union > 0 else 0.0