#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自主导航服务模块
集成路径规划、障碍物避让和导航控制功能
"""

import time
import math
import threading
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from enum import Enum
from loguru import logger

from .path_planner import PathPlanner, Point, Path

class NavigationState(Enum):
    """导航状态枚举"""
    IDLE = "idle"                    # 空闲
    PLANNING = "planning"            # 路径规划中
    NAVIGATING = "navigating"        # 导航中
    AVOIDING = "avoiding"            # 避障中
    REPLANNING = "replanning"        # 重新规划中
    PAUSED = "paused"                # 暂停
    COMPLETED = "completed"          # 完成
    FAILED = "failed"                # 失败

@dataclass
class NavigationGoal:
    """导航目标"""
    target: Point
    tolerance: float = 0.5  # 到达容差（米）
    max_speed: float = 1.0  # 最大速度（m/s）
    algorithm: str = 'astar'  # 规划算法
    avoid_obstacles: bool = True  # 是否启用障碍物避让
    
@dataclass
class NavigationStatus:
    """导航状态信息"""
    state: NavigationState
    current_position: Point
    target_position: Point
    current_path: Optional[Path]
    distance_to_goal: float
    progress: float  # 进度百分比
    error_message: str = ""
    timestamp: float = 0.0
    
    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = time.time()

class NavigationService:
    """自主导航服务"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.path_planner = PathPlanner(config)
        
        # 导航状态
        self.state = NavigationState.IDLE
        self.current_goal = None
        self.current_path = None
        self.current_position = Point(0, 0)
        self.path_index = 0
        
        # 障碍物避让参数
        self.obstacle_detection_range = config.get('obstacle_detection_range', 2.0)  # 米
        self.safety_margin = config.get('safety_margin', 0.5)  # 安全边距
        self.replan_threshold = config.get('replan_threshold', 1.0)  # 重规划阈值
        
        # 导航参数
        self.lookahead_distance = config.get('lookahead_distance', 1.0)  # 前瞻距离
        self.path_following_tolerance = config.get('path_following_tolerance', 0.2)  # 路径跟踪容差
        self.goal_tolerance = config.get('goal_tolerance', 0.5)  # 目标容差
        
        # 回调函数
        self.position_callback = None
        self.obstacle_callback = None
        self.status_callback = None
        self.command_callback = None
        
        # 线程控制
        self.navigation_thread = None
        self.running = False
        self.lock = threading.Lock()
        
        # 性能统计
        self.navigation_stats = {
            'total_navigations': 0,
            'successful_navigations': 0,
            'failed_navigations': 0,
            'total_distance': 0.0,
            'total_time': 0.0,
            'replanning_count': 0
        }
        
    def initialize(self) -> bool:
        """初始化导航服务"""
        try:
            logger.info("初始化自主导航服务...")
            
            # 初始化路径规划器
            if not self.path_planner.initialize():
                logger.error("路径规划器初始化失败")
                return False
                
            self.running = True
            logger.info("自主导航服务初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"导航服务初始化失败: {e}")
            return False
            
    def set_callbacks(self, 
                     position_callback: Callable[[Point], None] = None,
                     obstacle_callback: Callable[[], List[Dict[str, Any]]] = None,
                     status_callback: Callable[[NavigationStatus], None] = None,
                     command_callback: Callable[[Dict[str, Any]], None] = None):
        """设置回调函数"""
        self.position_callback = position_callback
        self.obstacle_callback = obstacle_callback
        self.status_callback = status_callback
        self.command_callback = command_callback
        
    def navigate_to(self, goal: NavigationGoal) -> bool:
        """开始导航到目标点"""
        try:
            with self.lock:
                if self.state in [NavigationState.NAVIGATING, NavigationState.PLANNING]:
                    logger.warning("导航正在进行中，请先停止当前导航")
                    return False
                    
                self.current_goal = goal
                self.state = NavigationState.PLANNING
                self.path_index = 0
                
                # 启动导航线程
                if self.navigation_thread and self.navigation_thread.is_alive():
                    self.navigation_thread.join(timeout=1.0)
                    
                self.navigation_thread = threading.Thread(target=self._navigation_loop)
                self.navigation_thread.daemon = True
                self.navigation_thread.start()
                
                logger.info(f"开始导航到目标: {goal.target}")
                return True
                
        except Exception as e:
            logger.error(f"启动导航失败: {e}")
            self._set_state(NavigationState.FAILED, f"启动导航失败: {e}")
            return False
            
    def stop_navigation(self):
        """停止导航"""
        with self.lock:
            if self.state in [NavigationState.NAVIGATING, NavigationState.PLANNING, NavigationState.AVOIDING]:
                self._set_state(NavigationState.IDLE)
                logger.info("导航已停止")
                
    def pause_navigation(self):
        """暂停导航"""
        with self.lock:
            if self.state == NavigationState.NAVIGATING:
                self._set_state(NavigationState.PAUSED)
                logger.info("导航已暂停")
                
    def resume_navigation(self):
        """恢复导航"""
        with self.lock:
            if self.state == NavigationState.PAUSED:
                self._set_state(NavigationState.NAVIGATING)
                logger.info("导航已恢复")
                
    def update_position(self, position: Point):
        """更新当前位置"""
        with self.lock:
            self.current_position = position
            
    def update_obstacles(self, obstacles: List[Dict[str, Any]]):
        """更新障碍物信息"""
        try:
            self.path_planner.update_map(obstacles)
            
            # 检查是否需要重新规划
            if (self.state == NavigationState.NAVIGATING and 
                self.current_path and 
                self._should_replan(obstacles)):
                self._set_state(NavigationState.REPLANNING)
                
        except Exception as e:
            logger.error(f"更新障碍物失败: {e}")
            
    def get_status(self) -> NavigationStatus:
        """获取导航状态"""
        with self.lock:
            distance_to_goal = 0.0
            progress = 0.0
            
            if self.current_goal:
                distance_to_goal = self.current_position.distance_to(self.current_goal.target)
                
                if self.current_path and self.current_path.length > 0:
                    traveled_distance = 0.0
                    if self.path_index > 0:
                        for i in range(min(self.path_index, len(self.current_path.points) - 1)):
                            traveled_distance += self.current_path.points[i].distance_to(
                                self.current_path.points[i + 1])
                    progress = min(traveled_distance / self.current_path.length * 100, 100.0)
                    
            return NavigationStatus(
                state=self.state,
                current_position=self.current_position,
                target_position=self.current_goal.target if self.current_goal else Point(0, 0),
                current_path=self.current_path,
                distance_to_goal=distance_to_goal,
                progress=progress
            )
            
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        stats = self.navigation_stats.copy()
        stats.update(self.path_planner.get_performance_stats())
        
        if stats['total_navigations'] > 0:
            stats['success_rate'] = stats['successful_navigations'] / stats['total_navigations']
            stats['avg_navigation_time'] = stats['total_time'] / stats['total_navigations']
        else:
            stats['success_rate'] = 0.0
            stats['avg_navigation_time'] = 0.0
            
        return stats
        
    def _navigation_loop(self):
        """导航主循环"""
        start_time = time.time()
        
        try:
            self.navigation_stats['total_navigations'] += 1
            
            while self.running and self.current_goal:
                with self.lock:
                    current_state = self.state
                    
                if current_state == NavigationState.PLANNING:
                    self._plan_path()
                    
                elif current_state == NavigationState.NAVIGATING:
                    self._follow_path()
                    
                elif current_state == NavigationState.REPLANNING:
                    self._replan_path()
                    
                elif current_state == NavigationState.AVOIDING:
                    self._avoid_obstacles()
                    
                elif current_state in [NavigationState.COMPLETED, NavigationState.FAILED, NavigationState.IDLE]:
                    break
                    
                elif current_state == NavigationState.PAUSED:
                    time.sleep(0.1)
                    continue
                    
                time.sleep(0.05)  # 20Hz控制频率
                
            # 统计结果
            navigation_time = time.time() - start_time
            self.navigation_stats['total_time'] += navigation_time
            
            if self.state == NavigationState.COMPLETED:
                self.navigation_stats['successful_navigations'] += 1
                if self.current_path:
                    self.navigation_stats['total_distance'] += self.current_path.length
            else:
                self.navigation_stats['failed_navigations'] += 1
                
        except Exception as e:
            logger.error(f"导航循环异常: {e}")
            self._set_state(NavigationState.FAILED, f"导航循环异常: {e}")
            
    def _plan_path(self):
        """规划路径"""
        try:
            if not self.current_goal:
                return
                
            # 获取当前位置
            if self.position_callback:
                self.current_position = self.position_callback()
                
            # 规划路径
            path = self.path_planner.plan_path(
                self.current_position,
                self.current_goal.target,
                self.current_goal.algorithm
            )
            
            if path and path.is_valid():
                self.current_path = path
                self.path_index = 0
                self._set_state(NavigationState.NAVIGATING)
                logger.info(f"路径规划成功，路径长度: {path.length:.2f}m")
            else:
                self._set_state(NavigationState.FAILED, "路径规划失败")
                
        except Exception as e:
            logger.error(f"路径规划异常: {e}")
            self._set_state(NavigationState.FAILED, f"路径规划异常: {e}")
            
    def _follow_path(self):
        """跟踪路径"""
        try:
            if not self.current_path or not self.current_goal:
                return
                
            # 检查是否到达目标
            distance_to_goal = self.current_position.distance_to(self.current_goal.target)
            if distance_to_goal <= self.current_goal.tolerance:
                self._set_state(NavigationState.COMPLETED)
                return
                
            # 获取前瞻点
            lookahead_point = self._get_lookahead_point()
            if not lookahead_point:
                self._set_state(NavigationState.FAILED, "无法获取前瞻点")
                return
                
            # 生成运动命令
            command = self._generate_motion_command(lookahead_point)
            
            # 发送命令
            if self.command_callback:
                self.command_callback(command)
                
        except Exception as e:
            logger.error(f"路径跟踪异常: {e}")
            self._set_state(NavigationState.FAILED, f"路径跟踪异常: {e}")
            
    def _replan_path(self):
        """重新规划路径"""
        try:
            logger.info("开始重新规划路径...")
            self.navigation_stats['replanning_count'] += 1
            
            # 重新规划
            self._set_state(NavigationState.PLANNING)
            
        except Exception as e:
            logger.error(f"重新规划异常: {e}")
            self._set_state(NavigationState.FAILED, f"重新规划异常: {e}")
            
    def _avoid_obstacles(self):
        """障碍物避让"""
        try:
            # 简单的停止策略，实际应用中可以实现更复杂的避让算法
            logger.warning("检测到障碍物，暂停导航")
            
            # 发送停止命令
            if self.command_callback:
                self.command_callback({
                    'type': 'stop',
                    'linear_velocity': 0.0,
                    'angular_velocity': 0.0
                })
                
            # 等待障碍物清除或重新规划
            time.sleep(1.0)
            self._set_state(NavigationState.REPLANNING)
            
        except Exception as e:
            logger.error(f"障碍物避让异常: {e}")
            self._set_state(NavigationState.FAILED, f"障碍物避让异常: {e}")
            
    def _get_lookahead_point(self) -> Optional[Point]:
        """获取前瞻点"""
        if not self.current_path:
            return None
            
        # 在路径上寻找前瞻距离处的点
        return self.current_path.get_point_at_distance(
            self.path_index * 0.1 + self.lookahead_distance
        )
        
    def _generate_motion_command(self, target_point: Point) -> Dict[str, Any]:
        """生成运动命令"""
        # 计算到目标点的方向和距离
        dx = target_point.x - self.current_position.x
        dy = target_point.y - self.current_position.y
        distance = (dx**2 + dy**2)**0.5
        
        # 计算期望的线速度和角速度
        max_speed = self.current_goal.max_speed if self.current_goal else 1.0
        linear_velocity = min(distance * 2.0, max_speed)  # 简单的比例控制
        
        # 计算角速度（简化版）
        target_angle = math.atan2(dy, dx)
        angular_velocity = target_angle * 0.5  # 简单的比例控制
        
        return {
            'type': 'move',
            'linear_velocity': linear_velocity,
            'angular_velocity': angular_velocity,
            'target_point': target_point
        }
        
    def _should_replan(self, obstacles: List[Dict[str, Any]]) -> bool:
        """判断是否需要重新规划"""
        if not self.current_path:
            return False
            
        # 检查路径是否与新障碍物冲突
        for obstacle in obstacles:
            if obstacle.get('type') == 'circle':
                center = Point(obstacle['x'], obstacle['y'])
                radius = obstacle['radius'] + self.safety_margin
                
                # 检查路径点是否与障碍物冲突
                for point in self.current_path.points[self.path_index:]:
                    if point.distance_to(center) < radius:
                        return True
                        
        return False
        
    def _set_state(self, new_state: NavigationState, error_message: str = ""):
        """设置导航状态"""
        self.state = new_state
        
        # 发送状态更新
        if self.status_callback:
            status = self.get_status()
            status.error_message = error_message
            self.status_callback(status)
            
        logger.debug(f"导航状态变更: {new_state.value}")
        
    def is_healthy(self) -> bool:
        """检查服务健康状态"""
        return (self.running and 
                self.path_planner.is_healthy() and
                self.state != NavigationState.FAILED)
                
    def shutdown(self):
        """关闭导航服务"""
        logger.info("关闭自主导航服务...")
        
        self.running = False
        self.stop_navigation()
        
        if self.navigation_thread and self.navigation_thread.is_alive():
            self.navigation_thread.join(timeout=2.0)
            
        self.path_planner.shutdown()
        logger.info("自主导航服务已关闭")