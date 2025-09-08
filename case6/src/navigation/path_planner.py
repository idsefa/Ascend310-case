#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
路径规划器模块
实现A*、RRT、RRT*等路径规划算法
"""

import numpy as np
import time
import math
import random
from loguru import logger
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from queue import PriorityQueue
import heapq

@dataclass
class Point:
    """点类"""
    x: float
    y: float
    
    def __post_init__(self):
        self.x = float(self.x)
        self.y = float(self.y)
        
    def distance_to(self, other: 'Point') -> float:
        """计算到另一点的距离"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
        
    def __eq__(self, other):
        if not isinstance(other, Point):
            return False
        return abs(self.x - other.x) < 1e-6 and abs(self.y - other.y) < 1e-6
        
    def __hash__(self):
        return hash((round(self.x, 6), round(self.y, 6)))
        
    def __repr__(self):
        return f"Point({self.x:.2f}, {self.y:.2f})"

@dataclass
class PathNode:
    """路径节点类"""
    point: Point
    parent: Optional['PathNode'] = None
    g_cost: float = 0.0  # 从起点到当前节点的实际代价
    h_cost: float = 0.0  # 从当前节点到终点的启发式代价
    f_cost: float = 0.0  # 总代价 f = g + h
    
    def __post_init__(self):
        self.f_cost = self.g_cost + self.h_cost
        
    def __lt__(self, other):
        return self.f_cost < other.f_cost
        
    def __eq__(self, other):
        if not isinstance(other, PathNode):
            return False
        return self.point == other.point
        
    def __hash__(self):
        return hash(self.point)

class Path:
    """路径类"""
    
    def __init__(self, points: List[Point] = None):
        self.points = points or []
        self.length = 0.0
        self.smoothness = 0.0
        self.safety_score = 0.0
        self.timestamp = time.time()
        self._calculate_metrics()
        
    def _calculate_metrics(self):
        """计算路径指标"""
        if len(self.points) < 2:
            return
            
        # 计算路径长度
        self.length = 0.0
        for i in range(len(self.points) - 1):
            self.length += self.points[i].distance_to(self.points[i + 1])
            
        # 计算平滑度（角度变化的标准差）
        if len(self.points) >= 3:
            angles = []
            for i in range(1, len(self.points) - 1):
                p1, p2, p3 = self.points[i-1], self.points[i], self.points[i+1]
                
                # 计算两个向量的角度
                v1 = (p2.x - p1.x, p2.y - p1.y)
                v2 = (p3.x - p2.x, p3.y - p2.y)
                
                dot_product = v1[0] * v2[0] + v1[1] * v2[1]
                mag1 = math.sqrt(v1[0]**2 + v1[1]**2)
                mag2 = math.sqrt(v2[0]**2 + v2[1]**2)
                
                if mag1 > 0 and mag2 > 0:
                    cos_angle = dot_product / (mag1 * mag2)
                    cos_angle = max(-1, min(1, cos_angle))  # 限制范围
                    angle = math.acos(cos_angle)
                    angles.append(angle)
                    
            if angles:
                self.smoothness = 1.0 / (1.0 + np.std(angles))  # 角度变化越小，平滑度越高
            else:
                self.smoothness = 1.0
                
    def add_point(self, point: Point):
        """添加路径点"""
        self.points.append(point)
        self._calculate_metrics()
        
    def insert_point(self, index: int, point: Point):
        """插入路径点"""
        self.points.insert(index, point)
        self._calculate_metrics()
        
    def remove_point(self, index: int):
        """移除路径点"""
        if 0 <= index < len(self.points):
            self.points.pop(index)
            self._calculate_metrics()
            
    def smooth(self, iterations: int = 3, alpha: float = 0.5):
        """路径平滑化"""
        if len(self.points) < 3:
            return
            
        for _ in range(iterations):
            new_points = [self.points[0]]  # 保持起点不变
            
            for i in range(1, len(self.points) - 1):
                # 使用相邻点的加权平均
                prev_point = self.points[i - 1]
                curr_point = self.points[i]
                next_point = self.points[i + 1]
                
                new_x = (1 - alpha) * curr_point.x + alpha * (prev_point.x + next_point.x) / 2
                new_y = (1 - alpha) * curr_point.y + alpha * (prev_point.y + next_point.y) / 2
                
                new_points.append(Point(new_x, new_y))
                
            new_points.append(self.points[-1])  # 保持终点不变
            self.points = new_points
            
        self._calculate_metrics()
        
    def is_valid(self) -> bool:
        """检查路径是否有效"""
        return len(self.points) >= 2 and self.length > 0
        
    def get_point_at_distance(self, distance: float) -> Optional[Point]:
        """获取距离起点指定距离的点"""
        if distance <= 0:
            return self.points[0] if self.points else None
            
        if distance >= self.length:
            return self.points[-1] if self.points else None
            
        current_distance = 0.0
        for i in range(len(self.points) - 1):
            segment_length = self.points[i].distance_to(self.points[i + 1])
            
            if current_distance + segment_length >= distance:
                # 在当前线段上
                ratio = (distance - current_distance) / segment_length
                x = self.points[i].x + ratio * (self.points[i + 1].x - self.points[i].x)
                y = self.points[i].y + ratio * (self.points[i + 1].y - self.points[i].y)
                return Point(x, y)
                
            current_distance += segment_length
            
        return None

class GridMap:
    """栅格地图类"""
    
    def __init__(self, width: int, height: int, resolution: float = 0.1):
        self.width = width
        self.height = height
        self.resolution = resolution  # 米/像素
        self.grid = np.zeros((height, width), dtype=np.uint8)  # 0=自由，255=障碍物
        self.origin = Point(0, 0)  # 地图原点在世界坐标系中的位置
        
    def world_to_grid(self, point: Point) -> Tuple[int, int]:
        """世界坐标转栅格坐标"""
        grid_x = int((point.x - self.origin.x) / self.resolution)
        grid_y = int((point.y - self.origin.y) / self.resolution)
        return grid_x, grid_y
        
    def grid_to_world(self, grid_x: int, grid_y: int) -> Point:
        """栅格坐标转世界坐标"""
        world_x = grid_x * self.resolution + self.origin.x
        world_y = grid_y * self.resolution + self.origin.y
        return Point(world_x, world_y)
        
    def is_valid_grid(self, grid_x: int, grid_y: int) -> bool:
        """检查栅格坐标是否有效"""
        return 0 <= grid_x < self.width and 0 <= grid_y < self.height
        
    def is_obstacle(self, point: Point) -> bool:
        """检查点是否为障碍物"""
        grid_x, grid_y = self.world_to_grid(point)
        if not self.is_valid_grid(grid_x, grid_y):
            return True  # 超出边界视为障碍物
        return self.grid[grid_y, grid_x] > 127  # 阈值127
        
    def set_obstacle(self, point: Point, is_obstacle: bool = True):
        """设置障碍物"""
        grid_x, grid_y = self.world_to_grid(point)
        if self.is_valid_grid(grid_x, grid_y):
            self.grid[grid_y, grid_x] = 255 if is_obstacle else 0
            
    def add_circle_obstacle(self, center: Point, radius: float):
        """添加圆形障碍物"""
        grid_radius = int(radius / self.resolution)
        center_x, center_y = self.world_to_grid(center)
        
        for dy in range(-grid_radius, grid_radius + 1):
            for dx in range(-grid_radius, grid_radius + 1):
                if dx*dx + dy*dy <= grid_radius*grid_radius:
                    grid_x = center_x + dx
                    grid_y = center_y + dy
                    if self.is_valid_grid(grid_x, grid_y):
                        self.grid[grid_y, grid_x] = 255
                        
    def add_rectangle_obstacle(self, top_left: Point, bottom_right: Point):
        """添加矩形障碍物"""
        tl_x, tl_y = self.world_to_grid(top_left)
        br_x, br_y = self.world_to_grid(bottom_right)
        
        min_x, max_x = min(tl_x, br_x), max(tl_x, br_x)
        min_y, max_y = min(tl_y, br_y), max(tl_y, br_y)
        
        for y in range(min_y, max_y + 1):
            for x in range(min_x, max_x + 1):
                if self.is_valid_grid(x, y):
                    self.grid[y, x] = 255

class AStarPlanner:
    """A*路径规划器"""
    
    def __init__(self, grid_map: GridMap):
        self.grid_map = grid_map
        self.allow_diagonal = True
        self.diagonal_cost = math.sqrt(2)
        
    def plan(self, start: Point, goal: Point) -> Optional[Path]:
        """A*路径规划"""
        try:
            start_time = time.time()
            
            # 检查起点和终点是否有效
            if self.grid_map.is_obstacle(start) or self.grid_map.is_obstacle(goal):
                logger.warning("起点或终点位于障碍物中")
                return None
                
            # 转换为栅格坐标
            start_grid = self.grid_map.world_to_grid(start)
            goal_grid = self.grid_map.world_to_grid(goal)
            
            # 初始化
            open_set = PriorityQueue()
            closed_set = set()
            came_from = {}
            g_score = {start_grid: 0}
            f_score = {start_grid: self._heuristic(start_grid, goal_grid)}
            
            open_set.put((f_score[start_grid], start_grid))
            
            while not open_set.empty():
                current_f, current = open_set.get()
                
                if current in closed_set:
                    continue
                    
                closed_set.add(current)
                
                # 检查是否到达目标
                if current == goal_grid:
                    path_points = self._reconstruct_path(came_from, current)
                    world_points = [self.grid_map.grid_to_world(gx, gy) for gx, gy in path_points]
                    
                    planning_time = time.time() - start_time
                    logger.info(f"A*规划完成，耗时: {planning_time:.3f}s，路径长度: {len(world_points)}")
                    
                    return Path(world_points)
                    
                # 探索邻居
                for neighbor in self._get_neighbors(current):
                    if neighbor in closed_set:
                        continue
                        
                    # 检查是否为障碍物
                    neighbor_point = self.grid_map.grid_to_world(neighbor[0], neighbor[1])
                    if self.grid_map.is_obstacle(neighbor_point):
                        continue
                        
                    # 计算代价
                    tentative_g = g_score[current] + self._distance(current, neighbor)
                    
                    if neighbor not in g_score or tentative_g < g_score[neighbor]:
                        came_from[neighbor] = current
                        g_score[neighbor] = tentative_g
                        f_score[neighbor] = tentative_g + self._heuristic(neighbor, goal_grid)
                        
                        open_set.put((f_score[neighbor], neighbor))
                        
            logger.warning("A*规划失败：未找到路径")
            return None
            
        except Exception as e:
            logger.error(f"A*规划失败: {e}")
            return None
            
    def _get_neighbors(self, grid_pos: Tuple[int, int]) -> List[Tuple[int, int]]:
        """获取邻居节点"""
        x, y = grid_pos
        neighbors = []
        
        # 4连通
        directions = [(0, 1), (1, 0), (0, -1), (-1, 0)]
        
        # 8连通
        if self.allow_diagonal:
            directions.extend([(1, 1), (1, -1), (-1, 1), (-1, -1)])
            
        for dx, dy in directions:
            nx, ny = x + dx, y + dy
            if self.grid_map.is_valid_grid(nx, ny):
                neighbors.append((nx, ny))
                
        return neighbors
        
    def _distance(self, pos1: Tuple[int, int], pos2: Tuple[int, int]) -> float:
        """计算两点间距离"""
        dx = abs(pos1[0] - pos2[0])
        dy = abs(pos1[1] - pos2[1])
        
        if dx == 1 and dy == 1:  # 对角线
            return self.diagonal_cost
        else:  # 直线
            return 1.0
            
    def _heuristic(self, pos1: Tuple[int, int], pos2: Tuple[int, int]) -> float:
        """启发式函数（曼哈顿距离）"""
        return abs(pos1[0] - pos2[0]) + abs(pos1[1] - pos2[1])
        
    def _reconstruct_path(self, came_from: Dict, current: Tuple[int, int]) -> List[Tuple[int, int]]:
        """重构路径"""
        path = [current]
        while current in came_from:
            current = came_from[current]
            path.append(current)
        path.reverse()
        return path

class RRTNode:
    """RRT节点类"""
    
    def __init__(self, point: Point, parent: Optional['RRTNode'] = None):
        self.point = point
        self.parent = parent
        self.children = []
        self.cost = 0.0  # 从根节点到当前节点的代价
        
        if parent:
            parent.children.append(self)
            self.cost = parent.cost + parent.point.distance_to(point)

class RRTPlanner:
    """RRT路径规划器"""
    
    def __init__(self, grid_map: GridMap):
        self.grid_map = grid_map
        self.max_iterations = 5000
        self.step_size = 1.0  # 步长（米）
        self.goal_threshold = 0.5  # 目标阈值（米）
        self.goal_bias = 0.1  # 目标偏向概率
        
    def plan(self, start: Point, goal: Point) -> Optional[Path]:
        """RRT路径规划"""
        try:
            start_time = time.time()
            
            # 检查起点和终点
            if self.grid_map.is_obstacle(start) or self.grid_map.is_obstacle(goal):
                logger.warning("起点或终点位于障碍物中")
                return None
                
            # 初始化树
            root = RRTNode(start)
            nodes = [root]
            
            for iteration in range(self.max_iterations):
                # 采样随机点
                if random.random() < self.goal_bias:
                    random_point = goal
                else:
                    random_point = self._sample_random_point()
                    
                # 找到最近节点
                nearest_node = self._find_nearest_node(nodes, random_point)
                
                # 扩展新节点
                new_point = self._steer(nearest_node.point, random_point)
                
                # 检查路径是否无碰撞
                if self._is_collision_free(nearest_node.point, new_point):
                    new_node = RRTNode(new_point, nearest_node)
                    nodes.append(new_node)
                    
                    # 检查是否到达目标
                    if new_point.distance_to(goal) < self.goal_threshold:
                        # 构建路径
                        path_points = self._extract_path(new_node)
                        path_points.append(goal)  # 添加精确的目标点
                        
                        planning_time = time.time() - start_time
                        logger.info(f"RRT规划完成，耗时: {planning_time:.3f}s，迭代: {iteration+1}，路径长度: {len(path_points)}")
                        
                        return Path(path_points)
                        
            logger.warning(f"RRT规划失败：达到最大迭代次数 {self.max_iterations}")
            return None
            
        except Exception as e:
            logger.error(f"RRT规划失败: {e}")
            return None
            
    def _sample_random_point(self) -> Point:
        """采样随机点"""
        # 在地图范围内随机采样
        world_width = self.grid_map.width * self.grid_map.resolution
        world_height = self.grid_map.height * self.grid_map.resolution
        
        x = random.uniform(self.grid_map.origin.x, self.grid_map.origin.x + world_width)
        y = random.uniform(self.grid_map.origin.y, self.grid_map.origin.y + world_height)
        
        return Point(x, y)
        
    def _find_nearest_node(self, nodes: List[RRTNode], point: Point) -> RRTNode:
        """找到最近节点"""
        min_distance = float('inf')
        nearest_node = nodes[0]
        
        for node in nodes:
            distance = node.point.distance_to(point)
            if distance < min_distance:
                min_distance = distance
                nearest_node = node
                
        return nearest_node
        
    def _steer(self, from_point: Point, to_point: Point) -> Point:
        """从from_point向to_point扩展step_size距离"""
        distance = from_point.distance_to(to_point)
        
        if distance <= self.step_size:
            return to_point
            
        # 计算方向向量
        direction_x = (to_point.x - from_point.x) / distance
        direction_y = (to_point.y - from_point.y) / distance
        
        # 扩展step_size距离
        new_x = from_point.x + direction_x * self.step_size
        new_y = from_point.y + direction_y * self.step_size
        
        return Point(new_x, new_y)
        
    def _is_collision_free(self, from_point: Point, to_point: Point) -> bool:
        """检查路径是否无碰撞"""
        # 沿路径采样点进行碰撞检测
        distance = from_point.distance_to(to_point)
        num_checks = max(int(distance / (self.grid_map.resolution * 0.5)), 1)
        
        for i in range(num_checks + 1):
            t = i / num_checks
            check_x = from_point.x + t * (to_point.x - from_point.x)
            check_y = from_point.y + t * (to_point.y - from_point.y)
            check_point = Point(check_x, check_y)
            
            if self.grid_map.is_obstacle(check_point):
                return False
                
        return True
        
    def _extract_path(self, node: RRTNode) -> List[Point]:
        """提取路径"""
        path = []
        current = node
        
        while current is not None:
            path.append(current.point)
            current = current.parent
            
        path.reverse()
        return path

class RRTStarPlanner(RRTPlanner):
    """RRT*路径规划器（优化版RRT）"""
    
    def __init__(self, grid_map: GridMap):
        super().__init__(grid_map)
        self.rewire_radius = 2.0  # 重连半径
        
    def plan(self, start: Point, goal: Point) -> Optional[Path]:
        """RRT*路径规划"""
        try:
            start_time = time.time()
            
            if self.grid_map.is_obstacle(start) or self.grid_map.is_obstacle(goal):
                logger.warning("起点或终点位于障碍物中")
                return None
                
            root = RRTNode(start)
            nodes = [root]
            best_goal_node = None
            
            for iteration in range(self.max_iterations):
                # 采样随机点
                if random.random() < self.goal_bias:
                    random_point = goal
                else:
                    random_point = self._sample_random_point()
                    
                # 找到最近节点
                nearest_node = self._find_nearest_node(nodes, random_point)
                
                # 扩展新节点
                new_point = self._steer(nearest_node.point, random_point)
                
                if self._is_collision_free(nearest_node.point, new_point):
                    # 找到重连半径内的所有节点
                    near_nodes = self._find_near_nodes(nodes, new_point)
                    
                    # 选择最优父节点
                    best_parent = self._choose_parent(near_nodes, new_point)
                    
                    if best_parent:
                        new_node = RRTNode(new_point, best_parent)
                        nodes.append(new_node)
                        
                        # 重连优化
                        self._rewire(nodes, new_node, near_nodes)
                        
                        # 检查是否到达目标
                        if new_point.distance_to(goal) < self.goal_threshold:
                            if best_goal_node is None or new_node.cost < best_goal_node.cost:
                                best_goal_node = new_node
                                
            if best_goal_node:
                path_points = self._extract_path(best_goal_node)
                path_points.append(goal)
                
                planning_time = time.time() - start_time
                logger.info(f"RRT*规划完成，耗时: {planning_time:.3f}s，路径代价: {best_goal_node.cost:.2f}")
                
                return Path(path_points)
            else:
                logger.warning("RRT*规划失败：未找到路径")
                return None
                
        except Exception as e:
            logger.error(f"RRT*规划失败: {e}")
            return None
            
    def _find_near_nodes(self, nodes: List[RRTNode], point: Point) -> List[RRTNode]:
        """找到重连半径内的节点"""
        near_nodes = []
        for node in nodes:
            if node.point.distance_to(point) <= self.rewire_radius:
                near_nodes.append(node)
        return near_nodes
        
    def _choose_parent(self, near_nodes: List[RRTNode], point: Point) -> Optional[RRTNode]:
        """选择最优父节点"""
        best_parent = None
        min_cost = float('inf')
        
        for node in near_nodes:
            if self._is_collision_free(node.point, point):
                cost = node.cost + node.point.distance_to(point)
                if cost < min_cost:
                    min_cost = cost
                    best_parent = node
                    
        return best_parent
        
    def _rewire(self, nodes: List[RRTNode], new_node: RRTNode, near_nodes: List[RRTNode]):
        """重连优化"""
        for node in near_nodes:
            if node != new_node.parent and node != new_node:
                new_cost = new_node.cost + new_node.point.distance_to(node.point)
                if new_cost < node.cost and self._is_collision_free(new_node.point, node.point):
                    # 更新父节点
                    if node.parent:
                        node.parent.children.remove(node)
                    node.parent = new_node
                    new_node.children.append(node)
                    
                    # 更新代价
                    self._update_cost(node, new_cost)
                    
    def _update_cost(self, node: RRTNode, new_cost: float):
        """递归更新节点代价"""
        cost_diff = new_cost - node.cost
        node.cost = new_cost
        
        for child in node.children:
            self._update_cost(child, child.cost + cost_diff)

class PathPlanner:
    """路径规划器主类"""
    
    def __init__(self, config):
        self.config = config
        self.grid_map = None
        self.planners = {}
        
        # 性能统计
        self.planning_times = []
        self.planning_count = 0
        self.success_count = 0
        
    def initialize(self, map_width: int = 1000, map_height: int = 1000, resolution: float = 0.1):
        """初始化路径规划器"""
        try:
            logger.info("初始化路径规划器...")
            
            # 创建栅格地图
            self.grid_map = GridMap(map_width, map_height, resolution)
            
            # 初始化规划算法
            self.planners['astar'] = AStarPlanner(self.grid_map)
            self.planners['rrt'] = RRTPlanner(self.grid_map)
            self.planners['rrt_star'] = RRTStarPlanner(self.grid_map)
            
            logger.info("路径规划器初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"路径规划器初始化失败: {e}")
            return False
            
    def update_map(self, obstacles: List[Dict[str, Any]]):
        """更新地图障碍物"""
        try:
            # 清空地图
            self.grid_map.grid.fill(0)
            
            # 添加障碍物
            for obstacle in obstacles:
                obs_type = obstacle.get('type', 'circle')
                
                if obs_type == 'circle':
                    center = Point(obstacle['x'], obstacle['y'])
                    radius = obstacle['radius']
                    self.grid_map.add_circle_obstacle(center, radius)
                    
                elif obs_type == 'rectangle':
                    top_left = Point(obstacle['x1'], obstacle['y1'])
                    bottom_right = Point(obstacle['x2'], obstacle['y2'])
                    self.grid_map.add_rectangle_obstacle(top_left, bottom_right)
                    
            logger.debug(f"地图更新完成，障碍物数量: {len(obstacles)}")
            
        except Exception as e:
            logger.error(f"地图更新失败: {e}")
            
    def plan_path(self, start: Point, goal: Point, algorithm: str = 'astar') -> Optional[Path]:
        """规划路径"""
        try:
            start_time = time.time()
            
            if algorithm not in self.planners:
                logger.error(f"未知的规划算法: {algorithm}")
                return None
                
            planner = self.planners[algorithm]
            path = planner.plan(start, goal)
            
            planning_time = time.time() - start_time
            self.planning_times.append(planning_time)
            if len(self.planning_times) > 100:
                self.planning_times.pop(0)
                
            self.planning_count += 1
            if path and path.is_valid():
                self.success_count += 1
                
                # 路径后处理
                if self.config.get('smooth_path', True):
                    path.smooth()
                    
                logger.info(f"路径规划成功，算法: {algorithm}，长度: {path.length:.2f}m")
            else:
                logger.warning(f"路径规划失败，算法: {algorithm}")
                
            return path
            
        except Exception as e:
            logger.error(f"路径规划失败: {e}")
            return None
            
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        if not self.planning_times:
            return {}
            
        return {
            'avg_planning_time': np.mean(self.planning_times),
            'min_planning_time': np.min(self.planning_times),
            'max_planning_time': np.max(self.planning_times),
            'total_plannings': self.planning_count,
            'success_count': self.success_count,
            'success_rate': self.success_count / max(self.planning_count, 1),
            'available_algorithms': list(self.planners.keys())
        }
        
    def is_healthy(self) -> bool:
        """检查规划器健康状态"""
        return self.grid_map is not None and len(self.planners) > 0
        
    def shutdown(self):
        """关闭路径规划器"""
        logger.info("关闭路径规划器")
        self.planners.clear()
        self.grid_map = None