#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数学工具模块
提供常用的数学计算函数，包括几何计算、坐标变换、滤波算法等
"""

import math
import numpy as np
from typing import Tuple, List, Optional, Union
from dataclasses import dataclass
from collections import deque

@dataclass
class Point2D:
    """二维点类"""
    x: float
    y: float
    
    def __add__(self, other: 'Point2D') -> 'Point2D':
        return Point2D(self.x + other.x, self.y + other.y)
        
    def __sub__(self, other: 'Point2D') -> 'Point2D':
        return Point2D(self.x - other.x, self.y - other.y)
        
    def __mul__(self, scalar: float) -> 'Point2D':
        return Point2D(self.x * scalar, self.y * scalar)
        
    def __truediv__(self, scalar: float) -> 'Point2D':
        return Point2D(self.x / scalar, self.y / scalar)
        
    def distance_to(self, other: 'Point2D') -> float:
        """计算到另一点的距离"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
        
    def angle_to(self, other: 'Point2D') -> float:
        """计算到另一点的角度（弧度）"""
        return math.atan2(other.y - self.y, other.x - self.x)
        
    def rotate(self, angle: float, center: Optional['Point2D'] = None) -> 'Point2D':
        """绕指定中心旋转"""
        if center is None:
            center = Point2D(0, 0)
            
        # 平移到原点
        translated = self - center
        
        # 旋转
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        rotated_x = translated.x * cos_a - translated.y * sin_a
        rotated_y = translated.x * sin_a + translated.y * cos_a
        
        # 平移回去
        return Point2D(rotated_x, rotated_y) + center
        
    def normalize(self) -> 'Point2D':
        """归一化向量"""
        length = math.sqrt(self.x**2 + self.y**2)
        if length == 0:
            return Point2D(0, 0)
        return Point2D(self.x / length, self.y / length)
        
    def to_tuple(self) -> Tuple[float, float]:
        """转换为元组"""
        return (self.x, self.y)
        
    def to_array(self) -> np.ndarray:
        """转换为numpy数组"""
        return np.array([self.x, self.y])

@dataclass
class Pose2D:
    """二维位姿类"""
    x: float
    y: float
    theta: float  # 角度（弧度）
    
    def to_point(self) -> Point2D:
        """转换为点"""
        return Point2D(self.x, self.y)
        
    def distance_to(self, other: 'Pose2D') -> float:
        """计算到另一位姿的距离"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
        
    def angle_difference(self, other: 'Pose2D') -> float:
        """计算角度差"""
        return normalize_angle(other.theta - self.theta)
        
    def transform_point(self, point: Point2D) -> Point2D:
        """将点从局部坐标系变换到全局坐标系"""
        cos_theta = math.cos(self.theta)
        sin_theta = math.sin(self.theta)
        
        global_x = self.x + point.x * cos_theta - point.y * sin_theta
        global_y = self.y + point.x * sin_theta + point.y * cos_theta
        
        return Point2D(global_x, global_y)
        
    def inverse_transform_point(self, point: Point2D) -> Point2D:
        """将点从全局坐标系变换到局部坐标系"""
        # 平移
        translated_x = point.x - self.x
        translated_y = point.y - self.y
        
        # 旋转
        cos_theta = math.cos(-self.theta)
        sin_theta = math.sin(-self.theta)
        
        local_x = translated_x * cos_theta - translated_y * sin_theta
        local_y = translated_x * sin_theta + translated_y * cos_theta
        
        return Point2D(local_x, local_y)
        
    def to_matrix(self) -> np.ndarray:
        """转换为变换矩阵"""
        cos_theta = math.cos(self.theta)
        sin_theta = math.sin(self.theta)
        
        return np.array([
            [cos_theta, -sin_theta, self.x],
            [sin_theta, cos_theta, self.y],
            [0, 0, 1]
        ])

class AngleUtils:
    """角度工具类"""
    
    @staticmethod
    def normalize_angle(angle: float) -> float:
        """将角度归一化到[-π, π]范围"""
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle
        
    @staticmethod
    def degrees_to_radians(degrees: float) -> float:
        """角度转弧度"""
        return degrees * math.pi / 180.0
        
    @staticmethod
    def radians_to_degrees(radians: float) -> float:
        """弧度转角度"""
        return radians * 180.0 / math.pi
        
    @staticmethod
    def angle_difference(angle1: float, angle2: float) -> float:
        """计算两个角度的差值"""
        diff = angle2 - angle1
        return AngleUtils.normalize_angle(diff)
        
    @staticmethod
    def interpolate_angle(angle1: float, angle2: float, t: float) -> float:
        """角度插值"""
        diff = AngleUtils.angle_difference(angle1, angle2)
        return AngleUtils.normalize_angle(angle1 + diff * t)

class GeometryUtils:
    """几何工具类"""
    
    @staticmethod
    def point_to_line_distance(point: Point2D, line_start: Point2D, line_end: Point2D) -> float:
        """计算点到直线的距离"""
        # 直线方程: ax + by + c = 0
        a = line_end.y - line_start.y
        b = line_start.x - line_end.x
        c = line_end.x * line_start.y - line_start.x * line_end.y
        
        # 点到直线距离公式
        distance = abs(a * point.x + b * point.y + c) / math.sqrt(a**2 + b**2)
        return distance
        
    @staticmethod
    def point_to_segment_distance(point: Point2D, seg_start: Point2D, seg_end: Point2D) -> float:
        """计算点到线段的距离"""
        # 线段向量
        seg_vec = seg_end - seg_start
        seg_length_sq = seg_vec.x**2 + seg_vec.y**2
        
        if seg_length_sq == 0:
            # 线段退化为点
            return point.distance_to(seg_start)
            
        # 计算投影参数
        point_vec = point - seg_start
        t = (point_vec.x * seg_vec.x + point_vec.y * seg_vec.y) / seg_length_sq
        
        if t < 0:
            # 投影在线段起点之前
            return point.distance_to(seg_start)
        elif t > 1:
            # 投影在线段终点之后
            return point.distance_to(seg_end)
        else:
            # 投影在线段上
            projection = seg_start + seg_vec * t
            return point.distance_to(projection)
            
    @staticmethod
    def closest_point_on_segment(point: Point2D, seg_start: Point2D, seg_end: Point2D) -> Point2D:
        """计算点在线段上的最近点"""
        seg_vec = seg_end - seg_start
        seg_length_sq = seg_vec.x**2 + seg_vec.y**2
        
        if seg_length_sq == 0:
            return seg_start
            
        point_vec = point - seg_start
        t = (point_vec.x * seg_vec.x + point_vec.y * seg_vec.y) / seg_length_sq
        t = max(0, min(1, t))  # 限制在[0, 1]范围内
        
        return seg_start + seg_vec * t
        
    @staticmethod
    def line_intersection(line1_start: Point2D, line1_end: Point2D, 
                         line2_start: Point2D, line2_end: Point2D) -> Optional[Point2D]:
        """计算两条直线的交点"""
        x1, y1 = line1_start.x, line1_start.y
        x2, y2 = line1_end.x, line1_end.y
        x3, y3 = line2_start.x, line2_start.y
        x4, y4 = line2_end.x, line2_end.y
        
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        
        if abs(denom) < 1e-10:
            # 平行线
            return None
            
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
        
        intersection_x = x1 + t * (x2 - x1)
        intersection_y = y1 + t * (y2 - y1)
        
        return Point2D(intersection_x, intersection_y)
        
    @staticmethod
    def polygon_area(points: List[Point2D]) -> float:
        """计算多边形面积（使用鞋带公式）"""
        if len(points) < 3:
            return 0.0
            
        area = 0.0
        n = len(points)
        
        for i in range(n):
            j = (i + 1) % n
            area += points[i].x * points[j].y
            area -= points[j].x * points[i].y
            
        return abs(area) / 2.0
        
    @staticmethod
    def point_in_polygon(point: Point2D, polygon: List[Point2D]) -> bool:
        """判断点是否在多边形内（射线法）"""
        if len(polygon) < 3:
            return False
            
        x, y = point.x, point.y
        n = len(polygon)
        inside = False
        
        p1x, p1y = polygon[0].x, polygon[0].y
        for i in range(1, n + 1):
            p2x, p2y = polygon[i % n].x, polygon[i % n].y
            
            if y > min(p1y, p2y):
                if y <= max(p1y, p2y):
                    if x <= max(p1x, p2x):
                        if p1y != p2y:
                            xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                        if p1x == p2x or x <= xinters:
                            inside = not inside
                            
            p1x, p1y = p2x, p2y
            
        return inside

class FilterUtils:
    """滤波工具类"""
    
    @staticmethod
    def moving_average(values: List[float], window_size: int) -> List[float]:
        """移动平均滤波"""
        if window_size <= 0 or len(values) == 0:
            return values
            
        result = []
        for i in range(len(values)):
            start_idx = max(0, i - window_size + 1)
            window = values[start_idx:i + 1]
            result.append(sum(window) / len(window))
            
        return result
        
    @staticmethod
    def exponential_smoothing(values: List[float], alpha: float) -> List[float]:
        """指数平滑滤波"""
        if not values or alpha <= 0 or alpha > 1:
            return values
            
        result = [values[0]]
        for i in range(1, len(values)):
            smoothed = alpha * values[i] + (1 - alpha) * result[-1]
            result.append(smoothed)
            
        return result
        
    @staticmethod
    def median_filter(values: List[float], window_size: int) -> List[float]:
        """中值滤波"""
        if window_size <= 0 or len(values) == 0:
            return values
            
        result = []
        half_window = window_size // 2
        
        for i in range(len(values)):
            start_idx = max(0, i - half_window)
            end_idx = min(len(values), i + half_window + 1)
            window = sorted(values[start_idx:end_idx])
            result.append(window[len(window) // 2])
            
        return result

class KalmanFilter:
    """一维卡尔曼滤波器"""
    
    def __init__(self, process_variance: float, measurement_variance: float, 
                 initial_value: float = 0.0, initial_variance: float = 1.0):
        self.process_variance = process_variance  # 过程噪声方差
        self.measurement_variance = measurement_variance  # 测量噪声方差
        self.state = initial_value  # 状态估计
        self.variance = initial_variance  # 状态方差
        
    def predict(self, control_input: float = 0.0):
        """预测步骤"""
        # 状态预测（假设状态转移矩阵为1）
        self.state += control_input
        
        # 方差预测
        self.variance += self.process_variance
        
    def update(self, measurement: float):
        """更新步骤"""
        # 卡尔曼增益
        kalman_gain = self.variance / (self.variance + self.measurement_variance)
        
        # 状态更新
        self.state += kalman_gain * (measurement - self.state)
        
        # 方差更新
        self.variance *= (1 - kalman_gain)
        
    def get_state(self) -> float:
        """获取当前状态估计"""
        return self.state
        
    def get_variance(self) -> float:
        """获取当前状态方差"""
        return self.variance

class MovingAverageFilter:
    """移动平均滤波器"""
    
    def __init__(self, window_size: int):
        self.window_size = max(1, window_size)
        self.values = deque(maxlen=self.window_size)
        
    def update(self, value: float) -> float:
        """更新滤波器并返回滤波后的值"""
        self.values.append(value)
        return sum(self.values) / len(self.values)
        
    def reset(self):
        """重置滤波器"""
        self.values.clear()
        
    def is_ready(self) -> bool:
        """检查滤波器是否已准备好（窗口已满）"""
        return len(self.values) == self.window_size

class LowPassFilter:
    """低通滤波器"""
    
    def __init__(self, cutoff_frequency: float, sample_rate: float):
        # 计算滤波系数
        rc = 1.0 / (2 * math.pi * cutoff_frequency)
        dt = 1.0 / sample_rate
        self.alpha = dt / (rc + dt)
        self.output = None
        
    def update(self, input_value: float) -> float:
        """更新滤波器并返回滤波后的值"""
        if self.output is None:
            self.output = input_value
        else:
            self.output = self.alpha * input_value + (1 - self.alpha) * self.output
            
        return self.output
        
    def reset(self, initial_value: float = 0.0):
        """重置滤波器"""
        self.output = initial_value

class InterpolationUtils:
    """插值工具类"""
    
    @staticmethod
    def linear_interpolate(x1: float, y1: float, x2: float, y2: float, x: float) -> float:
        """线性插值"""
        if x2 == x1:
            return y1
        return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
        
    @staticmethod
    def bilinear_interpolate(x1: float, y1: float, x2: float, y2: float,
                           z11: float, z12: float, z21: float, z22: float,
                           x: float, y: float) -> float:
        """双线性插值"""
        # 先在x方向插值
        r1 = InterpolationUtils.linear_interpolate(x1, z11, x2, z21, x)
        r2 = InterpolationUtils.linear_interpolate(x1, z12, x2, z22, x)
        
        # 再在y方向插值
        return InterpolationUtils.linear_interpolate(y1, r1, y2, r2, y)
        
    @staticmethod
    def cubic_spline_interpolate(points: List[Tuple[float, float]], x: float) -> float:
        """三次样条插值（简化版）"""
        if len(points) < 2:
            return 0.0
            
        # 找到插值区间
        points = sorted(points, key=lambda p: p[0])
        
        if x <= points[0][0]:
            return points[0][1]
        if x >= points[-1][0]:
            return points[-1][1]
            
        # 找到x所在的区间
        for i in range(len(points) - 1):
            if points[i][0] <= x <= points[i + 1][0]:
                # 简单的线性插值（实际的三次样条更复杂）
                return InterpolationUtils.linear_interpolate(
                    points[i][0], points[i][1],
                    points[i + 1][0], points[i + 1][1], x
                )
                
        return 0.0

class StatisticsUtils:
    """统计工具类"""
    
    @staticmethod
    def mean(values: List[float]) -> float:
        """计算均值"""
        return sum(values) / len(values) if values else 0.0
        
    @staticmethod
    def variance(values: List[float]) -> float:
        """计算方差"""
        if len(values) < 2:
            return 0.0
            
        mean_val = StatisticsUtils.mean(values)
        return sum((x - mean_val)**2 for x in values) / (len(values) - 1)
        
    @staticmethod
    def standard_deviation(values: List[float]) -> float:
        """计算标准差"""
        return math.sqrt(StatisticsUtils.variance(values))
        
    @staticmethod
    def median(values: List[float]) -> float:
        """计算中位数"""
        if not values:
            return 0.0
            
        sorted_values = sorted(values)
        n = len(sorted_values)
        
        if n % 2 == 0:
            return (sorted_values[n // 2 - 1] + sorted_values[n // 2]) / 2
        else:
            return sorted_values[n // 2]
            
    @staticmethod
    def percentile(values: List[float], p: float) -> float:
        """计算百分位数"""
        if not values:
            return 0.0
            
        sorted_values = sorted(values)
        n = len(sorted_values)
        index = p * (n - 1)
        
        if index.is_integer():
            return sorted_values[int(index)]
        else:
            lower = sorted_values[int(index)]
            upper = sorted_values[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))

# 便捷函数
def normalize_angle(angle: float) -> float:
    """角度归一化"""
    return AngleUtils.normalize_angle(angle)
    
def degrees_to_radians(degrees: float) -> float:
    """角度转弧度"""
    return AngleUtils.degrees_to_radians(degrees)
    
def radians_to_degrees(radians: float) -> float:
    """弧度转角度"""
    return AngleUtils.radians_to_degrees(radians)
    
def clamp(value: float, min_val: float, max_val: float) -> float:
    """限制值在指定范围内"""
    return max(min_val, min(max_val, value))
    
def lerp(a: float, b: float, t: float) -> float:
    """线性插值"""
    return a + (b - a) * t
    
def map_range(value: float, from_min: float, from_max: float, 
              to_min: float, to_max: float) -> float:
    """将值从一个范围映射到另一个范围"""
    if from_max == from_min:
        return to_min
    return to_min + (to_max - to_min) * (value - from_min) / (from_max - from_min)
    
def sign(value: float) -> int:
    """获取数值的符号"""
    if value > 0:
        return 1
    elif value < 0:
        return -1
    else:
        return 0
        
def is_approximately_equal(a: float, b: float, tolerance: float = 1e-6) -> bool:
    """判断两个浮点数是否近似相等"""
    return abs(a - b) < tolerance