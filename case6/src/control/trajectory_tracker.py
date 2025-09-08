#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
轨迹跟踪器模块
实现Pure Pursuit、Stanley等轨迹跟踪算法
"""

import numpy as np
import math
import time
from loguru import logger
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from collections import deque

@dataclass
class TrajectoryPoint:
    """轨迹点类"""
    x: float
    y: float
    heading: float = 0.0
    speed: float = 0.0
    curvature: float = 0.0
    timestamp: float = 0.0
    
    def distance_to(self, other: 'TrajectoryPoint') -> float:
        """计算到另一点的距离"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
        
    def __repr__(self):
        return f"TrajectoryPoint({self.x:.2f}, {self.y:.2f}, {math.degrees(self.heading):.1f}°)"

class Trajectory:
    """轨迹类"""
    
    def __init__(self, points: List[TrajectoryPoint] = None):
        self.points = points or []
        self.length = 0.0
        self.duration = 0.0
        self._calculate_properties()
        
    def _calculate_properties(self):
        """计算轨迹属性"""
        if len(self.points) < 2:
            return
            
        # 计算轨迹长度
        self.length = 0.0
        for i in range(len(self.points) - 1):
            self.length += self.points[i].distance_to(self.points[i + 1])
            
        # 计算轨迹持续时间
        if self.points:
            self.duration = self.points[-1].timestamp - self.points[0].timestamp
            
        # 计算曲率
        self._calculate_curvature()
        
    def _calculate_curvature(self):
        """计算轨迹点的曲率"""
        if len(self.points) < 3:
            return
            
        for i in range(1, len(self.points) - 1):
            p1 = self.points[i - 1]
            p2 = self.points[i]
            p3 = self.points[i + 1]
            
            # 使用三点法计算曲率
            try:
                # 计算三角形的三边长
                a = p2.distance_to(p3)
                b = p1.distance_to(p3)
                c = p1.distance_to(p2)
                
                # 计算三角形面积
                s = (a + b + c) / 2
                area = math.sqrt(s * (s - a) * (s - b) * (s - c))
                
                # 计算曲率半径和曲率
                if area > 1e-6:
                    radius = (a * b * c) / (4 * area)
                    curvature = 1 / radius
                    
                    # 判断曲率方向
                    cross_product = ((p2.x - p1.x) * (p3.y - p1.y) - 
                                   (p2.y - p1.y) * (p3.x - p1.x))
                    if cross_product < 0:
                        curvature = -curvature
                        
                    self.points[i].curvature = curvature
                else:
                    self.points[i].curvature = 0.0
                    
            except:
                self.points[i].curvature = 0.0
                
    def add_point(self, point: TrajectoryPoint):
        """添加轨迹点"""
        self.points.append(point)
        self._calculate_properties()
        
    def get_closest_point_index(self, x: float, y: float) -> int:
        """获取最近轨迹点的索引"""
        if not self.points:
            return -1
            
        min_distance = float('inf')
        closest_index = 0
        
        for i, point in enumerate(self.points):
            distance = math.sqrt((point.x - x)**2 + (point.y - y)**2)
            if distance < min_distance:
                min_distance = distance
                closest_index = i
                
        return closest_index
        
    def get_point_at_distance(self, distance: float) -> Optional[TrajectoryPoint]:
        """获取距离起点指定距离的轨迹点"""
        if distance <= 0 or not self.points:
            return self.points[0] if self.points else None
            
        current_distance = 0.0
        for i in range(len(self.points) - 1):
            segment_length = self.points[i].distance_to(self.points[i + 1])
            
            if current_distance + segment_length >= distance:
                # 在当前线段上插值
                ratio = (distance - current_distance) / segment_length
                
                p1 = self.points[i]
                p2 = self.points[i + 1]
                
                x = p1.x + ratio * (p2.x - p1.x)
                y = p1.y + ratio * (p2.y - p1.y)
                heading = p1.heading + ratio * (p2.heading - p1.heading)
                speed = p1.speed + ratio * (p2.speed - p1.speed)
                
                return TrajectoryPoint(x, y, heading, speed)
                
            current_distance += segment_length
            
        return self.points[-1] if self.points else None
        
    def is_valid(self) -> bool:
        """检查轨迹是否有效"""
        return len(self.points) >= 2 and self.length > 0

class PurePursuitController:
    """Pure Pursuit控制器"""
    
    def __init__(self, config):
        self.config = config
        self.lookahead_distance = config.get('lookahead_distance', 2.0)
        self.min_lookahead = config.get('min_lookahead', 1.0)
        self.max_lookahead = config.get('max_lookahead', 5.0)
        self.wheelbase = config.get('wheelbase', 0.5)  # 轴距
        
        # 自适应前瞻距离参数
        self.adaptive_lookahead = config.get('adaptive_lookahead', True)
        self.speed_lookahead_gain = config.get('speed_lookahead_gain', 1.0)
        
        # 性能统计
        self.tracking_errors = deque(maxlen=1000)
        self.steering_commands = deque(maxlen=1000)
        self.update_count = 0
        
    def compute_steering(self, current_x: float, current_y: float, current_heading: float,
                        current_speed: float, trajectory: Trajectory) -> Dict[str, float]:
        """计算转向控制"""
        try:
            if not trajectory.is_valid():
                logger.warning("轨迹无效")
                return {'steering': 0.0, 'target_speed': 0.0, 'error': float('inf')}
                
            # 自适应前瞻距离
            if self.adaptive_lookahead:
                lookahead = self.lookahead_distance + self.speed_lookahead_gain * abs(current_speed)
                lookahead = np.clip(lookahead, self.min_lookahead, self.max_lookahead)
            else:
                lookahead = self.lookahead_distance
                
            # 找到最近的轨迹点
            closest_index = trajectory.get_closest_point_index(current_x, current_y)
            
            # 从最近点开始寻找前瞻点
            target_point = self._find_lookahead_point(current_x, current_y, trajectory, 
                                                    closest_index, lookahead)
            
            if target_point is None:
                logger.warning("未找到前瞻点")
                return {'steering': 0.0, 'target_speed': 0.0, 'error': float('inf')}
                
            # 计算转向角
            steering_angle = self._calculate_steering_angle(current_x, current_y, current_heading,
                                                          target_point, lookahead)
            
            # 计算跟踪误差
            closest_point = trajectory.points[closest_index]
            lateral_error = self._calculate_lateral_error(current_x, current_y, current_heading,
                                                        closest_point)
            
            # 目标速度（可以根据曲率调整）
            target_speed = target_point.speed
            if abs(target_point.curvature) > 0.1:  # 弯道减速
                speed_factor = 1.0 / (1.0 + abs(target_point.curvature) * 2.0)
                target_speed *= speed_factor
                
            # 记录统计信息
            self.tracking_errors.append(abs(lateral_error))
            self.steering_commands.append(steering_angle)
            self.update_count += 1
            
            return {
                'steering': steering_angle,
                'target_speed': target_speed,
                'lateral_error': lateral_error,
                'lookahead_distance': lookahead,
                'target_point': target_point,
                'closest_index': closest_index
            }
            
        except Exception as e:
            logger.error(f"Pure Pursuit控制计算失败: {e}")
            return {'steering': 0.0, 'target_speed': 0.0, 'error': float('inf')}
            
    def _find_lookahead_point(self, current_x: float, current_y: float, trajectory: Trajectory,
                             start_index: int, lookahead: float) -> Optional[TrajectoryPoint]:
        """寻找前瞻点"""
        # 从最近点开始向前搜索
        for i in range(start_index, len(trajectory.points)):
            point = trajectory.points[i]
            distance = math.sqrt((point.x - current_x)**2 + (point.y - current_y)**2)
            
            if distance >= lookahead:
                # 找到第一个距离大于等于前瞻距离的点
                if i > 0:
                    # 在前一个点和当前点之间插值
                    prev_point = trajectory.points[i - 1]
                    prev_distance = math.sqrt((prev_point.x - current_x)**2 + 
                                            (prev_point.y - current_y)**2)
                    
                    # 线性插值
                    ratio = (lookahead - prev_distance) / (distance - prev_distance)
                    ratio = np.clip(ratio, 0, 1)
                    
                    x = prev_point.x + ratio * (point.x - prev_point.x)
                    y = prev_point.y + ratio * (point.y - prev_point.y)
                    heading = prev_point.heading + ratio * (point.heading - prev_point.heading)
                    speed = prev_point.speed + ratio * (point.speed - prev_point.speed)
                    
                    return TrajectoryPoint(x, y, heading, speed)
                else:
                    return point
                    
        # 如果没找到，返回轨迹的最后一个点
        return trajectory.points[-1] if trajectory.points else None
        
    def _calculate_steering_angle(self, current_x: float, current_y: float, current_heading: float,
                                 target_point: TrajectoryPoint, lookahead: float) -> float:
        """计算转向角"""
        # 将目标点转换到车辆坐标系
        dx = target_point.x - current_x
        dy = target_point.y - current_y
        
        # 转换到车辆坐标系
        local_x = dx * math.cos(current_heading) + dy * math.sin(current_heading)
        local_y = -dx * math.sin(current_heading) + dy * math.cos(current_heading)
        
        # Pure Pursuit算法
        curvature = 2 * local_y / (lookahead ** 2)
        
        # 转换为转向角（Ackermann转向模型）
        steering_angle = math.atan(curvature * self.wheelbase)
        
        # 限制转向角范围
        max_steering = math.radians(30)  # 最大转向角30度
        steering_angle = np.clip(steering_angle, -max_steering, max_steering)
        
        return steering_angle
        
    def _calculate_lateral_error(self, current_x: float, current_y: float, current_heading: float,
                               closest_point: TrajectoryPoint) -> float:
        """计算横向误差"""
        # 计算当前位置到最近轨迹点的向量
        dx = current_x - closest_point.x
        dy = current_y - closest_point.y
        
        # 计算横向误差（垂直于轨迹方向的距离）
        lateral_error = dx * math.sin(closest_point.heading) - dy * math.cos(closest_point.heading)
        
        return lateral_error

class StanleyController:
    """Stanley控制器"""
    
    def __init__(self, config):
        self.config = config
        self.k = config.get('stanley_k', 2.0)  # 增益参数
        self.wheelbase = config.get('wheelbase', 0.5)
        
        # 性能统计
        self.tracking_errors = deque(maxlen=1000)
        self.heading_errors = deque(maxlen=1000)
        self.update_count = 0
        
    def compute_steering(self, current_x: float, current_y: float, current_heading: float,
                        current_speed: float, trajectory: Trajectory) -> Dict[str, float]:
        """计算转向控制"""
        try:
            if not trajectory.is_valid():
                return {'steering': 0.0, 'target_speed': 0.0, 'error': float('inf')}
                
            # 找到最近的轨迹点
            closest_index = trajectory.get_closest_point_index(current_x, current_y)
            closest_point = trajectory.points[closest_index]
            
            # 计算航向误差
            heading_error = self._normalize_angle(closest_point.heading - current_heading)
            
            # 计算横向误差
            lateral_error = self._calculate_lateral_error(current_x, current_y, current_heading,
                                                        closest_point)
            
            # Stanley控制律
            cross_track_term = math.atan(self.k * lateral_error / (abs(current_speed) + 1e-6))
            steering_angle = heading_error + cross_track_term
            
            # 限制转向角
            max_steering = math.radians(30)
            steering_angle = np.clip(steering_angle, -max_steering, max_steering)
            
            # 目标速度
            target_speed = closest_point.speed
            
            # 记录统计信息
            self.tracking_errors.append(abs(lateral_error))
            self.heading_errors.append(abs(heading_error))
            self.update_count += 1
            
            return {
                'steering': steering_angle,
                'target_speed': target_speed,
                'lateral_error': lateral_error,
                'heading_error': heading_error,
                'closest_index': closest_index
            }
            
        except Exception as e:
            logger.error(f"Stanley控制计算失败: {e}")
            return {'steering': 0.0, 'target_speed': 0.0, 'error': float('inf')}
            
    def _normalize_angle(self, angle: float) -> float:
        """角度归一化到[-π, π]"""
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle
        
    def _calculate_lateral_error(self, current_x: float, current_y: float, current_heading: float,
                               closest_point: TrajectoryPoint) -> float:
        """计算横向误差"""
        dx = current_x - closest_point.x
        dy = current_y - closest_point.y
        
        # 横向误差（垂直于轨迹方向）
        lateral_error = dx * math.sin(closest_point.heading) - dy * math.cos(closest_point.heading)
        
        return lateral_error

class TrajectoryTracker:
    """轨迹跟踪器主类"""
    
    def __init__(self, config):
        self.config = config
        self.current_trajectory = None
        self.controller_type = config.get('controller_type', 'pure_pursuit')
        
        # 初始化控制器
        self.controllers = {
            'pure_pursuit': PurePursuitController(config),
            'stanley': StanleyController(config)
        }
        
        # 当前状态
        self.current_position = (0.0, 0.0)
        self.current_heading = 0.0
        self.current_speed = 0.0
        
        # 跟踪状态
        self.tracking_active = False
        self.trajectory_progress = 0.0
        self.completion_threshold = config.get('completion_threshold', 0.5)
        
        # 性能统计
        self.tracking_times = deque(maxlen=1000)
        self.tracking_count = 0
        
    def set_trajectory(self, trajectory: Trajectory) -> bool:
        """设置要跟踪的轨迹"""
        try:
            if not trajectory.is_valid():
                logger.error("轨迹无效")
                return False
                
            self.current_trajectory = trajectory
            self.trajectory_progress = 0.0
            self.tracking_active = True
            
            logger.info(f"设置新轨迹，长度: {trajectory.length:.2f}m，点数: {len(trajectory.points)}")
            return True
            
        except Exception as e:
            logger.error(f"设置轨迹失败: {e}")
            return False
            
    def update_state(self, x: float, y: float, heading: float, speed: float):
        """更新当前状态"""
        self.current_position = (x, y)
        self.current_heading = heading
        self.current_speed = speed
        
    def compute_control(self) -> Dict[str, Any]:
        """计算控制命令"""
        start_time = time.time()
        
        try:
            if not self.tracking_active or self.current_trajectory is None:
                return {
                    'steering': 0.0,
                    'target_speed': 0.0,
                    'tracking_active': False,
                    'error': 'No active trajectory'
                }
                
            # 选择控制器
            if self.controller_type not in self.controllers:
                logger.error(f"未知的控制器类型: {self.controller_type}")
                return {'steering': 0.0, 'target_speed': 0.0, 'error': 'Unknown controller'}
                
            controller = self.controllers[self.controller_type]
            
            # 计算控制命令
            control_result = controller.compute_steering(
                self.current_position[0], self.current_position[1],
                self.current_heading, self.current_speed,
                self.current_trajectory
            )
            
            # 更新轨迹进度
            self._update_trajectory_progress()
            
            # 检查是否完成轨迹
            if self._is_trajectory_completed():
                self.tracking_active = False
                logger.info("轨迹跟踪完成")
                
            # 添加额外信息
            control_result.update({
                'tracking_active': self.tracking_active,
                'trajectory_progress': self.trajectory_progress,
                'controller_type': self.controller_type,
                'trajectory_length': self.current_trajectory.length if self.current_trajectory else 0
            })
            
            # 记录性能统计
            tracking_time = time.time() - start_time
            self.tracking_times.append(tracking_time)
            self.tracking_count += 1
            
            return control_result
            
        except Exception as e:
            logger.error(f"轨迹跟踪控制计算失败: {e}")
            return {'steering': 0.0, 'target_speed': 0.0, 'error': str(e)}
            
    def _update_trajectory_progress(self):
        """更新轨迹进度"""
        if not self.current_trajectory:
            return
            
        # 找到最近的轨迹点
        closest_index = self.current_trajectory.get_closest_point_index(
            self.current_position[0], self.current_position[1]
        )
        
        # 计算已完成的距离
        completed_distance = 0.0
        for i in range(closest_index):
            if i + 1 < len(self.current_trajectory.points):
                completed_distance += self.current_trajectory.points[i].distance_to(
                    self.current_trajectory.points[i + 1]
                )
                
        # 计算进度百分比
        if self.current_trajectory.length > 0:
            self.trajectory_progress = completed_distance / self.current_trajectory.length
        else:
            self.trajectory_progress = 0.0
            
    def _is_trajectory_completed(self) -> bool:
        """检查轨迹是否完成"""
        if not self.current_trajectory:
            return True
            
        # 检查是否接近轨迹终点
        end_point = self.current_trajectory.points[-1]
        distance_to_end = math.sqrt(
            (self.current_position[0] - end_point.x)**2 + 
            (self.current_position[1] - end_point.y)**2
        )
        
        return distance_to_end < self.completion_threshold
        
    def set_controller_type(self, controller_type: str) -> bool:
        """设置控制器类型"""
        if controller_type not in self.controllers:
            logger.error(f"未知的控制器类型: {controller_type}")
            return False
            
        self.controller_type = controller_type
        logger.info(f"控制器类型已设置为: {controller_type}")
        return True
        
    def stop_tracking(self):
        """停止轨迹跟踪"""
        self.tracking_active = False
        logger.info("轨迹跟踪已停止")
        
    def resume_tracking(self):
        """恢复轨迹跟踪"""
        if self.current_trajectory:
            self.tracking_active = True
            logger.info("轨迹跟踪已恢复")
        else:
            logger.warning("没有可跟踪的轨迹")
            
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        stats = {
            'controller_type': self.controller_type,
            'tracking_active': self.tracking_active,
            'trajectory_progress': self.trajectory_progress,
            'tracking_count': self.tracking_count
        }
        
        if self.tracking_times:
            stats.update({
                'avg_tracking_time': np.mean(self.tracking_times),
                'max_tracking_time': np.max(self.tracking_times),
                'tracking_frequency': 1.0 / np.mean(self.tracking_times)
            })
            
        # 添加各控制器的统计
        for name, controller in self.controllers.items():
            if hasattr(controller, 'tracking_errors') and controller.tracking_errors:
                stats[f'{name}_avg_error'] = np.mean(controller.tracking_errors)
                stats[f'{name}_max_error'] = np.max(controller.tracking_errors)
                stats[f'{name}_update_count'] = controller.update_count
                
        return stats
        
    def get_current_status(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            'tracking_active': self.tracking_active,
            'controller_type': self.controller_type,
            'trajectory_progress': self.trajectory_progress,
            'current_position': self.current_position,
            'current_heading': math.degrees(self.current_heading),
            'current_speed': self.current_speed,
            'trajectory_length': self.current_trajectory.length if self.current_trajectory else 0,
            'trajectory_points': len(self.current_trajectory.points) if self.current_trajectory else 0
        }
        
    def is_healthy(self) -> bool:
        """检查跟踪器健康状态"""
        # 检查控制器是否正常
        if self.controller_type not in self.controllers:
            return False
            
        # 检查轨迹状态
        if self.tracking_active and not self.current_trajectory:
            return False
            
        return True
        
    def reset(self):
        """重置跟踪器"""
        logger.info("重置轨迹跟踪器")
        
        self.tracking_active = False
        self.current_trajectory = None
        self.trajectory_progress = 0.0
        
        # 清空统计
        self.tracking_times.clear()
        self.tracking_count = 0
        
        # 重置控制器统计
        for controller in self.controllers.values():
            if hasattr(controller, 'tracking_errors'):
                controller.tracking_errors.clear()
            if hasattr(controller, 'steering_commands'):
                controller.steering_commands.clear()
            if hasattr(controller, 'heading_errors'):
                controller.heading_errors.clear()
            controller.update_count = 0
            
    def shutdown(self):
        """关闭轨迹跟踪器"""
        logger.info("关闭轨迹跟踪器")
        self.reset()