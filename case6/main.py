#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能小车主程序
基于昇腾310B平台的自主导航智能小车系统
"""

import sys
import time
import signal
import threading
from pathlib import Path
from loguru import logger

# 添加项目路径
sys.path.append(str(Path(__file__).parent))

from src.core.smart_car import SmartCar
from src.utils.config_manager import ConfigManager
from src.utils.logger_setup import setup_logger

class SmartCarSystem:
    """智能小车系统主类"""
    
    def __init__(self):
        self.config = ConfigManager("config.yaml")
        self.smart_car = None
        self.running = False
        self.setup_signal_handlers()
        
    def setup_signal_handlers(self):
        """设置信号处理器"""
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
    def signal_handler(self, signum, frame):
        """信号处理函数"""
        logger.info(f"接收到信号 {signum}，正在安全关闭系统...")
        self.shutdown()
        
    def initialize(self):
        """初始化系统"""
        try:
            logger.info("正在初始化智能小车系统...")
            
            # 初始化智能小车
            self.smart_car = SmartCar(self.config)
            
            # 初始化各个模块
            if not self.smart_car.initialize():
                logger.error("智能小车初始化失败")
                return False
                
            logger.info("智能小车系统初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"系统初始化失败: {e}")
            return False
            
    def run(self):
        """运行主循环"""
        if not self.initialize():
            return False
            
        self.running = True
        logger.info("智能小车系统开始运行")
        
        try:
            while self.running:
                # 主循环
                self.smart_car.update()
                
                # 检查系统状态
                if not self.smart_car.is_healthy():
                    logger.warning("检测到系统异常，进入安全模式")
                    self.smart_car.enter_safe_mode()
                    
                # 控制循环频率
                time.sleep(0.01)  # 100Hz
                
        except KeyboardInterrupt:
            logger.info("用户中断程序")
        except Exception as e:
            logger.error(f"运行时错误: {e}")
        finally:
            self.shutdown()
            
    def shutdown(self):
        """安全关闭系统"""
        if not self.running:
            return
            
        logger.info("正在关闭智能小车系统...")
        self.running = False
        
        if self.smart_car:
            self.smart_car.shutdown()
            
        logger.info("智能小车系统已安全关闭")
        
    def run_mode(self, mode):
        """运行指定模式"""
        if not self.initialize():
            return False
            
        logger.info(f"启动模式: {mode}")
        
        try:
            if mode == "navigation":
                self.smart_car.start_navigation_mode()
            elif mode == "line_following":
                self.smart_car.start_line_following_mode()
            elif mode == "obstacle_avoidance":
                self.smart_car.start_obstacle_avoidance_mode()
            elif mode == "manual":
                self.smart_car.start_manual_mode()
            else:
                logger.error(f"未知模式: {mode}")
                return False
                
            # 运行主循环
            self.run()
            
        except Exception as e:
            logger.error(f"模式运行失败: {e}")
            return False
            
        return True

def main():
    """主函数"""
    # 设置日志
    setup_logger()
    
    logger.info("="*50)
    logger.info("智能小车系统启动")
    logger.info("基于昇腾310B平台")
    logger.info("="*50)
    
    # 解析命令行参数
    import argparse
    parser = argparse.ArgumentParser(description="智能小车系统")
    parser.add_argument("--mode", 
                       choices=["navigation", "line_following", "obstacle_avoidance", "manual"],
                       default="navigation",
                       help="运行模式")
    parser.add_argument("--config", 
                       default="config.yaml",
                       help="配置文件路径")
    parser.add_argument("--debug", 
                       action="store_true",
                       help="启用调试模式")
    
    args = parser.parse_args()
    
    # 设置调试模式
    if args.debug:
        logger.remove()
        logger.add(sys.stderr, level="DEBUG")
        
    # 创建并运行系统
    system = SmartCarSystem()
    
    try:
        success = system.run_mode(args.mode)
        sys.exit(0 if success else 1)
    except Exception as e:
        logger.error(f"系统运行失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()