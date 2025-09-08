#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能监控系统环境配置脚本

用于设置开发和生产环境
"""

import os
import sys
import subprocess
import platform
import argparse
import logging
import shutil
from pathlib import Path
from typing import Dict, List, Optional
import json
import yaml

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class EnvironmentSetup:
    """环境配置类"""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.os_type = platform.system().lower()
        self.python_executable = sys.executable
        
    def create_virtual_environment(self, env_name: str = "venv") -> bool:
        """创建虚拟环境"""
        logger.info(f"创建虚拟环境: {env_name}")
        
        venv_path = self.project_root / env_name
        
        try:
            # 删除已存在的虚拟环境
            if venv_path.exists():
                logger.info("删除已存在的虚拟环境")
                shutil.rmtree(venv_path)
            
            # 创建新的虚拟环境
            subprocess.run(
                [self.python_executable, '-m', 'venv', str(venv_path)],
                check=True,
                timeout=300
            )
            
            logger.info(f"虚拟环境创建成功: {venv_path}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"虚拟环境创建失败: {e}")
            return False
        except subprocess.TimeoutExpired:
            logger.error("虚拟环境创建超时")
            return False
    
    def get_venv_python(self, env_name: str = "venv") -> Path:
        """获取虚拟环境Python路径"""
        venv_path = self.project_root / env_name
        
        if self.os_type == 'windows':
            return venv_path / 'Scripts' / 'python.exe'
        else:
            return venv_path / 'bin' / 'python'
    
    def get_venv_pip(self, env_name: str = "venv") -> Path:
        """获取虚拟环境pip路径"""
        venv_path = self.project_root / env_name
        
        if self.os_type == 'windows':
            return venv_path / 'Scripts' / 'pip.exe'
        else:
            return venv_path / 'bin' / 'pip'
    
    def install_dependencies(self, env_name: str = "venv", dev: bool = False) -> bool:
        """安装依赖包"""
        logger.info("安装依赖包...")
        
        pip_executable = self.get_venv_pip(env_name)
        requirements_file = self.project_root / 'requirements.txt'
        
        if not pip_executable.exists():
            logger.error(f"pip不存在: {pip_executable}")
            return False
        
        if not requirements_file.exists():
            logger.error(f"requirements.txt不存在: {requirements_file}")
            return False
        
        try:
            # 升级pip
            subprocess.run(
                [str(pip_executable), 'install', '--upgrade', 'pip'],
                check=True,
                timeout=300
            )
            
            # 安装基础依赖
            subprocess.run(
                [str(pip_executable), 'install', '-r', str(requirements_file)],
                check=True,
                timeout=600
            )
            
            # 安装开发依赖
            if dev:
                dev_requirements = self.project_root / 'requirements-dev.txt'
                if dev_requirements.exists():
                    subprocess.run(
                        [str(pip_executable), 'install', '-r', str(dev_requirements)],
                        check=True,
                        timeout=300
                    )
                else:
                    # 安装常用开发工具
                    dev_packages = [
                        'pytest>=6.0.0',
                        'pytest-cov>=2.10.0',
                        'black>=21.0.0',
                        'flake8>=3.8.0',
                        'mypy>=0.800',
                        'pre-commit>=2.10.0',
                        'jupyter>=1.0.0',
                        'ipython>=7.0.0'
                    ]
                    
                    for package in dev_packages:
                        try:
                            subprocess.run(
                                [str(pip_executable), 'install', package],
                                check=True,
                                timeout=120
                            )
                        except subprocess.CalledProcessError:
                            logger.warning(f"开发包安装失败: {package}")
            
            logger.info("依赖包安装成功")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"依赖包安装失败: {e}")
            return False
        except subprocess.TimeoutExpired:
            logger.error("依赖包安装超时")
            return False
    
    def setup_pre_commit(self, env_name: str = "venv") -> bool:
        """设置pre-commit钩子"""
        logger.info("设置pre-commit钩子...")
        
        python_executable = self.get_venv_python(env_name)
        
        # 创建.pre-commit-config.yaml
        pre_commit_config = {
            'repos': [
                {
                    'repo': 'https://github.com/pre-commit/pre-commit-hooks',
                    'rev': 'v4.4.0',
                    'hooks': [
                        {'id': 'trailing-whitespace'},
                        {'id': 'end-of-file-fixer'},
                        {'id': 'check-yaml'},
                        {'id': 'check-added-large-files'},
                        {'id': 'check-json'},
                        {'id': 'check-merge-conflict'}
                    ]
                },
                {
                    'repo': 'https://github.com/psf/black',
                    'rev': '23.3.0',
                    'hooks': [
                        {'id': 'black', 'language_version': 'python3'}
                    ]
                },
                {
                    'repo': 'https://github.com/pycqa/flake8',
                    'rev': '6.0.0',
                    'hooks': [
                        {'id': 'flake8'}
                    ]
                }
            ]
        }
        
        try:
            with open(self.project_root / '.pre-commit-config.yaml', 'w') as f:
                yaml.dump(pre_commit_config, f, default_flow_style=False)
            
            # 安装pre-commit钩子
            subprocess.run(
                [str(python_executable), '-m', 'pre_commit', 'install'],
                cwd=self.project_root,
                check=True,
                timeout=60
            )
            
            logger.info("pre-commit钩子设置成功")
            return True
            
        except Exception as e:
            logger.warning(f"pre-commit钩子设置失败: {e}")
            return False
    
    def create_env_files(self, environment: str = "development") -> None:
        """创建环境配置文件"""
        logger.info(f"创建{environment}环境配置文件...")
        
        # 开发环境配置
        if environment == "development":
            env_config = {
                'system': {
                    'name': '昇腾310B智能监控系统 - 开发环境',
                    'version': '1.0.0-dev',
                    'debug': True,
                    'environment': 'development'
                },
                'web': {
                    'host': '127.0.0.1',
                    'port': 8000,
                    'secret_key': 'dev-secret-key-change-in-production',
                    'workers': 1,
                    'reload': True
                },
                'database': {
                    'type': 'sqlite',
                    'path': 'data/monitoring_dev.db',
                    'backup_enabled': False
                },
                'redis': {
                    'host': 'localhost',
                    'port': 6379,
                    'db': 1,
                    'password': ''
                },
                'logging': {
                    'level': 'DEBUG',
                    'file': 'logs/app_dev.log',
                    'console': True
                },
                'ai_engine': {
                    'model_path': 'models/',
                    'max_workers': 2,
                    'batch_size': 16,
                    'device': 'cpu'  # 开发环境使用CPU
                }
            }
            
            config_file = self.project_root / 'config_dev.yaml'
            
        # 生产环境配置
        elif environment == "production":
            env_config = {
                'system': {
                    'name': '昇腾310B智能监控系统',
                    'version': '1.0.0',
                    'debug': False,
                    'environment': 'production'
                },
                'web': {
                    'host': '0.0.0.0',
                    'port': 8000,
                    'secret_key': 'CHANGE-THIS-IN-PRODUCTION',
                    'workers': 4,
                    'reload': False
                },
                'database': {
                    'type': 'sqlite',
                    'path': 'data/monitoring.db',
                    'backup_enabled': True,
                    'backup_interval': 3600
                },
                'redis': {
                    'host': 'localhost',
                    'port': 6379,
                    'db': 0,
                    'password': 'CHANGE-THIS-PASSWORD'
                },
                'logging': {
                    'level': 'INFO',
                    'file': 'logs/app.log',
                    'console': False,
                    'max_size': '50MB',
                    'backup_count': 10
                },
                'ai_engine': {
                    'model_path': 'models/',
                    'max_workers': 4,
                    'batch_size': 32,
                    'device': 'npu'
                },
                'security': {
                    'enable_https': True,
                    'ssl_cert': '/etc/ssl/certs/ascend-monitoring.crt',
                    'ssl_key': '/etc/ssl/private/ascend-monitoring.key',
                    'session_timeout': 3600
                }
            }
            
            config_file = self.project_root / 'config_prod.yaml'
        
        # 测试环境配置
        elif environment == "testing":
            env_config = {
                'system': {
                    'name': '昇腾310B智能监控系统 - 测试环境',
                    'version': '1.0.0-test',
                    'debug': True,
                    'environment': 'testing'
                },
                'web': {
                    'host': '127.0.0.1',
                    'port': 8001,
                    'secret_key': 'test-secret-key',
                    'workers': 1
                },
                'database': {
                    'type': 'sqlite',
                    'path': ':memory:',  # 内存数据库
                    'backup_enabled': False
                },
                'logging': {
                    'level': 'DEBUG',
                    'console': True
                },
                'ai_engine': {
                    'model_path': 'models/',
                    'max_workers': 1,
                    'batch_size': 8,
                    'device': 'cpu'
                }
            }
            
            config_file = self.project_root / 'config_test.yaml'
        
        else:
            logger.error(f"不支持的环境类型: {environment}")
            return
        
        # 保存配置文件
        try:
            with open(config_file, 'w', encoding='utf-8') as f:
                yaml.dump(env_config, f, default_flow_style=False, allow_unicode=True)
            
            logger.info(f"配置文件已创建: {config_file}")
            
        except Exception as e:
            logger.error(f"配置文件创建失败: {e}")
    
    def create_directories(self) -> None:
        """创建项目目录"""
        logger.info("创建项目目录...")
        
        directories = [
            'data',
            'logs',
            'models',
            'backups',
            'temp',
            'uploads',
            'tests',
            'docs/images',
            'docker/nginx/conf.d',
            'docker/redis',
            'docker/backup',
            'docker/prometheus',
            'docker/grafana/provisioning/dashboards',
            'docker/grafana/provisioning/datasources',
            'scripts'
        ]
        
        for directory in directories:
            dir_path = self.project_root / directory
            dir_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"目录已创建: {dir_path}")
    
    def create_gitignore(self) -> None:
        """创建.gitignore文件"""
        logger.info("创建.gitignore文件...")
        
        gitignore_content = """
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg
PIPFILE.lock

# Virtual Environment
venv/
env/
ENV/
.venv/
.env/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
.DS_Store?
._*
.Spotlight-V100
.Trashes
ehthumbs.db
Thumbs.db

# Project specific
data/
logs/
temp/
uploads/
backups/
*.log
*.db
*.sqlite
*.sqlite3

# Configuration
config_local.yaml
config_prod.yaml
.env
.env.local
.env.production

# Docker
.dockerignore

# Testing
.coverage
.pytest_cache/
.tox/
htmlcov/

# Documentation
docs/_build/

# Models
models/*.onnx
models/*.om
models/*.pb

# Certificates
*.pem
*.key
*.crt
*.p12

# Temporary files
*.tmp
*.temp
*.bak
*.backup
""".strip()
        
        try:
            with open(self.project_root / '.gitignore', 'w') as f:
                f.write(gitignore_content)
            
            logger.info(".gitignore文件已创建")
            
        except Exception as e:
            logger.error(f".gitignore文件创建失败: {e}")
    
    def create_activation_scripts(self, env_name: str = "venv") -> None:
        """创建环境激活脚本"""
        logger.info("创建环境激活脚本...")
        
        # Windows激活脚本
        if self.os_type == 'windows':
            activate_script = f"""@echo off
echo 激活虚拟环境...
call {env_name}\\Scripts\\activate.bat
echo 虚拟环境已激活
echo Python路径: %VIRTUAL_ENV%\\Scripts\\python.exe
echo.
echo 可用命令:
echo   python run_web.py dev     - 启动开发服务器
echo   python run_web.py prod    - 启动生产服务器
echo   python run_web.py check   - 检查系统状态
echo   python deploy.py deploy   - 部署系统
echo.
cmd /k
"""
            
            with open(self.project_root / 'activate.bat', 'w') as f:
                f.write(activate_script)
        
        # Linux/macOS激活脚本
        else:
            activate_script = f"""#!/bin/bash
echo "激活虚拟环境..."
source {env_name}/bin/activate
echo "虚拟环境已激活"
echo "Python路径: $VIRTUAL_ENV/bin/python"
echo ""
echo "可用命令:"
echo "  python run_web.py dev     - 启动开发服务器"
echo "  python run_web.py prod    - 启动生产服务器"
echo "  python run_web.py check   - 检查系统状态"
echo "  python deploy.py deploy   - 部署系统"
echo ""
exec "$SHELL"
"""
            
            activate_file = self.project_root / 'activate.sh'
            with open(activate_file, 'w') as f:
                f.write(activate_script)
            
            # 设置执行权限
            activate_file.chmod(0o755)
    
    def setup_environment(self, env_type: str = "development", env_name: str = "venv") -> bool:
        """设置完整环境"""
        logger.info(f"设置{env_type}环境...")
        
        try:
            # 1. 创建目录
            self.create_directories()
            
            # 2. 创建虚拟环境
            if not self.create_virtual_environment(env_name):
                return False
            
            # 3. 安装依赖
            dev_mode = env_type == "development"
            if not self.install_dependencies(env_name, dev=dev_mode):
                return False
            
            # 4. 创建配置文件
            self.create_env_files(env_type)
            
            # 5. 创建.gitignore
            self.create_gitignore()
            
            # 6. 创建激活脚本
            self.create_activation_scripts(env_name)
            
            # 7. 设置pre-commit（仅开发环境）
            if env_type == "development":
                self.setup_pre_commit(env_name)
            
            logger.info(f"{env_type}环境设置完成")
            self.print_setup_info(env_type, env_name)
            return True
            
        except Exception as e:
            logger.error(f"环境设置失败: {e}")
            return False
    
    def print_setup_info(self, env_type: str, env_name: str) -> None:
        """打印设置信息"""
        venv_path = self.project_root / env_name
        python_path = self.get_venv_python(env_name)
        
        print("\n" + "="*60)
        print(f"{env_type.upper()}环境设置完成！")
        print("="*60)
        print(f"项目路径: {self.project_root}")
        print(f"虚拟环境: {venv_path}")
        print(f"Python路径: {python_path}")
        print(f"配置文件: config_{env_type[:4]}.yaml")
        
        print("\n激活环境:")
        if self.os_type == 'windows':
            print(f"  activate.bat")
            print(f"  或: {env_name}\\Scripts\\activate.bat")
        else:
            print(f"  source activate.sh")
            print(f"  或: source {env_name}/bin/activate")
        
        print("\n常用命令:")
        print(f"  python run_web.py dev     - 启动开发服务器")
        print(f"  python run_web.py prod    - 启动生产服务器")
        print(f"  python run_web.py check   - 检查系统状态")
        print(f"  python deploy.py deploy   - 部署系统")
        
        if env_type == "development":
            print(f"  pytest                    - 运行测试")
            print(f"  black .                   - 代码格式化")
            print(f"  flake8 .                  - 代码检查")
        
        print("="*60)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='昇腾310B智能监控系统环境配置脚本'
    )
    
    parser.add_argument(
        'env_type',
        choices=['development', 'production', 'testing'],
        help='环境类型'
    )
    
    parser.add_argument(
        '--env-name',
        default='venv',
        help='虚拟环境名称（默认: venv）'
    )
    
    parser.add_argument(
        '--project-root',
        type=Path,
        default=Path.cwd(),
        help='项目根目录（默认: 当前目录）'
    )
    
    args = parser.parse_args()
    
    # 创建环境设置器
    setup = EnvironmentSetup(args.project_root)
    
    try:
        success = setup.setup_environment(args.env_type, args.env_name)
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        logger.info("用户中断操作")
        sys.exit(1)
    except Exception as e:
        logger.error(f"环境设置失败: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()