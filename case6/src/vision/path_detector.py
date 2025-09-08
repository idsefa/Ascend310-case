#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
路径检测器模块
用于检测道路、车道线和可行驶路径
"""

import cv2
import numpy as np
import time
from loguru import logger
from typing import List, Tuple, Optional

class PathInfo:
    """路径信息类"""
    
    def __init__(self):
        self.center_line = []  # 中心线点列表
        self.left_boundary = []  # 左边界点列表
        self.right_boundary = []  # 右边界点列表
        self.width = 0  # 路径宽度
        self.curvature = 0  # 曲率
        self.direction = 0  # 方向角度
        self.confidence = 0  # 置信度
        self.drivable_area = None  # 可行驶区域mask
        self.timestamp = time.time()
        
    def is_valid(self):
        """检查路径信息是否有效"""
        return len(self.center_line) > 0 and self.confidence > 0.5
        
    def get_steering_angle(self, lookahead_distance=50):
        """计算转向角度"""
        if len(self.center_line) < 2:
            return 0
            
        # 找到前瞻点
        target_point = None
        for point in self.center_line:
            if point[1] < lookahead_distance:  # y坐标小于前瞻距离
                target_point = point
                break
                
        if target_point is None:
            target_point = self.center_line[0]
            
        # 计算转向角度
        image_center = 320  # 假设图像宽度640
        angle = np.arctan2(target_point[0] - image_center, target_point[1])
        return np.degrees(angle)

class PathDetector:
    """路径检测器类"""
    
    def __init__(self, config, inference_engine=None):
        self.config = config
        self.inference_engine = inference_engine
        
        # 模型参数
        self.model_path = config.model_path
        self.input_size = config.input_size
        
        # 图像处理参数
        self.roi_vertices = None  # 感兴趣区域顶点
        self.perspective_matrix = None  # 透视变换矩阵
        self.inv_perspective_matrix = None  # 逆透视变换矩阵
        
        # 车道线检测参数
        self.canny_low = 50
        self.canny_high = 150
        self.hough_threshold = 20
        self.hough_min_line_length = 20
        self.hough_max_line_gap = 300
        
        # 颜色阈值
        self.white_threshold = 200
        self.yellow_lower = np.array([20, 100, 100], dtype=np.uint8)
        self.yellow_upper = np.array([30, 255, 255], dtype=np.uint8)
        
        # 性能统计
        self.detection_times = []
        self.detection_count = 0
        
    def initialize(self):
        """初始化路径检测器"""
        try:
            logger.info("初始化路径检测器...")
            
            # 设置感兴趣区域
            self._setup_roi()
            
            # 设置透视变换
            self._setup_perspective_transform()
            
            if self.inference_engine and self.model_path:
                # 使用深度学习模型
                logger.info("使用深度学习路径检测模型")
                return self.inference_engine.load_model(self.model_path)
            else:
                # 使用传统计算机视觉方法
                logger.info("使用传统计算机视觉方法")
                return True
                
        except Exception as e:
            logger.error(f"路径检测器初始化失败: {e}")
            return False
            
    def _setup_roi(self):
        """设置感兴趣区域"""
        # 假设图像尺寸为640x480
        height, width = 480, 640
        
        # 定义梯形ROI区域
        self.roi_vertices = np.array([
            [(0, height),
             (width//4, height//2),
             (3*width//4, height//2),
             (width, height)]
        ], dtype=np.int32)
        
    def _setup_perspective_transform(self):
        """设置透视变换"""
        # 源点（图像中的梯形）
        src_points = np.float32([
            [200, 480],  # 左下
            [280, 300],  # 左上
            [360, 300],  # 右上
            [440, 480]   # 右下
        ])
        
        # 目标点（鸟瞰图中的矩形）
        dst_points = np.float32([
            [200, 480],  # 左下
            [200, 0],    # 左上
            [440, 0],    # 右上
            [440, 480]   # 右下
        ])
        
        # 计算透视变换矩阵
        self.perspective_matrix = cv2.getPerspectiveTransform(src_points, dst_points)
        self.inv_perspective_matrix = cv2.getPerspectiveTransform(dst_points, src_points)
        
    def detect(self, image):
        """检测图像中的路径"""
        if image is None:
            return PathInfo()
            
        start_time = time.time()
        
        try:
            if self.inference_engine and self.model_path:
                # 使用深度学习检测
                path_info = self._detect_with_model(image)
            else:
                # 使用传统方法检测
                path_info = self._detect_with_cv(image)
                
            # 记录检测时间
            detection_time = time.time() - start_time
            self.detection_times.append(detection_time)
            if len(self.detection_times) > 100:
                self.detection_times.pop(0)
                
            self.detection_count += 1
            
            return path_info
            
        except Exception as e:
            logger.error(f"路径检测失败: {e}")
            return PathInfo()
            
    def _detect_with_model(self, image):
        """使用深度学习模型检测路径"""
        try:
            # 预处理图像
            input_data = self._preprocess_for_model(image)
            
            # 推理
            outputs = self.inference_engine.infer(input_data)
            
            # 后处理
            path_info = self._postprocess_model_output(outputs, image.shape)
            
            return path_info
            
        except Exception as e:
            logger.error(f"模型路径检测失败: {e}")
            return PathInfo()
            
    def _detect_with_cv(self, image):
        """使用传统计算机视觉方法检测路径"""
        path_info = PathInfo()
        
        try:
            # 预处理
            processed = self._preprocess_image(image)
            
            # 检测车道线
            left_line, right_line = self._detect_lane_lines(processed)
            
            # 计算中心线
            center_line = self._calculate_center_line(left_line, right_line, image.shape)
            
            # 填充路径信息
            path_info.left_boundary = left_line
            path_info.right_boundary = right_line
            path_info.center_line = center_line
            path_info.width = self._calculate_path_width(left_line, right_line)
            path_info.curvature = self._calculate_curvature(center_line)
            path_info.direction = self._calculate_direction(center_line)
            path_info.confidence = self._calculate_confidence(left_line, right_line)
            path_info.drivable_area = self._generate_drivable_area(left_line, right_line, image.shape)
            
            return path_info
            
        except Exception as e:
            logger.error(f"传统方法路径检测失败: {e}")
            return path_info
            
    def _preprocess_image(self, image):
        """预处理图像"""
        # 转换为灰度图
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # 高斯模糊
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # 边缘检测
        edges = cv2.Canny(blurred, self.canny_low, self.canny_high)
        
        # 应用ROI mask
        masked = self._apply_roi_mask(edges)
        
        return masked
        
    def _apply_roi_mask(self, image):
        """应用感兴趣区域mask"""
        mask = np.zeros_like(image)
        cv2.fillPoly(mask, self.roi_vertices, 255)
        masked = cv2.bitwise_and(image, mask)
        return masked
        
    def _detect_lane_lines(self, image):
        """检测车道线"""
        # 霍夫变换检测直线
        lines = cv2.HoughLinesP(image, 1, np.pi/180, 
                               self.hough_threshold,
                               minLineLength=self.hough_min_line_length,
                               maxLineGap=self.hough_max_line_gap)
        
        if lines is None:
            return [], []
            
        # 分离左右车道线
        left_lines = []
        right_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            
            # 计算斜率
            if x2 - x1 == 0:
                continue
            slope = (y2 - y1) / (x2 - x1)
            
            # 根据斜率和位置分类
            if slope < -0.5 and x1 < 320:  # 左车道线
                left_lines.append(line[0])
            elif slope > 0.5 and x1 > 320:  # 右车道线
                right_lines.append(line[0])
                
        # 拟合车道线
        left_line = self._fit_line(left_lines)
        right_line = self._fit_line(right_lines)
        
        return left_line, right_line
        
    def _fit_line(self, lines):
        """拟合直线"""
        if not lines:
            return []
            
        # 提取所有点
        points = []
        for line in lines:
            x1, y1, x2, y2 = line
            points.extend([(x1, y1), (x2, y2)])
            
        if len(points) < 2:
            return []
            
        # 使用最小二乘法拟合直线
        points = np.array(points)
        x_coords = points[:, 0]
        y_coords = points[:, 1]
        
        # 拟合一次多项式 y = ax + b
        if len(np.unique(x_coords)) < 2:
            return []
            
        coeffs = np.polyfit(y_coords, x_coords, 1)
        
        # 生成线段点
        y_min = min(y_coords)
        y_max = max(y_coords)
        
        line_points = []
        for y in range(int(y_min), int(y_max), 10):
            x = int(coeffs[0] * y + coeffs[1])
            line_points.append((x, y))
            
        return line_points
        
    def _calculate_center_line(self, left_line, right_line, image_shape):
        """计算中心线"""
        if not left_line and not right_line:
            return []
            
        height = image_shape[0]
        center_points = []
        
        # 如果只有一条线，使用图像中心作为参考
        if not left_line:
            for point in right_line:
                center_x = point[0] - 100  # 假设车道宽度200像素
                center_points.append((center_x, point[1]))
        elif not right_line:
            for point in left_line:
                center_x = point[0] + 100
                center_points.append((center_x, point[1]))
        else:
            # 两条线都存在，计算中点
            min_len = min(len(left_line), len(right_line))
            for i in range(min_len):
                left_x = left_line[i][0]
                right_x = right_line[i][0]
                y = (left_line[i][1] + right_line[i][1]) // 2
                center_x = (left_x + right_x) // 2
                center_points.append((center_x, y))
                
        return center_points
        
    def _calculate_path_width(self, left_line, right_line):
        """计算路径宽度"""
        if not left_line or not right_line:
            return 0
            
        # 计算平均宽度
        widths = []
        min_len = min(len(left_line), len(right_line))
        
        for i in range(min_len):
            width = abs(right_line[i][0] - left_line[i][0])
            widths.append(width)
            
        return np.mean(widths) if widths else 0
        
    def _calculate_curvature(self, center_line):
        """计算曲率"""
        if len(center_line) < 3:
            return 0
            
        # 使用三点法计算曲率
        points = np.array(center_line)
        if len(points) < 3:
            return 0
            
        # 取前、中、后三个点
        p1 = points[0]
        p2 = points[len(points)//2]
        p3 = points[-1]
        
        # 计算曲率半径
        try:
            # 使用三点圆弧公式
            a = np.linalg.norm(p2 - p1)
            b = np.linalg.norm(p3 - p2)
            c = np.linalg.norm(p3 - p1)
            
            s = (a + b + c) / 2
            area = np.sqrt(s * (s - a) * (s - b) * (s - c))
            
            if area == 0:
                return 0
                
            radius = (a * b * c) / (4 * area)
            curvature = 1 / radius if radius > 0 else 0
            
            return curvature
            
        except:
            return 0
            
    def _calculate_direction(self, center_line):
        """计算方向角度"""
        if len(center_line) < 2:
            return 0
            
        # 使用起点和终点计算方向
        start_point = center_line[-1]  # 远端点
        end_point = center_line[0]     # 近端点
        
        dx = end_point[0] - start_point[0]
        dy = end_point[1] - start_point[1]
        
        angle = np.arctan2(dx, dy)
        return np.degrees(angle)
        
    def _calculate_confidence(self, left_line, right_line):
        """计算置信度"""
        confidence = 0
        
        # 基于检测到的线段数量
        if left_line:
            confidence += 0.5
        if right_line:
            confidence += 0.5
            
        # 基于线段长度
        total_length = len(left_line) + len(right_line)
        if total_length > 20:
            confidence *= 1.2
        elif total_length < 5:
            confidence *= 0.5
            
        return min(confidence, 1.0)
        
    def _generate_drivable_area(self, left_line, right_line, image_shape):
        """生成可行驶区域mask"""
        mask = np.zeros(image_shape[:2], dtype=np.uint8)
        
        if left_line and right_line:
            # 创建多边形
            polygon_points = []
            
            # 添加左边界点
            for point in left_line:
                polygon_points.append(point)
                
            # 添加右边界点（逆序）
            for point in reversed(right_line):
                polygon_points.append(point)
                
            if len(polygon_points) > 2:
                polygon = np.array(polygon_points, dtype=np.int32)
                cv2.fillPoly(mask, [polygon], 255)
                
        return mask
        
    def _preprocess_for_model(self, image):
        """为深度学习模型预处理图像"""
        # 调整大小
        resized = cv2.resize(image, self.input_size)
        
        # 归一化
        normalized = resized.astype(np.float32) / 255.0
        
        # 转换为模型输入格式
        input_data = np.transpose(normalized, (2, 0, 1))
        input_data = np.expand_dims(input_data, axis=0)
        
        return input_data
        
    def _postprocess_model_output(self, outputs, original_shape):
        """后处理模型输出"""
        path_info = PathInfo()
        
        # 这里需要根据具体模型的输出格式进行解析
        # 假设输出为分割mask
        if len(outputs) > 0:
            segmentation_mask = outputs[0][0]  # 假设第一个输出是分割结果
            
            # 调整到原始图像大小
            mask = cv2.resize(segmentation_mask, 
                            (original_shape[1], original_shape[0]))
            
            # 从分割结果提取路径信息
            path_info = self._extract_path_from_mask(mask)
            
        return path_info
        
    def _extract_path_from_mask(self, mask):
        """从分割mask提取路径信息"""
        path_info = PathInfo()
        
        try:
            # 二值化
            binary_mask = (mask > 0.5).astype(np.uint8) * 255
            
            # 查找轮廓
            contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # 找到最大轮廓
                largest_contour = max(contours, key=cv2.contourArea)
                
                # 提取中心线
                center_line = self._extract_centerline_from_contour(largest_contour)
                
                path_info.center_line = center_line
                path_info.drivable_area = binary_mask
                path_info.confidence = 0.8  # 模型检测的置信度
                
        except Exception as e:
            logger.error(f"从mask提取路径失败: {e}")
            
        return path_info
        
    def _extract_centerline_from_contour(self, contour):
        """从轮廓提取中心线"""
        # 简化的中心线提取
        # 实际应用中可能需要更复杂的算法
        center_points = []
        
        # 获取轮廓的边界矩形
        x, y, w, h = cv2.boundingRect(contour)
        
        # 在每个y坐标上找到轮廓的中心点
        for yi in range(y, y + h, 10):
            x_coords = []
            for point in contour:
                if abs(point[0][1] - yi) < 5:  # 在当前y坐标附近
                    x_coords.append(point[0][0])
                    
            if x_coords:
                center_x = int(np.mean(x_coords))
                center_points.append((center_x, yi))
                
        return center_points
        
    def draw_path_info(self, image, path_info):
        """在图像上绘制路径信息"""
        result_image = image.copy()
        
        # 绘制可行驶区域
        if path_info.drivable_area is not None:
            colored_mask = cv2.applyColorMap(path_info.drivable_area, cv2.COLORMAP_GREEN)
            result_image = cv2.addWeighted(result_image, 0.7, colored_mask, 0.3, 0)
            
        # 绘制边界线
        if path_info.left_boundary:
            points = np.array(path_info.left_boundary, dtype=np.int32)
            cv2.polylines(result_image, [points], False, (0, 255, 0), 3)
            
        if path_info.right_boundary:
            points = np.array(path_info.right_boundary, dtype=np.int32)
            cv2.polylines(result_image, [points], False, (0, 255, 0), 3)
            
        # 绘制中心线
        if path_info.center_line:
            points = np.array(path_info.center_line, dtype=np.int32)
            cv2.polylines(result_image, [points], False, (0, 0, 255), 2)
            
            # 绘制转向指示
            steering_angle = path_info.get_steering_angle()
            cv2.putText(result_image, f"Steering: {steering_angle:.1f}°", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                       
        # 绘制路径信息
        info_text = [
            f"Width: {path_info.width:.1f}",
            f"Curvature: {path_info.curvature:.3f}",
            f"Direction: {path_info.direction:.1f}°",
            f"Confidence: {path_info.confidence:.2f}"
        ]
        
        for i, text in enumerate(info_text):
            cv2.putText(result_image, text, (10, 60 + i * 25), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                       
        return result_image
        
    def get_performance_stats(self):
        """获取性能统计"""
        if not self.detection_times:
            return {}
            
        return {
            'avg_detection_time': np.mean(self.detection_times),
            'min_detection_time': np.min(self.detection_times),
            'max_detection_time': np.max(self.detection_times),
            'fps': 1.0 / np.mean(self.detection_times),
            'total_detections': self.detection_count
        }
        
    def is_healthy(self):
        """检查检测器健康状态"""
        if self.inference_engine:
            return self.inference_engine.is_healthy()
        return True
        
    def shutdown(self):
        """关闭路径检测器"""
        logger.info("关闭路径检测器")
        
        if self.inference_engine:
            self.inference_engine.unload_model()