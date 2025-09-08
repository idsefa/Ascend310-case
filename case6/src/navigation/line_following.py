#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动循迹模块
实现基于视觉的线路跟踪功能
"""

import cv2
import numpy as np
import time
import math
from typing import Tuple, List, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
from loguru import logger

from .path_planner import Point

class LineType(Enum):
    """线路类型"""
    WHITE_LINE = "white_line"      # 白线
    BLACK_LINE = "black_line"      # 黑线
    COLORED_LINE = "colored_line"  # 彩色线
    MAGNETIC_LINE = "magnetic_line" # 磁条线

class FollowingState(Enum):
    """循迹状态"""
    IDLE = "idle"                  # 空闲
    FOLLOWING = "following"        # 循迹中
    LOST = "lost"                  # 丢失线路
    TURNING = "turning"            # 转弯中
    STOPPED = "stopped"            # 停止
    ERROR = "error"                # 错误

@dataclass
class LineDetectionResult:
    """线路检测结果"""
    found: bool                    # 是否找到线路
    center_x: float               # 线路中心X坐标
    center_y: float               # 线路中心Y坐标
    angle: float                  # 线路角度（弧度）
    width: float                  # 线路宽度
    confidence: float             # 检测置信度
    contour_area: float           # 轮廓面积
    timestamp: float              # 时间戳
    
    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = time.time()

@dataclass
class FollowingCommand:
    """循迹控制命令"""
    linear_velocity: float        # 线速度
    angular_velocity: float       # 角速度
    steering_angle: float         # 转向角度
    confidence: float             # 命令置信度
    timestamp: float              # 时间戳
    
    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = time.time()

class LineDetector:
    """线路检测器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.line_type = LineType(config.get('line_type', 'white_line'))
        
        # 图像处理参数
        self.roi_height_ratio = config.get('roi_height_ratio', 0.3)  # ROI高度比例
        self.roi_y_offset = config.get('roi_y_offset', 0.7)         # ROI Y偏移比例
        
        # 颜色阈值参数
        self.hsv_lower = np.array(config.get('hsv_lower', [0, 0, 200]))    # HSV下限
        self.hsv_upper = np.array(config.get('hsv_upper', [180, 30, 255])) # HSV上限
        
        # 形态学操作参数
        self.kernel_size = config.get('kernel_size', 5)
        self.erosion_iterations = config.get('erosion_iterations', 1)
        self.dilation_iterations = config.get('dilation_iterations', 2)
        
        # 轮廓筛选参数
        self.min_contour_area = config.get('min_contour_area', 500)
        self.max_contour_area = config.get('max_contour_area', 50000)
        
        # 线路验证参数
        self.min_line_width = config.get('min_line_width', 10)
        self.max_line_width = config.get('max_line_width', 200)
        self.aspect_ratio_threshold = config.get('aspect_ratio_threshold', 3.0)
        
    def detect_line(self, image: np.ndarray) -> LineDetectionResult:
        """检测线路"""
        try:
            if image is None or image.size == 0:
                return LineDetectionResult(False, 0, 0, 0, 0, 0, 0, time.time())
                
            # 提取ROI区域
            roi = self._extract_roi(image)
            if roi is None:
                return LineDetectionResult(False, 0, 0, 0, 0, 0, 0, time.time())
                
            # 图像预处理
            processed = self._preprocess_image(roi)
            
            # 查找轮廓
            contours = self._find_contours(processed)
            
            # 筛选最佳轮廓
            best_contour = self._select_best_contour(contours)
            
            if best_contour is not None:
                # 计算线路参数
                center_x, center_y = self._calculate_center(best_contour, roi.shape)
                angle = self._calculate_angle(best_contour)
                width = self._calculate_width(best_contour)
                confidence = self._calculate_confidence(best_contour, roi.shape)
                area = cv2.contourArea(best_contour)
                
                return LineDetectionResult(
                    found=True,
                    center_x=center_x,
                    center_y=center_y,
                    angle=angle,
                    width=width,
                    confidence=confidence,
                    contour_area=area,
                    timestamp=time.time()
                )
            else:
                return LineDetectionResult(False, 0, 0, 0, 0, 0, 0, time.time())
                
        except Exception as e:
            logger.error(f"线路检测失败: {e}")
            return LineDetectionResult(False, 0, 0, 0, 0, 0, 0, time.time())
            
    def _extract_roi(self, image: np.ndarray) -> Optional[np.ndarray]:
        """提取感兴趣区域"""
        height, width = image.shape[:2]
        
        # 计算ROI区域
        roi_height = int(height * self.roi_height_ratio)
        roi_y_start = int(height * self.roi_y_offset)
        roi_y_end = min(roi_y_start + roi_height, height)
        
        if roi_y_start >= roi_y_end:
            return None
            
        return image[roi_y_start:roi_y_end, :]
        
    def _preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """图像预处理"""
        # 转换颜色空间
        if len(image.shape) == 3:
            if self.line_type in [LineType.WHITE_LINE, LineType.BLACK_LINE]:
                # 转换为灰度图
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                
                if self.line_type == LineType.WHITE_LINE:
                    # 白线检测：二值化
                    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                else:
                    # 黑线检测：反向二值化
                    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                    
            else:
                # 彩色线检测：HSV颜色空间
                hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
                binary = cv2.inRange(hsv, self.hsv_lower, self.hsv_upper)
        else:
            binary = image.copy()
            
        # 形态学操作
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (self.kernel_size, self.kernel_size))
        
        # 腐蚀操作去除噪声
        if self.erosion_iterations > 0:
            binary = cv2.erode(binary, kernel, iterations=self.erosion_iterations)
            
        # 膨胀操作连接断裂
        if self.dilation_iterations > 0:
            binary = cv2.dilate(binary, kernel, iterations=self.dilation_iterations)
            
        return binary
        
    def _find_contours(self, binary_image: np.ndarray) -> List[np.ndarray]:
        """查找轮廓"""
        contours, _ = cv2.findContours(binary_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        return contours
        
    def _select_best_contour(self, contours: List[np.ndarray]) -> Optional[np.ndarray]:
        """选择最佳轮廓"""
        if not contours:
            return None
            
        best_contour = None
        best_score = 0
        
        for contour in contours:
            # 面积筛选
            area = cv2.contourArea(contour)
            if area < self.min_contour_area or area > self.max_contour_area:
                continue
                
            # 计算边界矩形
            x, y, w, h = cv2.boundingRect(contour)
            
            # 宽度筛选
            if w < self.min_line_width or w > self.max_line_width:
                continue
                
            # 长宽比筛选（线路应该比较长）
            aspect_ratio = h / max(w, 1)
            if aspect_ratio < self.aspect_ratio_threshold:
                continue
                
            # 计算得分（面积 + 长宽比）
            score = area * aspect_ratio
            
            if score > best_score:
                best_score = score
                best_contour = contour
                
        return best_contour
        
    def _calculate_center(self, contour: np.ndarray, image_shape: Tuple[int, int]) -> Tuple[float, float]:
        """计算线路中心"""
        # 计算轮廓矩
        M = cv2.moments(contour)
        
        if M['m00'] != 0:
            cx = M['m10'] / M['m00']
            cy = M['m01'] / M['m00']
        else:
            # 使用边界矩形中心
            x, y, w, h = cv2.boundingRect(contour)
            cx = x + w / 2
            cy = y + h / 2
            
        # 归一化到图像中心坐标系
        height, width = image_shape[:2]
        normalized_x = (cx - width / 2) / (width / 2)  # [-1, 1]
        normalized_y = (cy - height / 2) / (height / 2)  # [-1, 1]
        
        return normalized_x, normalized_y
        
    def _calculate_angle(self, contour: np.ndarray) -> float:
        """计算线路角度"""
        # 使用最小外接矩形计算角度
        rect = cv2.minAreaRect(contour)
        angle = rect[2]
        
        # 角度归一化到[-90, 90]
        if angle < -45:
            angle += 90
        elif angle > 45:
            angle -= 90
            
        return math.radians(angle)
        
    def _calculate_width(self, contour: np.ndarray) -> float:
        """计算线路宽度"""
        rect = cv2.minAreaRect(contour)
        width, height = rect[1]
        return min(width, height)  # 取较小值作为线宽
        
    def _calculate_confidence(self, contour: np.ndarray, image_shape: Tuple[int, int]) -> float:
        """计算检测置信度"""
        # 基于轮廓面积和形状计算置信度
        area = cv2.contourArea(contour)
        perimeter = cv2.arcLength(contour, True)
        
        if perimeter == 0:
            return 0.0
            
        # 紧凑度（越接近矩形越好）
        compactness = 4 * math.pi * area / (perimeter * perimeter)
        
        # 面积占比
        image_area = image_shape[0] * image_shape[1]
        area_ratio = area / image_area
        
        # 综合置信度
        confidence = min(compactness * area_ratio * 10, 1.0)
        
        return confidence

class LineFollowingController:
    """循迹控制器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # PID控制参数
        self.kp = config.get('kp', 2.0)      # 比例系数
        self.ki = config.get('ki', 0.1)      # 积分系数
        self.kd = config.get('kd', 0.5)      # 微分系数
        
        # 速度参数
        self.base_speed = config.get('base_speed', 0.3)      # 基础速度
        self.max_speed = config.get('max_speed', 1.0)        # 最大速度
        self.min_speed = config.get('min_speed', 0.1)        # 最小速度
        self.turn_speed_factor = config.get('turn_speed_factor', 0.5)  # 转弯速度因子
        
        # 控制限制
        self.max_angular_velocity = config.get('max_angular_velocity', 2.0)  # 最大角速度
        self.max_steering_angle = config.get('max_steering_angle', math.pi/3)  # 最大转向角
        
        # PID状态
        self.previous_error = 0.0
        self.integral_error = 0.0
        self.last_time = time.time()
        
        # 丢失线路处理
        self.lost_timeout = config.get('lost_timeout', 2.0)  # 丢失超时时间
        self.search_angular_velocity = config.get('search_angular_velocity', 0.5)  # 搜索角速度
        
    def calculate_control(self, detection_result: LineDetectionResult) -> FollowingCommand:
        """计算控制命令"""
        try:
            current_time = time.time()
            dt = current_time - self.last_time
            self.last_time = current_time
            
            if not detection_result.found:
                # 线路丢失，执行搜索策略
                return self._handle_lost_line()
                
            # 计算横向误差（线路中心偏离图像中心的距离）
            lateral_error = detection_result.center_x  # [-1, 1]
            
            # PID控制
            angular_velocity = self._pid_control(lateral_error, dt)
            
            # 根据误差和角度调整线速度
            linear_velocity = self._calculate_linear_velocity(lateral_error, detection_result.angle)
            
            # 计算转向角
            steering_angle = self._calculate_steering_angle(angular_velocity)
            
            return FollowingCommand(
                linear_velocity=linear_velocity,
                angular_velocity=angular_velocity,
                steering_angle=steering_angle,
                confidence=detection_result.confidence,
                timestamp=current_time
            )
            
        except Exception as e:
            logger.error(f"控制计算失败: {e}")
            return FollowingCommand(0, 0, 0, 0, time.time())
            
    def _pid_control(self, error: float, dt: float) -> float:
        """PID控制计算"""
        if dt <= 0:
            dt = 0.01
            
        # 积分项
        self.integral_error += error * dt
        
        # 积分限幅
        max_integral = 1.0
        self.integral_error = max(-max_integral, min(max_integral, self.integral_error))
        
        # 微分项
        derivative_error = (error - self.previous_error) / dt
        
        # PID输出
        output = (self.kp * error + 
                 self.ki * self.integral_error + 
                 self.kd * derivative_error)
        
        # 输出限幅
        output = max(-self.max_angular_velocity, min(self.max_angular_velocity, output))
        
        self.previous_error = error
        
        return output
        
    def _calculate_linear_velocity(self, lateral_error: float, line_angle: float) -> float:
        """计算线速度"""
        # 基于横向误差和线路角度调整速度
        error_factor = 1.0 - abs(lateral_error)  # 误差越大，速度越慢
        angle_factor = 1.0 - abs(line_angle) / (math.pi / 2)  # 角度越大，速度越慢
        
        # 综合速度因子
        speed_factor = min(error_factor, angle_factor) * self.turn_speed_factor
        speed_factor = max(speed_factor, 0.1)  # 最小速度因子
        
        linear_velocity = self.base_speed * speed_factor
        
        # 速度限制
        linear_velocity = max(self.min_speed, min(self.max_speed, linear_velocity))
        
        return linear_velocity
        
    def _calculate_steering_angle(self, angular_velocity: float) -> float:
        """计算转向角度"""
        # 简单的角速度到转向角的映射
        steering_angle = angular_velocity * 0.5  # 缩放因子
        
        # 角度限制
        steering_angle = max(-self.max_steering_angle, min(self.max_steering_angle, steering_angle))
        
        return steering_angle
        
    def _handle_lost_line(self) -> FollowingCommand:
        """处理线路丢失"""
        # 停止前进，原地搜索
        return FollowingCommand(
            linear_velocity=0.0,
            angular_velocity=self.search_angular_velocity,
            steering_angle=0.0,
            confidence=0.0,
            timestamp=time.time()
        )
        
    def reset(self):
        """重置控制器状态"""
        self.previous_error = 0.0
        self.integral_error = 0.0
        self.last_time = time.time()

class LineFollowingService:
    """自动循迹服务"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.detector = LineDetector(config.get('detector', {}))
        self.controller = LineFollowingController(config.get('controller', {}))
        
        self.state = FollowingState.IDLE
        self.running = False
        
        # 回调函数
        self.image_callback = None
        self.command_callback = None
        self.status_callback = None
        
        # 统计信息
        self.stats = {
            'total_frames': 0,
            'detected_frames': 0,
            'lost_frames': 0,
            'detection_rate': 0.0,
            'avg_confidence': 0.0
        }
        
    def start_following(self) -> bool:
        """开始循迹"""
        try:
            if self.state == FollowingState.FOLLOWING:
                logger.warning("循迹已在进行中")
                return False
                
            self.running = True
            self.state = FollowingState.FOLLOWING
            self.controller.reset()
            
            logger.info("开始自动循迹")
            return True
            
        except Exception as e:
            logger.error(f"启动循迹失败: {e}")
            self.state = FollowingState.ERROR
            return False
            
    def stop_following(self):
        """停止循迹"""
        self.running = False
        self.state = FollowingState.STOPPED
        
        # 发送停止命令
        if self.command_callback:
            stop_command = FollowingCommand(0, 0, 0, 0, time.time())
            self.command_callback(stop_command)
            
        logger.info("停止自动循迹")
        
    def process_frame(self, image: np.ndarray) -> Optional[FollowingCommand]:
        """处理图像帧"""
        try:
            if not self.running or self.state != FollowingState.FOLLOWING:
                return None
                
            # 检测线路
            detection_result = self.detector.detect_line(image)
            
            # 更新统计
            self.stats['total_frames'] += 1
            if detection_result.found:
                self.stats['detected_frames'] += 1
                self.stats['avg_confidence'] = (
                    (self.stats['avg_confidence'] * (self.stats['detected_frames'] - 1) + 
                     detection_result.confidence) / self.stats['detected_frames']
                )
            else:
                self.stats['lost_frames'] += 1
                
            self.stats['detection_rate'] = (
                self.stats['detected_frames'] / self.stats['total_frames']
            )
            
            # 计算控制命令
            command = self.controller.calculate_control(detection_result)
            
            # 更新状态
            if detection_result.found:
                self.state = FollowingState.FOLLOWING
            else:
                self.state = FollowingState.LOST
                
            # 发送命令
            if self.command_callback:
                self.command_callback(command)
                
            # 发送状态
            if self.status_callback:
                self.status_callback({
                    'state': self.state,
                    'detection_result': detection_result,
                    'command': command,
                    'stats': self.stats
                })
                
            return command
            
        except Exception as e:
            logger.error(f"处理图像帧失败: {e}")
            self.state = FollowingState.ERROR
            return None
            
    def set_callbacks(self,
                     image_callback=None,
                     command_callback=None,
                     status_callback=None):
        """设置回调函数"""
        self.image_callback = image_callback
        self.command_callback = command_callback
        self.status_callback = status_callback
        
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return self.stats.copy()
        
    def is_healthy(self) -> bool:
        """检查服务健康状态"""
        return self.state != FollowingState.ERROR
        
    def shutdown(self):
        """关闭服务"""
        self.stop_following()
        logger.info("自动循迹服务已关闭")