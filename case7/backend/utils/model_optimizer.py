#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B模型优化工具
提供模型转换、量化和性能优化功能
"""

import os
import sys
import subprocess
import json
import shutil
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import tempfile
from loguru import logger
import yaml

class ModelOptimizer:
    """
    昇腾310B模型优化器
    支持PyTorch、ONNX等模型格式转换为昇腾格式
    """
    
    def __init__(self, config: Dict):
        """
        初始化模型优化器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.ascend_config = config.get('ascend', {})
        self.model_config = config.get('ai_models', {})
        
        # 工具路径配置
        self.atc_path = self.ascend_config.get('atc_path', 'atc')
        self.msame_path = self.ascend_config.get('msame_path', 'msame')
        
        # 优化参数
        self.soc_version = self.ascend_config.get('soc_version', 'Ascend310B1')
        self.precision_mode = self.ascend_config.get('precision_mode', 'allow_fp32_to_fp16')
        self.optimization_level = self.ascend_config.get('optimization_level', 'O2')
        
        # 输出目录
        self.output_dir = Path(self.ascend_config.get('optimized_models_path', './data/models/optimized'))
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"模型优化器初始化完成，SOC版本: {self.soc_version}")
    
    def convert_pytorch_to_om(self, 
                             model_path: str, 
                             input_shape: Tuple[int, ...],
                             model_name: str,
                             output_path: Optional[str] = None) -> Optional[str]:
        """
        将PyTorch模型转换为昇腾OM格式
        
        Args:
            model_path: PyTorch模型路径(.pth或.pt)
            input_shape: 输入张量形状
            model_name: 模型名称
            output_path: 输出路径，如果为None则自动生成
        
        Returns:
            转换后的OM模型路径，失败返回None
        """
        try:
            # 首先转换为ONNX格式
            onnx_path = self._pytorch_to_onnx(model_path, input_shape, model_name)
            if not onnx_path:
                return None
            
            # 然后转换为OM格式
            om_path = self._onnx_to_om(onnx_path, input_shape, model_name, output_path)
            
            # 清理临时ONNX文件
            if Path(onnx_path).exists():
                Path(onnx_path).unlink()
            
            return om_path
            
        except Exception as e:
            logger.error(f"PyTorch模型转换失败: {e}")
            return None
    
    def _pytorch_to_onnx(self, 
                        model_path: str, 
                        input_shape: Tuple[int, ...],
                        model_name: str) -> Optional[str]:
        """
        将PyTorch模型转换为ONNX格式
        
        Args:
            model_path: PyTorch模型路径
            input_shape: 输入形状
            model_name: 模型名称
        
        Returns:
            ONNX模型路径
        """
        try:
            import torch
            import torch.onnx
            
            # 加载PyTorch模型
            device = torch.device('cpu')  # 在CPU上进行转换
            model = torch.load(model_path, map_location=device)
            model.eval()
            
            # 创建虚拟输入
            dummy_input = torch.randn(input_shape)
            
            # 输出ONNX路径
            onnx_path = self.output_dir / f"{model_name}_temp.onnx"
            
            # 转换为ONNX
            torch.onnx.export(
                model,
                dummy_input,
                str(onnx_path),
                export_params=True,
                opset_version=11,
                do_constant_folding=True,
                input_names=['input'],
                output_names=['output'],
                dynamic_axes={
                    'input': {0: 'batch_size'},
                    'output': {0: 'batch_size'}
                }
            )
            
            logger.info(f"PyTorch转ONNX成功: {onnx_path}")
            return str(onnx_path)
            
        except Exception as e:
            logger.error(f"PyTorch转ONNX失败: {e}")
            return None
    
    def _onnx_to_om(self, 
                   onnx_path: str, 
                   input_shape: Tuple[int, ...],
                   model_name: str,
                   output_path: Optional[str] = None) -> Optional[str]:
        """
        将ONNX模型转换为昇腾OM格式
        
        Args:
            onnx_path: ONNX模型路径
            input_shape: 输入形状
            model_name: 模型名称
            output_path: 输出路径
        
        Returns:
            OM模型路径
        """
        try:
            if output_path is None:
                output_path = self.output_dir / f"{model_name}.om"
            else:
                output_path = Path(output_path)
            
            # 构建ATC命令
            input_shape_str = ','.join(map(str, input_shape))
            
            atc_cmd = [
                self.atc_path,
                '--framework=5',  # ONNX框架
                f'--model={onnx_path}',
                f'--output={output_path.with_suffix("").absolute()}',
                f'--input_format=NCHW',
                f'--input_shape=input:{input_shape_str}',
                f'--soc_version={self.soc_version}',
                f'--precision_mode={self.precision_mode}',
                f'--op_select_implmode=high_performance',
                f'--optypelist_for_implmode="Gelu"',
                '--out_nodes="output:0"'
            ]
            
            # 添加优化选项
            if self.optimization_level:
                atc_cmd.append(f'--optimize_option={self.optimization_level}')
            
            # 执行转换命令
            logger.info(f"执行ATC转换: {' '.join(atc_cmd)}")
            
            result = subprocess.run(
                atc_cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5分钟超时
            )
            
            if result.returncode == 0:
                om_path = output_path.with_suffix('.om')
                if om_path.exists():
                    logger.info(f"ONNX转OM成功: {om_path}")
                    return str(om_path)
                else:
                    logger.error("OM文件未生成")
                    return None
            else:
                logger.error(f"ATC转换失败: {result.stderr}")
                return None
                
        except subprocess.TimeoutExpired:
            logger.error("ATC转换超时")
            return None
        except Exception as e:
            logger.error(f"ONNX转OM失败: {e}")
            return None
    
    def convert_onnx_to_om(self, 
                          onnx_path: str, 
                          input_shape: Tuple[int, ...],
                          model_name: str,
                          output_path: Optional[str] = None) -> Optional[str]:
        """
        直接将ONNX模型转换为OM格式
        
        Args:
            onnx_path: ONNX模型路径
            input_shape: 输入形状
            model_name: 模型名称
            output_path: 输出路径
        
        Returns:
            OM模型路径
        """
        return self._onnx_to_om(onnx_path, input_shape, model_name, output_path)
    
    def quantize_model(self, 
                      model_path: str, 
                      calibration_data_path: str,
                      model_name: str,
                      quantization_type: str = 'int8') -> Optional[str]:
        """
        量化模型以减少内存占用和提高推理速度
        
        Args:
            model_path: 原始模型路径
            calibration_data_path: 校准数据路径
            model_name: 模型名称
            quantization_type: 量化类型 ('int8', 'int16')
        
        Returns:
            量化后的模型路径
        """
        try:
            output_path = self.output_dir / f"{model_name}_quantized.om"
            
            # 构建量化命令
            # 这里应该使用昇腾的量化工具，具体命令可能因版本而异
            quantize_cmd = [
                self.atc_path,
                f'--model={model_path}',
                f'--output={output_path.with_suffix("").absolute()}',
                f'--soc_version={self.soc_version}',
                f'--precision_mode=allow_fp32_to_{quantization_type}',
                f'--calibration_data_path={calibration_data_path}',
                '--quantize_config_path=./config/quantize_config.json'
            ]
            
            logger.info(f"执行模型量化: {' '.join(quantize_cmd)}")
            
            result = subprocess.run(
                quantize_cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10分钟超时
            )
            
            if result.returncode == 0 and output_path.exists():
                logger.info(f"模型量化成功: {output_path}")
                return str(output_path)
            else:
                logger.error(f"模型量化失败: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"模型量化失败: {e}")
            return None
    
    def benchmark_model(self, model_path: str, input_shape: Tuple[int, ...]) -> Dict:
        """
        对模型进行性能基准测试
        
        Args:
            model_path: 模型路径
            input_shape: 输入形状
        
        Returns:
            性能测试结果
        """
        try:
            # 创建测试输入数据
            test_data_path = self._create_test_data(input_shape)
            
            # 构建msame测试命令
            msame_cmd = [
                self.msame_path,
                f'--model={model_path}',
                f'--input={test_data_path}',
                '--output=./output',
                '--outfmt=TXT',
                '--loop=100'  # 运行100次取平均
            ]
            
            logger.info(f"执行性能测试: {' '.join(msame_cmd)}")
            
            result = subprocess.run(
                msame_cmd,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode == 0:
                # 解析性能结果
                performance_data = self._parse_benchmark_result(result.stdout)
                logger.info(f"性能测试完成: {performance_data}")
                return performance_data
            else:
                logger.error(f"性能测试失败: {result.stderr}")
                return {}
                
        except Exception as e:
            logger.error(f"性能测试失败: {e}")
            return {}
        finally:
            # 清理测试数据
            if 'test_data_path' in locals() and Path(test_data_path).exists():
                Path(test_data_path).unlink()
    
    def _create_test_data(self, input_shape: Tuple[int, ...]) -> str:
        """
        创建测试用的输入数据
        
        Args:
            input_shape: 输入形状
        
        Returns:
            测试数据文件路径
        """
        import numpy as np
        
        # 生成随机测试数据
        test_data = np.random.randn(*input_shape).astype(np.float32)
        
        # 保存为二进制文件
        test_data_path = self.output_dir / 'test_input.bin'
        test_data.tofile(str(test_data_path))
        
        return str(test_data_path)
    
    def _parse_benchmark_result(self, output: str) -> Dict:
        """
        解析性能测试结果
        
        Args:
            output: msame输出
        
        Returns:
            性能数据字典
        """
        performance_data = {
            'average_latency': 0.0,
            'throughput': 0.0,
            'min_latency': 0.0,
            'max_latency': 0.0
        }
        
        try:
            lines = output.split('\n')
            for line in lines:
                if 'average time' in line.lower():
                    # 提取平均延迟
                    parts = line.split()
                    for i, part in enumerate(parts):
                        if 'ms' in part and i > 0:
                            performance_data['average_latency'] = float(parts[i-1])
                            break
                elif 'throughput' in line.lower():
                    # 提取吞吐量
                    parts = line.split()
                    for i, part in enumerate(parts):
                        if 'fps' in part.lower() and i > 0:
                            performance_data['throughput'] = float(parts[i-1])
                            break
        except Exception as e:
            logger.error(f"解析性能结果失败: {e}")
        
        return performance_data
    
    def optimize_all_models(self) -> Dict[str, str]:
        """
        优化所有配置的模型
        
        Returns:
            优化结果字典 {模型名: 优化后路径}
        """
        optimized_models = {}
        
        # 人脸识别模型
        face_config = self.model_config.get('face_recognition', {})
        if face_config.get('enabled', True):
            model_path = face_config.get('model_path')
            if model_path and Path(model_path).exists():
                om_path = self.convert_pytorch_to_om(
                    model_path,
                    (1, 3, 112, 112),  # 标准人脸识别输入尺寸
                    'face_recognition'
                )
                if om_path:
                    optimized_models['face_recognition'] = om_path
        
        # 物体检测模型
        object_config = self.model_config.get('object_detection', {})
        if object_config.get('enabled', True):
            model_path = object_config.get('model_path')
            if model_path and Path(model_path).exists():
                om_path = self.convert_pytorch_to_om(
                    model_path,
                    (1, 3, 640, 640),  # YOLO标准输入尺寸
                    'object_detection'
                )
                if om_path:
                    optimized_models['object_detection'] = om_path
        
        # 场景分类模型
        scene_config = self.model_config.get('scene_classification', {})
        if scene_config.get('enabled', True):
            model_path = scene_config.get('model_path')
            if model_path and Path(model_path).exists():
                om_path = self.convert_pytorch_to_om(
                    model_path,
                    (1, 3, 224, 224),  # 标准分类模型输入尺寸
                    'scene_classification'
                )
                if om_path:
                    optimized_models['scene_classification'] = om_path
        
        logger.info(f"模型优化完成，共优化 {len(optimized_models)} 个模型")
        return optimized_models
    
    def create_quantization_config(self, output_path: str = None) -> str:
        """
        创建量化配置文件
        
        Args:
            output_path: 配置文件输出路径
        
        Returns:
            配置文件路径
        """
        if output_path is None:
            output_path = './config/quantize_config.json'
        
        quantize_config = {
            "calibration": {
                "calibration_method": "kl_divergence",
                "calibration_data_num": 100,
                "calibration_data_type": "float32"
            },
            "quantization": {
                "quantization_type": "int8",
                "weight_quantization": True,
                "activation_quantization": True,
                "skip_layers": []
            },
            "optimization": {
                "graph_optimization": True,
                "operator_fusion": True,
                "constant_folding": True
            }
        }
        
        # 确保目录存在
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # 保存配置
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(quantize_config, f, indent=2, ensure_ascii=False)
        
        logger.info(f"量化配置文件已创建: {output_path}")
        return output_path
    
    def get_model_info(self, model_path: str) -> Dict:
        """
        获取模型信息
        
        Args:
            model_path: 模型路径
        
        Returns:
            模型信息字典
        """
        info = {
            'path': model_path,
            'exists': Path(model_path).exists(),
            'size': 0,
            'format': 'unknown'
        }
        
        if info['exists']:
            info['size'] = Path(model_path).stat().st_size
            
            # 判断模型格式
            suffix = Path(model_path).suffix.lower()
            if suffix in ['.pth', '.pt']:
                info['format'] = 'pytorch'
            elif suffix == '.onnx':
                info['format'] = 'onnx'
            elif suffix == '.om':
                info['format'] = 'ascend_om'
            elif suffix in ['.pb', '.savedmodel']:
                info['format'] = 'tensorflow'
        
        return info
    
    def cleanup_temp_files(self):
        """
        清理临时文件
        """
        try:
            temp_patterns = ['*_temp.onnx', 'test_input.bin', 'output']
            
            for pattern in temp_patterns:
                for file_path in self.output_dir.glob(pattern):
                    if file_path.is_file():
                        file_path.unlink()
                    elif file_path.is_dir():
                        shutil.rmtree(file_path)
            
            logger.info("临时文件清理完成")
            
        except Exception as e:
            logger.error(f"清理临时文件失败: {e}")

# 全局优化器实例
_optimizer = None

def get_optimizer(config: Dict = None) -> ModelOptimizer:
    """
    获取全局优化器实例
    
    Args:
        config: 配置字典
    
    Returns:
        优化器实例
    """
    global _optimizer
    if _optimizer is None and config is not None:
        _optimizer = ModelOptimizer(config)
    return _optimizer

def initialize_optimizer(config: Dict) -> bool:
    """
    初始化全局优化器
    
    Args:
        config: 配置字典
    
    Returns:
        是否初始化成功
    """
    try:
        global _optimizer
        _optimizer = ModelOptimizer(config)
        return True
    except Exception as e:
        logger.error(f"初始化优化器失败: {e}")
        return False