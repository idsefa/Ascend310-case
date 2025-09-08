#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
隔空弹琴系统主程序
基于昇腾310B AI算力的实时手势识别音乐系统

Author: AI Assistant
Date: 2024
"""

import sys
import signal
import argparse
import threading
import time
import traceback
from pathlib import Path
from typing import Dict, Any, Optional

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.config_manager import ConfigManager
from src.utils.logger_setup import setup_logger, LoggerMixin
from src.core import AscendInferenceEngine, GestureRecognizer, VideoCapture, AudioEngine

# 尝试导入GUI组件
try:
    from src.ui import create_application, MainWindow
    GUI_AVAILABLE = True
except ImportError as e:
    print(f"GUI组件不可用: {e}")
    GUI_AVAILABLE = False


class AirPianoSystem(LoggerMixin):
    """隔空弹琴系统主类"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """初始化系统
        
        Args:
            config_path: 配置文件路径
        """
        self.config_manager = ConfigManager(config_path)
        self.config = self.config_manager.get_config()
        
        # 设置日志
        log_config = self.config.get('logging', {})
        setup_logger(
            level=log_config.get('level', 'INFO'),
            log_file=log_config.get('file', 'logs/air_piano.log')
        )
        
        self.logger.info("隔空弹琴系统初始化开始")
        
        # 系统组件
        self.ascend_engine = None
        self.video_capture = None
        self.gesture_recognizer = None
        self.audio_engine = None
        self.ui_app = None
        self.main_window = None
        
        # 运行控制
        self.running = False
        self.threads = []
        self._shutdown_event = threading.Event()
        
        # 性能统计
        self.frame_count = 0
        self.start_time = None
        
        # 初始化组件
        self._initialize_components()
        
        self.logger.info("隔空弹琴系统初始化完成")
        
    def _initialize_components(self):
        """初始化系统组件"""
        try:
            self.logger.info("初始化系统组件...")
            
            # 初始化昇腾推理引擎
            ai_config = self.config.get('ascend_ai', {})
            self.ascend_engine = AscendInferenceEngine(ai_config)
            
            # 初始化视频捕获
            video_config = self.config.get('video_capture', {})
            self.video_capture = VideoCapture(video_config)
            
            # 初始化手势识别器
            gesture_config = self.config.get('gesture_recognition', {})
            self.gesture_recognizer = GestureRecognizer(
                gesture_config, 
                self.ascend_engine
            )
            
            # 初始化音频引擎
            audio_config = self.config.get('audio', {})
            self.audio_engine = AudioEngine(audio_config)
            
            self.logger.info("系统组件初始化完成")
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            self.logger.error(traceback.format_exc())
            raise
    
    def start(self):
        """启动系统"""
        try:
            self.logger.info("启动隔空弹琴系统...")
            
            if self.running:
                self.logger.warning("系统已在运行中")
                return
            
            self.running = True
            self._shutdown_event.clear()
            self.start_time = time.time()
            self.frame_count = 0
            
            # 启动各个组件
            self._start_components()
            
            # 启动主循环
            self._start_main_loop()
            
            self.logger.info("隔空弹琴系统启动成功")
            
        except Exception as e:
            self.logger.error(f"系统启动失败: {e}")
            self.logger.error(traceback.format_exc())
            self.stop()
            raise
    
    def _start_components(self):
        """启动系统组件"""
        try:
            # 启动视频捕获
            if self.video_capture:
                self.video_capture.start()
                self.logger.info("视频捕获组件已启动")
            
            # 启动手势识别器
            if self.gesture_recognizer:
                self.gesture_recognizer.start()
                self.logger.info("手势识别组件已启动")
            
            # 音频引擎已在初始化时启动
            self.logger.info("音频引擎已就绪")
            
        except Exception as e:
            self.logger.error(f"组件启动失败: {e}")
            raise
    
    def _start_main_loop(self):
        """启动主循环线程"""
        main_thread = threading.Thread(
            target=self._main_loop,
            name="MainLoop",
            daemon=True
        )
        main_thread.start()
        self.threads.append(main_thread)
    
    def _main_loop(self):
        """主循环"""
        self.logger.info("主循环启动")
        
        last_fps_time = time.time()
        fps_frame_count = 0
        
        while self.running and not self._shutdown_event.is_set():
            try:
                loop_start = time.time()
                
                # 1. 获取视频帧
                frame = None
                if self.video_capture:
                    frame = self.video_capture.get_latest_frame()
                
                if frame is not None:
                    self.frame_count += 1
                    fps_frame_count += 1
                    
                    # 2. 进行手势识别
                    gesture_result = None
                    if self.gesture_recognizer:
                        gesture_result = self.gesture_recognizer.process_frame(frame)
                    
                    # 3. 播放对应音效
                    if gesture_result and self.audio_engine:
                        gesture = gesture_result.get('gesture')
                        if gesture and gesture != 'unknown':
                            self.audio_engine.play_gesture_sound(gesture)
                    
                    # 4. 更新性能统计
                    current_time = time.time()
                    if current_time - last_fps_time >= 1.0:  # 每秒更新一次FPS
                        fps = fps_frame_count / (current_time - last_fps_time)
                        self.logger.debug(f"当前FPS: {fps:.1f}")
                        last_fps_time = current_time
                        fps_frame_count = 0
                
                # 控制循环频率（目标30 FPS）
                loop_time = time.time() - loop_start
                target_time = 1.0 / 30.0  # 30 FPS
                if loop_time < target_time:
                    time.sleep(target_time - loop_time)
                
            except Exception as e:
                self.logger.error(f"主循环错误: {e}")
                self.logger.error(traceback.format_exc())
                time.sleep(0.1)
        
        self.logger.info("主循环结束")
    
    def run_with_gui(self):
        """运行带GUI的系统"""
        if not GUI_AVAILABLE:
            self.logger.warning("GUI组件不可用，切换到无头模式")
            return self.run_headless()
        
        try:
            self.logger.info("启动GUI模式")
            
            # 初始化GUI
            self.ui_app = create_application()
            self.main_window = MainWindow(self.config)
            
            # 设置系统组件引用
            self.main_window.set_system_components(
                self.video_capture,
                self.gesture_recognizer,
                self.audio_engine
            )
            
            # 连接GUI信号到系统方法
            self.main_window.control_panel.start_requested.connect(self._on_gui_start)
            self.main_window.control_panel.stop_requested.connect(self._on_gui_stop)
            
            # 显示主窗口
            self.main_window.show()
            
            # 自动启动系统
            self.start()
            
            # 运行GUI事件循环
            result = self.ui_app.exec_()
            
            return result
            
        except Exception as e:
            self.logger.error(f"GUI运行失败: {e}")
            self.logger.error(traceback.format_exc())
            return 1
        finally:
            self.stop()
    
    def _on_gui_start(self):
        """GUI启动请求处理"""
        if not self.running:
            self.start()
    
    def _on_gui_stop(self):
        """GUI停止请求处理"""
        if self.running:
            self.stop()
    
    def run_headless(self):
        """运行无头模式（无GUI）"""
        try:
            self.logger.info("启动无头模式")
            self.start()
            
            # 等待中断信号
            try:
                while self.running:
                    time.sleep(1)
                    
                    # 每10秒输出一次状态
                    if self.frame_count > 0 and self.frame_count % 300 == 0:  # 约10秒（30fps * 10s）
                        current_time = time.time()
                        if self.start_time:
                            avg_fps = self.frame_count / (current_time - self.start_time)
                            self.logger.info(f"系统运行中 - 处理帧数: {self.frame_count}, 平均FPS: {avg_fps:.2f}")
                        
            except KeyboardInterrupt:
                self.logger.info("接收到中断信号")
            
            return 0
            
        except Exception as e:
            self.logger.error(f"无头模式运行失败: {e}")
            self.logger.error(traceback.format_exc())
            return 1
        finally:
            self.stop()
    
    def stop(self):
        """停止系统"""
        self.logger.info("停止隔空弹琴系统...")
        
        self.running = False
        self._shutdown_event.set()
        
        # 等待线程结束
        for thread in self.threads:
            if thread.is_alive():
                thread.join(timeout=2.0)
                if thread.is_alive():
                    self.logger.warning(f"线程 {thread.name} 未能正常结束")
        
        # 清理组件
        self._cleanup_components()
        
        # 输出性能统计
        self._print_performance_stats()
        
        self.logger.info("隔空弹琴系统已停止")
    
    def _cleanup_components(self):
        """清理系统组件"""
        try:
            if self.audio_engine:
                self.audio_engine.cleanup()
                self.logger.info("音频引擎已清理")
            
            if self.gesture_recognizer:
                self.gesture_recognizer.cleanup()
                self.logger.info("手势识别器已清理")
            
            if self.video_capture:
                self.video_capture.cleanup()
                self.logger.info("视频捕获已清理")
            
            if self.ascend_engine:
                self.ascend_engine.cleanup()
                self.logger.info("昇腾推理引擎已清理")
            
        except Exception as e:
            self.logger.error(f"组件清理失败: {e}")
    
    def _print_performance_stats(self):
        """打印性能统计信息"""
        if self.start_time:
            total_time = time.time() - self.start_time
            avg_fps = self.frame_count / total_time if total_time > 0 else 0
            
            self.logger.info("=== 性能统计 ===")
            self.logger.info(f"运行时间: {total_time:.2f} 秒")
            self.logger.info(f"处理帧数: {self.frame_count}")
            self.logger.info(f"平均FPS: {avg_fps:.2f}")
            
            # 获取各组件性能统计
            if self.gesture_recognizer:
                gesture_stats = self.gesture_recognizer.get_performance_stats()
                self.logger.info(f"手势识别次数: {gesture_stats.get('gestures_recognized', 0)}")
                self.logger.info(f"平均识别延迟: {gesture_stats.get('average_latency', 0)*1000:.2f} ms")
            
            if self.audio_engine:
                audio_stats = self.audio_engine.get_performance_stats()
                self.logger.info(f"音符播放次数: {audio_stats.get('notes_played', 0)}")
                self.logger.info(f"平均音频延迟: {audio_stats.get('average_latency', 0)*1000:.2f} ms")
    
    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态
        
        Returns:
            系统状态字典
        """
        status = {
            'running': self.running,
            'frame_count': self.frame_count,
            'components': {
                'ascend_engine': self.ascend_engine is not None,
                'video_capture': self.video_capture is not None and getattr(self.video_capture, 'is_running', False),
                'gesture_recognizer': self.gesture_recognizer is not None,
                'audio_engine': self.audio_engine is not None,
                'gui': self.main_window is not None
            }
        }
        
        if self.start_time:
            status['uptime'] = time.time() - self.start_time
            status['avg_fps'] = self.frame_count / status['uptime'] if status['uptime'] > 0 else 0
        
        return status


def signal_handler(signum, frame):
    """信号处理器"""
    logger.info(f"接收到信号 {signum}，正在退出...")
    sys.exit(0)


def main():
    """主函数"""
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="隔空弹琴系统 - 基于昇腾310B的实时手势识别音乐系统")
    parser.add_argument(
        "--config", 
        default="config.yaml",
        help="配置文件路径 (默认: config.yaml)"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="无头模式运行（无GUI界面）"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="日志级别 (默认: INFO)"
    )
    parser.add_argument(
        "--version",
        action="version",
        version="隔空弹琴系统 v1.0.0"
    )
    
    args = parser.parse_args()
    
    try:
        print("隔空弹琴系统 v1.0.0")
        print("基于昇腾310B AI算力的实时手势识别音乐系统")
        print("=" * 50)
        
        # 检查配置文件
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"错误: 配置文件 {config_path} 不存在")
            return 1
        
        # 创建系统实例
        system = AirPianoSystem(args.config)
        
        # 输出系统信息
        print(f"配置文件: {config_path.absolute()}")
        print(f"运行模式: {'无头模式' if args.headless else 'GUI模式'}")
        print(f"日志级别: {args.log_level}")
        print("=" * 50)
        
        # 根据模式运行
        if args.headless:
            print("启动无头模式...")
            return system.run_headless()
        else:
            print("启动GUI模式...")
            return system.run_with_gui()
            
    except KeyboardInterrupt:
        print("\n用户中断，系统退出")
        return 0
    except Exception as e:
        print(f"系统启动失败: {e}")
        print("详细错误信息:")
        print(traceback.format_exc())
        return 1


if __name__ == "__main__":
    main()