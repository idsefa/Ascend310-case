#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
导航模块单元测试
测试路径规划器、地图管理器和导航服务的功能
"""

import pytest
import numpy as np
import time
import threading
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path
import math

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.navigation.path_planner import PathPlanner, Node, Path
from src.navigation.map_manager import MapManager, GridMap, Obstacle
from src.navigation.navigation_service import NavigationService

class TestNode:
    """节点测试类"""
    
    def test_node_creation(self):
        """测试节点创建"""
        node = Node(x=10, y=20)
        
        assert node.x == 10
        assert node.y == 20
        assert node.g == 0
        assert node.h == 0
        assert node.f == 0
        assert node.parent is None
        
    def test_node_with_costs(self):
        """测试带成本的节点"""
        parent_node = Node(x=5, y=5)
        node = Node(x=10, y=20, g=15, h=25, parent=parent_node)
        
        assert node.g == 15
        assert node.h == 25
        assert node.f == 40  # g + h
        assert node.parent == parent_node
        
    def test_node_equality(self):
        """测试节点相等性"""
        node1 = Node(x=10, y=20)
        node2 = Node(x=10, y=20)
        node3 = Node(x=15, y=20)
        
        assert node1 == node2
        assert node1 != node3
        
    def test_node_distance(self):
        """测试节点距离计算"""
        node1 = Node(x=0, y=0)
        node2 = Node(x=3, y=4)
        
        # 欧几里得距离
        distance = node1.distance_to(node2)
        assert abs(distance - 5.0) < 0.001  # 3-4-5三角形
        
        # 曼哈顿距离
        manhattan = node1.manhattan_distance_to(node2)
        assert manhattan == 7  # |3-0| + |4-0|
        
    def test_node_hash(self):
        """测试节点哈希"""
        node1 = Node(x=10, y=20)
        node2 = Node(x=10, y=20)
        node3 = Node(x=15, y=20)
        
        # 相同坐标的节点应该有相同的哈希
        assert hash(node1) == hash(node2)
        assert hash(node1) != hash(node3)
        
        # 可以用作字典键
        node_dict = {node1: "value1", node3: "value3"}
        assert node_dict[node2] == "value1"  # node2与node1相等

class TestPath:
    """路径测试类"""
    
    def test_path_creation(self):
        """测试路径创建"""
        nodes = [
            Node(x=0, y=0),
            Node(x=1, y=1),
            Node(x=2, y=2)
        ]
        
        path = Path(nodes)
        
        assert len(path.nodes) == 3
        assert path.length > 0
        assert path.is_valid() == True
        
    def test_empty_path(self):
        """测试空路径"""
        path = Path([])
        
        assert len(path.nodes) == 0
        assert path.length == 0
        assert path.is_valid() == False
        
    def test_path_length_calculation(self):
        """测试路径长度计算"""
        nodes = [
            Node(x=0, y=0),
            Node(x=3, y=0),  # 距离3
            Node(x=3, y=4)   # 距离4
        ]
        
        path = Path(nodes)
        
        assert abs(path.length - 7.0) < 0.001  # 3 + 4 = 7
        
    def test_path_smoothing(self):
        """测试路径平滑"""
        # 创建锯齿状路径
        nodes = [
            Node(x=0, y=0),
            Node(x=1, y=0),
            Node(x=1, y=1),
            Node(x=2, y=1),
            Node(x=2, y=2)
        ]
        
        path = Path(nodes)
        original_length = len(path.nodes)
        
        # 平滑路径
        smoothed_path = path.smooth()
        
        assert isinstance(smoothed_path, Path)
        assert smoothed_path.is_valid() == True
        # 平滑后的路径可能节点更少
        
    def test_path_interpolation(self):
        """测试路径插值"""
        nodes = [
            Node(x=0, y=0),
            Node(x=10, y=0)
        ]
        
        path = Path(nodes)
        
        # 插值到更密集的点
        interpolated = path.interpolate(step_size=2.0)
        
        assert isinstance(interpolated, Path)
        assert len(interpolated.nodes) > len(path.nodes)
        assert interpolated.is_valid() == True
        
    def test_path_point_at_distance(self):
        """测试根据距离获取路径点"""
        nodes = [
            Node(x=0, y=0),
            Node(x=5, y=0),
            Node(x=10, y=0)
        ]
        
        path = Path(nodes)
        
        # 获取距离起点2.5的点
        point = path.get_point_at_distance(2.5)
        
        assert point is not None
        assert abs(point.x - 2.5) < 0.001
        assert abs(point.y - 0) < 0.001
        
    def test_path_closest_point(self):
        """测试获取最近点"""
        nodes = [
            Node(x=0, y=0),
            Node(x=5, y=0),
            Node(x=10, y=0)
        ]
        
        path = Path(nodes)
        
        # 查找离(3, 2)最近的路径点
        closest = path.get_closest_point(Node(x=3, y=2))
        
        assert closest is not None
        assert abs(closest.x - 3) < 1.0  # 应该在路径上
        assert abs(closest.y - 0) < 0.001  # y坐标应该是0

class TestObstacle:
    """障碍物测试类"""
    
    def test_obstacle_creation(self):
        """测试障碍物创建"""
        obstacle = Obstacle(
            x=10, y=20, width=5, height=3,
            obstacle_type="static"
        )
        
        assert obstacle.x == 10
        assert obstacle.y == 20
        assert obstacle.width == 5
        assert obstacle.height == 3
        assert obstacle.obstacle_type == "static"
        
    def test_obstacle_bounds(self):
        """测试障碍物边界"""
        obstacle = Obstacle(x=10, y=20, width=5, height=3)
        
        bounds = obstacle.get_bounds()
        
        assert bounds == (10, 20, 15, 23)  # (x, y, x+width, y+height)
        
    def test_point_collision(self):
        """测试点碰撞检测"""
        obstacle = Obstacle(x=10, y=20, width=5, height=3)
        
        # 内部点
        assert obstacle.contains_point(12, 21) == True
        
        # 边界点
        assert obstacle.contains_point(10, 20) == True
        assert obstacle.contains_point(15, 23) == True
        
        # 外部点
        assert obstacle.contains_point(5, 15) == False
        assert obstacle.contains_point(20, 25) == False
        
    def test_obstacle_collision(self):
        """测试障碍物碰撞检测"""
        obstacle1 = Obstacle(x=10, y=20, width=5, height=3)
        obstacle2 = Obstacle(x=12, y=21, width=3, height=2)  # 重叠
        obstacle3 = Obstacle(x=20, y=30, width=2, height=2)  # 不重叠
        
        assert obstacle1.collides_with(obstacle2) == True
        assert obstacle1.collides_with(obstacle3) == False
        
    def test_obstacle_distance(self):
        """测试到障碍物的距离"""
        obstacle = Obstacle(x=10, y=20, width=5, height=3)
        
        # 内部点距离为0
        assert obstacle.distance_to_point(12, 21) == 0
        
        # 外部点
        distance = obstacle.distance_to_point(5, 20)
        assert abs(distance - 5.0) < 0.001  # 水平距离5
        
    def test_dynamic_obstacle(self):
        """测试动态障碍物"""
        obstacle = Obstacle(
            x=10, y=20, width=2, height=2,
            obstacle_type="dynamic",
            velocity_x=1.0, velocity_y=0.5
        )
        
        # 预测未来位置
        future_pos = obstacle.predict_position(2.0)  # 2秒后
        
        assert abs(future_pos[0] - 12.0) < 0.001  # x = 10 + 1*2
        assert abs(future_pos[1] - 21.0) < 0.001  # y = 20 + 0.5*2
        
    def test_obstacle_expansion(self):
        """测试障碍物膨胀"""
        obstacle = Obstacle(x=10, y=20, width=5, height=3)
        
        # 膨胀1个单位
        expanded = obstacle.expand(1.0)
        
        assert expanded.x == 9
        assert expanded.y == 19
        assert expanded.width == 7
        assert expanded.height == 5

class TestGridMap:
    """栅格地图测试类"""
    
    def test_grid_map_creation(self):
        """测试栅格地图创建"""
        grid_map = GridMap(width=100, height=80, resolution=0.1)
        
        assert grid_map.width == 100
        assert grid_map.height == 80
        assert grid_map.resolution == 0.1
        assert grid_map.grid.shape == (800, 1000)  # height/res, width/res
        
    def test_coordinate_conversion(self):
        """测试坐标转换"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 世界坐标到栅格坐标
        grid_x, grid_y = grid_map.world_to_grid(5.0, 3.0)
        assert grid_x == 50
        assert grid_y == 30
        
        # 栅格坐标到世界坐标
        world_x, world_y = grid_map.grid_to_world(50, 30)
        assert abs(world_x - 5.0) < 0.001
        assert abs(world_y - 3.0) < 0.001
        
    def test_obstacle_setting(self):
        """测试设置障碍物"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 设置单个点为障碍物
        grid_map.set_obstacle(5.0, 3.0)
        
        assert grid_map.is_obstacle(5.0, 3.0) == True
        assert grid_map.is_free(5.0, 3.0) == False
        
        # 设置区域为障碍物
        grid_map.set_obstacle_region(2.0, 2.0, 1.0, 1.0)
        
        assert grid_map.is_obstacle(2.5, 2.5) == True
        
    def test_path_collision(self):
        """测试路径碰撞检测"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 设置障碍物
        grid_map.set_obstacle_region(4.0, 4.0, 2.0, 2.0)
        
        # 测试穿过障碍物的路径
        path_nodes = [
            Node(x=3.0, y=5.0),
            Node(x=7.0, y=5.0)  # 穿过障碍物
        ]
        path = Path(path_nodes)
        
        assert grid_map.is_path_collision_free(path) == False
        
        # 测试绕过障碍物的路径
        safe_path_nodes = [
            Node(x=3.0, y=5.0),
            Node(x=3.0, y=7.0),
            Node(x=7.0, y=7.0)
        ]
        safe_path = Path(safe_path_nodes)
        
        assert grid_map.is_path_collision_free(safe_path) == True
        
    def test_distance_field(self):
        """测试距离场计算"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 设置障碍物
        grid_map.set_obstacle(5.0, 5.0)
        
        # 计算距离场
        distance_field = grid_map.compute_distance_field()
        
        assert distance_field.shape == grid_map.grid.shape
        
        # 障碍物处距离应该为0
        grid_x, grid_y = grid_map.world_to_grid(5.0, 5.0)
        assert distance_field[grid_y, grid_x] == 0
        
        # 远离障碍物的地方距离应该更大
        far_x, far_y = grid_map.world_to_grid(1.0, 1.0)
        assert distance_field[far_y, far_x] > 0
        
    def test_map_inflation(self):
        """测试地图膨胀"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 设置单个障碍物点
        grid_map.set_obstacle(5.0, 5.0)
        
        # 膨胀地图
        inflated_map = grid_map.inflate(radius=0.5)
        
        # 检查膨胀后的区域
        assert inflated_map.is_obstacle(5.0, 5.0) == True  # 原始点
        assert inflated_map.is_obstacle(5.3, 5.0) == True  # 膨胀区域内
        assert inflated_map.is_obstacle(6.0, 5.0) == False  # 膨胀区域外
        
    def test_map_update(self):
        """测试地图更新"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 添加障碍物
        obstacle = Obstacle(x=5.0, y=5.0, width=1.0, height=1.0)
        grid_map.add_obstacle(obstacle)
        
        assert grid_map.is_obstacle(5.5, 5.5) == True
        
        # 移除障碍物
        grid_map.remove_obstacle(obstacle)
        
        assert grid_map.is_obstacle(5.5, 5.5) == False
        
    def test_map_serialization(self):
        """测试地图序列化"""
        grid_map = GridMap(width=10, height=10, resolution=0.1)
        
        # 设置一些障碍物
        grid_map.set_obstacle(5.0, 5.0)
        grid_map.set_obstacle(3.0, 3.0)
        
        # 序列化
        map_data = grid_map.to_dict()
        
        assert 'width' in map_data
        assert 'height' in map_data
        assert 'resolution' in map_data
        assert 'grid' in map_data
        
        # 反序列化
        new_map = GridMap.from_dict(map_data)
        
        assert new_map.width == grid_map.width
        assert new_map.height == grid_map.height
        assert new_map.resolution == grid_map.resolution
        assert new_map.is_obstacle(5.0, 5.0) == True
        assert new_map.is_obstacle(3.0, 3.0) == True

class TestMapManager:
    """地图管理器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'map_width': 100.0,
            'map_height': 80.0,
            'resolution': 0.1,
            'inflation_radius': 0.3
        })()
        
    def test_map_manager_initialization(self):
        """测试地图管理器初始化"""
        manager = MapManager(self.config)
        
        assert manager.config == self.config
        assert manager.static_map is not None
        assert manager.dynamic_map is not None
        assert len(manager.obstacles) == 0
        
    def test_static_obstacle_management(self):
        """测试静态障碍物管理"""
        manager = MapManager(self.config)
        
        # 添加静态障碍物
        obstacle = Obstacle(
            x=10.0, y=20.0, width=5.0, height=3.0,
            obstacle_type="static"
        )
        
        manager.add_obstacle(obstacle)
        
        assert len(manager.obstacles) == 1
        assert manager.static_map.is_obstacle(12.0, 21.0) == True
        
        # 移除障碍物
        manager.remove_obstacle(obstacle)
        
        assert len(manager.obstacles) == 0
        assert manager.static_map.is_obstacle(12.0, 21.0) == False
        
    def test_dynamic_obstacle_management(self):
        """测试动态障碍物管理"""
        manager = MapManager(self.config)
        
        # 添加动态障碍物
        obstacle = Obstacle(
            x=10.0, y=20.0, width=2.0, height=2.0,
            obstacle_type="dynamic",
            velocity_x=1.0, velocity_y=0.0
        )
        
        manager.add_obstacle(obstacle)
        
        # 更新动态地图
        manager.update_dynamic_map()
        
        assert manager.dynamic_map.is_obstacle(11.0, 21.0) == True
        
        # 模拟时间推进
        time.sleep(0.1)
        manager.update_dynamic_map()
        
        # 动态障碍物应该移动了
        # 注意：实际测试中可能需要模拟时间
        
    def test_obstacle_detection_integration(self):
        """测试障碍物检测集成"""
        manager = MapManager(self.config)
        
        # 模拟传感器检测到的障碍物
        detected_obstacles = [
            {'x': 15.0, 'y': 25.0, 'width': 1.0, 'height': 1.0, 'confidence': 0.9},
            {'x': 30.0, 'y': 40.0, 'width': 2.0, 'height': 1.5, 'confidence': 0.8}
        ]
        
        manager.update_from_detection(detected_obstacles)
        
        # 检查障碍物是否被添加到地图
        assert manager.dynamic_map.is_obstacle(15.5, 25.5) == True
        assert manager.dynamic_map.is_obstacle(31.0, 40.5) == True
        
    def test_map_fusion(self):
        """测试地图融合"""
        manager = MapManager(self.config)
        
        # 添加静态障碍物
        static_obstacle = Obstacle(
            x=10.0, y=10.0, width=2.0, height=2.0,
            obstacle_type="static"
        )
        manager.add_obstacle(static_obstacle)
        
        # 添加动态障碍物
        dynamic_obstacle = Obstacle(
            x=20.0, y=20.0, width=1.0, height=1.0,
            obstacle_type="dynamic"
        )
        manager.add_obstacle(dynamic_obstacle)
        
        # 获取融合地图
        fused_map = manager.get_fused_map()
        
        # 检查两种障碍物都存在
        assert fused_map.is_obstacle(11.0, 11.0) == True  # 静态
        assert fused_map.is_obstacle(20.5, 20.5) == True  # 动态
        
    def test_path_validation(self):
        """测试路径验证"""
        manager = MapManager(self.config)
        
        # 添加障碍物
        obstacle = Obstacle(x=15.0, y=15.0, width=5.0, height=5.0)
        manager.add_obstacle(obstacle)
        
        # 测试碰撞路径
        collision_path = Path([
            Node(x=10.0, y=17.0),
            Node(x=25.0, y=17.0)  # 穿过障碍物
        ])
        
        assert manager.is_path_valid(collision_path) == False
        
        # 测试安全路径
        safe_path = Path([
            Node(x=10.0, y=10.0),
            Node(x=25.0, y=10.0)  # 绕过障碍物
        ])
        
        assert manager.is_path_valid(safe_path) == True
        
    def test_nearest_obstacle(self):
        """测试最近障碍物查找"""
        manager = MapManager(self.config)
        
        # 添加几个障碍物
        obstacles = [
            Obstacle(x=10.0, y=10.0, width=1.0, height=1.0),
            Obstacle(x=20.0, y=20.0, width=1.0, height=1.0),
            Obstacle(x=5.0, y=5.0, width=1.0, height=1.0)
        ]
        
        for obstacle in obstacles:
            manager.add_obstacle(obstacle)
            
        # 查找最近障碍物
        query_point = Node(x=8.0, y=8.0)
        nearest = manager.get_nearest_obstacle(query_point)
        
        assert nearest is not None
        # 应该是(5,5)处的障碍物最近
        assert abs(nearest.x - 5.0) < 0.001
        assert abs(nearest.y - 5.0) < 0.001
        
    def test_map_statistics(self):
        """测试地图统计"""
        manager = MapManager(self.config)
        
        # 添加一些障碍物
        for i in range(5):
            obstacle = Obstacle(
                x=i*10.0, y=i*10.0, width=2.0, height=2.0
            )
            manager.add_obstacle(obstacle)
            
        stats = manager.get_map_statistics()
        
        assert 'total_obstacles' in stats
        assert 'static_obstacles' in stats
        assert 'dynamic_obstacles' in stats
        assert 'occupied_area' in stats
        assert 'free_area' in stats
        
        assert stats['total_obstacles'] == 5
        
    def test_map_export_import(self):
        """测试地图导出导入"""
        manager = MapManager(self.config)
        
        # 添加一些障碍物
        obstacle = Obstacle(x=10.0, y=10.0, width=2.0, height=2.0)
        manager.add_obstacle(obstacle)
        
        # 导出地图
        map_data = manager.export_map()
        
        assert 'static_map' in map_data
        assert 'obstacles' in map_data
        assert 'config' in map_data
        
        # 创建新的管理器并导入
        new_manager = MapManager(self.config)
        new_manager.import_map(map_data)
        
        # 验证导入的数据
        assert len(new_manager.obstacles) == 1
        assert new_manager.static_map.is_obstacle(11.0, 11.0) == True

class TestPathPlanner:
    """路径规划器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'algorithm': 'astar',
            'heuristic': 'euclidean',
            'step_size': 1.0,
            'max_iterations': 1000
        })()
        
        # 创建简单的地图
        self.map_config = type('Config', (), {
            'map_width': 50.0,
            'map_height': 50.0,
            'resolution': 0.5,
            'inflation_radius': 0.5
        })()
        
        self.map_manager = MapManager(self.map_config)
        
    def test_path_planner_initialization(self):
        """测试路径规划器初始化"""
        planner = PathPlanner(self.config, self.map_manager)
        
        assert planner.config == self.config
        assert planner.map_manager == self.map_manager
        assert planner.algorithm == 'astar'
        
    def test_astar_planning_simple(self):
        """测试A*算法简单路径规划"""
        planner = PathPlanner(self.config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goal = Node(x=15.0, y=15.0)
        
        path = planner.plan_path(start, goal)
        
        assert path is not None
        assert isinstance(path, Path)
        assert path.is_valid() == True
        assert len(path.nodes) > 0
        
        # 检查起点和终点
        assert path.nodes[0].x == start.x
        assert path.nodes[0].y == start.y
        assert path.nodes[-1].x == goal.x
        assert path.nodes[-1].y == goal.y
        
    def test_astar_planning_with_obstacles(self):
        """测试带障碍物的A*路径规划"""
        planner = PathPlanner(self.config, self.map_manager)
        
        # 添加障碍物墙
        for y in range(8, 13):
            obstacle = Obstacle(x=10.0, y=float(y), width=1.0, height=1.0)
            self.map_manager.add_obstacle(obstacle)
            
        start = Node(x=5.0, y=10.0)
        goal = Node(x=15.0, y=10.0)
        
        path = planner.plan_path(start, goal)
        
        assert path is not None
        assert path.is_valid() == True
        
        # 路径应该绕过障碍物
        assert self.map_manager.is_path_valid(path) == True
        
    def test_astar_planning_no_solution(self):
        """测试无解的A*路径规划"""
        planner = PathPlanner(self.config, self.map_manager)
        
        # 创建完全封闭的障碍物
        for x in range(8, 13):
            for y in range(8, 13):
                obstacle = Obstacle(x=float(x), y=float(y), width=1.0, height=1.0)
                self.map_manager.add_obstacle(obstacle)
                
        start = Node(x=5.0, y=10.0)
        goal = Node(x=10.0, y=10.0)  # 在障碍物内部
        
        path = planner.plan_path(start, goal)
        
        assert path is None or not path.is_valid()
        
    def test_rrt_planning(self):
        """测试RRT算法路径规划"""
        config = type('Config', (), {
            'algorithm': 'rrt',
            'step_size': 2.0,
            'max_iterations': 500,
            'goal_bias': 0.1
        })()
        
        planner = PathPlanner(config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goal = Node(x=20.0, y=20.0)
        
        path = planner.plan_path(start, goal)
        
        assert path is not None
        assert isinstance(path, Path)
        assert path.is_valid() == True
        
    def test_rrt_star_planning(self):
        """测试RRT*算法路径规划"""
        config = type('Config', (), {
            'algorithm': 'rrt_star',
            'step_size': 2.0,
            'max_iterations': 500,
            'search_radius': 5.0
        })()
        
        planner = PathPlanner(config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goal = Node(x=20.0, y=20.0)
        
        path = planner.plan_path(start, goal)
        
        assert path is not None
        assert isinstance(path, Path)
        assert path.is_valid() == True
        
    def test_dijkstra_planning(self):
        """测试Dijkstra算法路径规划"""
        config = type('Config', (), {
            'algorithm': 'dijkstra',
            'step_size': 1.0,
            'max_iterations': 1000
        })()
        
        planner = PathPlanner(config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goal = Node(x=15.0, y=15.0)
        
        path = planner.plan_path(start, goal)
        
        assert path is not None
        assert isinstance(path, Path)
        assert path.is_valid() == True
        
    def test_heuristic_functions(self):
        """测试启发式函数"""
        planner = PathPlanner(self.config, self.map_manager)
        
        node1 = Node(x=0.0, y=0.0)
        node2 = Node(x=3.0, y=4.0)
        
        # 欧几里得距离
        euclidean = planner._euclidean_heuristic(node1, node2)
        assert abs(euclidean - 5.0) < 0.001
        
        # 曼哈顿距离
        manhattan = planner._manhattan_heuristic(node1, node2)
        assert manhattan == 7.0
        
        # 对角线距离
        diagonal = planner._diagonal_heuristic(node1, node2)
        assert diagonal > 0
        
    def test_path_optimization(self):
        """测试路径优化"""
        planner = PathPlanner(self.config, self.map_manager)
        
        # 创建次优路径
        nodes = [
            Node(x=0.0, y=0.0),
            Node(x=1.0, y=0.0),
            Node(x=2.0, y=0.0),
            Node(x=3.0, y=0.0),
            Node(x=4.0, y=0.0),
            Node(x=5.0, y=0.0)
        ]
        
        original_path = Path(nodes)
        original_length = len(original_path.nodes)
        
        # 优化路径
        optimized_path = planner.optimize_path(original_path)
        
        assert optimized_path is not None
        assert isinstance(optimized_path, Path)
        assert optimized_path.is_valid() == True
        # 优化后的路径应该更短或相等
        assert len(optimized_path.nodes) <= original_length
        
    def test_dynamic_replanning(self):
        """测试动态重规划"""
        planner = PathPlanner(self.config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goal = Node(x=20.0, y=20.0)
        
        # 初始规划
        original_path = planner.plan_path(start, goal)
        assert original_path is not None
        
        # 添加新障碍物阻挡原路径
        for i in range(10, 15):
            obstacle = Obstacle(x=float(i), y=12.0, width=1.0, height=1.0)
            self.map_manager.add_obstacle(obstacle)
            
        # 重新规划
        current_pos = Node(x=8.0, y=8.0)  # 模拟当前位置
        new_path = planner.replan_path(current_pos, goal, original_path)
        
        assert new_path is not None
        assert self.map_manager.is_path_valid(new_path) == True
        
    def test_planning_performance(self):
        """测试规划性能"""
        planner = PathPlanner(self.config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goal = Node(x=25.0, y=25.0)
        
        # 测量规划时间
        start_time = time.time()
        path = planner.plan_path(start, goal)
        planning_time = time.time() - start_time
        
        assert path is not None
        assert planning_time < 5.0  # 应该在5秒内完成
        
        # 获取性能统计
        stats = planner.get_performance_stats()
        
        assert 'avg_planning_time' in stats
        assert 'total_plannings' in stats
        assert 'success_rate' in stats
        
    def test_multi_goal_planning(self):
        """测试多目标路径规划"""
        planner = PathPlanner(self.config, self.map_manager)
        
        start = Node(x=5.0, y=5.0)
        goals = [
            Node(x=15.0, y=15.0),
            Node(x=25.0, y=10.0),
            Node(x=10.0, y=25.0)
        ]
        
        # 规划访问所有目标的路径
        path = planner.plan_multi_goal_path(start, goals)
        
        assert path is not None
        assert isinstance(path, Path)
        assert path.is_valid() == True
        
        # 路径应该经过所有目标点附近
        for goal in goals:
            min_distance = min(
                node.distance_to(goal) for node in path.nodes
            )
            assert min_distance < 3.0  # 应该在目标点3个单位内经过

class TestNavigationService:
    """导航服务测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'map_width': 50.0,
            'map_height': 50.0,
            'resolution': 0.5,
            'planning_algorithm': 'astar',
            'replanning_threshold': 2.0,
            'goal_tolerance': 1.0
        })()
        
    def test_navigation_service_initialization(self):
        """测试导航服务初始化"""
        service = NavigationService(self.config)
        
        assert service.config == self.config
        assert service.map_manager is not None
        assert service.path_planner is not None
        assert service.current_path is None
        assert service.current_goal is None
        
    def test_goal_setting(self):
        """测试目标设置"""
        service = NavigationService(self.config)
        
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        
        result = service.set_goal(goal, current_pos)
        
        assert result == True
        assert service.current_goal == goal
        assert service.current_path is not None
        assert service.current_path.is_valid() == True
        
    def test_navigation_update(self):
        """测试导航更新"""
        service = NavigationService(self.config)
        
        # 设置目标
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        
        # 模拟移动
        new_pos = Node(x=7.0, y=7.0)
        
        # 更新导航
        nav_command = service.update_navigation(new_pos)
        
        assert nav_command is not None
        assert 'target_point' in nav_command
        assert 'distance_to_goal' in nav_command
        assert 'heading_to_target' in nav_command
        
    def test_obstacle_avoidance_replanning(self):
        """测试障碍物避让重规划"""
        service = NavigationService(self.config)
        
        # 设置初始目标
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        
        original_path = service.current_path
        
        # 添加阻挡路径的障碍物
        obstacles = [
            {'x': 12.0, 'y': 12.0, 'width': 2.0, 'height': 2.0, 'confidence': 0.9}
        ]
        
        service.update_obstacles(obstacles)
        
        # 更新导航（应该触发重规划）
        new_pos = Node(x=10.0, y=10.0)
        nav_command = service.update_navigation(new_pos)
        
        assert nav_command is not None
        # 路径应该已经改变
        assert service.current_path != original_path
        
    def test_goal_reached(self):
        """测试目标到达检测"""
        service = NavigationService(self.config)
        
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        
        # 模拟接近目标
        near_goal_pos = Node(x=20.5, y=19.8)  # 在容忍范围内
        
        nav_command = service.update_navigation(near_goal_pos)
        
        assert nav_command is not None
        assert nav_command.get('goal_reached', False) == True
        
    def test_path_following(self):
        """测试路径跟踪"""
        service = NavigationService(self.config)
        
        # 创建预定义路径
        path_nodes = [
            Node(x=5.0, y=5.0),
            Node(x=10.0, y=10.0),
            Node(x=15.0, y=15.0),
            Node(x=20.0, y=20.0)
        ]
        path = Path(path_nodes)
        
        current_pos = Node(x=5.0, y=5.0)
        
        result = service.follow_path(path, current_pos)
        
        assert result == True
        assert service.current_path == path
        
        # 测试路径跟踪更新
        new_pos = Node(x=7.0, y=7.0)
        nav_command = service.update_navigation(new_pos)
        
        assert nav_command is not None
        assert 'target_point' in nav_command
        
    def test_emergency_stop(self):
        """测试紧急停止"""
        service = NavigationService(self.config)
        
        # 设置目标
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        
        # 触发紧急停止
        service.emergency_stop()
        
        assert service.current_path is None
        assert service.current_goal is None
        assert service.is_emergency_stopped == True
        
        # 尝试更新导航（应该返回停止命令）
        nav_command = service.update_navigation(current_pos)
        
        assert nav_command is not None
        assert nav_command.get('emergency_stop', False) == True
        
    def test_navigation_resume(self):
        """测试导航恢复"""
        service = NavigationService(self.config)
        
        # 设置目标并紧急停止
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        service.emergency_stop()
        
        # 恢复导航
        result = service.resume_navigation(current_pos)
        
        assert result == True
        assert service.is_emergency_stopped == False
        assert service.current_path is not None
        
    def test_waypoint_navigation(self):
        """测试航点导航"""
        service = NavigationService(self.config)
        
        waypoints = [
            Node(x=10.0, y=10.0),
            Node(x=20.0, y=15.0),
            Node(x=15.0, y=25.0)
        ]
        
        current_pos = Node(x=5.0, y=5.0)
        
        result = service.navigate_waypoints(waypoints, current_pos)
        
        assert result == True
        assert service.waypoints == waypoints
        assert service.current_waypoint_index == 0
        
        # 模拟到达第一个航点
        near_waypoint_pos = Node(x=10.2, y=9.8)
        nav_command = service.update_navigation(near_waypoint_pos)
        
        # 应该自动切换到下一个航点
        assert service.current_waypoint_index == 1
        
    def test_performance_monitoring(self):
        """测试性能监控"""
        service = NavigationService(self.config)
        
        # 执行一些导航操作
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        
        # 模拟几次更新
        for i in range(5):
            pos = Node(x=5.0 + i, y=5.0 + i)
            service.update_navigation(pos)
            
        stats = service.get_performance_stats()
        
        assert 'total_navigations' in stats
        assert 'avg_planning_time' in stats
        assert 'success_rate' in stats
        assert 'total_distance_traveled' in stats
        
    def test_health_check(self):
        """测试健康检查"""
        service = NavigationService(self.config)
        
        # 初始状态应该健康
        assert service.is_healthy() == True
        
        # 模拟地图管理器故障
        service.map_manager = None
        assert service.is_healthy() == False
        
    def test_navigation_cleanup(self):
        """测试导航清理"""
        service = NavigationService(self.config)
        
        # 设置一些状态
        goal = Node(x=20.0, y=20.0)
        current_pos = Node(x=5.0, y=5.0)
        service.set_goal(goal, current_pos)
        
        # 清理
        service.cleanup()
        
        assert service.current_path is None
        assert service.current_goal is None
        assert service.waypoints == []

# 集成测试
class TestNavigationIntegration:
    """导航模块集成测试"""
    
    def test_full_navigation_pipeline(self):
        """测试完整导航流水线"""
        config = type('Config', (), {
            'map_width': 100.0,
            'map_height': 100.0,
            'resolution': 0.5,
            'planning_algorithm': 'astar',
            'replanning_threshold': 3.0,
            'goal_tolerance': 1.5
        })()
        
        service = NavigationService(config)
        
        # 添加一些静态障碍物
        static_obstacles = [
            Obstacle(x=30.0, y=30.0, width=10.0, height=5.0),
            Obstacle(x=60.0, y=20.0, width=5.0, height=15.0)
        ]
        
        for obstacle in static_obstacles:
            service.map_manager.add_obstacle(obstacle)
            
        # 设置导航目标
        start_pos = Node(x=10.0, y=10.0)
        goal_pos = Node(x=80.0, y=80.0)
        
        result = service.set_goal(goal_pos, start_pos)
        assert result == True
        
        # 模拟导航过程
        current_pos = start_pos
        steps = 0
        max_steps = 100
        
        while steps < max_steps:
            nav_command = service.update_navigation(current_pos)
            
            if nav_command is None:
                break
                
            if nav_command.get('goal_reached', False):
                break
                
            # 模拟移动
            target = nav_command.get('target_point')
            if target:
                # 简单的移动模拟
                dx = target.x - current_pos.x
                dy = target.y - current_pos.y
                distance = math.sqrt(dx*dx + dy*dy)
                
                if distance > 0:
                    step_size = min(2.0, distance)
                    current_pos = Node(
                        x=current_pos.x + (dx/distance) * step_size,
                        y=current_pos.y + (dy/distance) * step_size
                    )
                    
            steps += 1
            
        # 验证导航成功
        final_distance = current_pos.distance_to(goal_pos)
        assert final_distance < config.goal_tolerance * 2  # 允许一些误差
        
    def test_dynamic_obstacle_avoidance(self):
        """测试动态障碍物避让"""
        config = type('Config', (), {
            'map_width': 50.0,
            'map_height': 50.0,
            'resolution': 0.5,
            'planning_algorithm': 'astar',
            'replanning_threshold': 2.0
        })()
        
        service = NavigationService(config)
        
        # 设置目标
        start_pos = Node(x=5.0, y=25.0)
        goal_pos = Node(x=45.0, y=25.0)
        
        service.set_goal(goal_pos, start_pos)
        original_path_length = len(service.current_path.nodes)
        
        # 模拟移动到中途
        current_pos = Node(x=20.0, y=25.0)
        
        # 突然出现动态障碍物
        dynamic_obstacles = [
            {'x': 25.0, 'y': 23.0, 'width': 2.0, 'height': 4.0, 'confidence': 0.9}
        ]
        
        service.update_obstacles(dynamic_obstacles)
        
        # 更新导航（应该重新规划）
        nav_command = service.update_navigation(current_pos)
        
        assert nav_command is not None
        # 新路径应该避开障碍物
        assert service.map_manager.is_path_valid(service.current_path) == True
        
    def test_multi_robot_coordination(self):
        """测试多机器人协调（简化版）"""
        config = type('Config', (), {
            'map_width': 30.0,
            'map_height': 30.0,
            'resolution': 0.5,
            'planning_algorithm': 'astar'
        })()
        
        # 创建两个导航服务实例
        service1 = NavigationService(config)
        service2 = NavigationService(config)
        
        # 设置相反的目标
        start1 = Node(x=5.0, y=15.0)
        goal1 = Node(x=25.0, y=15.0)
        
        start2 = Node(x=25.0, y=15.0)
        goal2 = Node(x=5.0, y=15.0)
        
        service1.set_goal(goal1, start1)
        service2.set_goal(goal2, start2)
        
        # 模拟协调：将另一个机器人视为动态障碍物
        current_pos1 = start1
        current_pos2 = start2
        
        for step in range(10):
            # 更新机器人1的导航
            robot2_obstacle = {
                'x': current_pos2.x - 1.0,
                'y': current_pos2.y - 1.0,
                'width': 2.0,
                'height': 2.0,
                'confidence': 1.0
            }
            service1.update_obstacles([robot2_obstacle])
            
            nav_command1 = service1.update_navigation(current_pos1)
            
            # 更新机器人2的导航
            robot1_obstacle = {
                'x': current_pos1.x - 1.0,
                'y': current_pos1.y - 1.0,
                'width': 2.0,
                'height': 2.0,
                'confidence': 1.0
            }
            service2.update_obstacles([robot1_obstacle])
            
            nav_command2 = service2.update_navigation(current_pos2)
            
            # 简单移动模拟
            if nav_command1 and 'target_point' in nav_command1:
                target1 = nav_command1['target_point']
                current_pos1 = Node(x=target1.x, y=target1.y)
                
            if nav_command2 and 'target_point' in nav_command2:
                target2 = nav_command2['target_point']
                current_pos2 = Node(x=target2.x, y=target2.y)
                
        # 验证两个机器人都在朝目标移动
        distance1 = current_pos1.distance_to(goal1)
        distance2 = current_pos2.distance_to(goal2)
        
        initial_distance1 = start1.distance_to(goal1)
        initial_distance2 = start2.distance_to(goal2)
        
        assert distance1 < initial_distance1  # 机器人1应该更接近目标
        assert distance2 < initial_distance2  # 机器人2应该更接近目标

if __name__ == '__main__':
    # 运行测试
    pytest.main([__file__, '-v'])