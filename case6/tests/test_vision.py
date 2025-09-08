#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
计算机视觉模块单元测试
测试摄像头管理器、目标检测器和路径检测器的功能
"""

import pytest
import cv2
import numpy as np
import time
import threading
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.vision.camera_manager import CameraManager
from src.vision.object_detector import ObjectDetector, DetectedObject
from src.vision.path_detector import PathDetector, PathInfo

class TestCameraManager:
    """摄像头管理器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'device_id': 0,
            'resolution': [640, 480],
            'fps': 30
        })()
        
    @patch('cv2.VideoCapture')
    def test_camera_manager_initialization(self, mock_video_capture):
        """测试摄像头管理器初始化"""
        # 模拟摄像头
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        mock_video_capture.return_value = mock_camera
        
        manager = CameraManager(self.config)
        result = manager.initialize()
        
        assert result == True
        assert manager.camera is not None
        assert manager.running == True
        
        # 清理
        manager.shutdown()
        
    @patch('cv2.VideoCapture')
    def test_camera_manager_initialization_failure(self, mock_video_capture):
        """测试摄像头管理器初始化失败"""
        # 模拟摄像头打开失败
        mock_camera = Mock()
        mock_camera.isOpened.return_value = False
        mock_video_capture.return_value = mock_camera
        
        manager = CameraManager(self.config)
        result = manager.initialize()
        
        assert result == False
        
    @patch('cv2.VideoCapture')
    def test_get_frame(self, mock_video_capture):
        """测试获取图像帧"""
        # 创建测试图像
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, test_image)
        mock_video_capture.return_value = mock_camera
        
        manager = CameraManager(self.config)
        manager.initialize()
        
        # 等待一帧图像
        time.sleep(0.1)
        
        frame = manager.get_frame()
        assert frame is not None
        assert frame.shape == (480, 640, 3)
        
        manager.shutdown()
        
    @patch('cv2.VideoCapture')
    def test_capture_image(self, mock_video_capture):
        """测试图像捕获"""
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, test_image)
        mock_video_capture.return_value = mock_camera
        
        manager = CameraManager(self.config)
        manager.initialize()
        
        # 等待一帧图像
        time.sleep(0.1)
        
        captured_image = manager.capture_image()
        assert captured_image is not None
        assert captured_image.shape == test_image.shape
        
        manager.shutdown()
        
    @patch('cv2.VideoCapture')
    def test_camera_settings(self, mock_video_capture):
        """测试摄像头参数设置"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        mock_video_capture.return_value = mock_camera
        
        manager = CameraManager(self.config)
        manager.initialize()
        
        # 测试分辨率设置
        result = manager.set_resolution(1280, 720)
        assert result == True
        assert manager.resolution == [1280, 720]
        
        # 测试帧率设置
        result = manager.set_fps(60)
        assert result == True
        assert manager.fps == 60
        
        # 测试亮度设置
        manager.set_brightness(50)
        assert manager.brightness == 50
        
        # 测试对比度设置
        manager.set_contrast(1.5)
        assert manager.contrast == 1.5
        
        manager.shutdown()
        
    @patch('cv2.VideoCapture')
    def test_camera_health_check(self, mock_video_capture):
        """测试摄像头健康检查"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        mock_video_capture.return_value = mock_camera
        
        manager = CameraManager(self.config)
        
        # 未初始化时不健康
        assert manager.is_healthy() == False
        
        # 初始化后健康
        manager.initialize()
        time.sleep(0.1)  # 等待采集线程启动
        assert manager.is_healthy() == True
        
        manager.shutdown()

class TestDetectedObject:
    """检测对象测试类"""
    
    def test_detected_object_creation(self):
        """测试检测对象创建"""
        obj = DetectedObject(
            class_id=0,
            class_name="person",
            confidence=0.85,
            bbox=(100, 100, 50, 80)
        )
        
        assert obj.class_id == 0
        assert obj.class_name == "person"
        assert obj.confidence == 0.85
        assert obj.bbox == (100, 100, 50, 80)
        assert obj.center == (125, 140)  # (100+50/2, 100+80/2)
        assert obj.area == 4000  # 50*80
        
    def test_distance_estimation(self):
        """测试距离估算"""
        obj = DetectedObject(
            class_id=0,
            class_name="person",
            confidence=0.85,
            bbox=(100, 100, 50, 80)
        )
        
        # 测试距离估算
        distance = obj.get_distance_estimate(known_width=1.7, focal_length=500)
        assert distance is not None
        assert distance > 0
        
        # 测试无参数情况
        distance = obj.get_distance_estimate()
        assert distance is None
        
    def test_region_check(self):
        """测试区域检查"""
        obj = DetectedObject(
            class_id=0,
            class_name="person",
            confidence=0.85,
            bbox=(100, 100, 50, 80)
        )
        
        # 测试在区域内
        region = (50, 50, 200, 200)
        assert obj.is_in_region(region) == True
        
        # 测试在区域外
        region = (200, 200, 100, 100)
        assert obj.is_in_region(region) == False
        
    def test_overlap_check(self):
        """测试重叠检查"""
        obj = DetectedObject(
            class_id=0,
            class_name="person",
            confidence=0.85,
            bbox=(100, 100, 50, 80)
        )
        
        # 测试重叠
        other_bbox = (120, 120, 50, 80)
        assert obj.overlaps_with(other_bbox, threshold=0.3) == True
        
        # 测试不重叠
        other_bbox = (200, 200, 50, 80)
        assert obj.overlaps_with(other_bbox, threshold=0.5) == False

class TestObjectDetector:
    """目标检测器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'model_path': 'test_model.onnx',
            'confidence_threshold': 0.5,
            'nms_threshold': 0.4,
            'input_size': (640, 640)
        })()
        
    def test_object_detector_initialization(self):
        """测试目标检测器初始化"""
        detector = ObjectDetector(self.config)
        assert detector.config == self.config
        assert detector.confidence_threshold == 0.5
        assert detector.nms_threshold == 0.4
        assert len(detector.class_names) == 80  # COCO数据集类别数
        
    @patch('cv2.dnn.readNetFromONNX')
    def test_opencv_dnn_initialization(self, mock_read_net):
        """测试OpenCV DNN初始化"""
        # 模拟网络
        mock_net = Mock()
        mock_net.getLayerNames.return_value = ['layer1', 'layer2', 'output']
        mock_net.getUnconnectedOutLayers.return_value = [[3]]  # 输出层索引
        mock_read_net.return_value = mock_net
        
        detector = ObjectDetector(self.config)
        result = detector.initialize()
        
        assert result == True
        assert detector.net is not None
        
    def test_detect_with_mock_inference(self):
        """测试使用模拟推理引擎检测"""
        # 创建模拟推理引擎
        mock_inference_engine = Mock()
        mock_inference_engine.load_model.return_value = True
        mock_inference_engine.infer.return_value = [np.random.random((1, 25200, 85))]
        mock_inference_engine.is_healthy.return_value = True
        
        detector = ObjectDetector(self.config, mock_inference_engine)
        detector.initialize()
        
        # 创建测试图像
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        # 执行检测
        detections = detector.detect(test_image)
        
        assert isinstance(detections, list)
        
    def test_filter_detections(self):
        """测试检测结果过滤"""
        detector = ObjectDetector(self.config)
        
        # 创建测试检测结果
        detections = [
            DetectedObject(0, "person", 0.8, (100, 100, 50, 80)),
            DetectedObject(2, "car", 0.9, (200, 200, 100, 60)),
            DetectedObject(0, "person", 0.6, (300, 300, 30, 40))
        ]
        
        # 测试类别过滤
        filtered = detector.filter_detections(detections, target_classes=["person"])
        assert len(filtered) == 2
        assert all(det.class_name == "person" for det in filtered)
        
        # 测试面积过滤
        filtered = detector.filter_detections(detections, min_area=2000)
        assert len(filtered) == 2  # 只有面积大于2000的
        
    def test_get_closest_object(self):
        """测试获取最近目标"""
        detector = ObjectDetector(self.config)
        
        detections = [
            DetectedObject(0, "person", 0.8, (100, 100, 50, 80)),  # center: (125, 140)
            DetectedObject(2, "car", 0.9, (300, 300, 100, 60)),    # center: (350, 330)
            DetectedObject(0, "person", 0.6, (200, 200, 30, 40))   # center: (215, 220)
        ]
        
        # 测试默认参考点
        closest = detector.get_closest_object(detections)
        assert closest is not None
        
        # 测试指定参考点
        reference_point = (120, 150)
        closest = detector.get_closest_object(detections, reference_point)
        assert closest.bbox == (100, 100, 50, 80)  # 应该是第一个person
        
    def test_performance_stats(self):
        """测试性能统计"""
        detector = ObjectDetector(self.config)
        
        # 模拟一些推理时间
        detector.inference_times = [0.1, 0.12, 0.08, 0.15, 0.09]
        detector.detection_count = 25
        
        stats = detector.get_performance_stats()
        
        assert 'avg_inference_time' in stats
        assert 'fps' in stats
        assert 'total_detections' in stats
        assert stats['total_detections'] == 25
        
    def test_health_check(self):
        """测试健康检查"""
        detector = ObjectDetector(self.config)
        
        # 未初始化时不健康
        assert detector.is_healthy() == False
        
        # 模拟初始化
        detector.net = Mock()
        assert detector.is_healthy() == True

class TestPathInfo:
    """路径信息测试类"""
    
    def test_path_info_creation(self):
        """测试路径信息创建"""
        path_info = PathInfo()
        
        assert path_info.center_line == []
        assert path_info.left_boundary == []
        assert path_info.right_boundary == []
        assert path_info.width == 0
        assert path_info.confidence == 0
        
    def test_path_validity(self):
        """测试路径有效性检查"""
        path_info = PathInfo()
        
        # 空路径无效
        assert path_info.is_valid() == False
        
        # 添加中心线和置信度
        path_info.center_line = [(320, 400), (320, 300), (320, 200)]
        path_info.confidence = 0.8
        
        assert path_info.is_valid() == True
        
    def test_steering_angle_calculation(self):
        """测试转向角度计算"""
        path_info = PathInfo()
        
        # 直线路径
        path_info.center_line = [(320, 400), (320, 300), (320, 200), (320, 100)]
        angle = path_info.get_steering_angle()
        assert abs(angle) < 1.0  # 应该接近0度
        
        # 左转路径
        path_info.center_line = [(280, 400), (300, 300), (320, 200), (340, 100)]
        angle = path_info.get_steering_angle()
        assert angle > 0  # 正角度表示左转
        
        # 右转路径
        path_info.center_line = [(360, 400), (340, 300), (320, 200), (300, 100)]
        angle = path_info.get_steering_angle()
        assert angle < 0  # 负角度表示右转

class TestPathDetector:
    """路径检测器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'model_path': 'path_model.onnx',
            'input_size': (640, 640)
        })()
        
    def test_path_detector_initialization(self):
        """测试路径检测器初始化"""
        detector = PathDetector(self.config)
        
        assert detector.config == self.config
        assert detector.roi_vertices is None
        assert detector.perspective_matrix is None
        
        # 测试初始化
        result = detector.initialize()
        assert result == True
        assert detector.roi_vertices is not None
        assert detector.perspective_matrix is not None
        
    def test_roi_setup(self):
        """测试ROI设置"""
        detector = PathDetector(self.config)
        detector._setup_roi()
        
        assert detector.roi_vertices is not None
        assert detector.roi_vertices.shape[1] == 4  # 4个顶点
        assert detector.roi_vertices.shape[2] == 2  # x,y坐标
        
    def test_perspective_transform_setup(self):
        """测试透视变换设置"""
        detector = PathDetector(self.config)
        detector._setup_perspective_transform()
        
        assert detector.perspective_matrix is not None
        assert detector.inv_perspective_matrix is not None
        assert detector.perspective_matrix.shape == (3, 3)
        
    def test_detect_with_cv(self):
        """测试使用传统CV方法检测"""
        detector = PathDetector(self.config)
        detector.initialize()
        
        # 创建测试图像（简单的车道线）
        test_image = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # 绘制左车道线
        cv2.line(test_image, (200, 480), (280, 300), (255, 255, 255), 5)
        # 绘制右车道线
        cv2.line(test_image, (440, 480), (360, 300), (255, 255, 255), 5)
        
        # 执行检测
        path_info = detector.detect(test_image)
        
        assert isinstance(path_info, PathInfo)
        # 由于是简单的测试图像，可能检测不到完整路径
        
    def test_detect_with_mock_model(self):
        """测试使用模拟模型检测"""
        # 创建模拟推理引擎
        mock_inference_engine = Mock()
        mock_inference_engine.load_model.return_value = True
        mock_inference_engine.infer.return_value = [np.random.random((1, 640, 640))]
        mock_inference_engine.is_healthy.return_value = True
        
        detector = PathDetector(self.config, mock_inference_engine)
        detector.initialize()
        
        # 创建测试图像
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        # 执行检测
        path_info = detector.detect(test_image)
        
        assert isinstance(path_info, PathInfo)
        
    def test_line_fitting(self):
        """测试直线拟合"""
        detector = PathDetector(self.config)
        
        # 创建测试线段
        lines = [
            [100, 400, 120, 300],
            [120, 300, 140, 200],
            [140, 200, 160, 100]
        ]
        
        fitted_line = detector._fit_line(lines)
        
        assert isinstance(fitted_line, list)
        if fitted_line:  # 如果拟合成功
            assert len(fitted_line) > 0
            assert all(len(point) == 2 for point in fitted_line)
            
    def test_center_line_calculation(self):
        """测试中心线计算"""
        detector = PathDetector(self.config)
        
        # 创建左右边界线
        left_line = [(200, 400), (220, 300), (240, 200)]
        right_line = [(400, 400), (380, 300), (360, 200)]
        
        center_line = detector._calculate_center_line(left_line, right_line, (480, 640))
        
        assert isinstance(center_line, list)
        assert len(center_line) > 0
        
        # 检查中心线是否在左右线之间
        for i, center_point in enumerate(center_line):
            if i < len(left_line) and i < len(right_line):
                left_x = left_line[i][0]
                right_x = right_line[i][0]
                center_x = center_point[0]
                assert left_x <= center_x <= right_x
                
    def test_path_width_calculation(self):
        """测试路径宽度计算"""
        detector = PathDetector(self.config)
        
        left_line = [(200, 400), (220, 300), (240, 200)]
        right_line = [(400, 400), (380, 300), (360, 200)]
        
        width = detector._calculate_path_width(left_line, right_line)
        
        assert width > 0
        assert 150 < width < 250  # 预期宽度范围
        
    def test_curvature_calculation(self):
        """测试曲率计算"""
        detector = PathDetector(self.config)
        
        # 直线路径
        straight_line = [(320, 400), (320, 300), (320, 200), (320, 100)]
        curvature = detector._calculate_curvature(straight_line)
        assert curvature >= 0  # 曲率应该很小
        
        # 弯曲路径
        curved_line = [(300, 400), (310, 300), (330, 200), (360, 100)]
        curvature = detector._calculate_curvature(curved_line)
        assert curvature >= 0
        
    def test_confidence_calculation(self):
        """测试置信度计算"""
        detector = PathDetector(self.config)
        
        # 两条线都存在
        left_line = [(200, 400), (220, 300)]
        right_line = [(400, 400), (380, 300)]
        confidence = detector._calculate_confidence(left_line, right_line)
        assert confidence == 1.0
        
        # 只有一条线
        confidence = detector._calculate_confidence(left_line, [])
        assert confidence == 0.5
        
        # 没有线
        confidence = detector._calculate_confidence([], [])
        assert confidence == 0.0
        
    def test_performance_stats(self):
        """测试性能统计"""
        detector = PathDetector(self.config)
        
        # 模拟一些检测时间
        detector.detection_times = [0.05, 0.06, 0.04, 0.07, 0.05]
        detector.detection_count = 15
        
        stats = detector.get_performance_stats()
        
        assert 'avg_detection_time' in stats
        assert 'fps' in stats
        assert 'total_detections' in stats
        assert stats['total_detections'] == 15
        
    def test_health_check(self):
        """测试健康检查"""
        detector = PathDetector(self.config)
        
        # 传统CV方法总是健康的
        assert detector.is_healthy() == True
        
        # 使用推理引擎时
        mock_inference_engine = Mock()
        mock_inference_engine.is_healthy.return_value = True
        
        detector.inference_engine = mock_inference_engine
        assert detector.is_healthy() == True
        
        mock_inference_engine.is_healthy.return_value = False
        assert detector.is_healthy() == False

# 集成测试
class TestVisionIntegration:
    """计算机视觉模块集成测试"""
    
    @patch('cv2.VideoCapture')
    def test_camera_and_detector_integration(self, mock_video_capture):
        """测试摄像头和检测器集成"""
        # 配置摄像头
        camera_config = type('Config', (), {
            'device_id': 0,
            'resolution': [640, 480],
            'fps': 30
        })()
        
        # 配置检测器
        detector_config = type('Config', (), {
            'model_path': 'test_model.onnx',
            'confidence_threshold': 0.5,
            'nms_threshold': 0.4,
            'input_size': (640, 640)
        })()
        
        path_detector_config = type('Config', (), {
            'model_path': '',
            'input_size': (640, 640)
        })()
        
        # 模拟摄像头
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, test_image)
        mock_video_capture.return_value = mock_camera
        
        # 初始化组件
        camera_manager = CameraManager(camera_config)
        object_detector = ObjectDetector(detector_config)
        path_detector = PathDetector(path_detector_config)
        
        assert camera_manager.initialize() == True
        assert object_detector.initialize() == False  # 没有真实模型
        assert path_detector.initialize() == True
        
        # 模拟处理循环
        for _ in range(3):
            # 获取图像
            frame = camera_manager.get_frame()
            if frame is not None:
                # 目标检测（会失败，但不应该崩溃）
                detections = object_detector.detect(frame)
                assert isinstance(detections, list)
                
                # 路径检测
                path_info = path_detector.detect(frame)
                assert isinstance(path_info, PathInfo)
                
            time.sleep(0.1)
            
        # 清理
        camera_manager.shutdown()
        object_detector.shutdown()
        path_detector.shutdown()
        
    def test_detection_pipeline(self):
        """测试检测流水线"""
        # 创建测试图像
        test_image = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # 绘制一些特征
        cv2.rectangle(test_image, (100, 100), (200, 300), (255, 255, 255), -1)  # 白色矩形
        cv2.line(test_image, (50, 450), (150, 250), (255, 255, 255), 5)  # 左车道线
        cv2.line(test_image, (490, 450), (390, 250), (255, 255, 255), 5)  # 右车道线
        
        # 配置检测器
        object_config = type('Config', (), {
            'model_path': 'test.onnx',
            'confidence_threshold': 0.5,
            'nms_threshold': 0.4,
            'input_size': (640, 640)
        })()
        
        path_config = type('Config', (), {
            'model_path': '',
            'input_size': (640, 640)
        })()
        
        # 初始化检测器
        object_detector = ObjectDetector(object_config)
        path_detector = PathDetector(path_config)
        
        path_detector.initialize()
        
        # 执行检测
        detections = object_detector.detect(test_image)
        path_info = path_detector.detect(test_image)
        
        # 验证结果
        assert isinstance(detections, list)
        assert isinstance(path_info, PathInfo)
        
        # 绘制结果
        result_image = object_detector.draw_detections(test_image, detections)
        result_image = path_detector.draw_path_info(result_image, path_info)
        
        assert result_image.shape == test_image.shape

if __name__ == '__main__':
    # 运行测试
    pytest.main([__file__, '-v'])