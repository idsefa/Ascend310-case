#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
绘图工具

提供性能分析和数据可视化功能
"""

import os
import json
import time
from typing import Dict, Any, List, Optional, Tuple, Union
import logging
from pathlib import Path
from datetime import datetime, timedelta

try:
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches
    from matplotlib.animation import FuncAnimation
    import seaborn as sns
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    plt = None
    patches = None
    FuncAnimation = None
    sns = None

import numpy as np
import cv2

class PlotUtils:
    """
    绘图工具类
    
    提供各种数据可视化功能
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化绘图工具
        
        Args:
            config: 绘图配置
        """
        if not MATPLOTLIB_AVAILABLE:
            raise ImportError("matplotlib和seaborn未安装，无法使用绘图功能")
            
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # 设置绘图样式
        self._setup_style()
        
        # 数据存储
        self.performance_data = {
            'timestamps': [],
            'fps': [],
            'detection_time': [],
            'tracking_time': [],
            'total_time': [],
            'memory_usage': [],
            'cpu_usage': [],
            'gpu_usage': []
        }
        
        self.tracking_data = {
            'frame_ids': [],
            'track_counts': [],
            'detection_counts': [],
            'track_lifetimes': [],
            'track_positions': {}
        }
        
    def _setup_style(self):
        """
        设置绘图样式
        """
        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False
        
        # 设置seaborn样式
        if sns:
            sns.set_style("whitegrid")
            sns.set_palette("husl")
            
        # 设置matplotlib样式
        plt.style.use('seaborn-v0_8' if hasattr(plt.style, 'available') and 'seaborn-v0_8' in plt.style.available else 'default')
        
    def add_performance_data(self, 
                           fps: float,
                           detection_time: float,
                           tracking_time: float,
                           total_time: float,
                           memory_usage: float = 0.0,
                           cpu_usage: float = 0.0,
                           gpu_usage: float = 0.0):
        """
        添加性能数据
        
        Args:
            fps: 帧率
            detection_time: 检测时间(ms)
            tracking_time: 跟踪时间(ms)
            total_time: 总时间(ms)
            memory_usage: 内存使用率(%)
            cpu_usage: CPU使用率(%)
            gpu_usage: GPU使用率(%)
        """
        current_time = time.time()
        
        self.performance_data['timestamps'].append(current_time)
        self.performance_data['fps'].append(fps)
        self.performance_data['detection_time'].append(detection_time)
        self.performance_data['tracking_time'].append(tracking_time)
        self.performance_data['total_time'].append(total_time)
        self.performance_data['memory_usage'].append(memory_usage)
        self.performance_data['cpu_usage'].append(cpu_usage)
        self.performance_data['gpu_usage'].append(gpu_usage)
        
        # 限制数据长度
        max_points = self.config.get('max_data_points', 1000)
        for key in self.performance_data:
            if len(self.performance_data[key]) > max_points:
                self.performance_data[key] = self.performance_data[key][-max_points:]
                
    def add_tracking_data(self,
                         frame_id: int,
                         track_count: int,
                         detection_count: int,
                         track_positions: Dict[int, Tuple[float, float]]):
        """
        添加跟踪数据
        
        Args:
            frame_id: 帧ID
            track_count: 跟踪目标数量
            detection_count: 检测目标数量
            track_positions: 跟踪位置 {track_id: (x, y)}
        """
        self.tracking_data['frame_ids'].append(frame_id)
        self.tracking_data['track_counts'].append(track_count)
        self.tracking_data['detection_counts'].append(detection_count)
        
        # 更新轨迹位置
        for track_id, position in track_positions.items():
            if track_id not in self.tracking_data['track_positions']:
                self.tracking_data['track_positions'][track_id] = []
            self.tracking_data['track_positions'][track_id].append({
                'frame_id': frame_id,
                'position': position
            })
            
        # 限制数据长度
        max_points = self.config.get('max_data_points', 1000)
        for key in ['frame_ids', 'track_counts', 'detection_counts']:
            if len(self.tracking_data[key]) > max_points:
                self.tracking_data[key] = self.tracking_data[key][-max_points:]
                
    def plot_performance_overview(self, save_path: Optional[str] = None) -> str:
        """
        绘制性能概览图
        
        Args:
            save_path: 保存路径
            
        Returns:
            图片路径
        """
        if not self.performance_data['timestamps']:
            raise ValueError("没有性能数据可绘制")
            
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle('性能监控概览', fontsize=16, fontweight='bold')
        
        # 转换时间戳为相对时间
        start_time = self.performance_data['timestamps'][0]
        relative_times = [(t - start_time) / 60 for t in self.performance_data['timestamps']]  # 分钟
        
        # FPS图
        axes[0, 0].plot(relative_times, self.performance_data['fps'], 'b-', linewidth=2)
        axes[0, 0].set_title('帧率 (FPS)')
        axes[0, 0].set_xlabel('时间 (分钟)')
        axes[0, 0].set_ylabel('FPS')
        axes[0, 0].grid(True, alpha=0.3)
        
        # 处理时间图
        axes[0, 1].plot(relative_times, self.performance_data['detection_time'], 'r-', label='检测时间', linewidth=2)
        axes[0, 1].plot(relative_times, self.performance_data['tracking_time'], 'g-', label='跟踪时间', linewidth=2)
        axes[0, 1].plot(relative_times, self.performance_data['total_time'], 'k-', label='总时间', linewidth=2)
        axes[0, 1].set_title('处理时间')
        axes[0, 1].set_xlabel('时间 (分钟)')
        axes[0, 1].set_ylabel('时间 (ms)')
        axes[0, 1].legend()
        axes[0, 1].grid(True, alpha=0.3)
        
        # 资源使用图
        axes[1, 0].plot(relative_times, self.performance_data['cpu_usage'], 'orange', label='CPU', linewidth=2)
        axes[1, 0].plot(relative_times, self.performance_data['memory_usage'], 'purple', label='内存', linewidth=2)
        if any(self.performance_data['gpu_usage']):
            axes[1, 0].plot(relative_times, self.performance_data['gpu_usage'], 'red', label='GPU', linewidth=2)
        axes[1, 0].set_title('资源使用率')
        axes[1, 0].set_xlabel('时间 (分钟)')
        axes[1, 0].set_ylabel('使用率 (%)')
        axes[1, 0].legend()
        axes[1, 0].grid(True, alpha=0.3)
        
        # 性能分布图
        fps_data = self.performance_data['fps']
        if fps_data:
            axes[1, 1].hist(fps_data, bins=30, alpha=0.7, color='skyblue', edgecolor='black')
            axes[1, 1].axvline(np.mean(fps_data), color='red', linestyle='--', linewidth=2, label=f'平均值: {np.mean(fps_data):.1f}')
            axes[1, 1].set_title('FPS分布')
            axes[1, 1].set_xlabel('FPS')
            axes[1, 1].set_ylabel('频次')
            axes[1, 1].legend()
            axes[1, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # 保存图片
        if save_path is None:
            save_path = f"performance_overview_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return save_path
        
    def plot_tracking_analysis(self, save_path: Optional[str] = None) -> str:
        """
        绘制跟踪分析图
        
        Args:
            save_path: 保存路径
            
        Returns:
            图片路径
        """
        if not self.tracking_data['frame_ids']:
            raise ValueError("没有跟踪数据可绘制")
            
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle('跟踪性能分析', fontsize=16, fontweight='bold')
        
        frame_ids = self.tracking_data['frame_ids']
        
        # 目标数量变化
        axes[0, 0].plot(frame_ids, self.tracking_data['track_counts'], 'b-', label='跟踪目标', linewidth=2)
        axes[0, 0].plot(frame_ids, self.tracking_data['detection_counts'], 'r-', label='检测目标', linewidth=2)
        axes[0, 0].set_title('目标数量变化')
        axes[0, 0].set_xlabel('帧ID')
        axes[0, 0].set_ylabel('目标数量')
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)
        
        # 目标数量分布
        track_counts = self.tracking_data['track_counts']
        detection_counts = self.tracking_data['detection_counts']
        
        axes[0, 1].hist([track_counts, detection_counts], bins=20, alpha=0.7, 
                       label=['跟踪目标', '检测目标'], color=['blue', 'red'])
        axes[0, 1].set_title('目标数量分布')
        axes[0, 1].set_xlabel('目标数量')
        axes[0, 1].set_ylabel('频次')
        axes[0, 1].legend()
        axes[0, 1].grid(True, alpha=0.3)
        
        # 轨迹长度分析
        track_lengths = []
        for track_id, positions in self.tracking_data['track_positions'].items():
            track_lengths.append(len(positions))
            
        if track_lengths:
            axes[1, 0].hist(track_lengths, bins=20, alpha=0.7, color='green', edgecolor='black')
            axes[1, 0].axvline(np.mean(track_lengths), color='red', linestyle='--', 
                              linewidth=2, label=f'平均长度: {np.mean(track_lengths):.1f}')
            axes[1, 0].set_title('轨迹长度分布')
            axes[1, 0].set_xlabel('轨迹长度 (帧数)')
            axes[1, 0].set_ylabel('频次')
            axes[1, 0].legend()
            axes[1, 0].grid(True, alpha=0.3)
        
        # 跟踪效率
        if len(frame_ids) > 1:
            efficiency = [t/d if d > 0 else 0 for t, d in zip(track_counts, detection_counts)]
            axes[1, 1].plot(frame_ids, efficiency, 'purple', linewidth=2)
            axes[1, 1].set_title('跟踪效率 (跟踪/检测)')
            axes[1, 1].set_xlabel('帧ID')
            axes[1, 1].set_ylabel('效率比')
            axes[1, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # 保存图片
        if save_path is None:
            save_path = f"tracking_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return save_path
        
    def plot_trajectory_heatmap(self, 
                               image_shape: Tuple[int, int] = (720, 1280),
                               save_path: Optional[str] = None) -> str:
        """
        绘制轨迹热力图
        
        Args:
            image_shape: 图像尺寸 (height, width)
            save_path: 保存路径
            
        Returns:
            图片路径
        """
        if not self.tracking_data['track_positions']:
            raise ValueError("没有轨迹数据可绘制")
            
        # 创建热力图数据
        height, width = image_shape
        heatmap = np.zeros((height // 10, width // 10))  # 降采样以提高性能
        
        for track_id, positions in self.tracking_data['track_positions'].items():
            for pos_data in positions:
                x, y = pos_data['position']
                # 转换到热力图坐标
                hx = int(y / 10) if y < height else height // 10 - 1
                hy = int(x / 10) if x < width else width // 10 - 1
                
                if 0 <= hx < heatmap.shape[0] and 0 <= hy < heatmap.shape[1]:
                    heatmap[hx, hy] += 1
                    
        # 绘制热力图
        plt.figure(figsize=(12, 8))
        
        if sns:
            sns.heatmap(heatmap, cmap='hot', cbar_kws={'label': '访问频次'})
        else:
            plt.imshow(heatmap, cmap='hot', aspect='auto')
            plt.colorbar(label='访问频次')
            
        plt.title('目标轨迹热力图', fontsize=16, fontweight='bold')
        plt.xlabel('X坐标 (×10)')
        plt.ylabel('Y坐标 (×10)')
        
        # 保存图片
        if save_path is None:
            save_path = f"trajectory_heatmap_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return save_path
        
    def plot_real_time_dashboard(self, save_path: Optional[str] = None) -> str:
        """
        绘制实时仪表板
        
        Args:
            save_path: 保存路径
            
        Returns:
            图片路径
        """
        fig = plt.figure(figsize=(16, 10))
        gs = fig.add_gridspec(3, 4, hspace=0.3, wspace=0.3)
        
        # 获取最近的数据
        recent_count = min(100, len(self.performance_data['timestamps']))
        if recent_count == 0:
            raise ValueError("没有数据可绘制")
            
        recent_times = self.performance_data['timestamps'][-recent_count:]
        start_time = recent_times[0] if recent_times else time.time()
        relative_times = [(t - start_time) for t in recent_times]
        
        # 实时FPS
        ax1 = fig.add_subplot(gs[0, :2])
        ax1.plot(relative_times, self.performance_data['fps'][-recent_count:], 'b-', linewidth=3)
        ax1.set_title('实时FPS', fontsize=14, fontweight='bold')
        ax1.set_ylabel('FPS')
        ax1.grid(True, alpha=0.3)
        
        # 当前FPS显示
        current_fps = self.performance_data['fps'][-1] if self.performance_data['fps'] else 0
        ax1.text(0.02, 0.98, f'当前FPS: {current_fps:.1f}', 
                transform=ax1.transAxes, fontsize=12, fontweight='bold',
                bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.8),
                verticalalignment='top')
        
        # 处理时间
        ax2 = fig.add_subplot(gs[0, 2:])
        ax2.plot(relative_times, self.performance_data['total_time'][-recent_count:], 'r-', linewidth=3)
        ax2.set_title('处理时间', fontsize=14, fontweight='bold')
        ax2.set_ylabel('时间 (ms)')
        ax2.grid(True, alpha=0.3)
        
        # 当前处理时间
        current_time = self.performance_data['total_time'][-1] if self.performance_data['total_time'] else 0
        ax2.text(0.02, 0.98, f'当前时间: {current_time:.1f}ms', 
                transform=ax2.transAxes, fontsize=12, fontweight='bold',
                bbox=dict(boxstyle='round', facecolor='lightcoral', alpha=0.8),
                verticalalignment='top')
        
        # 资源使用
        ax3 = fig.add_subplot(gs[1, :])
        ax3.plot(relative_times, self.performance_data['cpu_usage'][-recent_count:], 'orange', label='CPU', linewidth=2)
        ax3.plot(relative_times, self.performance_data['memory_usage'][-recent_count:], 'purple', label='内存', linewidth=2)
        if any(self.performance_data['gpu_usage']):
            ax3.plot(relative_times, self.performance_data['gpu_usage'][-recent_count:], 'red', label='GPU', linewidth=2)
        ax3.set_title('资源使用率', fontsize=14, fontweight='bold')
        ax3.set_ylabel('使用率 (%)')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        # 跟踪统计
        if self.tracking_data['frame_ids']:
            recent_track_count = min(100, len(self.tracking_data['frame_ids']))
            
            ax4 = fig.add_subplot(gs[2, :2])
            track_frames = self.tracking_data['frame_ids'][-recent_track_count:]
            track_counts = self.tracking_data['track_counts'][-recent_track_count:]
            detection_counts = self.tracking_data['detection_counts'][-recent_track_count:]
            
            ax4.plot(track_frames, track_counts, 'b-', label='跟踪目标', linewidth=2)
            ax4.plot(track_frames, detection_counts, 'r-', label='检测目标', linewidth=2)
            ax4.set_title('目标数量', fontsize=14, fontweight='bold')
            ax4.set_xlabel('帧ID')
            ax4.set_ylabel('数量')
            ax4.legend()
            ax4.grid(True, alpha=0.3)
            
            # 当前目标数量
            current_tracks = track_counts[-1] if track_counts else 0
            current_detections = detection_counts[-1] if detection_counts else 0
            ax4.text(0.02, 0.98, f'跟踪: {current_tracks}\n检测: {current_detections}', 
                    transform=ax4.transAxes, fontsize=12, fontweight='bold',
                    bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.8),
                    verticalalignment='top')
        
        # 性能统计
        ax5 = fig.add_subplot(gs[2, 2:])
        
        # 计算统计信息
        if self.performance_data['fps']:
            fps_stats = {
                '平均FPS': np.mean(self.performance_data['fps']),
                '最大FPS': np.max(self.performance_data['fps']),
                '最小FPS': np.min(self.performance_data['fps']),
                '标准差': np.std(self.performance_data['fps'])
            }
            
            stats_text = '\n'.join([f'{k}: {v:.1f}' for k, v in fps_stats.items()])
            ax5.text(0.1, 0.9, stats_text, transform=ax5.transAxes, 
                    fontsize=12, verticalalignment='top',
                    bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
                    
        ax5.set_title('性能统计', fontsize=14, fontweight='bold')
        ax5.axis('off')
        
        # 添加时间戳
        fig.suptitle(f'实时监控仪表板 - {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', 
                    fontsize=16, fontweight='bold')
        
        # 保存图片
        if save_path is None:
            save_path = f"dashboard_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return save_path
        
    def export_data(self, save_path: str):
        """
        导出数据到JSON文件
        
        Args:
            save_path: 保存路径
        """
        export_data = {
            'performance_data': self.performance_data,
            'tracking_data': self.tracking_data,
            'export_time': datetime.now().isoformat(),
            'config': self.config
        }
        
        with open(save_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
            
        self.logger.info(f"数据已导出到: {save_path}")
        
    def load_data(self, load_path: str):
        """
        从JSON文件加载数据
        
        Args:
            load_path: 加载路径
        """
        with open(load_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        self.performance_data = data.get('performance_data', {})
        self.tracking_data = data.get('tracking_data', {})
        
        self.logger.info(f"数据已从 {load_path} 加载")
        
    def clear_data(self):
        """
        清空所有数据
        """
        self.performance_data = {
            'timestamps': [],
            'fps': [],
            'detection_time': [],
            'tracking_time': [],
            'total_time': [],
            'memory_usage': [],
            'cpu_usage': [],
            'gpu_usage': []
        }
        
        self.tracking_data = {
            'frame_ids': [],
            'track_counts': [],
            'detection_counts': [],
            'track_lifetimes': [],
            'track_positions': {}
        }
        
        self.logger.info("数据已清空")
        
    def get_summary_stats(self) -> Dict[str, Any]:
        """
        获取汇总统计信息
        
        Returns:
            统计信息字典
        """
        stats = {}
        
        # 性能统计
        if self.performance_data['fps']:
            stats['performance'] = {
                'avg_fps': np.mean(self.performance_data['fps']),
                'max_fps': np.max(self.performance_data['fps']),
                'min_fps': np.min(self.performance_data['fps']),
                'std_fps': np.std(self.performance_data['fps']),
                'avg_detection_time': np.mean(self.performance_data['detection_time']),
                'avg_tracking_time': np.mean(self.performance_data['tracking_time']),
                'avg_total_time': np.mean(self.performance_data['total_time']),
                'total_frames': len(self.performance_data['fps'])
            }
            
        # 跟踪统计
        if self.tracking_data['track_counts']:
            stats['tracking'] = {
                'avg_track_count': np.mean(self.tracking_data['track_counts']),
                'max_track_count': np.max(self.tracking_data['track_counts']),
                'avg_detection_count': np.mean(self.tracking_data['detection_counts']),
                'max_detection_count': np.max(self.tracking_data['detection_counts']),
                'total_tracks': len(self.tracking_data['track_positions']),
                'total_frames': len(self.tracking_data['frame_ids'])
            }
            
        return stats

def create_plot_config(output_dir: str = "./plots") -> Dict[str, Any]:
    """
    创建绘图配置
    
    Args:
        output_dir: 输出目录
        
    Returns:
        配置字典
    """
    return {
        'output_dir': output_dir,
        'max_data_points': 1000,
        'figure_size': (12, 8),
        'dpi': 300,
        'style': 'seaborn',
        'color_palette': 'husl',
        'font_size': 12,
        'line_width': 2,
        'grid_alpha': 0.3,
        'save_format': 'png'
    }