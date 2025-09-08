#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能监控系统部署脚本

提供自动化部署、配置和管理功能
"""

import os
import sys
import subprocess
import shutil
import json
import yaml
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
import platform
import getpass
import time

# 版本信息
VERSION = "1.0.0"
SCRIPT_DIR = Path(__file__).parent.absolute()
PROJECT_ROOT = SCRIPT_DIR

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('deploy.log')
    ]
)
logger = logging.getLogger(__name__)

class DeploymentError(Exception):
    """部署异常"""
    pass

class SystemChecker:
    """系统环境检查器"""
    
    def __init__(self):
        self.os_type = platform.system().lower()
        self.python_version = sys.version_info
        
    def check_python_version(self) -> bool:
        """检查Python版本"""
        if self.python_version < (3, 7):
            logger.error(f"Python版本过低: {sys.version}，需要Python 3.7+")
            return False
        if self.python_version >= (3, 10):
            logger.warning(f"Python版本较新: {sys.version}，可能存在兼容性问题")
        logger.info(f"Python版本检查通过: {sys.version}")
        return True
    
    def check_system_requirements(self) -> bool:
        """检查系统要求"""
        logger.info("检查系统要求...")
        
        # 检查操作系统
        if self.os_type not in ['linux', 'windows']:
            logger.error(f"不支持的操作系统: {self.os_type}")
            return False
        
        # 检查内存
        try:
            if self.os_type == 'linux':
                with open('/proc/meminfo', 'r') as f:
                    meminfo = f.read()
                    mem_total = int([line for line in meminfo.split('\n') if 'MemTotal' in line][0].split()[1]) // 1024
            else:
                # Windows内存检查
                import psutil
                mem_total = psutil.virtual_memory().total // (1024 * 1024)
            
            if mem_total < 4096:  # 4GB
                logger.warning(f"内存不足: {mem_total}MB，推荐8GB以上")
            else:
                logger.info(f"内存检查通过: {mem_total}MB")
        except Exception as e:
            logger.warning(f"无法检查内存: {e}")
        
        # 检查磁盘空间
        try:
            disk_usage = shutil.disk_usage(SCRIPT_DIR)
            free_space = disk_usage.free // (1024 * 1024 * 1024)  # GB
            if free_space < 20:
                logger.error(f"磁盘空间不足: {free_space}GB，需要至少20GB")
                return False
            logger.info(f"磁盘空间检查通过: {free_space}GB可用")
        except Exception as e:
            logger.warning(f"无法检查磁盘空间: {e}")
        
        return True
    
    def check_dependencies(self) -> bool:
        """检查依赖软件"""
        logger.info("检查依赖软件...")
        
        dependencies = {
            'git': 'git --version',
            'pip': 'pip --version'
        }
        
        for name, command in dependencies.items():
            try:
                result = subprocess.run(
                    command.split(),
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    logger.info(f"{name} 已安装: {result.stdout.strip()}")
                else:
                    logger.error(f"{name} 未安装或不可用")
                    return False
            except (subprocess.TimeoutExpired, FileNotFoundError):
                logger.error(f"{name} 未安装")
                return False
        
        return True
    
    def check_ascend_environment(self) -> bool:
        """检查昇腾环境"""
        logger.info("检查昇腾环境...")
        
        # 检查昇腾驱动
        try:
            result = subprocess.run(
                ['npu-smi', 'info'],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                logger.info("昇腾驱动检查通过")
                return True
            else:
                logger.warning("昇腾驱动未安装或不可用")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            logger.warning("npu-smi 命令不可用")
        
        # 检查环境变量
        ascend_home = os.environ.get('ASCEND_HOME')
        if ascend_home:
            logger.info(f"ASCEND_HOME: {ascend_home}")
        else:
            logger.warning("ASCEND_HOME 环境变量未设置")
        
        return True  # 昇腾环境为可选

class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.config = {}
    
    def load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    if self.config_path.suffix.lower() == '.yaml':
                        self.config = yaml.safe_load(f) or {}
                    else:
                        self.config = json.load(f)
                logger.info(f"配置文件加载成功: {self.config_path}")
            except Exception as e:
                logger.error(f"配置文件加载失败: {e}")
                self.config = {}
        else:
            logger.info("配置文件不存在，使用默认配置")
            self.config = self.get_default_config()
        
        return self.config
    
    def save_config(self, config: Dict[str, Any]) -> None:
        """保存配置文件"""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                if self.config_path.suffix.lower() == '.yaml':
                    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
                else:
                    json.dump(config, f, indent=2, ensure_ascii=False)
            logger.info(f"配置文件保存成功: {self.config_path}")
        except Exception as e:
            logger.error(f"配置文件保存失败: {e}")
            raise DeploymentError(f"配置保存失败: {e}")
    
    def get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'system': {
                'name': '昇腾310B智能监控系统',
                'version': VERSION,
                'debug': False,
                'environment': 'production'
            },
            'web': {
                'host': '0.0.0.0',
                'port': 8000,
                'secret_key': self.generate_secret_key(),
                'workers': 4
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
                'password': ''
            },
            'logging': {
                'level': 'INFO',
                'file': 'logs/app.log',
                'max_size': '50MB',
                'backup_count': 10
            },
            'ai_engine': {
                'model_path': 'models/',
                'max_workers': 4,
                'batch_size': 32,
                'device': 'npu'
            },
            'sensors': {
                'scan_interval': 60,
                'timeout': 30,
                'retry_count': 3
            },
            'security': {
                'enable_https': False,
                'ssl_cert': '',
                'ssl_key': '',
                'session_timeout': 3600
            }
        }
    
    def generate_secret_key(self) -> str:
        """生成密钥"""
        import secrets
        return secrets.token_hex(32)

class ServiceManager:
    """服务管理器"""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.os_type = platform.system().lower()
    
    def create_systemd_service(self, config: Dict[str, Any]) -> None:
        """创建systemd服务文件"""
        if self.os_type != 'linux':
            logger.info("非Linux系统，跳过systemd服务创建")
            return
        
        service_content = f"""[Unit]
Description=Ascend 310B Monitoring System
After=network.target
Wants=network.target

[Service]
Type=exec
User={getpass.getuser()}
Group={getpass.getuser()}
WorkingDirectory={self.project_root}
Environment=PATH={sys.executable}:$PATH
ExecStart={sys.executable} run_web.py prod --host {config['web']['host']} --port {config['web']['port']}
ExecReload=/bin/kill -s HUP $MAINPID
Restart=always
RestartSec=10
TimeoutStopSec=30

# 安全设置
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths={self.project_root} /var/log /var/lib

[Install]
WantedBy=multi-user.target
"""
        
        service_file = Path('/etc/systemd/system/ascend-monitoring.service')
        try:
            # 需要sudo权限
            with open('ascend-monitoring.service', 'w') as f:
                f.write(service_content)
            
            logger.info("systemd服务文件已创建，请手动复制到 /etc/systemd/system/")
            logger.info("执行以下命令启用服务:")
            logger.info("sudo cp ascend-monitoring.service /etc/systemd/system/")
            logger.info("sudo systemctl daemon-reload")
            logger.info("sudo systemctl enable ascend-monitoring")
            
        except Exception as e:
            logger.error(f"创建systemd服务失败: {e}")
    
    def create_windows_service(self, config: Dict[str, Any]) -> None:
        """创建Windows服务脚本"""
        if self.os_type != 'windows':
            return
        
        # 创建启动脚本
        start_script = f"""@echo off
cd /d "{self.project_root}"
"{sys.executable}" run_web.py prod --host {config['web']['host']} --port {config['web']['port']}
pause
"""
        
        with open('start_service.bat', 'w') as f:
            f.write(start_script)
        
        # 创建停止脚本
        stop_script = """@echo off
taskkill /f /im python.exe
echo Service stopped
pause
"""
        
        with open('stop_service.bat', 'w') as f:
            f.write(stop_script)
        
        logger.info("Windows服务脚本已创建: start_service.bat, stop_service.bat")

class Deployer:
    """部署器"""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.checker = SystemChecker()
        self.config_manager = ConfigManager(project_root / 'config.yaml')
        self.service_manager = ServiceManager(project_root)
    
    def check_environment(self) -> bool:
        """检查部署环境"""
        logger.info("开始环境检查...")
        
        checks = [
            self.checker.check_python_version(),
            self.checker.check_system_requirements(),
            self.checker.check_dependencies(),
            self.checker.check_ascend_environment()
        ]
        
        if all(checks):
            logger.info("环境检查通过")
            return True
        else:
            logger.error("环境检查失败")
            return False
    
    def install_dependencies(self) -> bool:
        """安装依赖包"""
        logger.info("安装Python依赖包...")
        
        requirements_file = self.project_root / 'requirements.txt'
        if not requirements_file.exists():
            logger.error("requirements.txt 文件不存在")
            return False
        
        try:
            # 升级pip
            subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'],
                check=True,
                timeout=300
            )
            
            # 安装依赖
            subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '-r', str(requirements_file)],
                check=True,
                timeout=600
            )
            
            logger.info("依赖包安装成功")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"依赖包安装失败: {e}")
            return False
        except subprocess.TimeoutExpired:
            logger.error("依赖包安装超时")
            return False
    
    def setup_directories(self) -> None:
        """创建必要的目录"""
        logger.info("创建项目目录...")
        
        directories = [
            'data',
            'logs',
            'models',
            'backups',
            'temp',
            'uploads'
        ]
        
        for directory in directories:
            dir_path = self.project_root / directory
            dir_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"目录已创建: {dir_path}")
    
    def setup_configuration(self, interactive: bool = True) -> Dict[str, Any]:
        """设置配置"""
        logger.info("配置系统...")
        
        config = self.config_manager.load_config()
        
        if interactive:
            config = self.interactive_config(config)
        
        self.config_manager.save_config(config)
        return config
    
    def interactive_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """交互式配置"""
        print("\n=== 系统配置 ===")
        
        # Web服务配置
        print("\n--- Web服务配置 ---")
        host = input(f"服务器地址 [{config['web']['host']}]: ").strip()
        if host:
            config['web']['host'] = host
        
        port = input(f"服务器端口 [{config['web']['port']}]: ").strip()
        if port and port.isdigit():
            config['web']['port'] = int(port)
        
        # 数据库配置
        print("\n--- 数据库配置 ---")
        db_path = input(f"数据库路径 [{config['database']['path']}]: ").strip()
        if db_path:
            config['database']['path'] = db_path
        
        # AI引擎配置
        print("\n--- AI引擎配置 ---")
        model_path = input(f"模型路径 [{config['ai_engine']['model_path']}]: ").strip()
        if model_path:
            config['ai_engine']['model_path'] = model_path
        
        workers = input(f"工作进程数 [{config['ai_engine']['max_workers']}]: ").strip()
        if workers and workers.isdigit():
            config['ai_engine']['max_workers'] = int(workers)
        
        return config
    
    def initialize_database(self) -> bool:
        """初始化数据库"""
        logger.info("初始化数据库...")
        
        try:
            # 运行数据库初始化
            result = subprocess.run(
                [sys.executable, 'run_web.py', 'init'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode == 0:
                logger.info("数据库初始化成功")
                return True
            else:
                logger.error(f"数据库初始化失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"数据库初始化异常: {e}")
            return False
    
    def create_services(self, config: Dict[str, Any]) -> None:
        """创建系统服务"""
        logger.info("创建系统服务...")
        
        self.service_manager.create_systemd_service(config)
        self.service_manager.create_windows_service(config)
    
    def test_deployment(self) -> bool:
        """测试部署"""
        logger.info("测试部署...")
        
        try:
            # 运行系统检查
            result = subprocess.run(
                [sys.executable, 'run_web.py', 'check'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                logger.info("部署测试通过")
                return True
            else:
                logger.error(f"部署测试失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"部署测试异常: {e}")
            return False
    
    def deploy(self, interactive: bool = True, skip_deps: bool = False) -> bool:
        """执行完整部署"""
        logger.info(f"开始部署昇腾310B智能监控系统 v{VERSION}")
        
        try:
            # 1. 环境检查
            if not self.check_environment():
                raise DeploymentError("环境检查失败")
            
            # 2. 安装依赖
            if not skip_deps and not self.install_dependencies():
                raise DeploymentError("依赖安装失败")
            
            # 3. 创建目录
            self.setup_directories()
            
            # 4. 配置系统
            config = self.setup_configuration(interactive)
            
            # 5. 初始化数据库
            if not self.initialize_database():
                raise DeploymentError("数据库初始化失败")
            
            # 6. 创建服务
            self.create_services(config)
            
            # 7. 测试部署
            if not self.test_deployment():
                raise DeploymentError("部署测试失败")
            
            logger.info("部署完成！")
            self.print_deployment_info(config)
            return True
            
        except DeploymentError as e:
            logger.error(f"部署失败: {e}")
            return False
        except Exception as e:
            logger.error(f"部署异常: {e}")
            return False
    
    def print_deployment_info(self, config: Dict[str, Any]) -> None:
        """打印部署信息"""
        print("\n" + "="*50)
        print("部署完成！")
        print("="*50)
        print(f"系统名称: {config['system']['name']}")
        print(f"版本: {config['system']['version']}")
        print(f"Web地址: http://{config['web']['host']}:{config['web']['port']}")
        print(f"配置文件: {self.config_manager.config_path}")
        print(f"数据目录: {self.project_root / 'data'}")
        print(f"日志目录: {self.project_root / 'logs'}")
        print("\n启动命令:")
        print(f"  开发模式: python run_web.py dev")
        print(f"  生产模式: python run_web.py prod")
        print("\n管理命令:")
        print(f"  系统检查: python run_web.py check")
        print(f"  查看状态: python run_web.py status")
        print("="*50)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='昇腾310B智能监控系统部署脚本',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        'action',
        choices=['deploy', 'check', 'config', 'clean'],
        help='执行的操作'
    )
    
    parser.add_argument(
        '--interactive',
        action='store_true',
        default=True,
        help='交互式配置（默认启用）'
    )
    
    parser.add_argument(
        '--skip-deps',
        action='store_true',
        help='跳过依赖安装'
    )
    
    parser.add_argument(
        '--config-file',
        type=str,
        default='config.yaml',
        help='配置文件路径'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version=f'部署脚本版本: {VERSION}'
    )
    
    args = parser.parse_args()
    
    # 创建部署器
    deployer = Deployer(PROJECT_ROOT)
    deployer.config_manager.config_path = PROJECT_ROOT / args.config_file
    
    try:
        if args.action == 'deploy':
            success = deployer.deploy(
                interactive=args.interactive,
                skip_deps=args.skip_deps
            )
            sys.exit(0 if success else 1)
            
        elif args.action == 'check':
            success = deployer.check_environment()
            sys.exit(0 if success else 1)
            
        elif args.action == 'config':
            config = deployer.setup_configuration(interactive=True)
            print("配置已保存")
            
        elif args.action == 'clean':
            # 清理部署文件
            files_to_clean = [
                'deploy.log',
                'ascend-monitoring.service',
                'start_service.bat',
                'stop_service.bat'
            ]
            
            for file in files_to_clean:
                file_path = PROJECT_ROOT / file
                if file_path.exists():
                    file_path.unlink()
                    logger.info(f"已删除: {file}")
            
            print("清理完成")
            
    except KeyboardInterrupt:
        logger.info("用户中断操作")
        sys.exit(1)
    except Exception as e:
        logger.error(f"操作失败: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()