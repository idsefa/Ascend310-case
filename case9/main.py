#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能聊天机器人 - 主程序入口

本程序是基于昇腾310B平台的智能聊天机器人主入口，
集成了自然语言处理、语音识别、语音合成等AI功能。
"""

import asyncio
import signal
import sys
import os
from pathlib import Path
from typing import Optional

import click
import yaml
from loguru import logger

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.inference.ascend_engine import AscendInferenceEngine
from src.dialogue.manager import DialogueManager
from src.api.server import create_app
from src.utils.config import load_config
from src.utils.logger import setup_logger


class ChatBotApplication:
    """聊天机器人应用主类"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self.config = None
        self.inference_engine = None
        self.dialogue_manager = None
        self.app = None
        self.server = None
        
    async def initialize(self):
        """初始化应用组件"""
        try:
            # 加载配置
            self.config = load_config(self.config_path)
            
            # 设置日志
            setup_logger(self.config.get('logging', {}))
            logger.info("正在启动昇腾310B智能聊天机器人...")
            
            # 初始化推理引擎
            logger.info("初始化昇腾推理引擎...")
            self.inference_engine = AscendInferenceEngine(self.config['model'])
            await self.inference_engine.initialize()
            
            # 初始化对话管理器
            logger.info("初始化对话管理系统...")
            self.dialogue_manager = DialogueManager(
                self.config['dialogue'],
                self.inference_engine
            )
            await self.dialogue_manager.initialize()
            
            # 创建Web应用
            logger.info("创建Web服务...")
            self.app = create_app(self.config, self.dialogue_manager)
            
            logger.info("应用初始化完成")
            
        except Exception as e:
            logger.error(f"应用初始化失败: {e}")
            raise
    
    async def start_server(self):
        """启动Web服务器"""
        try:
            import uvicorn
            
            web_config = self.config.get('web', {})
            host = web_config.get('host', '0.0.0.0')
            port = web_config.get('port', 8000)
            
            logger.info(f"启动Web服务器: http://{host}:{port}")
            
            # 配置uvicorn
            config = uvicorn.Config(
                app=self.app,
                host=host,
                port=port,
                log_level="info",
                access_log=True
            )
            
            self.server = uvicorn.Server(config)
            await self.server.serve()
            
        except Exception as e:
            logger.error(f"Web服务器启动失败: {e}")
            raise
    
    async def shutdown(self):
        """优雅关闭应用"""
        logger.info("正在关闭应用...")
        
        try:
            # 关闭Web服务器
            if self.server:
                self.server.should_exit = True
                
            # 关闭对话管理器
            if self.dialogue_manager:
                await self.dialogue_manager.shutdown()
                
            # 关闭推理引擎
            if self.inference_engine:
                await self.inference_engine.shutdown()
                
            logger.info("应用已安全关闭")
            
        except Exception as e:
            logger.error(f"关闭应用时出错: {e}")
    
    async def run(self):
        """运行应用"""
        try:
            await self.initialize()
            await self.start_server()
        except KeyboardInterrupt:
            logger.info("收到中断信号")
        except Exception as e:
            logger.error(f"应用运行出错: {e}")
        finally:
            await self.shutdown()


def signal_handler(app: ChatBotApplication):
    """信号处理器"""
    def handler(signum, frame):
        logger.info(f"收到信号 {signum}，准备关闭应用")
        asyncio.create_task(app.shutdown())
    return handler


@click.command()
@click.option('--config', '-c', default='config.yaml', help='配置文件路径')
@click.option('--host', '-h', default=None, help='服务器主机地址')
@click.option('--port', '-p', default=None, type=int, help='服务器端口')
@click.option('--debug', '-d', is_flag=True, help='调试模式')
@click.option('--model-path', '-m', default=None, help='模型文件路径')
def main(config: str, host: Optional[str], port: Optional[int], 
         debug: bool, model_path: Optional[str]):
    """昇腾310B智能聊天机器人主程序"""
    
    # 检查配置文件
    if not os.path.exists(config):
        click.echo(f"错误: 配置文件 {config} 不存在")
        sys.exit(1)
    
    # 创建应用实例
    app = ChatBotApplication(config)
    
    # 如果提供了命令行参数，覆盖配置文件设置
    if host or port or model_path:
        # 这里可以添加动态配置覆盖逻辑
        pass
    
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler(app))
    signal.signal(signal.SIGTERM, signal_handler(app))
    
    # 显示启动信息
    click.echo("="*60)
    click.echo("🤖 昇腾310B智能聊天机器人")
    click.echo("="*60)
    click.echo(f"配置文件: {config}")
    click.echo(f"调试模式: {'开启' if debug else '关闭'}")
    click.echo("="*60)
    
    try:
        # 运行应用
        asyncio.run(app.run())
    except KeyboardInterrupt:
        click.echo("\n👋 再见！")
    except Exception as e:
        click.echo(f"❌ 应用启动失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()