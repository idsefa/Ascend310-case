#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B模型转换和部署工具

支持将ONNX、PyTorch、TensorFlow模型转换为昇腾310B可用的OM模型
"""

import os
import sys
import argparse
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
import subprocess
import shutil

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

class ModelConverter:
    """
    模型转换器
    
    支持多种深度学习框架模型转换为昇腾OM格式
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化模型转换器
        
        Args:
            config: 转换配置
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # 支持的模型格式
        self.supported_formats = {
            '.onnx': 'onnx',
            '.pth': 'pytorch',
            '.pt': 'pytorch',
            '.pb': 'tensorflow',
            '.tflite': 'tensorflow_lite',
            '.caffemodel': 'caffe'
        }
        
        # 转换工具路径
        self.atc_path = self._find_atc_tool()
        
    def _find_atc_tool(self) -> Optional[str]:
        """
        查找ATC转换工具
        
        Returns:
            ATC工具路径
        """
        # 常见的ATC工具路径
        possible_paths = [
            '/usr/local/Ascend/atc/bin/atc',
            '/opt/npu/atc/bin/atc',
            'atc'  # 系统PATH中
        ]
        
        for path in possible_paths:
            if shutil.which(path):
                return path
                
        return None
        
    def detect_model_format(self, model_path: str) -> str:
        """
        检测模型格式
        
        Args:
            model_path: 模型文件路径
            
        Returns:
            模型格式
        """
        suffix = Path(model_path).suffix.lower()
        return self.supported_formats.get(suffix, 'unknown')
        
    def convert_onnx_to_om(self, onnx_path: str, om_path: str, 
                          input_shape: List[int], **kwargs) -> bool:
        """
        转换ONNX模型到OM格式
        
        Args:
            onnx_path: ONNX模型路径
            om_path: 输出OM模型路径
            input_shape: 输入形状 [N, C, H, W]
            **kwargs: 其他转换参数
            
        Returns:
            是否转换成功
        """
        if not self.atc_path:
            self.logger.error("未找到ATC转换工具")
            return False
            
        try:
            # 构建ATC命令
            cmd = [
                self.atc_path,
                '--model', onnx_path,
                '--framework', '5',  # ONNX框架ID
                '--output', om_path.replace('.om', ''),
                '--input_format', 'NCHW',
                '--input_shape', f"input:{','.join(map(str, input_shape))}",
                '--log', 'error',
                '--soc_version', 'Ascend310B1'
            ]
            
            # 添加可选参数
            if 'precision_mode' in kwargs:
                cmd.extend(['--precision_mode', kwargs['precision_mode']])
            else:
                cmd.extend(['--precision_mode', 'allow_fp32_to_fp16'])
                
            if 'op_select_implmode' in kwargs:
                cmd.extend(['--op_select_implmode', kwargs['op_select_implmode']])
            else:
                cmd.extend(['--op_select_implmode', 'high_performance'])
                
            if 'optypelist_for_implmode' in kwargs:
                cmd.extend(['--optypelist_for_implmode', kwargs['optypelist_for_implmode']])
                
            if 'auto_tune_mode' in kwargs:
                cmd.extend(['--auto_tune_mode', kwargs['auto_tune_mode']])
                
            # 执行转换
            self.logger.info(f"开始转换ONNX模型: {onnx_path}")
            self.logger.info(f"转换命令: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5分钟超时
            )
            
            if result.returncode == 0:
                self.logger.info(f"模型转换成功: {om_path}")
                return True
            else:
                self.logger.error(f"模型转换失败: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            self.logger.error("模型转换超时")
            return False
        except Exception as e:
            self.logger.error(f"模型转换异常: {e}")
            return False
            
    def convert_pytorch_to_om(self, pytorch_path: str, om_path: str,
                             input_shape: List[int], **kwargs) -> bool:
        """
        转换PyTorch模型到OM格式
        
        Args:
            pytorch_path: PyTorch模型路径
            om_path: 输出OM模型路径
            input_shape: 输入形状
            **kwargs: 其他转换参数
            
        Returns:
            是否转换成功
        """
        try:
            # 首先将PyTorch模型转换为ONNX
            onnx_path = pytorch_path.replace('.pth', '.onnx').replace('.pt', '.onnx')
            
            if not self._pytorch_to_onnx(pytorch_path, onnx_path, input_shape, **kwargs):
                return False
                
            # 然后转换ONNX到OM
            return self.convert_onnx_to_om(onnx_path, om_path, input_shape, **kwargs)
            
        except Exception as e:
            self.logger.error(f"PyTorch模型转换失败: {e}")
            return False
            
    def _pytorch_to_onnx(self, pytorch_path: str, onnx_path: str,
                        input_shape: List[int], **kwargs) -> bool:
        """
        将PyTorch模型转换为ONNX
        
        Args:
            pytorch_path: PyTorch模型路径
            onnx_path: ONNX输出路径
            input_shape: 输入形状
            **kwargs: 其他参数
            
        Returns:
            是否转换成功
        """
        try:
            import torch
            import torch.onnx
            
            # 加载PyTorch模型
            model = torch.load(pytorch_path, map_location='cpu')
            model.eval()
            
            # 创建示例输入
            dummy_input = torch.randn(*input_shape)
            
            # 转换为ONNX
            torch.onnx.export(
                model,
                dummy_input,
                onnx_path,
                export_params=True,
                opset_version=kwargs.get('opset_version', 11),
                do_constant_folding=True,
                input_names=['input'],
                output_names=['output'],
                dynamic_axes=kwargs.get('dynamic_axes', {})
            )
            
            self.logger.info(f"PyTorch转ONNX成功: {onnx_path}")
            return True
            
        except ImportError:
            self.logger.error("PyTorch未安装，无法转换PyTorch模型")
            return False
        except Exception as e:
            self.logger.error(f"PyTorch转ONNX失败: {e}")
            return False
            
    def convert_tensorflow_to_om(self, tf_path: str, om_path: str,
                                input_shape: List[int], **kwargs) -> bool:
        """
        转换TensorFlow模型到OM格式
        
        Args:
            tf_path: TensorFlow模型路径
            om_path: 输出OM模型路径
            input_shape: 输入形状
            **kwargs: 其他转换参数
            
        Returns:
            是否转换成功
        """
        if not self.atc_path:
            self.logger.error("未找到ATC转换工具")
            return False
            
        try:
            # 构建ATC命令
            cmd = [
                self.atc_path,
                '--model', tf_path,
                '--framework', '3',  # TensorFlow框架ID
                '--output', om_path.replace('.om', ''),
                '--input_format', 'NHWC',
                '--input_shape', f"input:{','.join(map(str, input_shape))}",
                '--log', 'error',
                '--soc_version', 'Ascend310B1'
            ]
            
            # 添加TensorFlow特定参数
            if 'input_fp16_nodes' in kwargs:
                cmd.extend(['--input_fp16_nodes', kwargs['input_fp16_nodes']])
                
            if 'output_fp16_nodes' in kwargs:
                cmd.extend(['--output_fp16_nodes', kwargs['output_fp16_nodes']])
                
            # 执行转换
            self.logger.info(f"开始转换TensorFlow模型: {tf_path}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode == 0:
                self.logger.info(f"模型转换成功: {om_path}")
                return True
            else:
                self.logger.error(f"模型转换失败: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.error(f"TensorFlow模型转换失败: {e}")
            return False
            
    def convert_model(self, input_path: str, output_path: str,
                     input_shape: List[int], **kwargs) -> bool:
        """
        自动检测并转换模型
        
        Args:
            input_path: 输入模型路径
            output_path: 输出OM模型路径
            input_shape: 输入形状
            **kwargs: 其他转换参数
            
        Returns:
            是否转换成功
        """
        if not os.path.exists(input_path):
            self.logger.error(f"输入模型文件不存在: {input_path}")
            return False
            
        # 检测模型格式
        model_format = self.detect_model_format(input_path)
        
        if model_format == 'unknown':
            self.logger.error(f"不支持的模型格式: {input_path}")
            return False
            
        # 确保输出目录存在
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # 根据格式选择转换方法
        if model_format == 'onnx':
            return self.convert_onnx_to_om(input_path, output_path, input_shape, **kwargs)
        elif model_format == 'pytorch':
            return self.convert_pytorch_to_om(input_path, output_path, input_shape, **kwargs)
        elif model_format == 'tensorflow':
            return self.convert_tensorflow_to_om(input_path, output_path, input_shape, **kwargs)
        else:
            self.logger.error(f"暂不支持 {model_format} 格式的转换")
            return False
            
    def validate_om_model(self, om_path: str) -> Dict[str, Any]:
        """
        验证OM模型
        
        Args:
            om_path: OM模型路径
            
        Returns:
            验证结果
        """
        if not os.path.exists(om_path):
            return {'valid': False, 'error': '模型文件不存在'}
            
        try:
            # 获取模型信息
            info = self._get_om_model_info(om_path)
            
            # 基本验证
            if info['file_size'] == 0:
                return {'valid': False, 'error': '模型文件为空'}
                
            return {
                'valid': True,
                'info': info,
                'recommendations': self._get_optimization_recommendations(info)
            }
            
        except Exception as e:
            return {'valid': False, 'error': str(e)}
            
    def _get_om_model_info(self, om_path: str) -> Dict[str, Any]:
        """
        获取OM模型信息
        
        Args:
            om_path: OM模型路径
            
        Returns:
            模型信息
        """
        stat = os.stat(om_path)
        
        return {
            'file_path': om_path,
            'file_size': stat.st_size,
            'file_size_mb': stat.st_size / (1024 * 1024),
            'created_time': stat.st_ctime,
            'modified_time': stat.st_mtime
        }
        
    def _get_optimization_recommendations(self, model_info: Dict[str, Any]) -> List[str]:
        """
        获取优化建议
        
        Args:
            model_info: 模型信息
            
        Returns:
            优化建议列表
        """
        recommendations = []
        
        # 文件大小建议
        size_mb = model_info.get('file_size_mb', 0)
        if size_mb > 100:
            recommendations.append("模型文件较大，建议启用权重压缩")
        elif size_mb < 1:
            recommendations.append("模型文件较小，可能存在精度损失")
            
        return recommendations
        
    def create_deployment_config(self, om_path: str, config_path: str,
                               input_shape: List[int], **kwargs) -> bool:
        """
        创建部署配置文件
        
        Args:
            om_path: OM模型路径
            config_path: 配置文件输出路径
            input_shape: 输入形状
            **kwargs: 其他配置参数
            
        Returns:
            是否创建成功
        """
        try:
            config = {
                'model': {
                    'path': om_path,
                    'input_shape': input_shape,
                    'input_format': kwargs.get('input_format', 'NCHW'),
                    'output_format': kwargs.get('output_format', 'NCHW')
                },
                'device': {
                    'device_id': kwargs.get('device_id', 0),
                    'precision': kwargs.get('precision', 'FP16'),
                    'batch_size': kwargs.get('batch_size', 1)
                },
                'preprocessing': {
                    'mean': kwargs.get('mean', [0.485, 0.456, 0.406]),
                    'std': kwargs.get('std', [0.229, 0.224, 0.225]),
                    'bgr_to_rgb': kwargs.get('bgr_to_rgb', True)
                },
                'postprocessing': {
                    'confidence_threshold': kwargs.get('confidence_threshold', 0.5),
                    'nms_threshold': kwargs.get('nms_threshold', 0.4),
                    'max_detections': kwargs.get('max_detections', 100)
                }
            }
            
            # 确保目录存在
            Path(config_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 写入配置文件
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
                
            self.logger.info(f"部署配置文件已创建: {config_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"创建部署配置失败: {e}")
            return False
            
def parse_arguments():
    """
    解析命令行参数
    """
    parser = argparse.ArgumentParser(
        description='昇腾310B模型转换工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python model_converter.py --input model.onnx --output model.om --shape 1,3,300,300
  python model_converter.py --input model.pth --output model.om --shape 1,3,224,224 --precision FP16
        """
    )
    
    parser.add_argument(
        '--input', '-i',
        type=str,
        required=True,
        help='输入模型文件路径'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        required=True,
        help='输出OM模型文件路径'
    )
    
    parser.add_argument(
        '--shape', '-s',
        type=str,
        required=True,
        help='输入形状，格式: N,C,H,W'
    )
    
    parser.add_argument(
        '--precision',
        choices=['FP32', 'FP16', 'INT8'],
        default='FP16',
        help='模型精度 (默认: FP16)'
    )
    
    parser.add_argument(
        '--config',
        type=str,
        help='生成部署配置文件路径'
    )
    
    parser.add_argument(
        '--validate',
        action='store_true',
        help='验证转换后的模型'
    )
    
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='日志级别 (默认: INFO)'
    )
    
    return parser.parse_args()
    
def main():
    """
    主函数
    """
    args = parse_arguments()
    
    # 设置日志
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 解析输入形状
    try:
        input_shape = [int(x) for x in args.shape.split(',')]
    except ValueError:
        print(f"错误: 无效的输入形状格式: {args.shape}")
        return 1
        
    # 创建转换器
    converter = ModelConverter()
    
    # 转换参数
    convert_kwargs = {
        'precision_mode': 'allow_fp32_to_fp16' if args.precision == 'FP16' else 'force_fp32',
        'op_select_implmode': 'high_performance'
    }
    
    try:
        # 执行转换
        success = converter.convert_model(
            args.input,
            args.output,
            input_shape,
            **convert_kwargs
        )
        
        if not success:
            print("模型转换失败")
            return 1
            
        print(f"模型转换成功: {args.output}")
        
        # 验证模型
        if args.validate:
            validation_result = converter.validate_om_model(args.output)
            if validation_result['valid']:
                print("模型验证通过")
                if validation_result.get('recommendations'):
                    print("优化建议:")
                    for rec in validation_result['recommendations']:
                        print(f"  - {rec}")
            else:
                print(f"模型验证失败: {validation_result['error']}")
                
        # 生成配置文件
        if args.config:
            config_kwargs = {
                'precision': args.precision,
                'input_format': 'NCHW',
                'output_format': 'NCHW'
            }
            
            converter.create_deployment_config(
                args.output,
                args.config,
                input_shape,
                **config_kwargs
            )
            
        return 0
        
    except Exception as e:
        print(f"转换过程中发生错误: {e}")
        return 1
        
if __name__ == '__main__':
    sys.exit(main())