import cv2
import numpy as np
from typing import List, Tuple, Dict, Optional
import math

def preprocess_image(image: np.ndarray, target_size: Tuple[int, int], 
                    preprocessing_config: Dict) -> Tuple[np.ndarray, float, Tuple[int, int]]:
    """
    预处理输入图像
    
    Args:
        image: 输入图像 (BGR格式)
        target_size: 目标尺寸 (width, height)
        preprocessing_config: 预处理配置
        
    Returns:
        processed_image: 预处理后的图像
        scale_factor: 缩放因子
        pad_info: 填充信息 (pad_x, pad_y)
    """
    h, w = image.shape[:2]
    target_w, target_h = target_size
    
    # 计算缩放比例，保持宽高比
    scale = min(target_w / w, target_h / h)
    
    # 计算新的尺寸
    new_w = int(w * scale)
    new_h = int(h * scale)
    
    # 缩放图像
    resize_method = preprocessing_config.get('resize_method', 'bilinear')
    if resize_method == 'bilinear':
        resized_image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    else:
        resized_image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_NEAREST)
    
    # 创建目标尺寸的画布并居中放置
    canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
    pad_x = (target_w - new_w) // 2
    pad_y = (target_h - new_h) // 2
    
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized_image
    
    # 转换为RGB格式
    canvas_rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
    
    # 归一化
    canvas_rgb = canvas_rgb.astype(np.float32) / 255.0
    
    # 标准化
    normalize_config = preprocessing_config.get('normalize', {})
    if normalize_config:
        mean = np.array(normalize_config['mean'], dtype=np.float32)
        std = np.array(normalize_config['std'], dtype=np.float32)
        canvas_rgb = (canvas_rgb - mean) / std
    
    # 转换为NCHW格式
    canvas_rgb = np.transpose(canvas_rgb, (2, 0, 1))
    canvas_rgb = np.expand_dims(canvas_rgb, axis=0)
    
    return canvas_rgb, scale, (pad_x, pad_y)

def postprocess_detections(outputs: List[np.ndarray], 
                         original_shape: Tuple[int, int],
                         scale_factor: float,
                         pad_info: Tuple[int, int],
                         confidence_threshold: float,
                         nms_threshold: float,
                         target_classes: set) -> List[Dict]:
    """
    后处理检测结果
    
    Args:
        outputs: 模型输出
        original_shape: 原始图像尺寸 (height, width)
        scale_factor: 缩放因子
        pad_info: 填充信息
        confidence_threshold: 置信度阈值
        nms_threshold: NMS阈值
        target_classes: 目标类别集合
        
    Returns:
        检测结果列表
    """
    # SSD MobileNet输出格式：
    # outputs[0]: 检测框 [batch, num_detections, 4]
    # outputs[1]: 类别概率 [batch, num_detections, num_classes]
    # outputs[2]: 检测数量 [batch]
    
    if len(outputs) < 3:
        return []
        
    boxes = outputs[0][0]  # [num_detections, 4]
    scores = outputs[1][0]  # [num_detections, num_classes]
    num_detections = int(outputs[2][0])  # 检测数量
    
    detections = []
    original_h, original_w = original_shape
    pad_x, pad_y = pad_info
    
    for i in range(min(num_detections, len(boxes))):
        # 获取最高置信度的类别
        class_scores = scores[i]
        class_id = np.argmax(class_scores)
        confidence = class_scores[class_id]
        
        # 过滤低置信度和非目标类别
        if confidence < confidence_threshold or class_id not in target_classes:
            continue
            
        # 获取检测框坐标 (归一化坐标)
        y1, x1, y2, x2 = boxes[i]
        
        # 转换为像素坐标
        x1 = x1 * 300 - pad_x  # 假设输入尺寸为300x300
        y1 = y1 * 300 - pad_y
        x2 = x2 * 300 - pad_x
        y2 = y2 * 300 - pad_y
        
        # 缩放到原始图像尺寸
        x1 = int(x1 / scale_factor)
        y1 = int(y1 / scale_factor)
        x2 = int(x2 / scale_factor)
        y2 = int(y2 / scale_factor)
        
        # 限制在图像范围内
        x1 = max(0, min(x1, original_w))
        y1 = max(0, min(y1, original_h))
        x2 = max(0, min(x2, original_w))
        y2 = max(0, min(y2, original_h))
        
        # 过滤无效检测框
        if x2 <= x1 or y2 <= y1:
            continue
            
        detections.append({
            'bbox': [x1, y1, x2, y2],
            'confidence': float(confidence),
            'class_id': int(class_id)
        })
    
    # 应用非极大值抑制
    if len(detections) > 1:
        detections = apply_nms(detections, nms_threshold)
    
    return detections

def apply_nms(detections: List[Dict], nms_threshold: float) -> List[Dict]:
    """
    应用非极大值抑制
    
    Args:
        detections: 检测结果列表
        nms_threshold: NMS阈值
        
    Returns:
        NMS后的检测结果
    """
    if len(detections) <= 1:
        return detections
        
    # 按置信度排序
    detections.sort(key=lambda x: x['confidence'], reverse=True)
    
    # 计算IoU矩阵
    boxes = np.array([det['bbox'] for det in detections])
    ious = compute_iou_matrix(boxes)
    
    # NMS算法
    keep = []
    used = set()
    
    for i in range(len(detections)):
        if i in used:
            continue
            
        keep.append(i)
        
        # 标记重叠度高的检测框
        for j in range(i + 1, len(detections)):
            if j not in used and ious[i, j] > nms_threshold:
                # 如果是同一类别，则抑制
                if detections[i]['class_id'] == detections[j]['class_id']:
                    used.add(j)
    
    return [detections[i] for i in keep]

def compute_iou_matrix(boxes: np.ndarray) -> np.ndarray:
    """
    计算检测框的IoU矩阵
    
    Args:
        boxes: 检测框数组 [N, 4] (x1, y1, x2, y2)
        
    Returns:
        IoU矩阵 [N, N]
    """
    n = len(boxes)
    ious = np.zeros((n, n))
    
    for i in range(n):
        for j in range(i + 1, n):
            iou = compute_iou(boxes[i], boxes[j])
            ious[i, j] = iou
            ious[j, i] = iou
            
    return ious

def compute_iou(box1: np.ndarray, box2: np.ndarray) -> float:
    """
    计算两个检测框的IoU
    
    Args:
        box1: 检测框1 [x1, y1, x2, y2]
        box2: 检测框2 [x1, y1, x2, y2]
        
    Returns:
        IoU值
    """
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    
    if x2 <= x1 or y2 <= y1:
        return 0.0
        
    intersection = (x2 - x1) * (y2 - y1)
    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    union = area1 + area2 - intersection
    
    return intersection / union if union > 0 else 0.0

def draw_detections(image: np.ndarray, detections: List[Dict], 
                   class_colors: Optional[Dict] = None) -> np.ndarray:
    """
    在图像上绘制检测结果
    
    Args:
        image: 输入图像
        detections: 检测结果列表
        class_colors: 类别颜色映射
        
    Returns:
        绘制了检测框的图像
    """
    result_image = image.copy()
    
    # 默认颜色
    if class_colors is None:
        class_colors = {}
        
    for detection in detections:
        bbox = detection['bbox']
        confidence = detection['confidence']
        class_name = detection.get('class_name', f"class_{detection['class_id']}")
        
        x1, y1, x2, y2 = bbox
        
        # 获取颜色
        if class_name in class_colors:
            color = class_colors[class_name]
        else:
            # 根据类别ID生成颜色
            class_id = detection['class_id']
            color = (
                int((class_id * 50) % 255),
                int((class_id * 80) % 255),
                int((class_id * 120) % 255)
            )
            
        # 绘制检测框
        cv2.rectangle(result_image, (x1, y1), (x2, y2), color, 2)
        
        # 绘制标签
        label = f"{class_name}: {confidence:.2f}"
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
        
        # 标签背景
        cv2.rectangle(result_image, 
                     (x1, y1 - label_size[1] - 10), 
                     (x1 + label_size[0], y1), 
                     color, -1)
        
        # 标签文字
        cv2.putText(result_image, label, 
                   (x1, y1 - 5), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, 
                   (255, 255, 255), 2)
        
    return result_image

def resize_detections(detections: List[Dict], 
                     original_size: Tuple[int, int], 
                     new_size: Tuple[int, int]) -> List[Dict]:
    """
    调整检测结果的尺寸
    
    Args:
        detections: 检测结果列表
        original_size: 原始尺寸 (width, height)
        new_size: 新尺寸 (width, height)
        
    Returns:
        调整后的检测结果
    """
    if not detections:
        return detections
        
    orig_w, orig_h = original_size
    new_w, new_h = new_size
    
    scale_x = new_w / orig_w
    scale_y = new_h / orig_h
    
    resized_detections = []
    for detection in detections:
        bbox = detection['bbox']
        x1, y1, x2, y2 = bbox
        
        # 调整坐标
        new_bbox = [
            int(x1 * scale_x),
            int(y1 * scale_y),
            int(x2 * scale_x),
            int(y2 * scale_y)
        ]
        
        new_detection = detection.copy()
        new_detection['bbox'] = new_bbox
        resized_detections.append(new_detection)
        
    return resized_detections

def filter_detections_by_area(detections: List[Dict], 
                             image_area: int, 
                             min_ratio: float = 0.001, 
                             max_ratio: float = 0.8) -> List[Dict]:
    """
    根据检测框面积比例过滤检测结果
    
    Args:
        detections: 检测结果列表
        image_area: 图像总面积
        min_ratio: 最小面积比例
        max_ratio: 最大面积比例
        
    Returns:
        过滤后的检测结果
    """
    filtered_detections = []
    
    for detection in detections:
        bbox = detection['bbox']
        x1, y1, x2, y2 = bbox
        
        box_area = (x2 - x1) * (y2 - y1)
        area_ratio = box_area / image_area
        
        if min_ratio <= area_ratio <= max_ratio:
            filtered_detections.append(detection)
            
    return filtered_detections