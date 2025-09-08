#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B推理引擎
实现基于昇腾AI处理器的高效模型推理
"""

import numpy as np
import torch
import onnx
import onnxruntime as ort
from typing import Dict, List, Tuple, Optional, Union
import logging
import time
import os
from pathlib import Path

try:
    import acl
except ImportError:
    acl = None
    logging.warning("ACL库未安装，将使用CPU/GPU推理")

class ModelOptimizer:
    """模型优化器"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def pytorch_to_onnx(self, 
                       model: torch.nn.Module,
                       input_shape: Tuple[int, ...],
                       output_path: str,
                       dynamic_axes: Optional[Dict] = None,
                       opset_version: int = 11) -> bool:
        """
        将PyTorch模型转换为ONNX格式
        
        Args:
            model: PyTorch模型
            input_shape: 输入形状
            output_path: 输出路径
            dynamic_axes: 动态轴配置
            opset_version: ONNX操作集版本
            
        Returns:
            bool: 转换是否成功
        """
        try:
            model.eval()
            
            # 创建示例输入
            dummy_input = torch.randn(input_shape)
            
            # 默认动态轴配置
            if dynamic_axes is None:
                dynamic_axes = {
                    'input': {0: 'batch_size', 1: 'sequence_length'},
                    'static_output': {0: 'batch_size'},
                    'dynamic_output': {0: 'batch_size'},
                    'type_output': {0: 'batch_size'}
                }
            
            # 导出ONNX模型
            torch.onnx.export(
                model,
                dummy_input,
                output_path,
                export_params=True,
                opset_version=opset_version,
                do_constant_folding=True,
                input_names=['input'],
                output_names=['static_output', 'dynamic_output', 'type_output'],
                dynamic_axes=dynamic_axes,
                verbose=False
            )
            
            # 验证ONNX模型
            onnx_model = onnx.load(output_path)
            onnx.checker.check_model(onnx_model)
            
            self.logger.info(f"模型已成功转换为ONNX格式: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"ONNX转换失败: {e}")
            return False
    
    def optimize_onnx_model(self, 
                           input_path: str,
                           output_path: str,
                           optimization_level: str = 'all') -> bool:
        """
        优化ONNX模型
        
        Args:
            input_path: 输入模型路径
            output_path: 输出模型路径
            optimization_level: 优化级别 ('basic', 'extended', 'all')
            
        Returns:
            bool: 优化是否成功
        """
        try:
            # 设置优化选项
            sess_options = ort.SessionOptions()
            sess_options.graph_optimization_level = {
                'basic': ort.GraphOptimizationLevel.ORT_ENABLE_BASIC,
                'extended': ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED,
                'all': ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            }.get(optimization_level, ort.GraphOptimizationLevel.ORT_ENABLE_ALL)
            
            sess_options.optimized_model_filepath = output_path
            
            # 创建推理会话以触发优化
            session = ort.InferenceSession(input_path, sess_options)
            
            self.logger.info(f"模型已优化并保存到: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"ONNX模型优化失败: {e}")
            return False
    
    def quantize_model(self, 
                      input_path: str,
                      output_path: str,
                      quantization_mode: str = 'dynamic') -> bool:
        """
        量化模型以减少模型大小和提高推理速度
        
        Args:
            input_path: 输入模型路径
            output_path: 输出模型路径
            quantization_mode: 量化模式 ('dynamic', 'static')
            
        Returns:
            bool: 量化是否成功
        """
        try:
            from onnxruntime.quantization import quantize_dynamic, QuantType
            
            if quantization_mode == 'dynamic':
                quantize_dynamic(
                    input_path,
                    output_path,
                    weight_type=QuantType.QUInt8
                )
            else:
                # 静态量化需要校准数据集，这里简化处理
                self.logger.warning("静态量化需要校准数据集，使用动态量化")
                quantize_dynamic(
                    input_path,
                    output_path,
                    weight_type=QuantType.QUInt8
                )
            
            self.logger.info(f"模型已量化并保存到: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"模型量化失败: {e}")
            return False

class AscendInferenceEngine:
    """昇腾推理引擎"""
    
    def __init__(self, 
                 model_path: str,
                 device_id: int = 0,
                 use_acl: bool = True):
        """
        初始化昇腾推理引擎
        
        Args:
            model_path: 模型文件路径
            device_id: 设备ID
            use_acl: 是否使用ACL库
        """
        self.model_path = model_path
        self.device_id = device_id
        self.use_acl = use_acl and acl is not None
        
        self.logger = logging.getLogger(__name__)
        
        # 推理会话
        self.session = None
        self.input_names = []
        self.output_names = []
        
        # ACL相关
        self.acl_resource = None
        self.context = None
        self.stream = None
        
        # 性能统计
        self.inference_times = []
        
        self._initialize()
    
    def _initialize(self):
        """初始化推理引擎"""
        try:
            if self.use_acl:
                self._initialize_acl()
            else:
                self._initialize_onnxruntime()
                
            self.logger.info("推理引擎初始化成功")
            
        except Exception as e:
            self.logger.error(f"推理引擎初始化失败: {e}")
            raise
    
    def _initialize_acl(self):
        """初始化ACL推理"""
        if not self.use_acl:
            raise RuntimeError("ACL库不可用")
        
        # 初始化ACL
        ret = acl.init()
        if ret != 0:
            raise RuntimeError(f"ACL初始化失败: {ret}")
        
        # 设置设备
        ret = acl.rt.set_device(self.device_id)
        if ret != 0:
            raise RuntimeError(f"设置设备失败: {ret}")
        
        # 创建上下文
        self.context, ret = acl.rt.create_context(self.device_id)
        if ret != 0:
            raise RuntimeError(f"创建上下文失败: {ret}")
        
        # 创建流
        self.stream, ret = acl.rt.create_stream()
        if ret != 0:
            raise RuntimeError(f"创建流失败: {ret}")
        
        self.logger.info(f"ACL初始化完成，设备ID: {self.device_id}")
    
    def _initialize_onnxruntime(self):
        """初始化ONNXRuntime推理"""
        # 设置提供者
        providers = []
        
        # 尝试使用CUDA
        if torch.cuda.is_available():
            providers.append('CUDAExecutionProvider')
        
        # 添加CPU提供者作为后备
        providers.append('CPUExecutionProvider')
        
        # 创建推理会话
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        
        self.session = ort.InferenceSession(
            self.model_path,
            sess_options,
            providers=providers
        )
        
        # 获取输入输出信息
        self.input_names = [input.name for input in self.session.get_inputs()]
        self.output_names = [output.name for output in self.session.get_outputs()]
        
        self.logger.info(f"ONNXRuntime初始化完成，提供者: {self.session.get_providers()}")
    
    def preprocess_input(self, 
                        landmarks: np.ndarray,
                        sequence_length: Optional[int] = None) -> Dict[str, np.ndarray]:
        """
        预处理输入数据
        
        Args:
            landmarks: 手部关键点数据 (seq_len, 21, 3) 或 (21, 3)
            sequence_length: 序列长度
            
        Returns:
            Dict: 预处理后的输入数据
        """
        try:
            # 确保输入是3D数组
            if landmarks.ndim == 2:
                landmarks = landmarks[np.newaxis, :]  # 添加序列维度
            
            # 展平关键点坐标
            if landmarks.shape[-1] == 3 and landmarks.shape[-2] == 21:
                # (seq_len, 21, 3) -> (seq_len, 63)
                landmarks = landmarks.reshape(landmarks.shape[0], -1)
            
            # 添加批次维度
            if landmarks.ndim == 2:
                landmarks = landmarks[np.newaxis, :]  # (1, seq_len, 63)
            
            # 确保数据类型
            landmarks = landmarks.astype(np.float32)
            
            # 创建输入字典
            inputs = {
                'input': landmarks
            }
            
            # 如果有序列长度信息
            if sequence_length is not None:
                inputs['lengths'] = np.array([sequence_length], dtype=np.int64)
            
            return inputs
            
        except Exception as e:
            self.logger.error(f"输入预处理失败: {e}")
            raise
    
    def inference(self, inputs: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        """
        执行推理
        
        Args:
            inputs: 输入数据字典
            
        Returns:
            Dict: 推理结果
        """
        start_time = time.time()
        
        try:
            if self.use_acl:
                outputs = self._inference_acl(inputs)
            else:
                outputs = self._inference_onnxruntime(inputs)
            
            inference_time = time.time() - start_time
            self.inference_times.append(inference_time)
            
            return outputs
            
        except Exception as e:
            self.logger.error(f"推理失败: {e}")
            raise
    
    def _inference_onnxruntime(self, inputs: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        """ONNXRuntime推理"""
        # 过滤输入，只保留模型需要的输入
        filtered_inputs = {}
        for name in self.input_names:
            if name in inputs:
                filtered_inputs[name] = inputs[name]
        
        # 执行推理
        outputs = self.session.run(self.output_names, filtered_inputs)
        
        # 转换为字典格式
        output_dict = {}
        for i, name in enumerate(self.output_names):
            output_dict[name] = outputs[i]
        
        return output_dict
    
    def _inference_acl(self, inputs: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        """ACL推理（简化实现）"""
        # 这里应该实现具体的ACL推理逻辑
        # 由于ACL API较为复杂，这里提供一个框架
        
        self.logger.warning("ACL推理功能需要完整的ACL SDK支持")
        
        # 临时使用ONNXRuntime作为后备
        return self._inference_onnxruntime(inputs)
    
    def postprocess_output(self, outputs: Dict[str, np.ndarray]) -> Dict[str, Union[int, float, np.ndarray]]:
        """
        后处理输出结果
        
        Args:
            outputs: 原始推理输出
            
        Returns:
            Dict: 后处理结果
        """
        try:
            results = {}
            
            # 处理静态手势输出
            if 'static_output' in outputs:
                static_logits = outputs['static_output']
                static_probs = self._softmax(static_logits)
                static_pred = np.argmax(static_probs, axis=1)[0]
                static_confidence = np.max(static_probs, axis=1)[0]
                
                results['static_gesture'] = {
                    'prediction': int(static_pred),
                    'confidence': float(static_confidence),
                    'probabilities': static_probs[0]
                }
            
            # 处理动态手势输出
            if 'dynamic_output' in outputs:
                dynamic_logits = outputs['dynamic_output']
                dynamic_probs = self._softmax(dynamic_logits)
                dynamic_pred = np.argmax(dynamic_probs, axis=1)[0]
                dynamic_confidence = np.max(dynamic_probs, axis=1)[0]
                
                results['dynamic_gesture'] = {
                    'prediction': int(dynamic_pred),
                    'confidence': float(dynamic_confidence),
                    'probabilities': dynamic_probs[0]
                }
            
            # 处理手势类型输出
            if 'type_output' in outputs:
                type_logits = outputs['type_output']
                type_probs = self._softmax(type_logits)
                type_pred = np.argmax(type_probs, axis=1)[0]
                type_confidence = np.max(type_probs, axis=1)[0]
                
                results['gesture_type'] = {
                    'prediction': int(type_pred),  # 0: 静态, 1: 动态
                    'confidence': float(type_confidence),
                    'probabilities': type_probs[0]
                }
            
            return results
            
        except Exception as e:
            self.logger.error(f"输出后处理失败: {e}")
            raise
    
    def _softmax(self, x: np.ndarray) -> np.ndarray:
        """计算softmax"""
        exp_x = np.exp(x - np.max(x, axis=1, keepdims=True))
        return exp_x / np.sum(exp_x, axis=1, keepdims=True)
    
    def predict(self, landmarks: np.ndarray, sequence_length: Optional[int] = None) -> Dict:
        """
        端到端预测
        
        Args:
            landmarks: 手部关键点数据
            sequence_length: 序列长度
            
        Returns:
            Dict: 预测结果
        """
        # 预处理
        inputs = self.preprocess_input(landmarks, sequence_length)
        
        # 推理
        outputs = self.inference(inputs)
        
        # 后处理
        results = self.postprocess_output(outputs)
        
        return results
    
    def get_performance_stats(self) -> Dict[str, float]:
        """获取性能统计"""
        if not self.inference_times:
            return {}
        
        times = np.array(self.inference_times)
        
        return {
            'avg_inference_time': float(np.mean(times)),
            'min_inference_time': float(np.min(times)),
            'max_inference_time': float(np.max(times)),
            'std_inference_time': float(np.std(times)),
            'total_inferences': len(times),
            'fps': 1.0 / np.mean(times) if np.mean(times) > 0 else 0.0
        }
    
    def reset_performance_stats(self):
        """重置性能统计"""
        self.inference_times = []
    
    def cleanup(self):
        """清理资源"""
        try:
            if self.use_acl and acl is not None:
                if self.stream:
                    acl.rt.destroy_stream(self.stream)
                if self.context:
                    acl.rt.destroy_context(self.context)
                acl.rt.reset_device(self.device_id)
                acl.finalize()
            
            if self.session:
                del self.session
            
            self.logger.info("推理引擎资源已清理")
            
        except Exception as e:
            self.logger.error(f"资源清理失败: {e}")
    
    def __del__(self):
        """析构函数"""
        self.cleanup()

class InferenceManager:
    """推理管理器"""
    
    def __init__(self, 
                 model_path: str,
                 config_path: Optional[str] = None,
                 device_id: int = 0):
        """
        初始化推理管理器
        
        Args:
            model_path: 模型路径
            config_path: 配置文件路径
            device_id: 设备ID
        """
        self.model_path = model_path
        self.config_path = config_path
        self.device_id = device_id
        
        self.logger = logging.getLogger(__name__)
        
        # 推理引擎
        self.engine = None
        
        # 手势类别映射
        self.static_gesture_names = [
            'thumbs_up', 'thumbs_down', 'stop', 'ok', 'victory',
            'point_up', 'point_down', 'point_left', 'point_right', 'fist'
        ]
        
        self.dynamic_gesture_names = [
            'wave', 'swipe_left', 'swipe_right', 'zoom_in', 'zoom_out'
        ]
        
        self._initialize()
    
    def _initialize(self):
        """初始化管理器"""
        try:
            # 检查模型文件
            if not os.path.exists(self.model_path):
                raise FileNotFoundError(f"模型文件不存在: {self.model_path}")
            
            # 创建推理引擎
            self.engine = AscendInferenceEngine(
                model_path=self.model_path,
                device_id=self.device_id
            )
            
            self.logger.info("推理管理器初始化成功")
            
        except Exception as e:
            self.logger.error(f"推理管理器初始化失败: {e}")
            raise
    
    def predict_gesture(self, landmarks: np.ndarray, sequence_length: Optional[int] = None) -> Dict:
        """
        预测手势
        
        Args:
            landmarks: 手部关键点数据
            sequence_length: 序列长度
            
        Returns:
            Dict: 预测结果，包含手势名称和置信度
        """
        try:
            # 执行推理
            raw_results = self.engine.predict(landmarks, sequence_length)
            
            # 转换为可读格式
            results = {
                'timestamp': time.time(),
                'performance': self.engine.get_performance_stats()
            }
            
            # 处理静态手势
            if 'static_gesture' in raw_results:
                static_data = raw_results['static_gesture']
                static_idx = static_data['prediction']
                
                results['static_gesture'] = {
                    'name': self.static_gesture_names[static_idx] if static_idx < len(self.static_gesture_names) else 'unknown',
                    'index': static_idx,
                    'confidence': static_data['confidence']
                }
            
            # 处理动态手势
            if 'dynamic_gesture' in raw_results:
                dynamic_data = raw_results['dynamic_gesture']
                dynamic_idx = dynamic_data['prediction']
                
                results['dynamic_gesture'] = {
                    'name': self.dynamic_gesture_names[dynamic_idx] if dynamic_idx < len(self.dynamic_gesture_names) else 'unknown',
                    'index': dynamic_idx,
                    'confidence': dynamic_data['confidence']
                }
            
            # 处理手势类型
            if 'gesture_type' in raw_results:
                type_data = raw_results['gesture_type']
                type_idx = type_data['prediction']
                
                results['gesture_type'] = {
                    'name': 'static' if type_idx == 0 else 'dynamic',
                    'index': type_idx,
                    'confidence': type_data['confidence']
                }
                
                # 根据手势类型选择最终结果
                if type_idx == 0 and 'static_gesture' in results:
                    results['final_gesture'] = results['static_gesture']
                elif type_idx == 1 and 'dynamic_gesture' in results:
                    results['final_gesture'] = results['dynamic_gesture']
            
            return results
            
        except Exception as e:
            self.logger.error(f"手势预测失败: {e}")
            return {'error': str(e)}
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            'model_path': self.model_path,
            'device_id': self.device_id,
            'static_gestures': self.static_gesture_names,
            'dynamic_gestures': self.dynamic_gesture_names,
            'performance_stats': self.engine.get_performance_stats() if self.engine else {}
        }
    
    def cleanup(self):
        """清理资源"""
        if self.engine:
            self.engine.cleanup()
            self.engine = None

if __name__ == "__main__":
    # 测试推理引擎
    logging.basicConfig(level=logging.INFO)
    
    # 创建测试数据
    test_landmarks = np.random.randn(10, 21, 3).astype(np.float32)
    
    print(f"测试数据形状: {test_landmarks.shape}")
    
    # 注意：需要先有训练好的ONNX模型文件
    model_path = "models/gesture_model.onnx"
    
    if os.path.exists(model_path):
        try:
            manager = InferenceManager(model_path)
            results = manager.predict_gesture(test_landmarks)
            
            print("预测结果:")
            for key, value in results.items():
                print(f"{key}: {value}")
            
            manager.cleanup()
            
        except Exception as e:
            print(f"测试失败: {e}")
    else:
        print(f"模型文件不存在: {model_path}")
        print("请先训练模型并转换为ONNX格式")