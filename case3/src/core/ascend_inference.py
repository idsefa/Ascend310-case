#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B AI推理引擎
负责加载模型并执行AI推理任务

Author: AI Assistant
Date: 2024
"""

import os
import numpy as np
from typing import Dict, Any, Optional, Tuple, List
from pathlib import Path
from loguru import logger
import threading
import queue
import time

try:
    # 尝试导入昇腾ACL库
    import acl
except ImportError:
    logger.warning("昇腾ACL库未安装，将使用模拟模式")
    acl = None

from ..utils.logger_setup import LoggerMixin, log_performance


class AscendInferenceEngine(LoggerMixin):
    """昇腾310B AI推理引擎类"""
    
    def __init__(self, config: Dict[str, Any]):
        """初始化推理引擎
        
        Args:
            config: 昇腾配置字典
        """
        self.config = config
        self.device_id = config.get('device_id', 0)
        self.model_path = config.get('model_path', 'models/gesture_recognition.om')
        self.input_shape = config.get('input_shape', [1, 3, 224, 224])
        self.batch_size = config.get('batch_size', 1)
        self.precision = config.get('precision', 'FP16')
        
        # 推理相关变量
        self.context = None
        self.stream = None
        self.model_id = None
        self.model_desc = None
        self.input_dataset = None
        self.output_dataset = None
        self.device_buffer = None
        self.host_buffer = None
        
        # 性能统计
        self.inference_count = 0
        self.total_inference_time = 0.0
        self.last_inference_time = 0.0
        
        # 线程安全
        self._lock = threading.Lock()
        self._inference_queue = queue.Queue(maxsize=10)
        
        # 初始化
        self._initialize()
    
    def _initialize(self):
        """初始化昇腾推理环境"""
        try:
            if acl is None:
                self.logger.warning("使用模拟推理模式")
                self._init_simulation_mode()
                return
            
            self.logger.info("初始化昇腾推理引擎...")
            
            # 初始化ACL
            ret = acl.init()
            if ret != 0:
                raise RuntimeError(f"ACL初始化失败，错误码: {ret}")
            
            # 设置设备
            ret = acl.rt.set_device(self.device_id)
            if ret != 0:
                raise RuntimeError(f"设备设置失败，错误码: {ret}")
            
            # 创建上下文
            self.context, ret = acl.rt.create_context(self.device_id)
            if ret != 0:
                raise RuntimeError(f"上下文创建失败，错误码: {ret}")
            
            # 创建流
            self.stream, ret = acl.rt.create_stream()
            if ret != 0:
                raise RuntimeError(f"流创建失败，错误码: {ret}")
            
            # 加载模型
            self._load_model()
            
            # 准备输入输出数据集
            self._prepare_datasets()
            
            self.logger.info("昇腾推理引擎初始化完成")
            
        except Exception as e:
            self.logger.error(f"昇腾推理引擎初始化失败: {e}")
            self._cleanup()
            raise
    
    def _init_simulation_mode(self):
        """初始化模拟模式"""
        self.logger.info("初始化模拟推理模式")
        self.simulation_mode = True
        
        # 模拟模型加载
        import torch
        import torchvision.models as models
        
        # 创建一个简单的分类模型用于模拟
        self.simulation_model = models.mobilenet_v2(pretrained=True)
        self.simulation_model.classifier = torch.nn.Linear(
            self.simulation_model.last_channel, 
            len(self.config.get('gesture_classes', []))
        )
        self.simulation_model.eval()
        
        self.logger.info("模拟推理模式初始化完成")
    
    def _load_model(self):
        """加载模型文件"""
        model_path = Path(self.model_path)
        if not model_path.exists():
            raise FileNotFoundError(f"模型文件不存在: {model_path}")
        
        self.logger.info(f"加载模型: {model_path}")
        
        # 加载模型
        self.model_id, ret = acl.mdl.load_from_file(str(model_path))
        if ret != 0:
            raise RuntimeError(f"模型加载失败，错误码: {ret}")
        
        # 获取模型描述
        self.model_desc = acl.mdl.create_desc()
        ret = acl.mdl.get_desc(self.model_desc, self.model_id)
        if ret != 0:
            raise RuntimeError(f"模型描述获取失败，错误码: {ret}")
        
        self.logger.info("模型加载完成")
    
    def _prepare_datasets(self):
        """准备输入输出数据集"""
        # 创建输入数据集
        self.input_dataset = acl.mdl.create_dataset()
        
        # 获取输入信息
        input_size = acl.mdl.get_input_size_by_index(self.model_desc, 0)
        
        # 分配设备内存
        self.device_buffer, ret = acl.rt.malloc(input_size, acl.rt.ACL_MEM_MALLOC_HUGE_FIRST)
        if ret != 0:
            raise RuntimeError(f"设备内存分配失败，错误码: {ret}")
        
        # 分配主机内存
        self.host_buffer, ret = acl.rt.malloc_host(input_size)
        if ret != 0:
            raise RuntimeError(f"主机内存分配失败，错误码: {ret}")
        
        # 创建数据缓冲区
        data_buffer = acl.create_data_buffer(self.device_buffer, input_size)
        acl.mdl.add_dataset_buffer(self.input_dataset, data_buffer)
        
        # 创建输出数据集
        self.output_dataset = acl.mdl.create_dataset()
        output_size = acl.mdl.get_output_size_by_index(self.model_desc, 0)
        
        output_device_buffer, ret = acl.rt.malloc(output_size, acl.rt.ACL_MEM_MALLOC_HUGE_FIRST)
        if ret != 0:
            raise RuntimeError(f"输出设备内存分配失败，错误码: {ret}")
        
        output_data_buffer = acl.create_data_buffer(output_device_buffer, output_size)
        acl.mdl.add_dataset_buffer(self.output_dataset, output_data_buffer)
        
        self.logger.info("数据集准备完成")
    
    @log_performance
    def inference(self, input_data: np.ndarray) -> np.ndarray:
        """执行推理
        
        Args:
            input_data: 输入数据，形状为 [H, W, C] 或 [N, H, W, C]
            
        Returns:
            推理结果
        """
        with self._lock:
            start_time = time.time()
            
            try:
                if hasattr(self, 'simulation_mode') and self.simulation_mode:
                    result = self._simulate_inference(input_data)
                else:
                    result = self._real_inference(input_data)
                
                # 更新性能统计
                inference_time = time.time() - start_time
                self.inference_count += 1
                self.total_inference_time += inference_time
                self.last_inference_time = inference_time
                
                self.logger.debug(
                    f"推理完成 - 耗时: {inference_time:.4f}s, "
                    f"平均耗时: {self.get_average_inference_time():.4f}s"
                )
                
                return result
                
            except Exception as e:
                self.logger.error(f"推理执行失败: {e}")
                raise
    
    def _real_inference(self, input_data: np.ndarray) -> np.ndarray:
        """执行真实的昇腾推理
        
        Args:
            input_data: 输入数据
            
        Returns:
            推理结果
        """
        # 预处理输入数据
        processed_input = self._preprocess_input(input_data)
        
        # 将数据复制到主机内存
        np.copyto(
            np.frombuffer(self.host_buffer, dtype=np.float32).reshape(self.input_shape),
            processed_input
        )
        
        # 将数据从主机内存复制到设备内存
        ret = acl.rt.memcpy(
            self.device_buffer,
            processed_input.nbytes,
            self.host_buffer,
            processed_input.nbytes,
            acl.rt.ACL_MEMCPY_HOST_TO_DEVICE
        )
        if ret != 0:
            raise RuntimeError(f"数据复制到设备失败，错误码: {ret}")
        
        # 执行推理
        ret = acl.mdl.execute(
            self.model_id,
            self.input_dataset,
            self.output_dataset
        )
        if ret != 0:
            raise RuntimeError(f"模型推理执行失败，错误码: {ret}")
        
        # 获取输出结果
        output_buffer = acl.mdl.get_dataset_buffer(self.output_dataset, 0)
        output_ptr = acl.get_data_buffer_addr(output_buffer)
        output_size = acl.get_data_buffer_size(output_buffer)
        
        # 将结果复制到主机内存
        host_output_buffer, ret = acl.rt.malloc_host(output_size)
        if ret != 0:
            raise RuntimeError(f"输出主机内存分配失败，错误码: {ret}")
        
        ret = acl.rt.memcpy(
            host_output_buffer,
            output_size,
            output_ptr,
            output_size,
            acl.rt.ACL_MEMCPY_DEVICE_TO_HOST
        )
        if ret != 0:
            raise RuntimeError(f"输出数据复制失败，错误码: {ret}")
        
        # 转换为numpy数组
        output_array = np.frombuffer(host_output_buffer, dtype=np.float32)
        
        # 释放临时内存
        acl.rt.free_host(host_output_buffer)
        
        return output_array
    
    def _simulate_inference(self, input_data: np.ndarray) -> np.ndarray:
        """模拟推理（用于测试）
        
        Args:
            input_data: 输入数据
            
        Returns:
            模拟推理结果
        """
        import torch
        import torch.nn.functional as F
        
        # 预处理输入
        processed_input = self._preprocess_input(input_data)
        
        # 转换为PyTorch张量
        input_tensor = torch.from_numpy(processed_input).float()
        
        # 执行推理
        with torch.no_grad():
            output = self.simulation_model(input_tensor)
            probabilities = F.softmax(output, dim=1)
        
        return probabilities.numpy().flatten()
    
    def _preprocess_input(self, input_data: np.ndarray) -> np.ndarray:
        """预处理输入数据
        
        Args:
            input_data: 原始输入数据
            
        Returns:
            预处理后的数据
        """
        # 确保输入是4维的 [N, C, H, W]
        if input_data.ndim == 3:  # [H, W, C]
            input_data = np.expand_dims(input_data, axis=0)  # [1, H, W, C]
        
        if input_data.shape[-1] == 3:  # [N, H, W, C] -> [N, C, H, W]
            input_data = np.transpose(input_data, (0, 3, 1, 2))
        
        # 调整到目标尺寸
        target_shape = self.input_shape
        if input_data.shape != target_shape:
            import cv2
            resized_data = []
            for i in range(input_data.shape[0]):
                img = np.transpose(input_data[i], (1, 2, 0))  # [C, H, W] -> [H, W, C]
                img_resized = cv2.resize(img, (target_shape[3], target_shape[2]))
                if img_resized.ndim == 2:
                    img_resized = np.expand_dims(img_resized, axis=2)
                img_resized = np.transpose(img_resized, (2, 0, 1))  # [H, W, C] -> [C, H, W]
                resized_data.append(img_resized)
            input_data = np.array(resized_data)
        
        # 归一化到 [0, 1]
        if input_data.max() > 1.0:
            input_data = input_data.astype(np.float32) / 255.0
        
        # 标准化（ImageNet标准）
        mean = np.array([0.485, 0.456, 0.406]).reshape(1, 3, 1, 1)
        std = np.array([0.229, 0.224, 0.225]).reshape(1, 3, 1, 1)
        input_data = (input_data - mean) / std
        
        return input_data.astype(np.float32)
    
    def get_average_inference_time(self) -> float:
        """获取平均推理时间
        
        Returns:
            平均推理时间（秒）
        """
        if self.inference_count == 0:
            return 0.0
        return self.total_inference_time / self.inference_count
    
    def get_fps(self) -> float:
        """获取推理FPS
        
        Returns:
            推理FPS
        """
        if self.last_inference_time == 0:
            return 0.0
        return 1.0 / self.last_inference_time
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息
        
        Returns:
            性能统计字典
        """
        return {
            'inference_count': self.inference_count,
            'total_time': self.total_inference_time,
            'average_time': self.get_average_inference_time(),
            'last_time': self.last_inference_time,
            'fps': self.get_fps()
        }
    
    def reset_performance_stats(self):
        """重置性能统计"""
        self.inference_count = 0
        self.total_inference_time = 0.0
        self.last_inference_time = 0.0
        self.logger.info("性能统计已重置")
    
    def _cleanup(self):
        """清理资源"""
        try:
            if acl is None:
                return
            
            # 清理数据集
            if self.input_dataset:
                acl.mdl.destroy_dataset(self.input_dataset)
            
            if self.output_dataset:
                acl.mdl.destroy_dataset(self.output_dataset)
            
            # 释放内存
            if self.device_buffer:
                acl.rt.free(self.device_buffer)
            
            if self.host_buffer:
                acl.rt.free_host(self.host_buffer)
            
            # 卸载模型
            if self.model_id is not None:
                acl.mdl.unload(self.model_id)
            
            if self.model_desc:
                acl.mdl.destroy_desc(self.model_desc)
            
            # 销毁流和上下文
            if self.stream:
                acl.rt.destroy_stream(self.stream)
            
            if self.context:
                acl.rt.destroy_context(self.context)
            
            # 重置设备
            acl.rt.reset_device(self.device_id)
            
            # 清理ACL
            acl.finalize()
            
            self.logger.info("昇腾推理引擎资源清理完成")
            
        except Exception as e:
            self.logger.error(f"资源清理失败: {e}")
    
    def cleanup(self):
        """公共清理接口"""
        self._cleanup()
    
    def __del__(self):
        """析构函数"""
        self._cleanup()
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self._cleanup()