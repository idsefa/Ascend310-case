#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI模块单元测试
测试推理引擎、模型管理器和AI服务的功能
"""

import pytest
import numpy as np
import time
import threading
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path
import tempfile
import os

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.ai.inference_engine import InferenceEngine, ModelInfo
from src.ai.model_manager import ModelManager
from src.ai.ai_service import AIService

class TestModelInfo:
    """模型信息测试类"""
    
    def test_model_info_creation(self):
        """测试模型信息创建"""
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        
        assert model_info.name == "test_model"
        assert model_info.path == "/path/to/model.om"
        assert model_info.input_shape == (1, 3, 640, 640)
        assert model_info.output_shape == (1, 25200, 85)
        assert model_info.device_id == 0
        assert model_info.is_loaded == False
        assert model_info.load_time is None
        
    def test_model_info_validation(self):
        """测试模型信息验证"""
        # 有效的模型信息
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        
        assert model_info.is_valid() == True
        
        # 无效的模型信息（空名称）
        model_info.name = ""
        assert model_info.is_valid() == False
        
        # 无效的模型信息（空路径）
        model_info.name = "test"
        model_info.path = ""
        assert model_info.is_valid() == False
        
    def test_model_info_memory_estimation(self):
        """测试模型内存估算"""
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        
        memory = model_info.estimate_memory_usage()
        assert memory > 0
        
        # 检查内存估算是否合理（输入+输出的字节数）
        input_size = np.prod(model_info.input_shape) * 4  # float32
        output_size = np.prod(model_info.output_shape) * 4
        expected_min = input_size + output_size
        
        assert memory >= expected_min

class TestInferenceEngine:
    """推理引擎测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'device_id': 0,
            'model_path': 'test_model.om',
            'batch_size': 1,
            'precision': 'FP16'
        })()
        
    def test_inference_engine_initialization(self):
        """测试推理引擎初始化"""
        engine = InferenceEngine(self.config)
        
        assert engine.config == self.config
        assert engine.device_id == 0
        assert engine.model is None
        assert engine.context is None
        assert engine.is_initialized == False
        
    @patch('acl.init')
    @patch('acl.rt.set_device')
    @patch('acl.rt.create_context')
    def test_acl_initialization(self, mock_create_context, mock_set_device, mock_init):
        """测试ACL初始化"""
        # 模拟ACL函数
        mock_init.return_value = 0  # ACL_SUCCESS
        mock_set_device.return_value = 0
        mock_create_context.return_value = (0, 'mock_context')
        
        engine = InferenceEngine(self.config)
        result = engine._init_acl()
        
        assert result == True
        assert engine.context is not None
        
        # 验证ACL函数被调用
        mock_init.assert_called_once()
        mock_set_device.assert_called_once_with(0)
        mock_create_context.assert_called_once()
        
    @patch('acl.mdl.load_from_file')
    def test_model_loading(self, mock_load_model):
        """测试模型加载"""
        # 模拟模型加载
        mock_load_model.return_value = (0, 'mock_model_id')
        
        engine = InferenceEngine(self.config)
        engine.context = 'mock_context'  # 模拟已初始化的上下文
        
        result = engine.load_model('test_model.om')
        
        assert result == True
        assert engine.model is not None
        
    def test_model_loading_failure(self):
        """测试模型加载失败"""
        engine = InferenceEngine(self.config)
        
        # 没有初始化ACL的情况下加载模型
        result = engine.load_model('nonexistent_model.om')
        
        assert result == False
        assert engine.model is None
        
    def test_input_preprocessing(self):
        """测试输入预处理"""
        engine = InferenceEngine(self.config)
        
        # 创建测试输入
        test_input = np.random.random((640, 640, 3)).astype(np.float32)
        
        # 预处理
        processed = engine._preprocess_input(test_input, (1, 3, 640, 640))
        
        assert processed.shape == (1, 3, 640, 640)
        assert processed.dtype == np.float32
        assert 0 <= processed.min() <= processed.max() <= 1
        
    def test_output_postprocessing(self):
        """测试输出后处理"""
        engine = InferenceEngine(self.config)
        
        # 创建模拟输出
        mock_output = np.random.random((1, 25200, 85)).astype(np.float32)
        
        # 后处理
        processed = engine._postprocess_output([mock_output])
        
        assert isinstance(processed, list)
        assert len(processed) == 1
        assert processed[0].shape == (1, 25200, 85)
        
    @patch('acl.mdl.execute')
    def test_inference_execution(self, mock_execute):
        """测试推理执行"""
        # 模拟推理执行
        mock_output = np.random.random((1, 25200, 85)).astype(np.float32)
        mock_execute.return_value = (0, [mock_output])
        
        engine = InferenceEngine(self.config)
        engine.model = 'mock_model'
        engine.context = 'mock_context'
        engine.is_initialized = True
        
        # 创建测试输入
        test_input = np.random.random((640, 640, 3)).astype(np.float32)
        
        # 执行推理
        result = engine.infer(test_input)
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].shape == (1, 25200, 85)
        
    def test_inference_without_initialization(self):
        """测试未初始化时的推理"""
        engine = InferenceEngine(self.config)
        
        test_input = np.random.random((640, 640, 3)).astype(np.float32)
        
        # 未初始化时推理应该返回None
        result = engine.infer(test_input)
        
        assert result is None
        
    def test_batch_inference(self):
        """测试批量推理"""
        engine = InferenceEngine(self.config)
        engine.is_initialized = True
        engine.model = 'mock_model'
        
        # 创建批量输入
        batch_inputs = [
            np.random.random((640, 640, 3)).astype(np.float32),
            np.random.random((640, 640, 3)).astype(np.float32),
            np.random.random((640, 640, 3)).astype(np.float32)
        ]
        
        # 模拟推理函数
        def mock_infer(input_data):
            return [np.random.random((1, 25200, 85)).astype(np.float32)]
        
        engine.infer = mock_infer
        
        # 执行批量推理
        results = engine.batch_infer(batch_inputs)
        
        assert isinstance(results, list)
        assert len(results) == 3
        
    def test_performance_monitoring(self):
        """测试性能监控"""
        engine = InferenceEngine(self.config)
        
        # 模拟一些推理时间
        engine.inference_times = [0.1, 0.12, 0.08, 0.15, 0.09]
        
        stats = engine.get_performance_stats()
        
        assert 'avg_inference_time' in stats
        assert 'min_inference_time' in stats
        assert 'max_inference_time' in stats
        assert 'total_inferences' in stats
        assert 'fps' in stats
        
        assert stats['avg_inference_time'] == 0.108
        assert stats['min_inference_time'] == 0.08
        assert stats['max_inference_time'] == 0.15
        assert stats['total_inferences'] == 5
        
    def test_memory_monitoring(self):
        """测试内存监控"""
        engine = InferenceEngine(self.config)
        
        # 获取内存使用情况
        memory_info = engine.get_memory_info()
        
        assert 'device_memory_total' in memory_info
        assert 'device_memory_used' in memory_info
        assert 'device_memory_free' in memory_info
        
    def test_health_check(self):
        """测试健康检查"""
        engine = InferenceEngine(self.config)
        
        # 未初始化时不健康
        assert engine.is_healthy() == False
        
        # 模拟初始化
        engine.is_initialized = True
        engine.model = 'mock_model'
        engine.context = 'mock_context'
        
        assert engine.is_healthy() == True
        
    @patch('acl.rt.destroy_context')
    @patch('acl.mdl.unload')
    @patch('acl.finalize')
    def test_cleanup(self, mock_finalize, mock_unload, mock_destroy_context):
        """测试资源清理"""
        engine = InferenceEngine(self.config)
        engine.model = 'mock_model'
        engine.context = 'mock_context'
        engine.is_initialized = True
        
        # 执行清理
        engine.cleanup()
        
        # 验证清理函数被调用
        mock_unload.assert_called_once()
        mock_destroy_context.assert_called_once()
        mock_finalize.assert_called_once()
        
        # 验证状态重置
        assert engine.model is None
        assert engine.context is None
        assert engine.is_initialized == False

class TestModelManager:
    """模型管理器测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'model_dir': '/tmp/models',
            'max_models': 3,
            'device_id': 0
        })()
        
    def test_model_manager_initialization(self):
        """测试模型管理器初始化"""
        manager = ModelManager(self.config)
        
        assert manager.config == self.config
        assert manager.models == {}
        assert manager.max_models == 3
        assert manager.device_id == 0
        
    def test_model_registration(self):
        """测试模型注册"""
        manager = ModelManager(self.config)
        
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        
        result = manager.register_model(model_info)
        
        assert result == True
        assert "test_model" in manager.models
        assert manager.models["test_model"] == model_info
        
    def test_duplicate_model_registration(self):
        """测试重复模型注册"""
        manager = ModelManager(self.config)
        
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        
        # 第一次注册
        result1 = manager.register_model(model_info)
        assert result1 == True
        
        # 第二次注册相同模型
        result2 = manager.register_model(model_info)
        assert result2 == False  # 应该失败
        
    def test_model_loading(self):
        """测试模型加载"""
        manager = ModelManager(self.config)
        
        # 注册模型
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        manager.register_model(model_info)
        
        # 模拟推理引擎
        mock_engine = Mock()
        mock_engine.load_model.return_value = True
        manager.inference_engines["test_model"] = mock_engine
        
        # 加载模型
        result = manager.load_model("test_model")
        
        assert result == True
        assert manager.models["test_model"].is_loaded == True
        
    def test_model_loading_nonexistent(self):
        """测试加载不存在的模型"""
        manager = ModelManager(self.config)
        
        result = manager.load_model("nonexistent_model")
        
        assert result == False
        
    def test_model_unloading(self):
        """测试模型卸载"""
        manager = ModelManager(self.config)
        
        # 注册并加载模型
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        model_info.is_loaded = True
        manager.register_model(model_info)
        
        # 模拟推理引擎
        mock_engine = Mock()
        manager.inference_engines["test_model"] = mock_engine
        
        # 卸载模型
        result = manager.unload_model("test_model")
        
        assert result == True
        assert manager.models["test_model"].is_loaded == False
        
    def test_model_inference(self):
        """测试模型推理"""
        manager = ModelManager(self.config)
        
        # 注册并加载模型
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        model_info.is_loaded = True
        manager.register_model(model_info)
        
        # 模拟推理引擎
        mock_engine = Mock()
        mock_output = np.random.random((1, 25200, 85)).astype(np.float32)
        mock_engine.infer.return_value = [mock_output]
        mock_engine.is_healthy.return_value = True
        manager.inference_engines["test_model"] = mock_engine
        
        # 执行推理
        test_input = np.random.random((640, 640, 3)).astype(np.float32)
        result = manager.infer("test_model", test_input)
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].shape == (1, 25200, 85)
        
    def test_model_inference_unloaded(self):
        """测试未加载模型的推理"""
        manager = ModelManager(self.config)
        
        # 注册但未加载模型
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        manager.register_model(model_info)
        
        test_input = np.random.random((640, 640, 3)).astype(np.float32)
        result = manager.infer("test_model", test_input)
        
        assert result is None
        
    def test_model_limit_enforcement(self):
        """测试模型数量限制"""
        manager = ModelManager(self.config)
        manager.max_models = 2  # 设置最大模型数为2
        
        # 注册两个模型
        for i in range(2):
            model_info = ModelInfo(
                name=f"test_model_{i}",
                path=f"/path/to/model_{i}.om",
                input_shape=(1, 3, 640, 640),
                output_shape=(1, 25200, 85),
                device_id=0
            )
            result = manager.register_model(model_info)
            assert result == True
            
        # 尝试注册第三个模型
        model_info = ModelInfo(
            name="test_model_2",
            path="/path/to/model_2.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        result = manager.register_model(model_info)
        assert result == False  # 应该失败
        
    def test_model_list(self):
        """测试模型列表"""
        manager = ModelManager(self.config)
        
        # 注册几个模型
        for i in range(3):
            model_info = ModelInfo(
                name=f"test_model_{i}",
                path=f"/path/to/model_{i}.om",
                input_shape=(1, 3, 640, 640),
                output_shape=(1, 25200, 85),
                device_id=0
            )
            manager.register_model(model_info)
            
        model_list = manager.list_models()
        
        assert len(model_list) == 3
        assert all(name.startswith("test_model_") for name in model_list)
        
    def test_model_info_retrieval(self):
        """测试模型信息获取"""
        manager = ModelManager(self.config)
        
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        manager.register_model(model_info)
        
        retrieved_info = manager.get_model_info("test_model")
        
        assert retrieved_info == model_info
        assert retrieved_info.name == "test_model"
        
    def test_performance_stats(self):
        """测试性能统计"""
        manager = ModelManager(self.config)
        
        # 注册模型并模拟推理引擎
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        manager.register_model(model_info)
        
        mock_engine = Mock()
        mock_engine.get_performance_stats.return_value = {
            'avg_inference_time': 0.1,
            'total_inferences': 100,
            'fps': 10.0
        }
        manager.inference_engines["test_model"] = mock_engine
        
        stats = manager.get_performance_stats("test_model")
        
        assert 'avg_inference_time' in stats
        assert 'total_inferences' in stats
        assert 'fps' in stats
        
    def test_health_check(self):
        """测试健康检查"""
        manager = ModelManager(self.config)
        
        # 注册模型
        model_info = ModelInfo(
            name="test_model",
            path="/path/to/model.om",
            input_shape=(1, 3, 640, 640),
            output_shape=(1, 25200, 85),
            device_id=0
        )
        manager.register_model(model_info)
        
        # 模拟健康的推理引擎
        mock_engine = Mock()
        mock_engine.is_healthy.return_value = True
        manager.inference_engines["test_model"] = mock_engine
        
        assert manager.is_healthy("test_model") == True
        
        # 模拟不健康的推理引擎
        mock_engine.is_healthy.return_value = False
        assert manager.is_healthy("test_model") == False
        
    def test_cleanup(self):
        """测试资源清理"""
        manager = ModelManager(self.config)
        
        # 注册几个模型
        for i in range(2):
            model_info = ModelInfo(
                name=f"test_model_{i}",
                path=f"/path/to/model_{i}.om",
                input_shape=(1, 3, 640, 640),
                output_shape=(1, 25200, 85),
                device_id=0
            )
            manager.register_model(model_info)
            
            # 模拟推理引擎
            mock_engine = Mock()
            manager.inference_engines[f"test_model_{i}"] = mock_engine
            
        # 执行清理
        manager.cleanup()
        
        # 验证所有推理引擎的cleanup被调用
        for engine in manager.inference_engines.values():
            engine.cleanup.assert_called_once()
            
        # 验证状态重置
        assert len(manager.models) == 0
        assert len(manager.inference_engines) == 0

class TestAIService:
    """AI服务测试类"""
    
    def setup_method(self):
        """测试前的设置"""
        self.config = type('Config', (), {
            'device_id': 0,
            'models': {
                'object_detection': {
                    'path': 'yolo.om',
                    'input_shape': (1, 3, 640, 640),
                    'output_shape': (1, 25200, 85)
                },
                'path_detection': {
                    'path': 'path.om',
                    'input_shape': (1, 3, 640, 640),
                    'output_shape': (1, 640, 640)
                }
            }
        })()
        
    def test_ai_service_initialization(self):
        """测试AI服务初始化"""
        service = AIService(self.config)
        
        assert service.config == self.config
        assert service.model_manager is not None
        assert service.running == False
        
    @patch('src.ai.model_manager.ModelManager')
    def test_service_initialization_with_models(self, mock_model_manager):
        """测试带模型的服务初始化"""
        # 模拟模型管理器
        mock_manager = Mock()
        mock_manager.register_model.return_value = True
        mock_manager.load_model.return_value = True
        mock_model_manager.return_value = mock_manager
        
        service = AIService(self.config)
        result = service.initialize()
        
        assert result == True
        assert service.running == True
        
        # 验证模型注册和加载
        assert mock_manager.register_model.call_count == 2
        assert mock_manager.load_model.call_count == 2
        
    def test_object_detection_service(self):
        """测试目标检测服务"""
        service = AIService(self.config)
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_output = np.random.random((1, 25200, 85)).astype(np.float32)
        mock_manager.infer.return_value = [mock_output]
        service.model_manager = mock_manager
        service.running = True
        
        # 创建测试输入
        test_image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        
        # 执行目标检测
        result = service.detect_objects(test_image)
        
        assert isinstance(result, list)
        mock_manager.infer.assert_called_once_with('object_detection', test_image)
        
    def test_path_detection_service(self):
        """测试路径检测服务"""
        service = AIService(self.config)
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_output = np.random.random((1, 640, 640)).astype(np.float32)
        mock_manager.infer.return_value = [mock_output]
        service.model_manager = mock_manager
        service.running = True
        
        # 创建测试输入
        test_image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        
        # 执行路径检测
        result = service.detect_path(test_image)
        
        assert isinstance(result, np.ndarray)
        assert result.shape == (640, 640)
        mock_manager.infer.assert_called_once_with('path_detection', test_image)
        
    def test_batch_processing(self):
        """测试批量处理"""
        service = AIService(self.config)
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_manager.infer.return_value = [np.random.random((1, 25200, 85)).astype(np.float32)]
        service.model_manager = mock_manager
        service.running = True
        
        # 创建批量输入
        batch_images = [
            np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
            for _ in range(3)
        ]
        
        # 执行批量检测
        results = service.batch_detect_objects(batch_images)
        
        assert isinstance(results, list)
        assert len(results) == 3
        assert mock_manager.infer.call_count == 3
        
    def test_async_processing(self):
        """测试异步处理"""
        service = AIService(self.config)
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_manager.infer.return_value = [np.random.random((1, 25200, 85)).astype(np.float32)]
        service.model_manager = mock_manager
        service.running = True
        
        # 创建测试输入
        test_image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        
        # 执行异步检测
        future = service.async_detect_objects(test_image)
        
        # 等待结果
        result = future.result(timeout=5.0)
        
        assert isinstance(result, list)
        
    def test_performance_monitoring(self):
        """测试性能监控"""
        service = AIService(self.config)
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_manager.get_performance_stats.return_value = {
            'object_detection': {'avg_inference_time': 0.1, 'fps': 10.0},
            'path_detection': {'avg_inference_time': 0.05, 'fps': 20.0}
        }
        service.model_manager = mock_manager
        
        stats = service.get_performance_stats()
        
        assert 'object_detection' in stats
        assert 'path_detection' in stats
        assert 'total_requests' in stats
        assert 'avg_response_time' in stats
        
    def test_health_check(self):
        """测试健康检查"""
        service = AIService(self.config)
        
        # 未运行时不健康
        assert service.is_healthy() == False
        
        # 模拟运行状态
        service.running = True
        mock_manager = Mock()
        mock_manager.is_healthy.return_value = True
        service.model_manager = mock_manager
        
        assert service.is_healthy() == True
        
        # 模型管理器不健康
        mock_manager.is_healthy.return_value = False
        assert service.is_healthy() == False
        
    def test_service_shutdown(self):
        """测试服务关闭"""
        service = AIService(self.config)
        service.running = True
        
        # 模拟模型管理器
        mock_manager = Mock()
        service.model_manager = mock_manager
        
        # 关闭服务
        service.shutdown()
        
        assert service.running == False
        mock_manager.cleanup.assert_called_once()
        
    def test_error_handling(self):
        """测试错误处理"""
        service = AIService(self.config)
        service.running = True
        
        # 模拟模型管理器抛出异常
        mock_manager = Mock()
        mock_manager.infer.side_effect = Exception("Inference failed")
        service.model_manager = mock_manager
        
        # 创建测试输入
        test_image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        
        # 执行检测（应该处理异常）
        result = service.detect_objects(test_image)
        
        assert result is None or result == []
        
    def test_model_switching(self):
        """测试模型切换"""
        service = AIService(self.config)
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_manager.unload_model.return_value = True
        mock_manager.load_model.return_value = True
        service.model_manager = mock_manager
        service.running = True
        
        # 切换模型
        result = service.switch_model('object_detection', 'new_model.om')
        
        assert result == True
        mock_manager.unload_model.assert_called_once_with('object_detection')
        mock_manager.load_model.assert_called_once_with('object_detection')

# 集成测试
class TestAIIntegration:
    """AI模块集成测试"""
    
    def test_full_pipeline(self):
        """测试完整的AI处理流水线"""
        # 配置
        config = type('Config', (), {
            'device_id': 0,
            'models': {
                'object_detection': {
                    'path': 'yolo.om',
                    'input_shape': (1, 3, 640, 640),
                    'output_shape': (1, 25200, 85)
                }
            }
        })()
        
        # 创建AI服务
        ai_service = AIService(config)
        
        # 模拟初始化
        ai_service.running = True
        mock_manager = Mock()
        mock_manager.infer.return_value = [np.random.random((1, 25200, 85)).astype(np.float32)]
        ai_service.model_manager = mock_manager
        
        # 创建测试图像序列
        test_images = [
            np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
            for _ in range(5)
        ]
        
        # 处理图像序列
        results = []
        for image in test_images:
            result = ai_service.detect_objects(image)
            results.append(result)
            
        # 验证结果
        assert len(results) == 5
        assert all(isinstance(result, list) for result in results)
        
        # 获取性能统计
        stats = ai_service.get_performance_stats()
        assert isinstance(stats, dict)
        
        # 健康检查
        assert ai_service.is_healthy() == True
        
        # 清理
        ai_service.shutdown()
        
    def test_concurrent_processing(self):
        """测试并发处理"""
        config = type('Config', (), {
            'device_id': 0,
            'models': {
                'object_detection': {
                    'path': 'yolo.om',
                    'input_shape': (1, 3, 640, 640),
                    'output_shape': (1, 25200, 85)
                }
            }
        })()
        
        ai_service = AIService(config)
        ai_service.running = True
        
        # 模拟模型管理器
        mock_manager = Mock()
        mock_manager.infer.return_value = [np.random.random((1, 25200, 85)).astype(np.float32)]
        ai_service.model_manager = mock_manager
        
        # 创建多个线程进行并发处理
        def process_image(image_id):
            test_image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
            result = ai_service.detect_objects(test_image)
            return result
        
        # 启动多个线程
        threads = []
        for i in range(5):
            thread = threading.Thread(target=process_image, args=(i,))
            threads.append(thread)
            thread.start()
            
        # 等待所有线程完成
        for thread in threads:
            thread.join()
            
        # 验证所有推理都被调用
        assert mock_manager.infer.call_count == 5

if __name__ == '__main__':
    # 运行测试
    pytest.main([__file__, '-v'])