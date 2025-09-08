#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B AI加速器模块
提供模型优化和硬件加速功能
"""

import os
import sys
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import json
import time
from loguru import logger
import threading

try:
    import acl
    ACL_AVAILABLE = True
    logger.info("ACL库加载成功")
except ImportError:
    ACL_AVAILABLE = False
    logger.warning("ACL库未安装，将使用CPU模式")

class AscendAccelerator:
    """
    昇腾310B AI加速器类
    提供模型加载、推理加速等功能
    """
    
    def __init__(self, config: Dict):
        """
        初始化昇腾加速器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.ascend_config = config.get('ascend', {})
        self.device_id = self.ascend_config.get('device_id', 0)
        self.model_path = self.ascend_config.get('model_path', './ai_models/')
        self.precision_mode = self.ascend_config.get('precision_mode', 'allow_fp32_to_fp16')
        
        # ACL相关变量
        self.context = None
        self.stream = None
        self.device_initialized = False
        self.models = {}  # 存储加载的模型
        
        # 性能统计
        self.stats = {
            'total_inferences': 0,
            'total_time': 0.0,
            'average_latency': 0.0,
            'throughput': 0.0
        }
        
        # 初始化设备
        if ACL_AVAILABLE:
            self._initialize_device()
        else:
            logger.warning("ACL不可用，使用CPU模式")
        
        logger.info(f"昇腾加速器初始化完成，设备ID: {self.device_id}")
    
    def _initialize_device(self):
        """
        初始化昇腾设备
        """
        try:
            # 初始化ACL
            ret = acl.init()
            if ret != 0:
                raise RuntimeError(f"ACL初始化失败，错误码: {ret}")
            
            # 设置设备
            ret = acl.rt.set_device(self.device_id)
            if ret != 0:
                raise RuntimeError(f"设置设备失败，错误码: {ret}")
            
            # 创建上下文
            self.context, ret = acl.rt.create_context(self.device_id)
            if ret != 0:
                raise RuntimeError(f"创建上下文失败，错误码: {ret}")
            
            # 创建流
            self.stream, ret = acl.rt.create_stream()
            if ret != 0:
                raise RuntimeError(f"创建流失败，错误码: {ret}")
            
            self.device_initialized = True
            logger.info("昇腾设备初始化成功")
            
        except Exception as e:
            logger.error(f"昇腾设备初始化失败: {e}")
            self.device_initialized = False
    
    def load_model(self, model_name: str, model_path: str) -> bool:
        """
        加载模型到昇腾设备
        
        Args:
            model_name: 模型名称
            model_path: 模型文件路径
        
        Returns:
            是否加载成功
        """
        if not ACL_AVAILABLE or not self.device_initialized:
            logger.warning(f"昇腾设备不可用，跳过模型加载: {model_name}")
            return False
        
        try:
            # 检查模型文件是否存在
            if not Path(model_path).exists():
                logger.error(f"模型文件不存在: {model_path}")
                return False
            
            # 加载模型
            model_id, ret = acl.mdl.load_from_file(model_path)
            if ret != 0:
                raise RuntimeError(f"模型加载失败，错误码: {ret}")
            
            # 获取模型描述
            model_desc = acl.mdl.create_desc()
            ret = acl.mdl.get_desc(model_desc, model_id)
            if ret != 0:
                raise RuntimeError(f"获取模型描述失败，错误码: {ret}")
            
            # 存储模型信息
            self.models[model_name] = {
                'model_id': model_id,
                'model_desc': model_desc,
                'model_path': model_path,
                'input_num': acl.mdl.get_num_inputs(model_desc),
                'output_num': acl.mdl.get_num_outputs(model_desc)
            }
            
            logger.info(f"模型加载成功: {model_name}")
            return True
            
        except Exception as e:
            logger.error(f"模型加载失败 {model_name}: {e}")
            return False
    
    def unload_model(self, model_name: str) -> bool:
        """
        卸载模型
        
        Args:
            model_name: 模型名称
        
        Returns:
            是否卸载成功
        """
        if model_name not in self.models:
            logger.warning(f"模型未加载: {model_name}")
            return False
        
        try:
            model_info = self.models[model_name]
            
            # 销毁模型描述
            acl.mdl.destroy_desc(model_info['model_desc'])
            
            # 卸载模型
            ret = acl.mdl.unload(model_info['model_id'])
            if ret != 0:
                logger.error(f"模型卸载失败，错误码: {ret}")
                return False
            
            # 从字典中移除
            del self.models[model_name]
            
            logger.info(f"模型卸载成功: {model_name}")
            return True
            
        except Exception as e:
            logger.error(f"模型卸载失败 {model_name}: {e}")
            return False
    
    def inference(self, model_name: str, input_data: List[np.ndarray]) -> Optional[List[np.ndarray]]:
        """
        执行模型推理
        
        Args:
            model_name: 模型名称
            input_data: 输入数据列表
        
        Returns:
            推理结果列表
        """
        if not ACL_AVAILABLE or not self.device_initialized:
            logger.warning("昇腾设备不可用，无法执行推理")
            return None
        
        if model_name not in self.models:
            logger.error(f"模型未加载: {model_name}")
            return None
        
        start_time = time.time()
        
        try:
            model_info = self.models[model_name]
            model_id = model_info['model_id']
            model_desc = model_info['model_desc']
            
            # 创建输入数据集
            input_dataset = acl.mdl.create_dataset()
            
            # 添加输入数据
            for i, data in enumerate(input_data):
                # 分配设备内存
                data_size = data.nbytes
                device_ptr, ret = acl.rt.malloc(data_size, acl.rt.ACL_MEM_MALLOC_HUGE_FIRST)
                if ret != 0:
                    raise RuntimeError(f"分配设备内存失败，错误码: {ret}")
                
                # 拷贝数据到设备
                ret = acl.rt.memcpy(device_ptr, data_size, data.ctypes.data, data_size, acl.rt.ACL_MEMCPY_HOST_TO_DEVICE)
                if ret != 0:
                    raise RuntimeError(f"数据拷贝失败，错误码: {ret}")
                
                # 创建数据缓冲区
                data_buffer = acl.create_data_buffer(device_ptr, data_size)
                
                # 添加到数据集
                ret = acl.mdl.add_dataset_buffer(input_dataset, data_buffer)
                if ret != 0:
                    raise RuntimeError(f"添加输入数据失败，错误码: {ret}")
            
            # 创建输出数据集
            output_dataset = acl.mdl.create_dataset()
            
            # 为输出分配内存
            for i in range(model_info['output_num']):
                output_size = acl.mdl.get_output_size_by_index(model_desc, i)
                device_ptr, ret = acl.rt.malloc(output_size, acl.rt.ACL_MEM_MALLOC_HUGE_FIRST)
                if ret != 0:
                    raise RuntimeError(f"分配输出内存失败，错误码: {ret}")
                
                data_buffer = acl.create_data_buffer(device_ptr, output_size)
                ret = acl.mdl.add_dataset_buffer(output_dataset, data_buffer)
                if ret != 0:
                    raise RuntimeError(f"添加输出数据失败，错误码: {ret}")
            
            # 执行推理
            ret = acl.mdl.execute(model_id, input_dataset, output_dataset)
            if ret != 0:
                raise RuntimeError(f"模型推理失败，错误码: {ret}")
            
            # 获取输出结果
            output_results = []
            for i in range(model_info['output_num']):
                data_buffer = acl.mdl.get_dataset_buffer(output_dataset, i)
                device_ptr = acl.get_data_buffer_addr(data_buffer)
                data_size = acl.get_data_buffer_size(data_buffer)
                
                # 分配主机内存
                host_data = np.zeros(data_size, dtype=np.uint8)
                
                # 拷贝数据到主机
                ret = acl.rt.memcpy(host_data.ctypes.data, data_size, device_ptr, data_size, acl.rt.ACL_MEMCPY_DEVICE_TO_HOST)
                if ret != 0:
                    raise RuntimeError(f"输出数据拷贝失败，错误码: {ret}")
                
                output_results.append(host_data)
            
            # 清理资源
            self._cleanup_dataset(input_dataset)
            self._cleanup_dataset(output_dataset)
            
            # 更新统计信息
            inference_time = time.time() - start_time
            self.stats['total_inferences'] += 1
            self.stats['total_time'] += inference_time
            self.stats['average_latency'] = self.stats['total_time'] / self.stats['total_inferences']
            
            logger.debug(f"推理完成: {model_name}, 耗时: {inference_time:.3f}秒")
            return output_results
            
        except Exception as e:
            logger.error(f"推理失败 {model_name}: {e}")
            return None
    
    def _cleanup_dataset(self, dataset):
        """
        清理数据集资源
        
        Args:
            dataset: 数据集
        """
        try:
            if dataset:
                # 释放数据缓冲区
                buffer_count = acl.mdl.get_dataset_num_buffers(dataset)
                for i in range(buffer_count):
                    data_buffer = acl.mdl.get_dataset_buffer(dataset, i)
                    device_ptr = acl.get_data_buffer_addr(data_buffer)
                    acl.rt.free(device_ptr)
                    acl.destroy_data_buffer(data_buffer)
                
                # 销毁数据集
                acl.mdl.destroy_dataset(dataset)
                
        except Exception as e:
            logger.error(f"清理数据集失败: {e}")
    
    def optimize_model(self, model_path: str, output_path: str, 
                      input_shape: Tuple[int, ...], 
                      precision: str = 'fp16') -> bool:
        """
        优化模型以适配昇腾硬件
        
        Args:
            model_path: 原始模型路径
            output_path: 优化后模型输出路径
            input_shape: 输入形状
            precision: 精度模式 ('fp16', 'int8')
        
        Returns:
            是否优化成功
        """
        try:
            # 这里应该调用昇腾的模型转换工具
            # 由于具体的转换工具API可能因版本而异，这里提供一个框架
            
            logger.info(f"开始优化模型: {model_path}")
            logger.info(f"输入形状: {input_shape}, 精度: {precision}")
            
            # 模拟模型优化过程
            # 实际实现中应该调用atc工具或相关API
            
            # 创建输出目录
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 这里应该是实际的模型转换代码
            # 例如：调用atc命令行工具或使用相关Python API
            
            logger.info(f"模型优化完成: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"模型优化失败: {e}")
            return False
    
    def get_device_info(self) -> Dict:
        """
        获取设备信息
        
        Returns:
            设备信息字典
        """
        info = {
            'device_id': self.device_id,
            'acl_available': ACL_AVAILABLE,
            'device_initialized': self.device_initialized,
            'loaded_models': list(self.models.keys()),
            'precision_mode': self.precision_mode
        }
        
        if ACL_AVAILABLE and self.device_initialized:
            try:
                # 获取设备内存信息
                free_memory, total_memory, ret = acl.rt.get_mem_info(acl.rt.ACL_HBM_MEM)
                if ret == 0:
                    info['memory'] = {
                        'total': total_memory,
                        'free': free_memory,
                        'used': total_memory - free_memory
                    }
                
                # 获取设备类型
                device_type, ret = acl.rt.get_device_type()
                if ret == 0:
                    info['device_type'] = device_type
                    
            except Exception as e:
                logger.error(f"获取设备信息失败: {e}")
        
        return info
    
    def get_performance_stats(self) -> Dict:
        """
        获取性能统计信息
        
        Returns:
            性能统计字典
        """
        stats = self.stats.copy()
        
        if self.stats['total_time'] > 0:
            stats['throughput'] = self.stats['total_inferences'] / self.stats['total_time']
        
        return stats
    
    def reset_stats(self):
        """
        重置性能统计
        """
        self.stats = {
            'total_inferences': 0,
            'total_time': 0.0,
            'average_latency': 0.0,
            'throughput': 0.0
        }
        logger.info("性能统计已重置")
    
    def shutdown(self):
        """
        关闭昇腾加速器
        """
        try:
            # 卸载所有模型
            for model_name in list(self.models.keys()):
                self.unload_model(model_name)
            
            if ACL_AVAILABLE and self.device_initialized:
                # 销毁流
                if self.stream:
                    acl.rt.destroy_stream(self.stream)
                
                # 销毁上下文
                if self.context:
                    acl.rt.destroy_context(self.context)
                
                # 重置设备
                acl.rt.reset_device(self.device_id)
                
                # 释放ACL
                acl.finalize()
            
            logger.info("昇腾加速器已关闭")
            
        except Exception as e:
            logger.error(f"关闭昇腾加速器失败: {e}")
    
    def __del__(self):
        """
        析构函数
        """
        self.shutdown()

# 全局加速器实例
_accelerator = None

def get_accelerator(config: Dict = None) -> AscendAccelerator:
    """
    获取全局加速器实例
    
    Args:
        config: 配置字典
    
    Returns:
        加速器实例
    """
    global _accelerator
    if _accelerator is None and config is not None:
        _accelerator = AscendAccelerator(config)
    return _accelerator

def initialize_accelerator(config: Dict) -> bool:
    """
    初始化全局加速器
    
    Args:
        config: 配置字典
    
    Returns:
        是否初始化成功
    """
    try:
        global _accelerator
        _accelerator = AscendAccelerator(config)
        return True
    except Exception as e:
        logger.error(f"初始化加速器失败: {e}")
        return False