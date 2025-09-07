#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B实时目标跟踪系统主程序

集成SSD MobileNet目标检测和DeepSORT多目标跟踪算法
支持视频文件、摄像头和RTSP流输入
"""

import os
import sys
import argparse
import time
import signal
from pathlib import Path
from typing import Optional, Dict, Any, List

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import cv2
import numpy as np

from src.detection.ssd_detector import SSDDetector
from src.tracking.deepsort_tracker import DeepSORTTracker
from src.utils.video_processor import VideoProcessor
from src.utils.config_manager import ConfigManager
from src.utils.performance_monitor import PerformanceMonitor
from src.utils.logger import init_logging, get_main_logger, get_performance_logger

class AscendTrackingSystem:
    """
    昇腾310B实时目标跟踪系统主类
    
    整合目标检测、多目标跟踪、视频处理等功能
    """
    
    def __init__(self, config_path: str):
        """
        初始化跟踪系统
        
        Args:
            config_path: 配置文件路径
        """
        self.config_manager = ConfigManager()
        self.config = self.config_manager.load_config(config_path)
        
        # 初始化日志系统
        init_logging(self.config.get('logging', {}))
        self.logger = get_main_logger()
        self.perf_logger = get_performance_logger()
        
        # 初始化组件
        self.detector: Optional[SSDDetector] = None
        self.tracker: Optional[DeepSORTTracker] = None
        self.video_processor: Optional[VideoProcessor] = None
        self.performance_monitor: Optional[PerformanceMonitor] = None
        
        # 运行状态
        self.running = False
        self.frame_count = 0
        self.start_time = None
        
        # 统计信息
        self.stats = {
            'total_frames': 0,
            'total_detections': 0,
            'total_tracks': 0,
            'avg_fps': 0.0,
            'avg_detection_time': 0.0,
            'avg_tracking_time': 0.0
        }
        
        self.logger.info("昇腾跟踪系统初始化完成")
        
    def initialize_components(self) -> bool:
        """
        初始化系统组件
        
        Returns:
            是否初始化成功
        """
        try:
            # 初始化检测器
            detection_config = self.config.get('detection', {})
            self.detector = SSDDetector(detection_config)
            if not self.detector.load_model():
                self.logger.error("检测器模型加载失败")
                return False
            self.logger.info("检测器初始化成功")
            
            # 初始化跟踪器
            tracking_config = self.config.get('tracking', {})
            self.tracker = DeepSORTTracker(tracking_config)
            if not self.tracker.load_model():
                self.logger.error("跟踪器模型加载失败")
                return False
            self.logger.info("跟踪器初始化成功")
            
            # 初始化性能监控
            monitor_config = self.config.get('performance', {})
            self.performance_monitor = PerformanceMonitor(monitor_config)
            self.logger.info("性能监控初始化成功")
            
            return True
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            return False
            
    def setup_video_source(self, source: str, output_path: Optional[str] = None) -> bool:
        """
        设置视频源
        
        Args:
            source: 视频源路径（文件、摄像头ID或RTSP URL）
            output_path: 输出视频路径（可选）
            
        Returns:
            是否设置成功
        """
        try:
            video_config = self.config.get('video', {})
            self.video_processor = VideoProcessor(
                source=source,
                output_path=output_path,
                **video_config
            )
            
            if not self.video_processor.open():
                self.logger.error(f"无法打开视频源: {source}")
                return False
                
            self.logger.info(f"视频源设置成功: {source}")
            return True
            
        except Exception as e:
            self.logger.error(f"视频源设置失败: {e}")
            return False
            
    def process_frame(self, frame: np.ndarray) -> tuple:
        """
        处理单帧图像
        
        Args:
            frame: 输入帧
            
        Returns:
            (处理后的帧, 检测结果, 跟踪结果)
        """
        # 目标检测
        detection_start = time.time()
        detections = self.detector.detect(frame)
        detection_time = time.time() - detection_start
        
        # 多目标跟踪
        tracking_start = time.time()
        tracks = self.tracker.update(detections, frame)
        tracking_time = time.time() - tracking_start
        
        # 绘制结果
        result_frame = self._draw_results(frame.copy(), detections, tracks)
        
        # 更新统计信息
        self.stats['total_detections'] += len(detections)
        self.stats['total_tracks'] = len([t for t in tracks if t.is_confirmed()])
        
        # 记录性能数据
        if self.performance_monitor:
            self.performance_monitor.record_frame(
                detection_time=detection_time,
                tracking_time=tracking_time,
                total_time=detection_time + tracking_time,
                detections=len(detections),
                tracks=len(tracks)
            )
            
        return result_frame, detections, tracks
        
    def _draw_results(self, frame: np.ndarray, detections: List, tracks: List) -> np.ndarray:
        """
        在帧上绘制检测和跟踪结果
        
        Args:
            frame: 输入帧
            detections: 检测结果
            tracks: 跟踪结果
            
        Returns:
            绘制结果的帧
        """
        # 绘制检测框
        for detection in detections:
            bbox = detection.get('bbox', [])
            if len(bbox) == 4:
                x1, y1, x2, y2 = map(int, bbox)
                confidence = detection.get('confidence', 0.0)
                class_name = detection.get('class_name', 'unknown')
                
                # 绘制检测框（绿色）
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                
                # 绘制标签
                label = f"{class_name}: {confidence:.2f}"
                cv2.putText(frame, label, (x1, y1 - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                           
        # 绘制跟踪轨迹
        for track in tracks:
            if not track.is_confirmed():
                continue
                
            bbox = track.to_tlbr()
            track_id = track.track_id
            
            # 绘制跟踪框（蓝色）
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
            
            # 绘制轨迹ID
            cv2.putText(frame, f"ID: {track_id}", (x1, y2 + 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                       
            # 绘制轨迹历史（可选）
            if hasattr(track, 'history') and len(track.history) > 1:
                points = [(int(p[0] + p[2]/2), int(p[1] + p[3]/2)) for p in track.history[-10:]]
                for i in range(1, len(points)):
                    cv2.line(frame, points[i-1], points[i], (255, 255, 0), 2)
                    
        # 绘制统计信息
        self._draw_stats(frame)
        
        return frame
        
    def _draw_stats(self, frame: np.ndarray) -> None:
        """
        在帧上绘制统计信息
        
        Args:
            frame: 输入帧
        """
        height, width = frame.shape[:2]
        
        # 计算FPS
        if self.start_time:
            elapsed = time.time() - self.start_time
            fps = self.frame_count / elapsed if elapsed > 0 else 0
        else:
            fps = 0
            
        # 绘制信息背景
        cv2.rectangle(frame, (10, 10), (300, 120), (0, 0, 0), -1)
        cv2.rectangle(frame, (10, 10), (300, 120), (255, 255, 255), 2)
        
        # 绘制统计信息
        info_lines = [
            f"FPS: {fps:.1f}",
            f"Frame: {self.frame_count}",
            f"Detections: {self.stats['total_detections']}",
            f"Active Tracks: {self.stats['total_tracks']}"
        ]
        
        for i, line in enumerate(info_lines):
            y = 30 + i * 20
            cv2.putText(frame, line, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.5, (255, 255, 255), 1)
                       
    def run(self, source: str, output_path: Optional[str] = None, 
           display: bool = True) -> bool:
        """
        运行跟踪系统
        
        Args:
            source: 视频源
            output_path: 输出路径
            display: 是否显示结果
            
        Returns:
            是否运行成功
        """
        try:
            # 初始化组件
            if not self.initialize_components():
                return False
                
            # 设置视频源
            if not self.setup_video_source(source, output_path):
                return False
                
            self.running = True
            self.start_time = time.time()
            self.frame_count = 0
            
            self.logger.info("开始处理视频流")
            
            while self.running:
                # 读取帧
                frame = self.video_processor.read_frame()
                if frame is None:
                    self.logger.info("视频流结束")
                    break
                    
                self.frame_count += 1
                
                # 处理帧
                result_frame, detections, tracks = self.process_frame(frame)
                
                # 写入输出视频
                if output_path:
                    self.video_processor.write_frame(result_frame)
                    
                # 显示结果
                if display:
                    cv2.imshow('Ascend Tracking System', result_frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q') or key == 27:  # 'q' 或 ESC 退出
                        break
                    elif key == ord('p'):  # 'p' 暂停
                        cv2.waitKey(0)
                        
                # 定期输出性能统计
                if self.frame_count % 100 == 0:
                    self._log_performance()
                    
            self.logger.info("视频处理完成")
            return True
            
        except KeyboardInterrupt:
            self.logger.info("用户中断处理")
            return True
        except Exception as e:
            self.logger.error(f"处理过程中发生错误: {e}")
            return False
        finally:
            self.cleanup()
            
    def _log_performance(self) -> None:
        """
        记录性能统计信息
        """
        if self.start_time:
            elapsed = time.time() - self.start_time
            fps = self.frame_count / elapsed if elapsed > 0 else 0
            
            self.perf_logger.info(
                f"处理进度 - 帧数: {self.frame_count}, "
                f"FPS: {fps:.2f}, "
                f"检测总数: {self.stats['total_detections']}, "
                f"活跃跟踪: {self.stats['total_tracks']}"
            )
            
    def stop(self) -> None:
        """
        停止系统运行
        """
        self.running = False
        self.logger.info("系统停止信号已发送")
        
    def cleanup(self) -> None:
        """
        清理资源
        """
        try:
            if self.video_processor:
                self.video_processor.release()
                
            if self.detector:
                self.detector.cleanup()
                
            if self.tracker:
                self.tracker.cleanup()
                
            if self.performance_monitor:
                # 生成性能报告
                report = self.performance_monitor.generate_report()
                self.logger.info(f"性能报告: {report}")
                
            cv2.destroyAllWindows()
            self.logger.info("资源清理完成")
            
        except Exception as e:
            self.logger.error(f"资源清理时发生错误: {e}")
            
def signal_handler(signum, frame):
    """
    信号处理函数
    """
    print("\n接收到中断信号，正在停止系统...")
    if hasattr(signal_handler, 'system'):
        signal_handler.system.stop()
        
def parse_arguments():
    """
    解析命令行参数
    """
    parser = argparse.ArgumentParser(
        description='昇腾310B实时目标跟踪系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python main.py --source 0                          # 使用摄像头
  python main.py --source video.mp4                  # 处理视频文件
  python main.py --source rtsp://192.168.1.100:554  # 处理RTSP流
  python main.py --source video.mp4 --output result.mp4 --no-display
        """
    )
    
    parser.add_argument(
        '--source', '-s',
        type=str,
        required=True,
        help='视频源：文件路径、摄像头ID(0,1,...)或RTSP URL'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        help='输出视频文件路径'
    )
    
    parser.add_argument(
        '--config', '-c',
        type=str,
        default='config.yaml',
        help='配置文件路径 (默认: config.yaml)'
    )
    
    parser.add_argument(
        '--no-display',
        action='store_true',
        help='不显示实时结果窗口'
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
    # 解析命令行参数
    args = parse_arguments()
    
    # 检查配置文件
    if not os.path.exists(args.config):
        print(f"错误: 配置文件不存在: {args.config}")
        return 1
        
    # 处理视频源参数
    source = args.source
    if source.isdigit():
        source = int(source)  # 摄像头ID
        
    try:
        # 创建跟踪系统
        system = AscendTrackingSystem(args.config)
        
        # 设置信号处理
        signal_handler.system = system
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # 运行系统
        success = system.run(
            source=source,
            output_path=args.output,
            display=not args.no_display
        )
        
        return 0 if success else 1
        
    except Exception as e:
        print(f"系统运行失败: {e}")
        return 1
        
if __name__ == '__main__':
    sys.exit(main())