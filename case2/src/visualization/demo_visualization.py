#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可视化演示脚本

展示各种可视化功能的使用方法
"""

import os
import sys
import time
import argparse
import threading
from pathlib import Path
from typing import Dict, Any, Optional

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import cv2
import numpy as np

from src.visualization.visualizer import Visualizer
from src.visualization.gui_interface import GUIInterface
from src.visualization.web_interface import WebInterface
from src.visualization.plot_utils import PlotUtils, create_plot_config
from src.utils.logger import setup_logger

class VisualizationDemo:
    """
    可视化演示类
    
    展示各种可视化功能
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化演示
        
        Args:
            config: 配置参数
        """
        self.config = config or {}
        self.logger = setup_logger('visualization_demo')
        
        # 创建输出目录
        self.output_dir = Path(self.config.get('output_dir', './demo_output'))
        self.output_dir.mkdir(exist_ok=True)
        
        # 初始化可视化组件
        self.visualizer = None
        self.gui_interface = None
        self.web_interface = None
        self.plot_utils = None
        
        # 演示数据
        self.demo_running = False
        self.frame_count = 0
        
    def setup_components(self):
        """
        设置可视化组件
        """
        try:
            # 基础可视化器
            self.visualizer = Visualizer({
                'show_fps': True,
                'show_info': True,
                'track_history_length': 30
            })
            
            # 绘图工具
            plot_config = create_plot_config(str(self.output_dir / 'plots'))
            self.plot_utils = PlotUtils(plot_config)
            
            self.logger.info("可视化组件初始化完成")
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            
    def demo_basic_visualization(self):
        """
        演示基础可视化功能
        """
        self.logger.info("开始基础可视化演示")
        
        # 创建测试图像
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        frame[:] = (50, 50, 50)  # 深灰色背景
        
        # 模拟检测结果
        detections = [
            {'bbox': [100, 100, 200, 200], 'confidence': 0.95, 'class_id': 0, 'class_name': 'person'},
            {'bbox': [300, 150, 400, 250], 'confidence': 0.87, 'class_id': 1, 'class_name': 'car'},
            {'bbox': [450, 200, 550, 300], 'confidence': 0.92, 'class_id': 0, 'class_name': 'person'}
        ]
        
        # 模拟跟踪结果
        tracks = [
            {
                'track_id': 1,
                'bbox': [105, 105, 195, 195],
                'confidence': 0.95,
                'class_name': 'person',
                'trajectory': [(110, 110), (108, 108), (105, 105)]
            },
            {
                'track_id': 2,
                'bbox': [305, 155, 395, 245],
                'confidence': 0.87,
                'class_name': 'car',
                'trajectory': [(310, 160), (308, 158), (305, 155)]
            }
        ]
        
        # 绘制检测结果
        frame_with_detections = self.visualizer.draw_detections(frame.copy(), detections)
        cv2.imwrite(str(self.output_dir / 'demo_detections.jpg'), frame_with_detections)
        
        # 绘制跟踪结果
        frame_with_tracks = self.visualizer.draw_tracks(frame.copy(), tracks)
        cv2.imwrite(str(self.output_dir / 'demo_tracks.jpg'), frame_with_tracks)
        
        # 绘制轨迹
        frame_with_trajectories = self.visualizer.draw_trajectories(frame.copy(), tracks)
        cv2.imwrite(str(self.output_dir / 'demo_trajectories.jpg'), frame_with_trajectories)
        
        # 绘制完整结果
        stats = {
            'fps': 25.6,
            'detection_count': len(detections),
            'track_count': len(tracks),
            'processing_time': 35.2
        }
        
        frame_complete = self.visualizer.draw_complete_frame(
            frame.copy(), detections, tracks, stats
        )
        cv2.imwrite(str(self.output_dir / 'demo_complete.jpg'), frame_complete)
        
        self.logger.info(f"基础可视化演示完成，结果保存到: {self.output_dir}")
        
    def demo_gui_interface(self):
        """
        演示GUI界面
        """
        try:
            self.logger.info("启动GUI界面演示")
            
            # 创建GUI界面
            self.gui_interface = GUIInterface({
                'window_title': '昇腾310B目标跟踪系统 - 演示',
                'window_size': (1200, 800)
            })
            
            # 设置回调函数
            self.gui_interface.set_callbacks(
                start_callback=self._gui_start_callback,
                stop_callback=self._gui_stop_callback,
                config_callback=self._gui_config_callback
            )
            
            # 启动GUI（阻塞）
            self.gui_interface.run()
            
        except ImportError:
            self.logger.warning("tkinter未安装，跳过GUI演示")
        except Exception as e:
            self.logger.error(f"GUI演示失败: {e}")
            
    def demo_web_interface(self):
        """
        演示Web界面
        """
        try:
            self.logger.info("启动Web界面演示")
            
            # 创建Web界面
            self.web_interface = WebInterface({
                'host': '127.0.0.1',
                'port': 5000,
                'debug': False
            })
            
            # 设置回调函数
            self.web_interface.set_callbacks(
                start_callback=self._web_start_callback,
                stop_callback=self._web_stop_callback,
                config_callback=self._web_config_callback
            )
            
            # 启动Web服务器（非阻塞）
            self.web_interface.run(threaded=True)
            
            # 模拟数据更新
            self._simulate_web_data()
            
        except ImportError:
            self.logger.warning("Flask未安装，跳过Web演示")
        except Exception as e:
            self.logger.error(f"Web演示失败: {e}")
            
    def demo_plot_utils(self):
        """
        演示绘图工具
        """
        self.logger.info("开始绘图工具演示")
        
        # 生成模拟数据
        self._generate_demo_data()
        
        try:
            # 绘制性能概览
            perf_path = self.plot_utils.plot_performance_overview(
                str(self.output_dir / 'performance_overview.png')
            )
            self.logger.info(f"性能概览图已保存: {perf_path}")
            
            # 绘制跟踪分析
            track_path = self.plot_utils.plot_tracking_analysis(
                str(self.output_dir / 'tracking_analysis.png')
            )
            self.logger.info(f"跟踪分析图已保存: {track_path}")
            
            # 绘制轨迹热力图
            heatmap_path = self.plot_utils.plot_trajectory_heatmap(
                image_shape=(480, 640),
                save_path=str(self.output_dir / 'trajectory_heatmap.png')
            )
            self.logger.info(f"轨迹热力图已保存: {heatmap_path}")
            
            # 绘制实时仪表板
            dashboard_path = self.plot_utils.plot_real_time_dashboard(
                str(self.output_dir / 'dashboard.png')
            )
            self.logger.info(f"实时仪表板已保存: {dashboard_path}")
            
            # 导出数据
            data_path = str(self.output_dir / 'demo_data.json')
            self.plot_utils.export_data(data_path)
            self.logger.info(f"数据已导出: {data_path}")
            
            # 获取统计信息
            stats = self.plot_utils.get_summary_stats()
            self.logger.info(f"统计信息: {stats}")
            
        except ImportError:
            self.logger.warning("matplotlib未安装，跳过绘图演示")
        except Exception as e:
            self.logger.error(f"绘图演示失败: {e}")
            
    def _generate_demo_data(self):
        """
        生成演示数据
        """
        import random
        import math
        
        # 生成性能数据
        for i in range(200):
            # 模拟FPS波动
            base_fps = 25 + 5 * math.sin(i * 0.1)
            fps = base_fps + random.uniform(-2, 2)
            
            # 模拟处理时间
            detection_time = 15 + random.uniform(-3, 3)
            tracking_time = 8 + random.uniform(-2, 2)
            total_time = detection_time + tracking_time + random.uniform(0, 5)
            
            # 模拟资源使用
            cpu_usage = 60 + 20 * math.sin(i * 0.05) + random.uniform(-5, 5)
            memory_usage = 45 + 10 * math.cos(i * 0.03) + random.uniform(-3, 3)
            gpu_usage = 70 + 15 * math.sin(i * 0.08) + random.uniform(-8, 8)
            
            self.plot_utils.add_performance_data(
                fps=max(0, fps),
                detection_time=max(0, detection_time),
                tracking_time=max(0, tracking_time),
                total_time=max(0, total_time),
                memory_usage=max(0, min(100, memory_usage)),
                cpu_usage=max(0, min(100, cpu_usage)),
                gpu_usage=max(0, min(100, gpu_usage))
            )
            
        # 生成跟踪数据
        track_positions = {}
        for i in range(200):
            # 模拟目标数量变化
            track_count = max(0, int(3 + 2 * math.sin(i * 0.02) + random.uniform(-1, 1)))
            detection_count = max(track_count, int(track_count + random.uniform(0, 2)))
            
            # 生成轨迹位置
            current_positions = {}
            for track_id in range(1, track_count + 1):
                # 模拟目标移动
                x = 320 + 200 * math.sin(i * 0.01 + track_id)
                y = 240 + 100 * math.cos(i * 0.015 + track_id)
                current_positions[track_id] = (x, y)
                
            self.plot_utils.add_tracking_data(
                frame_id=i,
                track_count=track_count,
                detection_count=detection_count,
                track_positions=current_positions
            )
            
    def _gui_start_callback(self, source):
        """
        GUI开始回调
        """
        self.logger.info(f"GUI: 开始跟踪，源: {source}")
        self.demo_running = True
        self._simulate_tracking_data()
        
    def _gui_stop_callback(self):
        """
        GUI停止回调
        """
        self.logger.info("GUI: 停止跟踪")
        self.demo_running = False
        
    def _gui_config_callback(self, config):
        """
        GUI配置回调
        """
        self.logger.info(f"GUI: 配置更新: {config}")
        
    def _web_start_callback(self, source):
        """
        Web开始回调
        """
        self.logger.info(f"Web: 开始跟踪，源: {source}")
        self.demo_running = True
        self._simulate_tracking_data()
        
    def _web_stop_callback(self):
        """
        Web停止回调
        """
        self.logger.info("Web: 停止跟踪")
        self.demo_running = False
        
    def _web_config_callback(self, config):
        """
        Web配置回调
        """
        self.logger.info(f"Web: 配置更新: {config}")
        
    def _simulate_tracking_data(self):
        """
        模拟跟踪数据
        """
        def update_loop():
            while self.demo_running:
                # 创建模拟帧
                frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
                
                # 添加一些模拟目标
                cv2.rectangle(frame, (100, 100), (200, 200), (0, 255, 0), 2)
                cv2.rectangle(frame, (300, 150), (400, 250), (255, 0, 0), 2)
                
                # 更新界面
                if self.gui_interface:
                    self.gui_interface.update_frame(frame)
                    stats = {
                        'fps': 25.0 + np.random.uniform(-2, 2),
                        'detection_count': np.random.randint(1, 5),
                        'track_count': np.random.randint(1, 4),
                        'processing_time': 30.0 + np.random.uniform(-5, 5)
                    }
                    self.gui_interface.update_statistics(stats)
                    
                if self.web_interface:
                    self.web_interface.update_frame(frame)
                    stats = {
                        'fps': 25.0 + np.random.uniform(-2, 2),
                        'detection_count': np.random.randint(1, 5),
                        'track_count': np.random.randint(1, 4),
                        'processing_time': 30.0 + np.random.uniform(-5, 5)
                    }
                    self.web_interface.update_statistics(stats)
                    
                self.frame_count += 1
                time.sleep(0.04)  # ~25 FPS
                
        threading.Thread(target=update_loop, daemon=True).start()
        
    def _simulate_web_data(self):
        """
        模拟Web数据更新
        """
        def data_loop():
            while True:
                if self.web_interface:
                    # 创建模拟帧
                    frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
                    
                    # 添加时间戳
                    timestamp = time.strftime('%H:%M:%S')
                    cv2.putText(frame, timestamp, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    
                    self.web_interface.update_frame(frame)
                    
                time.sleep(1)
                
        threading.Thread(target=data_loop, daemon=True).start()
        
    def run_all_demos(self):
        """
        运行所有演示
        """
        self.logger.info("开始可视化功能演示")
        
        # 设置组件
        self.setup_components()
        
        # 基础可视化演示
        self.demo_basic_visualization()
        
        # 绘图工具演示
        self.demo_plot_utils()
        
        self.logger.info("所有演示完成")
        
def main():
    """
    主函数
    """
    parser = argparse.ArgumentParser(description='可视化功能演示')
    parser.add_argument('--demo', choices=['all', 'basic', 'gui', 'web', 'plot'], 
                       default='all', help='演示类型')
    parser.add_argument('--output-dir', default='./demo_output', help='输出目录')
    parser.add_argument('--web-port', type=int, default=5000, help='Web服务器端口')
    
    args = parser.parse_args()
    
    # 创建演示配置
    config = {
        'output_dir': args.output_dir,
        'web_port': args.web_port
    }
    
    # 创建演示实例
    demo = VisualizationDemo(config)
    
    try:
        if args.demo == 'all':
            demo.run_all_demos()
        elif args.demo == 'basic':
            demo.setup_components()
            demo.demo_basic_visualization()
        elif args.demo == 'gui':
            demo.setup_components()
            demo.demo_gui_interface()
        elif args.demo == 'web':
            demo.setup_components()
            demo.demo_web_interface()
            print(f"Web界面已启动: http://127.0.0.1:{args.web_port}")
            print("按Ctrl+C退出")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\n演示结束")
        elif args.demo == 'plot':
            demo.setup_components()
            demo.demo_plot_utils()
            
    except KeyboardInterrupt:
        print("\n演示被用户中断")
    except Exception as e:
        print(f"演示失败: {e}")
        
if __name__ == '__main__':
    main()