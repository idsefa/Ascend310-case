#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势识别主程序
整合所有模块，实现完整的实时手势识别系统
"""

import os
import sys
import time
import json
import logging
import argparse
import threading
from pathlib import Path
from typing import Dict, Optional, Any
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(str(Path(__file__).parent.parent.parent))

from src.inference.realtime_inference import RealtimeInference, RealtimeVisualizer
from src.control.command_converter import CommandConverter, CommandType
from src.control.system_executor import SystemExecutor, MediaExecutor, NavigationExecutor

class GestureControlApp:
    """手势控制应用主类"""
    
    def __init__(self, 
                 model_path: str,
                 config_path: Optional[str] = None,
                 camera_id: int = 0,
                 log_level: str = 'INFO'):
        """
        初始化手势控制应用
        
        Args:
            model_path: 模型文件路径
            config_path: 配置文件路径
            camera_id: 摄像头ID
            log_level: 日志级别
        """
        self.model_path = model_path
        self.config_path = config_path
        self.camera_id = camera_id
        
        # 设置日志
        self._setup_logging(log_level)
        self.logger = logging.getLogger(__name__)
        
        # 核心组件
        self.realtime_inference = None
        self.command_converter = None
        self.visualizer = None
        
        # 执行器
        self.system_executor = None
        self.media_executor = None
        self.navigation_executor = None
        
        # 运行状态
        self.running = False
        self.paused = False
        
        # 统计信息
        self.stats = {
            'start_time': None,
            'total_gestures': 0,
            'total_commands': 0,
            'successful_executions': 0,
            'failed_executions': 0
        }
        
        # 配置参数
        self.config = {
            'sequence_length': 10,
            'fps_limit': 30,
            'confidence_threshold': 0.7,
            'min_duration': 0.5,
            'enable_visualization': True,
            'enable_logging': True,
            'log_commands': True
        }
        
        self._initialize()
    
    def _setup_logging(self, log_level: str):
        """设置日志系统"""
        # 创建logs目录
        log_dir = Path('logs')
        log_dir.mkdir(exist_ok=True)
        
        # 配置日志格式
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
        # 文件日志
        log_file = log_dir / f'gesture_control_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format=log_format,
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
    
    def _initialize(self):
        """初始化所有组件"""
        try:
            self.logger.info("初始化手势控制应用...")
            
            # 加载配置
            self._load_config()
            
            # 初始化实时推理系统
            self.realtime_inference = RealtimeInference(
                model_path=self.model_path,
                camera_id=self.camera_id,
                sequence_length=self.config['sequence_length'],
                fps_limit=self.config['fps_limit'],
                confidence_threshold=self.config['confidence_threshold']
            )
            
            # 初始化指令转换器
            self.command_converter = CommandConverter(
                mapping_config=self.config_path,
                min_confidence=self.config['confidence_threshold'],
                min_duration=self.config['min_duration']
            )
            
            # 初始化执行器
            self.system_executor = SystemExecutor()
            self.media_executor = MediaExecutor()
            self.navigation_executor = NavigationExecutor()
            
            # 注册执行器
            self.command_converter.register_executor(
                CommandType.SYSTEM, self.system_executor.execute_command
            )
            self.command_converter.register_executor(
                CommandType.MEDIA, self.media_executor.execute_command
            )
            self.command_converter.register_executor(
                CommandType.NAVIGATION, self.navigation_executor.execute_command
            )
            
            # 初始化可视化器
            if self.config['enable_visualization']:
                self.visualizer = RealtimeVisualizer("Gesture Control System")
            
            # 添加回调函数
            self.realtime_inference.add_result_callback(self._process_gesture_result)
            
            if self.visualizer:
                self.realtime_inference.add_result_callback(self._visualization_callback)
            
            self.logger.info("手势控制应用初始化完成")
            
        except Exception as e:
            self.logger.error(f"初始化失败: {e}")
            raise
    
    def _load_config(self):
        """加载配置文件"""
        if self.config_path and Path(self.config_path).exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                
                # 更新配置
                self.config.update(config_data.get('app_config', {}))
                
                self.logger.info(f"已加载配置文件: {self.config_path}")
                
            except Exception as e:
                self.logger.error(f"加载配置文件失败: {e}")
    
    def _process_gesture_result(self, gesture_result: Dict):
        """处理手势识别结果"""
        try:
            if self.paused:
                return
            
            self.stats['total_gestures'] += 1
            
            # 转换为指令并执行
            command_result = self.command_converter.process_gesture_result(gesture_result)
            
            if command_result:
                self.stats['total_commands'] += 1
                
                if command_result['execution_success']:
                    self.stats['successful_executions'] += 1
                else:
                    self.stats['failed_executions'] += 1
                
                # 记录指令日志
                if self.config['log_commands']:
                    self._log_command(command_result)
            
        except Exception as e:
            self.logger.error(f"处理手势结果失败: {e}")
    
    def _visualization_callback(self, result_data: Dict):
        """可视化回调函数"""
        try:
            if self.visualizer and not self.paused:
                # 添加应用状态信息
                result_data['app_stats'] = self.get_statistics()
                result_data['app_status'] = 'Running' if self.running else 'Stopped'
                
                if not self.visualizer.show_result(result_data):
                    # 用户请求退出
                    self.stop()
        
        except Exception as e:
            self.logger.error(f"可视化回调失败: {e}")
    
    def _log_command(self, command_result: Dict):
        """记录指令日志"""
        try:
            command = command_result['command']
            success = command_result['execution_success']
            
            log_msg = (
                f"指令执行: {command['gesture_name']} -> "
                f"{command['action_type']} ({command['command_type']}) - "
                f"{'成功' if success else '失败'} - "
                f"置信度: {command['confidence']:.2f}"
            )
            
            if success:
                self.logger.info(log_msg)
            else:
                self.logger.warning(log_msg)
                
        except Exception as e:
            self.logger.error(f"记录指令日志失败: {e}")
    
    def start(self):
        """启动应用"""
        if self.running:
            self.logger.warning("应用已在运行")
            return
        
        try:
            self.logger.info("启动手势控制应用...")
            
            self.running = True
            self.paused = False
            self.stats['start_time'] = time.time()
            
            # 启动实时推理
            self.realtime_inference.start()
            
            self.logger.info("手势控制应用已启动")
            
        except Exception as e:
            self.logger.error(f"启动应用失败: {e}")
            self.running = False
            raise
    
    def stop(self):
        """停止应用"""
        if not self.running:
            return
        
        self.logger.info("正在停止手势控制应用...")
        
        self.running = False
        
        # 停止实时推理
        if self.realtime_inference:
            self.realtime_inference.stop()
        
        # 清理可视化器
        if self.visualizer:
            self.visualizer.cleanup()
        
        # 打印最终统计
        self._print_final_stats()
        
        self.logger.info("手势控制应用已停止")
    
    def pause(self):
        """暂停应用"""
        self.paused = True
        self.logger.info("应用已暂停")
    
    def resume(self):
        """恢复应用"""
        self.paused = False
        self.logger.info("应用已恢复")
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算运行时间
        if stats['start_time']:
            stats['runtime'] = time.time() - stats['start_time']
        else:
            stats['runtime'] = 0
        
        # 计算成功率
        if stats['total_commands'] > 0:
            stats['success_rate'] = stats['successful_executions'] / stats['total_commands']
        else:
            stats['success_rate'] = 0.0
        
        # 添加系统状态
        if self.realtime_inference:
            stats.update(self.realtime_inference.get_system_status())
        
        # 添加转换器统计
        if self.command_converter:
            stats.update(self.command_converter.get_statistics())
        
        return stats
    
    def _print_final_stats(self):
        """打印最终统计信息"""
        stats = self.get_statistics()
        
        self.logger.info("=== 运行统计 ===")
        self.logger.info(f"运行时间: {stats['runtime']:.1f}秒")
        self.logger.info(f"总手势数: {stats['total_gestures']}")
        self.logger.info(f"总指令数: {stats['total_commands']}")
        self.logger.info(f"成功执行: {stats['successful_executions']}")
        self.logger.info(f"执行失败: {stats['failed_executions']}")
        self.logger.info(f"成功率: {stats['success_rate']:.2%}")
        self.logger.info(f"平均FPS: {stats.get('fps', 0):.1f}")
    
    def run_interactive(self):
        """运行交互模式"""
        self.start()
        
        try:
            print("\n=== 手势控制系统 ===")
            print("指令:")
            print("  q - 退出")
            print("  p - 暂停/恢复")
            print("  s - 显示统计")
            print("  h - 显示帮助")
            print("\n系统已启动，开始手势识别...\n")
            
            while self.running:
                try:
                    # 非阻塞输入检查
                    import select
                    import sys
                    
                    if sys.stdin in select.select([sys.stdin], [], [], 0.1)[0]:
                        command = input().strip().lower()
                        
                        if command == 'q':
                            break
                        elif command == 'p':
                            if self.paused:
                                self.resume()
                                print("系统已恢复")
                            else:
                                self.pause()
                                print("系统已暂停")
                        elif command == 's':
                            self._print_stats()
                        elif command == 'h':
                            self._print_help()
                    
                    time.sleep(0.1)
                    
                except (EOFError, KeyboardInterrupt):
                    break
                except Exception as e:
                    # Windows下可能不支持select，使用简单的输入检查
                    time.sleep(0.1)
        
        except KeyboardInterrupt:
            print("\n用户中断")
        
        finally:
            self.stop()
    
    def _print_stats(self):
        """打印当前统计信息"""
        stats = self.get_statistics()
        
        print("\n=== 当前统计 ===")
        print(f"运行时间: {stats['runtime']:.1f}秒")
        print(f"总手势数: {stats['total_gestures']}")
        print(f"总指令数: {stats['total_commands']}")
        print(f"成功率: {stats['success_rate']:.2%}")
        print(f"当前FPS: {stats.get('fps', 0):.1f}")
        print(f"状态: {'暂停' if self.paused else '运行中'}")
        print()
    
    def _print_help(self):
        """打印帮助信息"""
        print("\n=== 帮助信息 ===")
        print("支持的手势:")
        print("  静态手势: thumbs_up, thumbs_down, stop, ok, victory, point_up, point_down, point_left, point_right, fist")
        print("  动态手势: wave, swipe_left, swipe_right, zoom_in, zoom_out")
        print("\n手势功能:")
        print("  thumbs_up - 确认")
        print("  thumbs_down - 取消")
        print("  stop - 停止媒体")
        print("  ok - 鼠标点击")
        print("  point_up/down - 音量调节")
        print("  point_left/right - 导航")
        print("  wave - 切换窗口")
        print("  swipe_left/right - 滑动")
        print("  zoom_in/out - 缩放")
        print()
    
    def cleanup(self):
        """清理资源"""
        self.stop()
        
        if self.realtime_inference:
            self.realtime_inference.cleanup()
    
    def __del__(self):
        """析构函数"""
        self.cleanup()

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='手势识别控制系统')
    parser.add_argument('--model', '-m', required=True, help='模型文件路径')
    parser.add_argument('--config', '-c', help='配置文件路径')
    parser.add_argument('--camera', '-cam', type=int, default=0, help='摄像头ID')
    parser.add_argument('--log-level', '-l', default='INFO', 
                       choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       help='日志级别')
    parser.add_argument('--no-gui', action='store_true', help='禁用图形界面')
    
    args = parser.parse_args()
    
    # 检查模型文件
    if not Path(args.model).exists():
        print(f"错误: 模型文件不存在: {args.model}")
        print("请先训练模型并转换为ONNX格式")
        return 1
    
    try:
        # 创建应用
        app = GestureControlApp(
            model_path=args.model,
            config_path=args.config,
            camera_id=args.camera,
            log_level=args.log_level
        )
        
        # 禁用GUI模式
        if args.no_gui:
            app.config['enable_visualization'] = False
            app.visualizer = None
        
        # 运行应用
        app.run_interactive()
        
        return 0
        
    except Exception as e:
        print(f"应用运行失败: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())