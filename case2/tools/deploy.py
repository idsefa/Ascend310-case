#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B部署脚本

自动化部署目标跟踪系统到昇腾310B设备
"""

import os
import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional
import logging
import yaml

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

class AscendDeployer:
    """
    昇腾310B部署器
    
    负责将目标跟踪系统部署到昇腾310B设备
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化部署器
        
        Args:
            config: 部署配置
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # 部署路径
        self.source_dir = Path(config.get('source_dir', project_root))
        self.target_dir = Path(config.get('target_dir', '/opt/ascend_tracking'))
        self.models_dir = self.target_dir / 'models'
        self.config_dir = self.target_dir / 'config'
        self.logs_dir = self.target_dir / 'logs'
        
        # 昇腾工具路径
        self.atc_tool = config.get('atc_tool', '/usr/local/Ascend/atc/bin/atc')
        self.acl_lib = config.get('acl_lib', '/usr/local/Ascend/acllib')
        
    def check_environment(self) -> bool:
        """
        检查部署环境
        
        Returns:
            环境是否满足要求
        """
        self.logger.info("检查部署环境")
        
        # 检查昇腾驱动
        try:
            result = subprocess.run(['npu-smi', 'info'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                self.logger.error("昇腾NPU设备未检测到")
                return False
            self.logger.info("昇腾NPU设备检测正常")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self.logger.error("npu-smi命令不可用")
            return False
            
        # 检查ATC工具
        if not os.path.exists(self.atc_tool):
            self.logger.error(f"ATC工具未找到: {self.atc_tool}")
            return False
        self.logger.info("ATC工具检测正常")
        
        # 检查ACL库
        if not os.path.exists(self.acl_lib):
            self.logger.error(f"ACL库未找到: {self.acl_lib}")
            return False
        self.logger.info("ACL库检测正常")
        
        # 检查Python依赖
        required_packages = ['opencv-python', 'numpy', 'scipy', 'pyyaml']
        for package in required_packages:
            try:
                __import__(package.replace('-', '_'))
            except ImportError:
                self.logger.error(f"Python包未安装: {package}")
                return False
        self.logger.info("Python依赖检测正常")
        
        return True
        
    def create_directories(self) -> bool:
        """
        创建部署目录结构
        
        Returns:
            是否创建成功
        """
        self.logger.info("创建部署目录结构")
        
        try:
            directories = [
                self.target_dir,
                self.models_dir,
                self.config_dir,
                self.logs_dir,
                self.target_dir / 'src',
                self.target_dir / 'tools',
                self.target_dir / 'data'
            ]
            
            for directory in directories:
                directory.mkdir(parents=True, exist_ok=True)
                self.logger.debug(f"创建目录: {directory}")
                
            self.logger.info("目录结构创建完成")
            return True
            
        except Exception as e:
            self.logger.error(f"目录创建失败: {e}")
            return False
            
    def copy_source_code(self) -> bool:
        """
        复制源代码
        
        Returns:
            是否复制成功
        """
        self.logger.info("复制源代码")
        
        try:
            # 复制源代码目录
            src_source = self.source_dir / 'src'
            src_target = self.target_dir / 'src'
            
            if src_source.exists():
                if src_target.exists():
                    shutil.rmtree(src_target)
                shutil.copytree(src_source, src_target)
                self.logger.info("源代码复制完成")
            else:
                self.logger.error(f"源代码目录不存在: {src_source}")
                return False
                
            # 复制工具脚本
            tools_source = self.source_dir / 'tools'
            tools_target = self.target_dir / 'tools'
            
            if tools_source.exists():
                if tools_target.exists():
                    shutil.rmtree(tools_target)
                shutil.copytree(tools_source, tools_target)
                self.logger.info("工具脚本复制完成")
                
            # 复制主程序
            main_files = ['main.py', 'demo.py']
            for main_file in main_files:
                source_file = self.source_dir / main_file
                target_file = self.target_dir / main_file
                
                if source_file.exists():
                    shutil.copy2(source_file, target_file)
                    self.logger.debug(f"复制文件: {main_file}")
                    
            # 复制配置文件
            config_files = ['requirements.txt', 'README.md']
            for config_file in config_files:
                source_file = self.source_dir / config_file
                target_file = self.target_dir / config_file
                
                if source_file.exists():
                    shutil.copy2(source_file, target_file)
                    self.logger.debug(f"复制文件: {config_file}")
                    
            return True
            
        except Exception as e:
            self.logger.error(f"源代码复制失败: {e}")
            return False
            
    def convert_models(self) -> bool:
        """
        转换模型为昇腾格式
        
        Returns:
            是否转换成功
        """
        self.logger.info("转换模型为昇腾格式")
        
        models_config = self.config.get('models', {})
        
        for model_name, model_info in models_config.items():
            self.logger.info(f"转换模型: {model_name}")
            
            source_path = model_info.get('source_path')
            if not source_path or not os.path.exists(source_path):
                self.logger.warning(f"模型文件不存在: {source_path}")
                continue
                
            target_path = self.models_dir / f"{model_name}.om"
            
            # 构建ATC转换命令
            atc_cmd = [
                self.atc_tool,
                '--model', source_path,
                '--framework', model_info.get('framework', '5'),  # ONNX
                '--output', str(target_path.with_suffix('')),
                '--soc_version', model_info.get('soc_version', 'Ascend310B1'),
                '--input_shape', model_info.get('input_shape', '1,3,640,640'),
                '--log', 'error'
            ]
            
            # 添加可选参数
            if 'precision_mode' in model_info:
                atc_cmd.extend(['--precision_mode', model_info['precision_mode']])
                
            if 'op_select_implmode' in model_info:
                atc_cmd.extend(['--op_select_implmode', model_info['op_select_implmode']])
                
            try:
                self.logger.debug(f"执行ATC命令: {' '.join(atc_cmd)}")
                result = subprocess.run(atc_cmd, capture_output=True, text=True, timeout=300)
                
                if result.returncode == 0:
                    self.logger.info(f"模型转换成功: {model_name}")
                else:
                    self.logger.error(f"模型转换失败: {model_name}")
                    self.logger.error(f"错误信息: {result.stderr}")
                    return False
                    
            except subprocess.TimeoutExpired:
                self.logger.error(f"模型转换超时: {model_name}")
                return False
            except Exception as e:
                self.logger.error(f"模型转换异常: {model_name}, {e}")
                return False
                
        self.logger.info("模型转换完成")
        return True
        
    def create_config_files(self) -> bool:
        """
        创建配置文件
        
        Returns:
            是否创建成功
        """
        self.logger.info("创建配置文件")
        
        try:
            # 检测配置
            detection_config = {
                'model_path': str(self.models_dir / 'ssd_mobilenet.om'),
                'input_size': [640, 640],
                'confidence_threshold': 0.5,
                'nms_threshold': 0.4,
                'class_names': [
                    'person', 'bicycle', 'car', 'motorcycle', 'airplane',
                    'bus', 'train', 'truck', 'boat', 'traffic_light'
                ],
                'device_id': 0,
                'batch_size': 1
            }
            
            with open(self.config_dir / 'detection_config.yaml', 'w') as f:
                yaml.dump(detection_config, f, default_flow_style=False)
                
            # 跟踪配置
            tracking_config = {
                'model_path': str(self.models_dir / 'deep_sort.om'),
                'max_age': 30,
                'min_hits': 3,
                'iou_threshold': 0.3,
                'max_distance': 0.2,
                'feature_dim': 512,
                'device_id': 0
            }
            
            with open(self.config_dir / 'tracking_config.yaml', 'w') as f:
                yaml.dump(tracking_config, f, default_flow_style=False)
                
            # 系统配置
            system_config = {
                'video': {
                    'input_source': 0,  # 摄像头
                    'output_path': str(self.target_dir / 'output.mp4'),
                    'fps': 30,
                    'resolution': [1280, 720]
                },
                'display': {
                    'show_window': True,
                    'save_video': False,
                    'draw_tracks': True,
                    'draw_detections': True
                },
                'performance': {
                    'enable_monitoring': True,
                    'log_interval': 100,
                    'save_stats': True
                },
                'logging': {
                    'level': 'INFO',
                    'file': str(self.logs_dir / 'system.log'),
                    'max_size': '10MB',
                    'backup_count': 5
                }
            }
            
            with open(self.config_dir / 'system_config.yaml', 'w') as f:
                yaml.dump(system_config, f, default_flow_style=False)
                
            # 昇腾配置
            ascend_config = {
                'device_id': 0,
                'precision': 'FP16',
                'memory_pool_size': '2GB',
                'op_select_implmode': 'high_performance',
                'optypelist_for_implmode': 'Gelu',
                'auto_tune_mode': 'RL,GA'
            }
            
            with open(self.config_dir / 'ascend_config.yaml', 'w') as f:
                yaml.dump(ascend_config, f, default_flow_style=False)
                
            self.logger.info("配置文件创建完成")
            return True
            
        except Exception as e:
            self.logger.error(f"配置文件创建失败: {e}")
            return False
            
    def install_dependencies(self) -> bool:
        """
        安装Python依赖
        
        Returns:
            是否安装成功
        """
        self.logger.info("安装Python依赖")
        
        requirements_file = self.target_dir / 'requirements.txt'
        
        if not requirements_file.exists():
            self.logger.warning("requirements.txt文件不存在")
            return True
            
        try:
            cmd = [sys.executable, '-m', 'pip', 'install', '-r', str(requirements_file)]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                self.logger.info("依赖安装成功")
                return True
            else:
                self.logger.error(f"依赖安装失败: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            self.logger.error("依赖安装超时")
            return False
        except Exception as e:
            self.logger.error(f"依赖安装异常: {e}")
            return False
            
    def create_service_script(self) -> bool:
        """
        创建系统服务脚本
        
        Returns:
            是否创建成功
        """
        self.logger.info("创建系统服务脚本")
        
        try:
            # 启动脚本
            start_script = f"""#!/bin/bash
# 昇腾310B目标跟踪系统启动脚本

cd {self.target_dir}

# 设置环境变量
export PYTHONPATH={self.target_dir}:$PYTHONPATH
export LD_LIBRARY_PATH={self.acl_lib}/lib64:$LD_LIBRARY_PATH

# 启动系统
python3 main.py --config config/system_config.yaml "$@"
"""
            
            start_script_path = self.target_dir / 'start.sh'
            with open(start_script_path, 'w') as f:
                f.write(start_script)
            os.chmod(start_script_path, 0o755)
            
            # 停止脚本
            stop_script = f"""#!/bin/bash
# 昇腾310B目标跟踪系统停止脚本

# 查找并终止进程
pkill -f "python3 main.py"

echo "系统已停止"
"""
            
            stop_script_path = self.target_dir / 'stop.sh'
            with open(stop_script_path, 'w') as f:
                f.write(stop_script)
            os.chmod(stop_script_path, 0o755)
            
            # 状态检查脚本
            status_script = f"""#!/bin/bash
# 昇腾310B目标跟踪系统状态检查脚本

if pgrep -f "python3 main.py" > /dev/null; then
    echo "系统正在运行"
    echo "进程信息:"
    ps aux | grep "python3 main.py" | grep -v grep
else
    echo "系统未运行"
fi

# 检查设备状态
echo "\n昇腾设备状态:"
npu-smi info
"""
            
            status_script_path = self.target_dir / 'status.sh'
            with open(status_script_path, 'w') as f:
                f.write(status_script)
            os.chmod(status_script_path, 0o755)
            
            self.logger.info("服务脚本创建完成")
            return True
            
        except Exception as e:
            self.logger.error(f"服务脚本创建失败: {e}")
            return False
            
    def test_deployment(self) -> bool:
        """
        测试部署
        
        Returns:
            测试是否通过
        """
        self.logger.info("测试部署")
        
        try:
            # 测试导入
            test_script = f"""
import sys
sys.path.insert(0, '{self.target_dir}')

try:
    from src.detection.ssd_detector import SSDDetector
    from src.tracking.deepsort_tracker import DeepSORTTracker
    from src.utils.ascend_optimizer import AscendOptimizer
    print('模块导入成功')
except ImportError as e:
    print(f'模块导入失败: {{e}}')
    sys.exit(1)
"""
            
            result = subprocess.run([sys.executable, '-c', test_script], 
                                  capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                self.logger.info("模块导入测试通过")
            else:
                self.logger.error(f"模块导入测试失败: {result.stderr}")
                return False
                
            # 测试配置文件
            config_files = [
                'detection_config.yaml',
                'tracking_config.yaml', 
                'system_config.yaml',
                'ascend_config.yaml'
            ]
            
            for config_file in config_files:
                config_path = self.config_dir / config_file
                if not config_path.exists():
                    self.logger.error(f"配置文件不存在: {config_file}")
                    return False
                    
                try:
                    with open(config_path, 'r') as f:
                        yaml.safe_load(f)
                    self.logger.debug(f"配置文件有效: {config_file}")
                except yaml.YAMLError as e:
                    self.logger.error(f"配置文件格式错误: {config_file}, {e}")
                    return False
                    
            self.logger.info("部署测试通过")
            return True
            
        except Exception as e:
            self.logger.error(f"部署测试失败: {e}")
            return False
            
    def deploy(self) -> bool:
        """
        执行完整部署流程
        
        Returns:
            部署是否成功
        """
        self.logger.info("开始部署昇腾310B目标跟踪系统")
        
        steps = [
            ("检查环境", self.check_environment),
            ("创建目录", self.create_directories),
            ("复制源代码", self.copy_source_code),
            ("转换模型", self.convert_models),
            ("创建配置", self.create_config_files),
            ("安装依赖", self.install_dependencies),
            ("创建服务脚本", self.create_service_script),
            ("测试部署", self.test_deployment)
        ]
        
        for step_name, step_func in steps:
            self.logger.info(f"执行步骤: {step_name}")
            
            if not step_func():
                self.logger.error(f"步骤失败: {step_name}")
                return False
                
            self.logger.info(f"步骤完成: {step_name}")
            
        self.logger.info("部署完成")
        return True
        
    def generate_deployment_report(self) -> str:
        """
        生成部署报告
        
        Returns:
            部署报告内容
        """
        report = f"""
昇腾310B目标跟踪系统部署报告
{'='*50}

部署路径: {self.target_dir}
模型路径: {self.models_dir}
配置路径: {self.config_dir}
日志路径: {self.logs_dir}

部署文件:
{'-'*30}
"""
        
        # 列出部署的文件
        if self.target_dir.exists():
            for root, dirs, files in os.walk(self.target_dir):
                level = root.replace(str(self.target_dir), '').count(os.sep)
                indent = ' ' * 2 * level
                report += f"{indent}{os.path.basename(root)}/\n"
                subindent = ' ' * 2 * (level + 1)
                for file in files:
                    report += f"{subindent}{file}\n"
                    
        report += f"""

使用说明:
{'-'*30}
1. 启动系统: {self.target_dir}/start.sh
2. 停止系统: {self.target_dir}/stop.sh
3. 查看状态: {self.target_dir}/status.sh
4. 查看日志: tail -f {self.logs_dir}/system.log

配置文件:
{'-'*30}
- 检测配置: {self.config_dir}/detection_config.yaml
- 跟踪配置: {self.config_dir}/tracking_config.yaml
- 系统配置: {self.config_dir}/system_config.yaml
- 昇腾配置: {self.config_dir}/ascend_config.yaml
"""
        
        return report
        
def create_deployment_config() -> Dict[str, Any]:
    """
    创建部署配置
    
    Returns:
        部署配置
    """
    return {
        'source_dir': str(project_root),
        'target_dir': '/opt/ascend_tracking',
        'atc_tool': '/usr/local/Ascend/atc/bin/atc',
        'acl_lib': '/usr/local/Ascend/acllib',
        'models': {
            'ssd_mobilenet': {
                'source_path': 'models/ssd_mobilenet_v2.onnx',
                'framework': '5',  # ONNX
                'soc_version': 'Ascend310B1',
                'input_shape': '1,3,640,640',
                'precision_mode': 'allow_fp32_to_fp16'
            },
            'deep_sort': {
                'source_path': 'models/deep_sort_feature.onnx',
                'framework': '5',  # ONNX
                'soc_version': 'Ascend310B1', 
                'input_shape': '1,3,128,64',
                'precision_mode': 'allow_fp32_to_fp16'
            }
        }
    }
    
def parse_arguments():
    """
    解析命令行参数
    """
    parser = argparse.ArgumentParser(
        description='昇腾310B部署脚本'
    )
    
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='部署配置文件路径'
    )
    
    parser.add_argument(
        '--target-dir', '-t',
        type=str,
        default='/opt/ascend_tracking',
        help='部署目标目录'
    )
    
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='日志级别'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='仅检查环境，不执行实际部署'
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
    
    try:
        # 加载配置
        if args.config and os.path.exists(args.config):
            with open(args.config, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
        else:
            config = create_deployment_config()
            
        # 更新目标目录
        config['target_dir'] = args.target_dir
        
        # 创建部署器
        deployer = AscendDeployer(config)
        
        if args.dry_run:
            # 仅检查环境
            print("执行环境检查...")
            if deployer.check_environment():
                print("环境检查通过")
                return 0
            else:
                print("环境检查失败")
                return 1
        else:
            # 执行完整部署
            print("开始部署...")
            if deployer.deploy():
                print("部署成功")
                
                # 生成报告
                report = deployer.generate_deployment_report()
                report_path = Path(args.target_dir) / 'deployment_report.txt'
                with open(report_path, 'w', encoding='utf-8') as f:
                    f.write(report)
                    
                print(f"部署报告已保存到: {report_path}")
                return 0
            else:
                print("部署失败")
                return 1
                
    except Exception as e:
        print(f"部署异常: {e}")
        return 1
        
if __name__ == '__main__':
    sys.exit(main())