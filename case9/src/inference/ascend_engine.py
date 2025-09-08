#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B推理引擎

本模块实现了基于昇腾310B平台的高效推理引擎，
支持大语言模型的加载、优化和推理。
"""

import asyncio
import time
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
import json

import torch
import numpy as np
from loguru import logger
from transformers import (
    AutoTokenizer, 
    AutoModelForCausalLM,
    GenerationConfig
)

try:
    # 昇腾NPU相关导入
    import torch_npu
    from torch_npu.contrib import transfer_to_npu
    NPU_AVAILABLE = True
except ImportError:
    logger.warning("torch_npu未安装，将使用CPU模式")
    NPU_AVAILABLE = False


class AscendInferenceEngine:
    """昇腾310B推理引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.model = None
        self.tokenizer = None
        self.device = None
        self.generation_config = None
        self.model_loaded = False
        
        # 性能统计
        self.stats = {
            'total_requests': 0,
            'total_tokens': 0,
            'total_time': 0.0,
            'avg_latency': 0.0,
            'tokens_per_second': 0.0
        }
        
    async def initialize(self):
        """初始化推理引擎"""
        try:
            logger.info("初始化昇腾推理引擎...")
            
            # 设置设备
            await self._setup_device()
            
            # 加载模型和分词器
            await self._load_model()
            
            # 配置生成参数
            self._setup_generation_config()
            
            # 预热模型
            await self._warmup_model()
            
            self.model_loaded = True
            logger.info("昇腾推理引擎初始化完成")
            
        except Exception as e:
            logger.error(f"推理引擎初始化失败: {e}")
            raise
    
    async def _setup_device(self):
        """设置计算设备"""
        device_config = self.config.get('system', {})
        device_type = device_config.get('device', 'npu')
        device_id = device_config.get('device_id', 0)
        
        if device_type == 'npu' and NPU_AVAILABLE:
            # 检查NPU可用性
            if torch_npu.npu.is_available():
                self.device = f'npu:{device_id}'
                torch_npu.npu.set_device(device_id)
                logger.info(f"使用昇腾NPU设备: {self.device}")
            else:
                logger.warning("NPU不可用，切换到CPU")
                self.device = 'cpu'
        else:
            self.device = 'cpu'
            logger.info("使用CPU设备")
    
    async def _load_model(self):
        """加载模型和分词器"""
        llm_config = self.config.get('llm', {})
        model_path = llm_config.get('model_path')
        model_type = llm_config.get('model_type', 'chatglm2')
        
        if not model_path or not Path(model_path).exists():
            raise FileNotFoundError(f"模型路径不存在: {model_path}")
        
        logger.info(f"加载模型: {model_path}")
        
        # 加载分词器
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_path,
            trust_remote_code=True
        )
        
        # 加载模型
        optimization = self.config.get('optimization', {})
        precision = optimization.get('precision', 'fp16')
        
        # 设置模型加载参数
        model_kwargs = {
            'trust_remote_code': True,
            'device_map': None,  # 手动管理设备
        }
        
        if precision == 'fp16':
            model_kwargs['torch_dtype'] = torch.float16
        elif precision == 'int8':
            model_kwargs['load_in_8bit'] = True
        
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            **model_kwargs
        )
        
        # 移动模型到指定设备
        if 'npu' in self.device:
            self.model = self.model.to(self.device)
            # 昇腾特定优化
            if NPU_AVAILABLE:
                self.model = transfer_to_npu(self.model)
        else:
            self.model = self.model.to(self.device)
        
        # 设置为评估模式
        self.model.eval()
        
        logger.info(f"模型加载完成，设备: {self.device}")
    
    def _setup_generation_config(self):
        """配置生成参数"""
        llm_config = self.config.get('llm', {})
        
        self.generation_config = GenerationConfig(
            max_length=llm_config.get('max_length', 2048),
            temperature=llm_config.get('temperature', 0.7),
            top_p=llm_config.get('top_p', 0.9),
            top_k=llm_config.get('top_k', 50),
            repetition_penalty=llm_config.get('repetition_penalty', 1.1),
            do_sample=True,
            pad_token_id=self.tokenizer.pad_token_id,
            eos_token_id=self.tokenizer.eos_token_id,
        )
    
    async def _warmup_model(self):
        """预热模型"""
        logger.info("预热模型...")
        
        warmup_text = "你好，这是一个测试。"
        try:
            await self.generate_response(warmup_text)
            logger.info("模型预热完成")
        except Exception as e:
            logger.warning(f"模型预热失败: {e}")
    
    async def generate_response(
        self, 
        prompt: str, 
        max_new_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """生成响应"""
        if not self.model_loaded:
            raise RuntimeError("模型未加载")
        
        start_time = time.time()
        
        try:
            # 编码输入
            inputs = self.tokenizer.encode(prompt, return_tensors='pt')
            inputs = inputs.to(self.device)
            
            # 更新生成配置
            gen_config = self.generation_config
            if max_new_tokens:
                gen_config.max_new_tokens = max_new_tokens
            if temperature:
                gen_config.temperature = temperature
            
            # 生成响应
            with torch.no_grad():
                if 'npu' in self.device and NPU_AVAILABLE:
                    # 昇腾NPU推理
                    outputs = self.model.generate(
                        inputs,
                        generation_config=gen_config,
                        **kwargs
                    )
                else:
                    # CPU推理
                    outputs = self.model.generate(
                        inputs,
                        generation_config=gen_config,
                        **kwargs
                    )
            
            # 解码输出
            response = self.tokenizer.decode(
                outputs[0][len(inputs[0]):], 
                skip_special_tokens=True
            )
            
            # 计算统计信息
            end_time = time.time()
            latency = end_time - start_time
            input_tokens = len(inputs[0])
            output_tokens = len(outputs[0]) - input_tokens
            total_tokens = input_tokens + output_tokens
            
            # 更新统计
            self._update_stats(latency, total_tokens)
            
            return {
                'response': response.strip(),
                'input_tokens': input_tokens,
                'output_tokens': output_tokens,
                'total_tokens': total_tokens,
                'latency': latency,
                'tokens_per_second': output_tokens / latency if latency > 0 else 0
            }
            
        except Exception as e:
            logger.error(f"生成响应失败: {e}")
            raise
    
    async def batch_generate(
        self, 
        prompts: List[str], 
        **kwargs
    ) -> List[Dict[str, Any]]:
        """批量生成响应"""
        if not self.model_loaded:
            raise RuntimeError("模型未加载")
        
        optimization = self.config.get('optimization', {})
        batch_size = optimization.get('batch_size', 1)
        
        results = []
        
        # 分批处理
        for i in range(0, len(prompts), batch_size):
            batch_prompts = prompts[i:i + batch_size]
            
            # 并发处理批次内的请求
            tasks = [
                self.generate_response(prompt, **kwargs) 
                for prompt in batch_prompts
            ]
            
            batch_results = await asyncio.gather(*tasks)
            results.extend(batch_results)
        
        return results
    
    def _update_stats(self, latency: float, tokens: int):
        """更新性能统计"""
        self.stats['total_requests'] += 1
        self.stats['total_tokens'] += tokens
        self.stats['total_time'] += latency
        
        # 计算平均值
        self.stats['avg_latency'] = (
            self.stats['total_time'] / self.stats['total_requests']
        )
        self.stats['tokens_per_second'] = (
            self.stats['total_tokens'] / self.stats['total_time']
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        return self.stats.copy()
    
    def get_model_info(self) -> Dict[str, Any]:
        """获取模型信息"""
        if not self.model_loaded:
            return {}
        
        return {
            'model_type': self.config.get('llm', {}).get('model_type'),
            'model_path': self.config.get('llm', {}).get('model_path'),
            'device': self.device,
            'precision': self.config.get('optimization', {}).get('precision'),
            'vocab_size': len(self.tokenizer) if self.tokenizer else 0,
            'max_length': self.generation_config.max_length if self.generation_config else 0
        }
    
    async def shutdown(self):
        """关闭推理引擎"""
        logger.info("关闭推理引擎...")
        
        try:
            # 清理模型
            if self.model:
                del self.model
                self.model = None
            
            # 清理分词器
            if self.tokenizer:
                del self.tokenizer
                self.tokenizer = None
            
            # 清理GPU/NPU缓存
            if 'npu' in str(self.device) and NPU_AVAILABLE:
                torch_npu.npu.empty_cache()
            elif torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            self.model_loaded = False
            logger.info("推理引擎已关闭")
            
        except Exception as e:
            logger.error(f"关闭推理引擎时出错: {e}")


class ModelOptimizer:
    """模型优化器"""
    
    @staticmethod
    def optimize_for_ascend(model, config: Dict[str, Any]):
        """为昇腾平台优化模型"""
        optimization = config.get('optimization', {})
        
        # 启用KV缓存
        if optimization.get('enable_kv_cache', True):
            if hasattr(model.config, 'use_cache'):
                model.config.use_cache = True
        
        # 启用动态shape
        if optimization.get('enable_dynamic_shape', True):
            # 这里可以添加动态shape优化逻辑
            pass
        
        return model
    
    @staticmethod
    def convert_to_onnx(model, tokenizer, output_path: str):
        """转换模型为ONNX格式"""
        # 这里可以添加ONNX转换逻辑
        pass