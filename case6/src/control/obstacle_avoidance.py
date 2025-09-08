#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
障碍物避让模块
实现动态窗口法(DWA)、人工势场法等避障算法
"""

import numpy as np
import math
import time
from loguru import logger
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from collections import deque

@dataclass
class Obstacle:
    """障碍物类"""
    x: float
    y: float
    radius: float
    velocity_x: float = 0.0
    velocity_y: float = 0.0
    confidence: float = 1.0
    timestamp: float = 0.0
    
    def distance_to(self, x: float, y: float) -> float:
        """计算到指定点的距离"""
        return math.sqrt((self.x - x)**2 + (self.y - y)**2)
        
    def is_collision(self, x: float, y: float, safety_margin: float = 0.0) -> bool:
        """检查是否与指定点碰撞"""
        return self.distance_to(x, y) <= (self.radius + safety_margin)
        
    def predict_position(self, dt: float) -> Tuple[float, float]:
        """预测未来位置"""
        future_x = self.x + self.velocity_x * dt
        future_y = self.y + self.velocity_y * dt
        return future_x, future_y
        
    def __repr__(self):
        return f"Obstacle({self.x:.2f}, {self.y:.2f}, r={self.radius:.2f})"

@dataclass
class VelocityCommand:
    """速度命令类"""
    linear_velocity: float
    angular_velocity: float
    cost: float = float('inf')
    
    def __repr__(self):
        return f"VelCmd(v={self.linear_velocity:.2f}, w={self.angular_velocity:.2f}, cost={self.cost:.2f})"

class DynamicWindowApproach:
    """动态窗口法避障算法"""
    
    def __init__(self, config):
        self.config = config
        
        # 机器人参数
        self.max_linear_vel = config.get('max_linear_velocity', 2.0)
        self.max_angular_vel = config.get('max_angular_velocity', 1.0)
        self.max_linear_acc = config.get('max_linear_acceleration', 1.0)
        self.max_angular_acc = config.get('max_angular_acceleration', 1.0)
        self.robot_radius = config.get('robot_radius', 0.3)
        
        # DWA参数
        self.dt = config.get('dt', 0.1)  # 时间步长
        self.predict_time = config.get('predict_time', 3.0)  # 预测时间
        self.velocity_resolution = config.get('velocity_resolution', 0.1)
        self.angular_resolution = config.get('angular_resolution', 0.1)
        
        # 代价函数权重
        self.heading_weight = config.get('heading_weight', 0.15)
        self.distance_weight = config.get('distance_weight', 1.0)
        self.velocity_weight = config.get('velocity_weight', 1.0)
        self.obstacle_weight = config.get('obstacle_weight', 2.0)
        
        # 安全参数
        self.safety_margin = config.get('safety_margin', 0.2)
        self.min_obstacle_distance = config.get('min_obstacle_distance', 0.5)
        
        # 性能统计
        self.computation_times = deque(maxlen=1000)
        self.velocity_commands = deque(maxlen=1000)
        self.update_count = 0
        
    def compute_velocity(self, current_x: float, current_y: float, current_heading: float,
                        current_linear_vel: float, current_angular_vel: float,
                        target_x: float, target_y: float, obstacles: List[Obstacle]) -> VelocityCommand:
        """计算避障速度命令"""
        start_time = time.time()
        
        try:
            # 计算动态窗口
            dynamic_window = self._calculate_dynamic_window(current_linear_vel, current_angular_vel)
            
            # 生成候选速度
            velocity_candidates = self._generate_velocity_candidates(dynamic_window)
            
            # 评估每个候选速度
            best_velocity = VelocityCommand(0.0, 0.0, float('inf'))
            
            for vel_cmd in velocity_candidates:
                # 检查是否安全
                if not self._is_velocity_safe(current_x, current_y, current_heading,
                                             vel_cmd, obstacles):
                    continue
                    
                # 计算代价
                cost = self._calculate_cost(current_x, current_y, current_heading,
                                          vel_cmd, target_x, target_y, obstacles)
                
                vel_cmd.cost = cost
                
                # 选择最优速度
                if cost < best_velocity.cost:
                    best_velocity = vel_cmd
                    
            # 如果没有找到安全速度，紧急停车
            if best_velocity.cost == float('inf'):
                logger.warning("未找到安全速度，紧急停车")
                best_velocity = VelocityCommand(0.0, 0.0, 0.0)
                
            # 记录统计信息
            computation_time = time.time() - start_time
            self.computation_times.append(computation_time)
            self.velocity_commands.append(best_velocity)
            self.update_count += 1
            
            return best_velocity
            
        except Exception as e:
            logger.error(f"DWA速度计算失败: {e}")
            return VelocityCommand(0.0, 0.0, float('inf'))
            
    def _calculate_dynamic_window(self, current_linear_vel: float, 
                                 current_angular_vel: float) -> Tuple[float, float, float, float]:
        """计算动态窗口"""
        # 基于最大速度的窗口
        v_min = -self.max_linear_vel
        v_max = self.max_linear_vel
        w_min = -self.max_angular_vel
        w_max = self.max_angular_vel
        
        # 基于加速度限制的窗口
        v_min = max(v_min, current_linear_vel - self.max_linear_acc * self.dt)
        v_max = min(v_max, current_linear_vel + self.max_linear_acc * self.dt)
        w_min = max(w_min, current_angular_vel - self.max_angular_acc * self.dt)
        w_max = min(w_max, current_angular_vel + self.max_angular_acc * self.dt)
        
        return v_min, v_max, w_min, w_max
        
    def _generate_velocity_candidates(self, dynamic_window: Tuple[float, float, float, float]) -> List[VelocityCommand]:
        """生成候选速度"""
        v_min, v_max, w_min, w_max = dynamic_window
        
        candidates = []
        
        # 生成速度网格
        v_range = np.arange(v_min, v_max + self.velocity_resolution, self.velocity_resolution)
        w_range = np.arange(w_min, w_max + self.angular_resolution, self.angular_resolution)
        
        for v in v_range:
            for w in w_range:
                candidates.append(VelocityCommand(v, w))
                
        return candidates
        
    def _is_velocity_safe(self, current_x: float, current_y: float, current_heading: float,
                         vel_cmd: VelocityCommand, obstacles: List[Obstacle]) -> bool:
        """检查速度是否安全"""
        # 模拟轨迹
        trajectory = self._simulate_trajectory(current_x, current_y, current_heading, vel_cmd)
        
        # 检查轨迹上的每个点是否与障碍物碰撞
        for x, y, _ in trajectory:
            for obstacle in obstacles:
                if obstacle.is_collision(x, y, self.robot_radius + self.safety_margin):
                    return False
                    
        return True
        
    def _simulate_trajectory(self, start_x: float, start_y: float, start_heading: float,
                           vel_cmd: VelocityCommand) -> List[Tuple[float, float, float]]:
        """模拟轨迹"""
        trajectory = []
        
        x, y, heading = start_x, start_y, start_heading
        
        for _ in range(int(self.predict_time / self.dt)):
            # 更新位置和航向
            x += vel_cmd.linear_velocity * math.cos(heading) * self.dt
            y += vel_cmd.linear_velocity * math.sin(heading) * self.dt
            heading += vel_cmd.angular_velocity * self.dt
            
            trajectory.append((x, y, heading))
            
        return trajectory
        
    def _calculate_cost(self, current_x: float, current_y: float, current_heading: float,
                       vel_cmd: VelocityCommand, target_x: float, target_y: float,
                       obstacles: List[Obstacle]) -> float:
        """计算代价函数"""
        # 模拟轨迹
        trajectory = self._simulate_trajectory(current_x, current_y, current_heading, vel_cmd)
        
        if not trajectory:
            return float('inf')
            
        # 轨迹终点
        end_x, end_y, end_heading = trajectory[-1]
        
        # 1. 航向代价（朝向目标的程度）
        target_heading = math.atan2(target_y - end_y, target_x - end_x)
        heading_error = abs(self._normalize_angle(target_heading - end_heading))
        heading_cost = self.heading_weight * heading_error
        
        # 2. 距离代价（到目标的距离）
        distance_to_target = math.sqrt((end_x - target_x)**2 + (end_y - target_y)**2)
        distance_cost = self.distance_weight * distance_to_target
        
        # 3. 速度代价（鼓励高速度）
        velocity_cost = self.velocity_weight * (self.max_linear_vel - abs(vel_cmd.linear_velocity))
        
        # 4. 障碍物代价
        obstacle_cost = self._calculate_obstacle_cost(trajectory, obstacles)
        
        total_cost = heading_cost + distance_cost + velocity_cost + obstacle_cost
        
        return total_cost
        
    def _calculate_obstacle_cost(self, trajectory: List[Tuple[float, float, float]], 
                               obstacles: List[Obstacle]) -> float:
        """计算障碍物代价"""
        min_distance = float('inf')
        
        for x, y, _ in trajectory:
            for obstacle in obstacles:
                distance = obstacle.distance_to(x, y) - obstacle.radius - self.robot_radius
                min_distance = min(min_distance, distance)
                
        if min_distance < self.min_obstacle_distance:
            # 距离越近，代价越高
            obstacle_cost = self.obstacle_weight * (self.min_obstacle_distance - min_distance) ** 2
        else:
            obstacle_cost = 0.0
            
        return obstacle_cost
        
    def _normalize_angle(self, angle: float) -> float:
        """角度归一化到[-π, π]"""
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

class ArtificialPotentialField:
    """人工势场法避障算法"""
    
    def __init__(self, config):
        self.config = config
        
        # 势场参数
        self.attractive_gain = config.get('attractive_gain', 1.0)
        self.repulsive_gain = config.get('repulsive_gain', 2.0)
        self.influence_distance = config.get('influence_distance', 2.0)
        self.max_force = config.get('max_force', 5.0)
        
        # 机器人参数
        self.robot_radius = config.get('robot_radius', 0.3)
        self.max_velocity = config.get('max_velocity', 2.0)
        
        # 性能统计
        self.computation_times = deque(maxlen=1000)
        self.force_magnitudes = deque(maxlen=1000)
        self.update_count = 0
        
    def compute_velocity(self, current_x: float, current_y: float, current_heading: float,
                        target_x: float, target_y: float, obstacles: List[Obstacle]) -> VelocityCommand:
        """计算避障速度命令"""
        start_time = time.time()
        
        try:
            # 计算引力
            attractive_force = self._calculate_attractive_force(current_x, current_y, target_x, target_y)
            
            # 计算斥力
            repulsive_force = self._calculate_repulsive_force(current_x, current_y, obstacles)
            
            # 合力
            total_force_x = attractive_force[0] + repulsive_force[0]
            total_force_y = attractive_force[1] + repulsive_force[1]
            
            # 限制力的大小
            force_magnitude = math.sqrt(total_force_x**2 + total_force_y**2)
            if force_magnitude > self.max_force:
                total_force_x = total_force_x / force_magnitude * self.max_force
                total_force_y = total_force_y / force_magnitude * self.max_force
                force_magnitude = self.max_force
                
            # 转换为速度命令
            if force_magnitude > 1e-6:
                target_heading = math.atan2(total_force_y, total_force_x)
                heading_error = self._normalize_angle(target_heading - current_heading)
                
                # 线速度与力的大小成正比
                linear_velocity = min(force_magnitude / self.max_force * self.max_velocity, self.max_velocity)
                
                # 角速度与航向误差成正比
                angular_velocity = heading_error * 2.0  # 简单比例控制
                angular_velocity = np.clip(angular_velocity, -1.0, 1.0)
            else:
                linear_velocity = 0.0
                angular_velocity = 0.0
                
            # 记录统计信息
            computation_time = time.time() - start_time
            self.computation_times.append(computation_time)
            self.force_magnitudes.append(force_magnitude)
            self.update_count += 1
            
            return VelocityCommand(linear_velocity, angular_velocity, 0.0)
            
        except Exception as e:
            logger.error(f"人工势场速度计算失败: {e}")
            return VelocityCommand(0.0, 0.0, float('inf'))
            
    def _calculate_attractive_force(self, current_x: float, current_y: float,
                                  target_x: float, target_y: float) -> Tuple[float, float]:
        """计算引力"""
        dx = target_x - current_x
        dy = target_y - current_y
        distance = math.sqrt(dx**2 + dy**2)
        
        if distance < 1e-6:
            return 0.0, 0.0
            
        # 引力与距离成正比
        force_magnitude = self.attractive_gain * distance
        
        force_x = force_magnitude * dx / distance
        force_y = force_magnitude * dy / distance
        
        return force_x, force_y
        
    def _calculate_repulsive_force(self, current_x: float, current_y: float,
                                 obstacles: List[Obstacle]) -> Tuple[float, float]:
        """计算斥力"""
        total_force_x = 0.0
        total_force_y = 0.0
        
        for obstacle in obstacles:
            dx = current_x - obstacle.x
            dy = current_y - obstacle.y
            distance = math.sqrt(dx**2 + dy**2)
            
            # 考虑机器人和障碍物的半径
            effective_distance = distance - obstacle.radius - self.robot_radius
            
            if effective_distance <= 0:
                # 已经碰撞，施加很大的斥力
                force_magnitude = self.max_force
            elif effective_distance < self.influence_distance:
                # 在影响范围内，斥力与距离的平方成反比
                force_magnitude = self.repulsive_gain * (1.0 / effective_distance - 1.0 / self.influence_distance) * (1.0 / effective_distance**2)
            else:
                # 超出影响范围
                continue
                
            if distance > 1e-6:
                force_x = force_magnitude * dx / distance
                force_y = force_magnitude * dy / distance
                
                total_force_x += force_x
                total_force_y += force_y
                
        return total_force_x, total_force_y
        
    def _normalize_angle(self, angle: float) -> float:
        """角度归一化到[-π, π]"""
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

class ObstacleAvoidance:
    """障碍物避让主类"""
    
    def __init__(self, config):
        self.config = config
        self.algorithm_type = config.get('avoidance_algorithm', 'dwa')
        
        # 初始化避障算法
        self.algorithms = {
            'dwa': DynamicWindowApproach(config),
            'apf': ArtificialPotentialField(config)
        }
        
        # 障碍物管理
        self.obstacles = []
        self.obstacle_timeout = config.get('obstacle_timeout', 2.0)
        
        # 避障状态
        self.avoidance_active = True
        self.emergency_stop = False
        self.min_safe_distance = config.get('min_safe_distance', 0.5)
        
        # 性能统计
        self.avoidance_times = deque(maxlen=1000)
        self.obstacle_counts = deque(maxlen=1000)
        self.update_count = 0
        
    def update_obstacles(self, detected_obstacles: List[Dict[str, Any]]):
        """更新障碍物信息"""
        try:
            current_time = time.time()
            new_obstacles = []
            
            for obs_data in detected_obstacles:
                obstacle = Obstacle(
                    x=obs_data.get('x', 0.0),
                    y=obs_data.get('y', 0.0),
                    radius=obs_data.get('radius', 0.3),
                    velocity_x=obs_data.get('velocity_x', 0.0),
                    velocity_y=obs_data.get('velocity_y', 0.0),
                    confidence=obs_data.get('confidence', 1.0),
                    timestamp=current_time
                )
                new_obstacles.append(obstacle)
                
            # 移除过期的障碍物
            self.obstacles = [obs for obs in new_obstacles 
                            if current_time - obs.timestamp < self.obstacle_timeout]
            
            # 记录统计信息
            self.obstacle_counts.append(len(self.obstacles))
            
            logger.debug(f"更新障碍物信息，当前障碍物数量: {len(self.obstacles)}")
            
        except Exception as e:
            logger.error(f"更新障碍物信息失败: {e}")
            
    def compute_avoidance_velocity(self, current_x: float, current_y: float, current_heading: float,
                                 current_linear_vel: float, current_angular_vel: float,
                                 target_x: float, target_y: float) -> Dict[str, Any]:
        """计算避障速度命令"""
        start_time = time.time()
        
        try:
            if not self.avoidance_active:
                return {
                    'linear_velocity': current_linear_vel,
                    'angular_velocity': current_angular_vel,
                    'avoidance_active': False,
                    'emergency_stop': False
                }
                
            # 检查紧急停车条件
            self._check_emergency_stop(current_x, current_y)
            
            if self.emergency_stop:
                logger.warning("紧急停车激活")
                return {
                    'linear_velocity': 0.0,
                    'angular_velocity': 0.0,
                    'avoidance_active': True,
                    'emergency_stop': True,
                    'reason': 'Emergency stop due to close obstacles'
                }
                
            # 选择避障算法
            if self.algorithm_type not in self.algorithms:
                logger.error(f"未知的避障算法: {self.algorithm_type}")
                return {
                    'linear_velocity': 0.0,
                    'angular_velocity': 0.0,
                    'error': 'Unknown avoidance algorithm'
                }
                
            algorithm = self.algorithms[self.algorithm_type]
            
            # 计算避障速度
            if self.algorithm_type == 'dwa':
                velocity_cmd = algorithm.compute_velocity(
                    current_x, current_y, current_heading,
                    current_linear_vel, current_angular_vel,
                    target_x, target_y, self.obstacles
                )
            else:  # APF
                velocity_cmd = algorithm.compute_velocity(
                    current_x, current_y, current_heading,
                    target_x, target_y, self.obstacles
                )
                
            # 记录性能统计
            avoidance_time = time.time() - start_time
            self.avoidance_times.append(avoidance_time)
            self.update_count += 1
            
            return {
                'linear_velocity': velocity_cmd.linear_velocity,
                'angular_velocity': velocity_cmd.angular_velocity,
                'avoidance_active': True,
                'emergency_stop': False,
                'algorithm_type': self.algorithm_type,
                'obstacle_count': len(self.obstacles),
                'cost': velocity_cmd.cost
            }
            
        except Exception as e:
            logger.error(f"避障速度计算失败: {e}")
            return {
                'linear_velocity': 0.0,
                'angular_velocity': 0.0,
                'error': str(e)
            }
            
    def _check_emergency_stop(self, current_x: float, current_y: float):
        """检查紧急停车条件"""
        self.emergency_stop = False
        
        for obstacle in self.obstacles:
            distance = obstacle.distance_to(current_x, current_y)
            if distance < self.min_safe_distance:
                self.emergency_stop = True
                logger.warning(f"检测到近距离障碍物，距离: {distance:.2f}m")
                break
                
    def set_algorithm_type(self, algorithm_type: str) -> bool:
        """设置避障算法类型"""
        if algorithm_type not in self.algorithms:
            logger.error(f"未知的避障算法类型: {algorithm_type}")
            return False
            
        self.algorithm_type = algorithm_type
        logger.info(f"避障算法已设置为: {algorithm_type}")
        return True
        
    def enable_avoidance(self):
        """启用避障"""
        self.avoidance_active = True
        self.emergency_stop = False
        logger.info("避障功能已启用")
        
    def disable_avoidance(self):
        """禁用避障"""
        self.avoidance_active = False
        self.emergency_stop = False
        logger.info("避障功能已禁用")
        
    def clear_obstacles(self):
        """清除所有障碍物"""
        self.obstacles.clear()
        self.emergency_stop = False
        logger.info("已清除所有障碍物")
        
    def get_obstacles(self) -> List[Obstacle]:
        """获取当前障碍物列表"""
        return self.obstacles.copy()
        
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        stats = {
            'algorithm_type': self.algorithm_type,
            'avoidance_active': self.avoidance_active,
            'emergency_stop': self.emergency_stop,
            'obstacle_count': len(self.obstacles),
            'update_count': self.update_count
        }
        
        if self.avoidance_times:
            stats.update({
                'avg_avoidance_time': np.mean(self.avoidance_times),
                'max_avoidance_time': np.max(self.avoidance_times),
                'avoidance_frequency': 1.0 / np.mean(self.avoidance_times)
            })
            
        if self.obstacle_counts:
            stats.update({
                'avg_obstacle_count': np.mean(self.obstacle_counts),
                'max_obstacle_count': np.max(self.obstacle_counts)
            })
            
        # 添加各算法的统计
        for name, algorithm in self.algorithms.items():
            if hasattr(algorithm, 'computation_times') and algorithm.computation_times:
                stats[f'{name}_avg_time'] = np.mean(algorithm.computation_times)
                stats[f'{name}_update_count'] = algorithm.update_count
                
        return stats
        
    def get_current_status(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            'avoidance_active': self.avoidance_active,
            'emergency_stop': self.emergency_stop,
            'algorithm_type': self.algorithm_type,
            'obstacle_count': len(self.obstacles),
            'obstacles': [{
                'x': obs.x,
                'y': obs.y,
                'radius': obs.radius,
                'confidence': obs.confidence
            } for obs in self.obstacles]
        }
        
    def is_healthy(self) -> bool:
        """检查避障系统健康状态"""
        # 检查算法是否正常
        if self.algorithm_type not in self.algorithms:
            return False
            
        # 检查障碍物数据是否过期
        current_time = time.time()
        for obstacle in self.obstacles:
            if current_time - obstacle.timestamp > self.obstacle_timeout * 2:
                return False
                
        return True
        
    def reset(self):
        """重置避障系统"""
        logger.info("重置避障系统")
        
        self.obstacles.clear()
        self.emergency_stop = False
        
        # 清空统计
        self.avoidance_times.clear()
        self.obstacle_counts.clear()
        self.update_count = 0
        
        # 重置算法统计
        for algorithm in self.algorithms.values():
            if hasattr(algorithm, 'computation_times'):
                algorithm.computation_times.clear()
            if hasattr(algorithm, 'velocity_commands'):
                algorithm.velocity_commands.clear()
            if hasattr(algorithm, 'force_magnitudes'):
                algorithm.force_magnitudes.clear()
            algorithm.update_count = 0
            
    def shutdown(self):
        """关闭避障系统"""
        logger.info("关闭避障系统")
        self.reset()
        self.avoidance_active = False