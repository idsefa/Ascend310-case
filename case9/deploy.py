#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能聊天机器人部署脚本

提供自动化部署、环境检查、服务管理等功能。
支持开发环境、测试环境和生产环境的部署。

作者: AI Assistant
版本: 1.0.0
创建时间: 2024
"""

import os
import sys
import subprocess
import shutil
import argparse
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from loguru import logger


class DeploymentManager:
    """
    部署管理器
    
    负责管理聊天机器人的部署流程，包括：
    - 环境检查和准备
    - 依赖安装
    - 配置文件生成
    - 服务启动和停止
    - 性能优化
    - 健康检查
    """
    
    def __init__(self, project_root: str = None):
        """
        初始化部署管理器
        
        Args:
            project_root: 项目根目录路径
        """
        self.project_root = Path(project_root or Path(__file__).parent)
        self.config_dir = self.project_root / "config"
        self.logs_dir = self.project_root / "logs"
        self.models_dir = self.project_root / "models"
        self.data_dir = self.project_root / "data"
        
        # 确保目录存在
        self._ensure_directories()
        
        # 设置日志
        self._setup_logging()
        
        logger.info(f"部署管理器初始化完成，项目根目录: {self.project_root}")
    
    def _ensure_directories(self):
        """
        确保必要的目录存在
        """
        directories = [
            self.config_dir,
            self.logs_dir,
            self.models_dir,
            self.data_dir,
            self.project_root / "temp",
            self.project_root / "backup"
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
    
    def _setup_logging(self):
        """
        设置部署日志
        """
        log_file = self.logs_dir / "deployment.log"
        
        logger.add(
            log_file,
            rotation="10 MB",
            retention="30 days",
            level="INFO",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}"
        )
    
    def check_environment(self) -> Dict[str, bool]:
        """
        检查部署环境
        
        Returns:
            环境检查结果字典
        """
        logger.info("开始环境检查...")
        
        checks = {
            'python_version': self._check_python_version(),
            'ascend_runtime': self._check_ascend_runtime(),
            'required_packages': self._check_required_packages(),
            'system_resources': self._check_system_resources(),
            'network_connectivity': self._check_network_connectivity(),
            'file_permissions': self._check_file_permissions()
        }
        
        # 输出检查结果
        logger.info("环境检查结果:")
        for check_name, result in checks.items():
            status = "✓" if result else "✗"
            logger.info(f"  {status} {check_name}: {'通过' if result else '失败'}")
        
        all_passed = all(checks.values())
        logger.info(f"环境检查{'通过' if all_passed else '失败'}")
        
        return checks
    
    def _check_python_version(self) -> bool:
        """
        检查Python版本
        """
        try:
            version = sys.version_info
            required_version = (3, 8)
            
            if version >= required_version:
                logger.info(f"Python版本: {version.major}.{version.minor}.{version.micro}")
                return True
            else:
                logger.error(f"Python版本过低: {version.major}.{version.minor}.{version.micro}，要求 >= {required_version[0]}.{required_version[1]}")
                return False
        except Exception as e:
            logger.error(f"检查Python版本失败: {e}")
            return False
    
    def _check_ascend_runtime(self) -> bool:
        """
        检查昇腾运行时环境
        """
        try:
            # 检查昇腾驱动
            result = subprocess.run(['npu-smi', 'info'], 
                                  capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                logger.info("昇腾运行时环境检查通过")
                return True
            else:
                logger.warning("昇腾运行时环境检查失败，可能在非昇腾设备上运行")
                return False
        except (subprocess.TimeoutExpired, FileNotFoundError):
            logger.warning("未找到昇腾运行时环境，将使用CPU模式")
            return False
        except Exception as e:
            logger.error(f"检查昇腾运行时环境失败: {e}")
            return False
    
    def _check_required_packages(self) -> bool:
        """
        检查必需的Python包
        """
        required_packages = [
            'fastapi', 'uvicorn', 'websockets', 'pydantic',
            'numpy', 'torch', 'transformers', 'jieba',
            'loguru', 'pyyaml', 'click', 'aiofiles'
        ]
        
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package)
            except ImportError:
                missing_packages.append(package)
        
        if missing_packages:
            logger.error(f"缺少必需的包: {', '.join(missing_packages)}")
            return False
        else:
            logger.info("所有必需的包都已安装")
            return True
    
    def _check_system_resources(self) -> bool:
        """
        检查系统资源
        """
        try:
            import psutil
            
            # 检查内存
            memory = psutil.virtual_memory()
            memory_gb = memory.total / (1024**3)
            
            # 检查磁盘空间
            disk = psutil.disk_usage(str(self.project_root))
            disk_free_gb = disk.free / (1024**3)
            
            # 检查CPU
            cpu_count = psutil.cpu_count()
            
            logger.info(f"系统资源: 内存 {memory_gb:.1f}GB, 可用磁盘 {disk_free_gb:.1f}GB, CPU核心 {cpu_count}")
            
            # 最低要求：4GB内存，10GB磁盘空间
            if memory_gb >= 4 and disk_free_gb >= 10:
                return True
            else:
                logger.error("系统资源不足，建议至少4GB内存和10GB可用磁盘空间")
                return False
                
        except ImportError:
            logger.warning("无法检查系统资源（缺少psutil包）")
            return True
        except Exception as e:
            logger.error(f"检查系统资源失败: {e}")
            return False
    
    def _check_network_connectivity(self) -> bool:
        """
        检查网络连接
        """
        try:
            import urllib.request
            
            # 测试网络连接
            urllib.request.urlopen('http://www.baidu.com', timeout=5)
            logger.info("网络连接正常")
            return True
        except Exception:
            logger.warning("网络连接检查失败，某些功能可能受限")
            return False
    
    def _check_file_permissions(self) -> bool:
        """
        检查文件权限
        """
        try:
            # 检查项目目录的读写权限
            test_file = self.project_root / "test_permission.tmp"
            
            # 写入测试
            test_file.write_text("test")
            
            # 读取测试
            content = test_file.read_text()
            
            # 删除测试文件
            test_file.unlink()
            
            if content == "test":
                logger.info("文件权限检查通过")
                return True
            else:
                logger.error("文件权限检查失败")
                return False
                
        except Exception as e:
            logger.error(f"文件权限检查失败: {e}")
            return False
    
    def install_dependencies(self, requirements_file: str = "requirements.txt") -> bool:
        """
        安装项目依赖
        
        Args:
            requirements_file: 依赖文件路径
            
        Returns:
            安装是否成功
        """
        logger.info("开始安装项目依赖...")
        
        requirements_path = self.project_root / requirements_file
        
        if not requirements_path.exists():
            logger.error(f"依赖文件不存在: {requirements_path}")
            return False
        
        try:
            # 升级pip
            subprocess.run([sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'], 
                         check=True, capture_output=True)
            
            # 安装依赖
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '-r', str(requirements_path)],
                check=True, capture_output=True, text=True
            )
            
            logger.info("依赖安装完成")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"依赖安装失败: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"依赖安装失败: {e}")
            return False
    
    def generate_config(self, environment: str = "production") -> bool:
        """
        生成配置文件
        
        Args:
            environment: 环境类型 (development, testing, production)
            
        Returns:
            配置生成是否成功
        """
        logger.info(f"生成{environment}环境配置文件...")
        
        try:
            config = self._get_config_template(environment)
            
            config_file = self.config_dir / f"config_{environment}.yaml"
            
            with open(config_file, 'w', encoding='utf-8') as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
            
            # 创建默认配置链接
            default_config = self.config_dir / "config.yaml"
            if default_config.exists():
                default_config.unlink()
            
            # 在Windows上创建副本而不是符号链接
            shutil.copy2(config_file, default_config)
            
            logger.info(f"配置文件生成完成: {config_file}")
            return True
            
        except Exception as e:
            logger.error(f"配置文件生成失败: {e}")
            return False
    
    def _get_config_template(self, environment: str) -> dict:
        """
        获取配置模板
        
        Args:
            environment: 环境类型
            
        Returns:
            配置字典
        """
        base_config = {
            'logging': {
                'level': 'INFO' if environment == 'production' else 'DEBUG',
                'file': f'logs/chatbot_{environment}.log',
                'max_size': '50MB',
                'backup_count': 10
            },
            'model': {
                'path': 'models/chatbot_model',
                'device_id': 0,
                'max_batch_size': 4 if environment == 'production' else 1,
                'max_sequence_length': 512,
                'warmup': True
            },
            'dialogue': {
                'max_turns': 20,
                'context_window': 5,
                'response_timeout': 30.0,
                'enable_history': True
            },
            'web': {
                'host': '0.0.0.0',
                'port': 8000 if environment == 'production' else 8080,
                'workers': 4 if environment == 'production' else 1,
                'reload': environment == 'development'
            },
            'speech': {
                'enable_asr': True,
                'enable_tts': True,
                'asr_engine': 'google',
                'tts_engine': 'pyttsx3'
            },
            'performance': {
                'enable_caching': True,
                'cache_size': 1000,
                'enable_compression': True,
                'max_concurrent_requests': 100
            },
            'security': {
                'enable_cors': True,
                'allowed_origins': ['*'] if environment != 'production' else ['http://localhost:3000'],
                'rate_limit': {
                    'enabled': True,
                    'requests_per_minute': 60
                }
            }
        }
        
        return base_config
    
    def optimize_performance(self) -> bool:
        """
        性能优化
        
        Returns:
            优化是否成功
        """
        logger.info("开始性能优化...")
        
        try:
            # 1. 设置环境变量
            self._set_performance_env_vars()
            
            # 2. 优化Python设置
            self._optimize_python_settings()
            
            # 3. 创建性能监控脚本
            self._create_monitoring_script()
            
            logger.info("性能优化完成")
            return True
            
        except Exception as e:
            logger.error(f"性能优化失败: {e}")
            return False
    
    def _set_performance_env_vars(self):
        """
        设置性能相关的环境变量
        """
        env_vars = {
            'OMP_NUM_THREADS': '4',
            'MKL_NUM_THREADS': '4',
            'NUMEXPR_NUM_THREADS': '4',
            'PYTHONUNBUFFERED': '1',
            'PYTHONDONTWRITEBYTECODE': '1'
        }
        
        for key, value in env_vars.items():
            os.environ[key] = value
            logger.info(f"设置环境变量: {key}={value}")
    
    def _optimize_python_settings(self):
        """
        优化Python设置
        """
        # 启用垃圾回收优化
        import gc
        gc.set_threshold(700, 10, 10)
        
        logger.info("Python设置优化完成")
    
    def _create_monitoring_script(self):
        """
        创建性能监控脚本
        """
        monitoring_script = self.project_root / "monitor.py"
        
        script_content = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能监控脚本
"""

import time
import psutil
import requests
from loguru import logger

def monitor_system():
    """监控系统资源"""
    while True:
        try:
            # CPU使用率
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # 内存使用率
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # 磁盘使用率
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            
            logger.info(f"系统监控 - CPU: {cpu_percent}%, 内存: {memory_percent}%, 磁盘: {disk_percent:.1f}%")
            
            # 检查服务健康状态
            try:
                response = requests.get('http://localhost:8000/health', timeout=5)
                if response.status_code == 200:
                    logger.info("服务健康检查: 正常")
                else:
                    logger.warning(f"服务健康检查: 异常 (状态码: {response.status_code})")
            except Exception as e:
                logger.error(f"服务健康检查失败: {e}")
            
            time.sleep(60)  # 每分钟检查一次
            
        except Exception as e:
            logger.error(f"监控出错: {e}")
            time.sleep(60)

if __name__ == "__main__":
    monitor_system()
'''
        
        with open(monitoring_script, 'w', encoding='utf-8') as f:
            f.write(script_content)
        
        # 设置执行权限（Unix系统）
        if os.name != 'nt':
            os.chmod(monitoring_script, 0o755)
        
        logger.info(f"性能监控脚本创建完成: {monitoring_script}")
    
    def start_service(self, environment: str = "production", daemon: bool = False) -> bool:
        """
        启动服务
        
        Args:
            environment: 环境类型
            daemon: 是否以守护进程模式运行
            
        Returns:
            启动是否成功
        """
        logger.info(f"启动{environment}环境服务...")
        
        try:
            config_file = self.config_dir / f"config_{environment}.yaml"
            
            if not config_file.exists():
                logger.error(f"配置文件不存在: {config_file}")
                return False
            
            # 构建启动命令
            cmd = [sys.executable, 'main.py', '--config', str(config_file)]
            
            if daemon:
                # 守护进程模式
                subprocess.Popen(cmd, cwd=self.project_root)
                logger.info("服务已在后台启动")
            else:
                # 前台模式
                subprocess.run(cmd, cwd=self.project_root)
            
            return True
            
        except Exception as e:
            logger.error(f"服务启动失败: {e}")
            return False
    
    def stop_service(self) -> bool:
        """
        停止服务
        
        Returns:
            停止是否成功
        """
        logger.info("停止服务...")
        
        try:
            # 查找并终止进程
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    if 'main.py' in ' '.join(proc.info['cmdline'] or []):
                        proc.terminate()
                        proc.wait(timeout=10)
                        logger.info(f"已终止进程: {proc.info['pid']}")
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
                    pass
            
            logger.info("服务已停止")
            return True
            
        except Exception as e:
            logger.error(f"停止服务失败: {e}")
            return False
    
    def health_check(self, url: str = "http://localhost:8000") -> bool:
        """
        健康检查
        
        Args:
            url: 服务URL
            
        Returns:
            健康检查是否通过
        """
        try:
            import requests
            
            response = requests.get(f"{url}/health", timeout=10)
            
            if response.status_code == 200:
                logger.info("健康检查通过")
                return True
            else:
                logger.error(f"健康检查失败: HTTP {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return False
    
    def backup_data(self) -> bool:
        """
        备份数据
        
        Returns:
            备份是否成功
        """
        logger.info("开始数据备份...")
        
        try:
            import tarfile
            from datetime import datetime
            
            # 创建备份文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = self.project_root / "backup" / f"chatbot_backup_{timestamp}.tar.gz"
            
            # 创建备份
            with tarfile.open(backup_file, "w:gz") as tar:
                # 备份配置文件
                if self.config_dir.exists():
                    tar.add(self.config_dir, arcname="config")
                
                # 备份数据文件
                if self.data_dir.exists():
                    tar.add(self.data_dir, arcname="data")
                
                # 备份日志文件（最近的）
                if self.logs_dir.exists():
                    tar.add(self.logs_dir, arcname="logs")
            
            logger.info(f"数据备份完成: {backup_file}")
            return True
            
        except Exception as e:
            logger.error(f"数据备份失败: {e}")
            return False


def main():
    """
    主函数
    """
    parser = argparse.ArgumentParser(description='昇腾310B智能聊天机器人部署脚本')
    parser.add_argument('action', choices=[
        'check', 'install', 'config', 'optimize', 'start', 'stop', 
        'health', 'backup', 'deploy'
    ], help='执行的操作')
    parser.add_argument('--env', default='production', 
                       choices=['development', 'testing', 'production'],
                       help='环境类型')
    parser.add_argument('--daemon', action='store_true', help='守护进程模式')
    parser.add_argument('--url', default='http://localhost:8000', help='服务URL')
    
    args = parser.parse_args()
    
    # 创建部署管理器
    deployer = DeploymentManager()
    
    try:
        if args.action == 'check':
            # 环境检查
            checks = deployer.check_environment()
            if not all(checks.values()):
                sys.exit(1)
        
        elif args.action == 'install':
            # 安装依赖
            if not deployer.install_dependencies():
                sys.exit(1)
        
        elif args.action == 'config':
            # 生成配置
            if not deployer.generate_config(args.env):
                sys.exit(1)
        
        elif args.action == 'optimize':
            # 性能优化
            if not deployer.optimize_performance():
                sys.exit(1)
        
        elif args.action == 'start':
            # 启动服务
            if not deployer.start_service(args.env, args.daemon):
                sys.exit(1)
        
        elif args.action == 'stop':
            # 停止服务
            if not deployer.stop_service():
                sys.exit(1)
        
        elif args.action == 'health':
            # 健康检查
            if not deployer.health_check(args.url):
                sys.exit(1)
        
        elif args.action == 'backup':
            # 数据备份
            if not deployer.backup_data():
                sys.exit(1)
        
        elif args.action == 'deploy':
            # 完整部署流程
            logger.info("开始完整部署流程...")
            
            # 1. 环境检查
            if not all(deployer.check_environment().values()):
                logger.error("环境检查失败，部署终止")
                sys.exit(1)
            
            # 2. 安装依赖
            if not deployer.install_dependencies():
                logger.error("依赖安装失败，部署终止")
                sys.exit(1)
            
            # 3. 生成配置
            if not deployer.generate_config(args.env):
                logger.error("配置生成失败，部署终止")
                sys.exit(1)
            
            # 4. 性能优化
            if not deployer.optimize_performance():
                logger.error("性能优化失败，部署终止")
                sys.exit(1)
            
            # 5. 启动服务
            if not deployer.start_service(args.env, args.daemon):
                logger.error("服务启动失败，部署终止")
                sys.exit(1)
            
            logger.info("部署完成！")
        
        logger.info(f"操作 '{args.action}' 执行成功")
        
    except KeyboardInterrupt:
        logger.info("操作被用户中断")
    except Exception as e:
        logger.error(f"操作执行失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()