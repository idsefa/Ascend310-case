import acl
import numpy as np
from typing import List, Tuple, Optional
import yaml
import os
from loguru import logger

class AscendInference:
    """昇腾310B推理引擎类"""
    
    def __init__(self, config_path: str):
        """
        初始化昇腾推理引擎
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self.device_id = self.config['device']['device_id']
        self.context = None
        self.stream = None
        self.model_id = None
        self.model_desc = None
        self.input_dataset = None
        self.output_dataset = None
        
        # 初始化ACL
        self._init_acl()
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
            
    def _init_acl(self):
        """初始化ACL环境"""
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
                
            logger.info(f"ACL环境初始化成功，设备ID: {self.device_id}")
            
        except Exception as e:
            logger.error(f"ACL初始化失败: {e}")
            raise
            
    def load_model(self, model_path: str):
        """加载模型"""
        try:
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"模型文件不存在: {model_path}")
                
            # 加载模型
            self.model_id, ret = acl.mdl.load_from_file(model_path)
            if ret != 0:
                raise RuntimeError(f"模型加载失败，错误码: {ret}")
                
            # 获取模型描述
            self.model_desc = acl.mdl.create_desc()
            ret = acl.mdl.get_desc(self.model_desc, self.model_id)
            if ret != 0:
                raise RuntimeError(f"获取模型描述失败，错误码: {ret}")
                
            logger.info(f"模型加载成功: {model_path}")
            
            # 打印模型信息
            self._print_model_info()
            
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            raise
            
    def _print_model_info(self):
        """打印模型信息"""
        if self.model_desc is None:
            return
            
        # 输入信息
        input_size = acl.mdl.get_num_inputs(self.model_desc)
        logger.info(f"模型输入数量: {input_size}")
        
        for i in range(input_size):
            input_dims = acl.mdl.get_input_dims(self.model_desc, i)
            input_datatype = acl.mdl.get_input_data_type(self.model_desc, i)
            logger.info(f"输入{i}: 维度={input_dims}, 数据类型={input_datatype}")
            
        # 输出信息
        output_size = acl.mdl.get_num_outputs(self.model_desc)
        logger.info(f"模型输出数量: {output_size}")
        
        for i in range(output_size):
            output_dims = acl.mdl.get_output_dims(self.model_desc, i)
            output_datatype = acl.mdl.get_output_data_type(self.model_desc, i)
            logger.info(f"输出{i}: 维度={output_dims}, 数据类型={output_datatype}")
            
    def _create_input_dataset(self, input_data: List[np.ndarray]):
        """创建输入数据集"""
        self.input_dataset = acl.mdl.create_dataset()
        
        for i, data in enumerate(input_data):
            # 获取输入大小
            input_size = acl.mdl.get_input_size_by_index(self.model_desc, i)
            
            # 申请设备内存
            device_ptr, ret = acl.rt.malloc(input_size, acl.rt.ACL_MEM_MALLOC_HUGE_FIRST)
            if ret != 0:
                raise RuntimeError(f"申请设备内存失败，错误码: {ret}")
                
            # 拷贝数据到设备
            ret = acl.rt.memcpy(device_ptr, input_size, data.ctypes.data, data.nbytes, acl.rt.ACL_MEMCPY_HOST_TO_DEVICE)
            if ret != 0:
                raise RuntimeError(f"数据拷贝失败，错误码: {ret}")
                
            # 创建数据缓冲区
            data_buffer = acl.create_data_buffer(device_ptr, input_size)
            
            # 添加到数据集
            ret = acl.mdl.add_dataset_buffer(self.input_dataset, data_buffer)
            if ret != 0:
                raise RuntimeError(f"添加输入数据失败，错误码: {ret}")
                
    def _create_output_dataset(self):
        """创建输出数据集"""
        self.output_dataset = acl.mdl.create_dataset()
        
        output_size = acl.mdl.get_num_outputs(self.model_desc)
        
        for i in range(output_size):
            # 获取输出大小
            output_size_bytes = acl.mdl.get_output_size_by_index(self.model_desc, i)
            
            # 申请设备内存
            device_ptr, ret = acl.rt.malloc(output_size_bytes, acl.rt.ACL_MEM_MALLOC_HUGE_FIRST)
            if ret != 0:
                raise RuntimeError(f"申请输出内存失败，错误码: {ret}")
                
            # 创建数据缓冲区
            data_buffer = acl.create_data_buffer(device_ptr, output_size_bytes)
            
            # 添加到数据集
            ret = acl.mdl.add_dataset_buffer(self.output_dataset, data_buffer)
            if ret != 0:
                raise RuntimeError(f"添加输出数据失败，错误码: {ret}")
                
    def inference(self, input_data: List[np.ndarray]) -> List[np.ndarray]:
        """执行推理"""
        try:
            # 创建输入数据集
            self._create_input_dataset(input_data)
            
            # 创建输出数据集
            self._create_output_dataset()
            
            # 执行推理
            ret = acl.mdl.execute(self.model_id, self.input_dataset, self.output_dataset)
            if ret != 0:
                raise RuntimeError(f"模型推理失败，错误码: {ret}")
                
            # 获取输出结果
            outputs = self._get_output_data()
            
            # 清理资源
            self._cleanup_datasets()
            
            return outputs
            
        except Exception as e:
            logger.error(f"推理执行失败: {e}")
            self._cleanup_datasets()
            raise
            
    def _get_output_data(self) -> List[np.ndarray]:
        """获取输出数据"""
        outputs = []
        output_size = acl.mdl.get_num_outputs(self.model_desc)
        
        for i in range(output_size):
            # 获取输出缓冲区
            data_buffer = acl.mdl.get_dataset_buffer(self.output_dataset, i)
            device_ptr = acl.get_data_buffer_addr(data_buffer)
            size = acl.get_data_buffer_size(data_buffer)
            
            # 申请主机内存
            host_ptr = acl.rt.malloc_host(size)
            
            # 拷贝数据到主机
            ret = acl.rt.memcpy(host_ptr, size, device_ptr, size, acl.rt.ACL_MEMCPY_DEVICE_TO_HOST)
            if ret != 0:
                raise RuntimeError(f"输出数据拷贝失败，错误码: {ret}")
                
            # 转换为numpy数组
            output_dims = acl.mdl.get_output_dims(self.model_desc, i)
            output_shape = tuple(output_dims['dims'][:output_dims['dimCount']])
            
            # 根据数据类型创建numpy数组
            output_datatype = acl.mdl.get_output_data_type(self.model_desc, i)
            if output_datatype == acl.ACL_FLOAT:
                dtype = np.float32
            elif output_datatype == acl.ACL_FLOAT16:
                dtype = np.float16
            else:
                dtype = np.float32
                
            output_array = np.frombuffer(acl.util.ptr_to_bytes(host_ptr, size), dtype=dtype).reshape(output_shape)
            outputs.append(output_array.copy())
            
            # 释放主机内存
            acl.rt.free_host(host_ptr)
            
        return outputs
        
    def _cleanup_datasets(self):
        """清理数据集资源"""
        if self.input_dataset:
            # 释放输入数据集内存
            dataset_size = acl.mdl.get_dataset_num_buffers(self.input_dataset)
            for i in range(dataset_size):
                data_buffer = acl.mdl.get_dataset_buffer(self.input_dataset, i)
                device_ptr = acl.get_data_buffer_addr(data_buffer)
                acl.rt.free(device_ptr)
                acl.destroy_data_buffer(data_buffer)
            acl.mdl.destroy_dataset(self.input_dataset)
            self.input_dataset = None
            
        if self.output_dataset:
            # 释放输出数据集内存
            dataset_size = acl.mdl.get_dataset_num_buffers(self.output_dataset)
            for i in range(dataset_size):
                data_buffer = acl.mdl.get_dataset_buffer(self.output_dataset, i)
                device_ptr = acl.get_data_buffer_addr(data_buffer)
                acl.rt.free(device_ptr)
                acl.destroy_data_buffer(data_buffer)
            acl.mdl.destroy_dataset(self.output_dataset)
            self.output_dataset = None
            
    def __del__(self):
        """析构函数，清理资源"""
        self.cleanup()
        
    def cleanup(self):
        """清理所有资源"""
        try:
            # 清理数据集
            self._cleanup_datasets()
            
            # 卸载模型
            if self.model_id is not None:
                acl.mdl.unload(self.model_id)
                self.model_id = None
                
            # 销毁模型描述
            if self.model_desc is not None:
                acl.mdl.destroy_desc(self.model_desc)
                self.model_desc = None
                
            # 销毁流
            if self.stream is not None:
                acl.rt.destroy_stream(self.stream)
                self.stream = None
                
            # 销毁上下文
            if self.context is not None:
                acl.rt.destroy_context(self.context)
                self.context = None
                
            # 重置设备
            acl.rt.reset_device(self.device_id)
            
            # 终止ACL
            acl.finalize()
            
            logger.info("昇腾推理引擎资源清理完成")
            
        except Exception as e:
            logger.error(f"资源清理失败: {e}")