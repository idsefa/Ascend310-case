#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B推理引擎模块
用于AI模型的加载、推理和管理
"""

import os
import time
import numpy as np
from loguru import logger
from typing import Dict, List, Optional, Any
import threading
from queue import Queue, Empty

try:
    # 尝试导入昇腾推理库
    import acl
    import acllite_utils as utils
    from acllite_model import AclLiteModel
    from acllite_resource import AclLiteResource
    ASCEND_AVAILABLE = True
except ImportError:
    logger.warning("昇腾推理库未安装，将使用模拟模式")
    ASCEND_AVAILABLE = False

class ModelInfo:
    """模型信息类"""
    
    def __init__(self, model_path: str, model_type: str = "detection"):
        self.model_path = model_path
        self.model_type = model_type  # detection, segmentation, classification
        self.input_shapes = []
        self.output_shapes = []
        self.input_names = []
        self.output_names = []
        self.loaded = False
        self.load_time = 0
        
class InferenceResult:
    """推理结果类"""
    
    def __init__(self):
        self.outputs = []
        self.inference_time = 0
        self.preprocessing_time = 0
        self.postprocessing_time = 0
        self.total_time = 0
        self.success = False
        self.error_message = ""
        self.timestamp = time.time()
        
class AscendInferenceEngine:
    """昇腾310B推理引擎类"""
    
    def __init__(self, config):
        self.config = config
        self.device_id = config.get('device_id', 0)
        self.context = None
        self.stream = None
        self.resource = None
        
        # 模型管理
        self.models = {}  # 模型字典
        self.current_model = None
        
        # 性能统计
        self.inference_times = []
        self.inference_count = 0
        self.error_count = 0
        
        # 异步推理
        self.async_mode = config.get('async_mode', False)
        self.inference_queue = Queue(maxsize=10)
        self.result_queue = Queue(maxsize=10)
        self.worker_thread = None
        self.running = False
        
        # 内存池
        self.memory_pool = {}
        self.max_pool_size = config.get('max_pool_size', 10)
        
    def initialize(self):
        """初始化推理引擎"""
        try:
            logger.info("初始化昇腾310B推理引擎...")
            
            if not ASCEND_AVAILABLE:
                logger.warning("昇腾库不可用，使用模拟模式")
                return True
                
            # 初始化ACL
            ret = acl.init()
            if ret != 0:
                logger.error(f"ACL初始化失败: {ret}")
                return False
                
            # 设置设备
            ret = acl.rt.set_device(self.device_id)
            if ret != 0:
                logger.error(f"设置设备失败: {ret}")
                return False
                
            # 创建context
            self.context, ret = acl.rt.create_context(self.device_id)
            if ret != 0:
                logger.error(f"创建context失败: {ret}")
                return False
                
            # 创建stream
            self.stream, ret = acl.rt.create_stream()
            if ret != 0:
                logger.error(f"创建stream失败: {ret}")
                return False
                
            # 初始化资源管理器
            self.resource = AclLiteResource()
            ret = self.resource.init()
            if ret != 0:
                logger.error(f"资源管理器初始化失败: {ret}")
                return False
                
            # 启动异步推理线程
            if self.async_mode:
                self._start_async_worker()
                
            logger.info("昇腾310B推理引擎初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"推理引擎初始化失败: {e}")
            return False
            
    def load_model(self, model_path: str, model_type: str = "detection") -> bool:
        """加载模型"""
        try:
            logger.info(f"加载模型: {model_path}")
            
            if not os.path.exists(model_path):
                logger.error(f"模型文件不存在: {model_path}")
                return False
                
            start_time = time.time()
            
            if ASCEND_AVAILABLE:
                # 使用昇腾推理
                model = AclLiteModel(model_path)
                ret = model.load()
                if ret != 0:
                    logger.error(f"模型加载失败: {ret}")
                    return False
            else:
                # 模拟模式
                model = self._create_mock_model(model_path)
                
            # 创建模型信息
            model_info = ModelInfo(model_path, model_type)
            model_info.loaded = True
            model_info.load_time = time.time() - start_time
            
            if ASCEND_AVAILABLE:
                # 获取模型输入输出信息
                model_info.input_shapes = [model.get_input_shape(i) for i in range(model.get_input_num())]
                model_info.output_shapes = [model.get_output_shape(i) for i in range(model.get_output_num())]
            else:
                # 模拟输入输出形状
                model_info.input_shapes = [(1, 3, 640, 640)]
                model_info.output_shapes = [(1, 25200, 85)]
                
            # 存储模型
            model_name = os.path.basename(model_path)
            self.models[model_name] = {
                'model': model,
                'info': model_info
            }
            
            self.current_model = model_name
            
            logger.info(f"模型加载成功，耗时: {model_info.load_time:.3f}s")
            return True
            
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            return False
            
    def _create_mock_model(self, model_path):
        """创建模拟模型"""
        class MockModel:
            def __init__(self, path):
                self.path = path
                
            def execute(self, inputs):
                # 模拟推理延迟
                time.sleep(0.01)
                
                # 返回模拟结果
                if "detection" in self.path.lower():
                    # 目标检测结果
                    return [np.random.random((1, 25200, 85)).astype(np.float32)]
                elif "segmentation" in self.path.lower():
                    # 分割结果
                    return [np.random.random((1, 640, 640)).astype(np.float32)]
                else:
                    # 分类结果
                    return [np.random.random((1, 1000)).astype(np.float32)]
                    
        return MockModel(model_path)
        
    def infer(self, input_data, model_name: Optional[str] = None) -> InferenceResult:
        """执行推理"""
        result = InferenceResult()
        
        try:
            # 选择模型
            if model_name is None:
                model_name = self.current_model
                
            if model_name not in self.models:
                result.error_message = f"模型未加载: {model_name}"
                return result
                
            model_data = self.models[model_name]
            model = model_data['model']
            
            start_time = time.time()
            
            # 预处理
            preprocess_start = time.time()
            processed_input = self._preprocess_input(input_data, model_data['info'])
            result.preprocessing_time = time.time() - preprocess_start
            
            # 推理
            inference_start = time.time()
            if ASCEND_AVAILABLE:
                outputs = model.execute(processed_input)
            else:
                outputs = model.execute(processed_input)
            result.inference_time = time.time() - inference_start
            
            # 后处理
            postprocess_start = time.time()
            result.outputs = self._postprocess_output(outputs, model_data['info'])
            result.postprocessing_time = time.time() - postprocess_start
            
            result.total_time = time.time() - start_time
            result.success = True
            
            # 更新统计
            self.inference_times.append(result.total_time)
            if len(self.inference_times) > 1000:
                self.inference_times.pop(0)
            self.inference_count += 1
            
            return result
            
        except Exception as e:
            logger.error(f"推理失败: {e}")
            result.error_message = str(e)
            self.error_count += 1
            return result
            
    def infer_async(self, input_data, callback=None, model_name: Optional[str] = None):
        """异步推理"""
        if not self.async_mode or not self.running:
            logger.warning("异步模式未启用")
            return self.infer(input_data, model_name)
            
        try:
            # 添加到推理队列
            task = {
                'input_data': input_data,
                'model_name': model_name,
                'callback': callback,
                'timestamp': time.time()
            }
            
            self.inference_queue.put(task, timeout=1.0)
            
        except Exception as e:
            logger.error(f"异步推理任务添加失败: {e}")
            
    def _start_async_worker(self):
        """启动异步推理工作线程"""
        self.running = True
        self.worker_thread = threading.Thread(target=self._async_worker)
        self.worker_thread.daemon = True
        self.worker_thread.start()
        logger.info("异步推理工作线程已启动")
        
    def _async_worker(self):
        """异步推理工作线程"""
        while self.running:
            try:
                # 获取推理任务
                task = self.inference_queue.get(timeout=1.0)
                
                # 执行推理
                result = self.infer(task['input_data'], task['model_name'])
                
                # 调用回调函数
                if task['callback']:
                    try:
                        task['callback'](result)
                    except Exception as e:
                        logger.error(f"回调函数执行失败: {e}")
                        
                # 将结果放入结果队列
                try:
                    self.result_queue.put(result, timeout=0.1)
                except:
                    pass  # 队列满时忽略
                    
            except Empty:
                continue
            except Exception as e:
                logger.error(f"异步推理工作线程错误: {e}")
                
    def get_async_result(self, timeout=0.1):
        """获取异步推理结果"""
        try:
            return self.result_queue.get(timeout=timeout)
        except Empty:
            return None
            
    def _preprocess_input(self, input_data, model_info):
        """预处理输入数据"""
        if isinstance(input_data, np.ndarray):
            # 确保数据类型和形状正确
            if len(model_info.input_shapes) > 0:
                target_shape = model_info.input_shapes[0]
                if input_data.shape != target_shape:
                    # 简单的形状调整
                    if len(target_shape) == 4:  # NCHW格式
                        if len(input_data.shape) == 3:  # HWC -> NCHW
                            input_data = np.transpose(input_data, (2, 0, 1))
                            input_data = np.expand_dims(input_data, axis=0)
                            
            # 确保数据类型为float32
            if input_data.dtype != np.float32:
                input_data = input_data.astype(np.float32)
                
            return [input_data]
        else:
            return input_data
            
    def _postprocess_output(self, outputs, model_info):
        """后处理输出数据"""
        if ASCEND_AVAILABLE:
            # 将昇腾输出转换为numpy数组
            processed_outputs = []
            for output in outputs:
                if hasattr(output, 'copy_to_host'):
                    numpy_output = output.copy_to_host()
                    processed_outputs.append(numpy_output)
                else:
                    processed_outputs.append(output)
            return processed_outputs
        else:
            return outputs
            
    def get_model_info(self, model_name: Optional[str] = None) -> Optional[ModelInfo]:
        """获取模型信息"""
        if model_name is None:
            model_name = self.current_model
            
        if model_name in self.models:
            return self.models[model_name]['info']
        return None
        
    def list_models(self) -> List[str]:
        """列出已加载的模型"""
        return list(self.models.keys())
        
    def unload_model(self, model_name: Optional[str] = None) -> bool:
        """卸载模型"""
        try:
            if model_name is None:
                model_name = self.current_model
                
            if model_name not in self.models:
                logger.warning(f"模型未加载: {model_name}")
                return False
                
            model_data = self.models[model_name]
            
            if ASCEND_AVAILABLE and hasattr(model_data['model'], 'unload'):
                model_data['model'].unload()
                
            del self.models[model_name]
            
            if self.current_model == model_name:
                self.current_model = None
                
            logger.info(f"模型已卸载: {model_name}")
            return True
            
        except Exception as e:
            logger.error(f"模型卸载失败: {e}")
            return False
            
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        if not self.inference_times:
            return {}
            
        return {
            'avg_inference_time': np.mean(self.inference_times),
            'min_inference_time': np.min(self.inference_times),
            'max_inference_time': np.max(self.inference_times),
            'fps': 1.0 / np.mean(self.inference_times),
            'total_inferences': self.inference_count,
            'error_count': self.error_count,
            'error_rate': self.error_count / max(self.inference_count, 1),
            'loaded_models': len(self.models),
            'current_model': self.current_model
        }
        
    def get_memory_usage(self) -> Dict[str, Any]:
        """获取内存使用情况"""
        if not ASCEND_AVAILABLE:
            return {'simulated': True}
            
        try:
            # 获取设备内存信息
            free_memory, total_memory, ret = acl.rt.get_mem_info(acl.rt.ACL_MEMTYPE_DEVICE)
            if ret == 0:
                used_memory = total_memory - free_memory
                return {
                    'total_memory': total_memory,
                    'used_memory': used_memory,
                    'free_memory': free_memory,
                    'usage_percent': (used_memory / total_memory) * 100
                }
        except Exception as e:
            logger.error(f"获取内存信息失败: {e}")
            
        return {}
        
    def is_healthy(self) -> bool:
        """检查推理引擎健康状态"""
        try:
            # 检查基本状态
            if not ASCEND_AVAILABLE:
                return True  # 模拟模式总是健康的
                
            # 检查设备状态
            if self.context is None or self.stream is None:
                return False
                
            # 检查错误率
            if self.inference_count > 0:
                error_rate = self.error_count / self.inference_count
                if error_rate > 0.1:  # 错误率超过10%
                    return False
                    
            # 检查内存使用
            memory_info = self.get_memory_usage()
            if 'usage_percent' in memory_info and memory_info['usage_percent'] > 90:
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return False
            
    def reset(self):
        """重置推理引擎"""
        try:
            logger.info("重置推理引擎...")
            
            # 清空统计信息
            self.inference_times.clear()
            self.inference_count = 0
            self.error_count = 0
            
            # 清空队列
            if self.async_mode:
                while not self.inference_queue.empty():
                    try:
                        self.inference_queue.get_nowait()
                    except Empty:
                        break
                        
                while not self.result_queue.empty():
                    try:
                        self.result_queue.get_nowait()
                    except Empty:
                        break
                        
            logger.info("推理引擎重置完成")
            
        except Exception as e:
            logger.error(f"推理引擎重置失败: {e}")
            
    def shutdown(self):
        """关闭推理引擎"""
        try:
            logger.info("关闭推理引擎...")
            
            # 停止异步工作线程
            if self.async_mode and self.running:
                self.running = False
                if self.worker_thread and self.worker_thread.is_alive():
                    self.worker_thread.join(timeout=5.0)
                    
            # 卸载所有模型
            for model_name in list(self.models.keys()):
                self.unload_model(model_name)
                
            if ASCEND_AVAILABLE:
                # 清理昇腾资源
                if self.resource:
                    self.resource.release()
                    
                if self.stream:
                    acl.rt.destroy_stream(self.stream)
                    
                if self.context:
                    acl.rt.destroy_context(self.context)
                    
                acl.rt.reset_device(self.device_id)
                acl.finalize()
                
            logger.info("推理引擎已关闭")
            
        except Exception as e:
            logger.error(f"推理引擎关闭失败: {e}")
            
    def __enter__(self):
        """上下文管理器入口"""
        if not self.initialize():
            raise RuntimeError("推理引擎初始化失败")
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.shutdown()