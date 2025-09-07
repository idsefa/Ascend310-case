#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可视化器

实现目标检测和跟踪结果的可视化绘制
"""

import cv2
import numpy as np
from typing import List, Dict, Any, Tuple, Optional
import colorsys
import logging

class Visualizer:
    """
    可视化器
    
    负责绘制检测框、跟踪轨迹、统计信息等
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化可视化器
        
        Args:
            config: 可视化配置
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # 可视化参数
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_scale = 0.6
        self.thickness = 2
        self.text_thickness = 1
        
        # 颜色配置
        self.detection_color = self.config.get('detection_color', (0, 255, 0))  # 绿色
        self.tracking_color = self.config.get('tracking_color', (255, 0, 0))    # 蓝色
        self.text_color = self.config.get('text_color', (255, 255, 255))        # 白色
        self.background_color = self.config.get('background_color', (0, 0, 0))  # 黑色
        
        # 显示选项
        self.show_detections = self.config.get('show_detections', True)
        self.show_tracks = self.config.get('show_tracks', True)
        self.show_trajectories = self.config.get('show_trajectories', True)
        self.show_ids = self.config.get('show_ids', True)
        self.show_confidence = self.config.get('show_confidence', True)
        self.show_fps = self.config.get('show_fps', True)
        self.show_stats = self.config.get('show_stats', True)
        
        # 轨迹历史
        self.trajectory_history = {}
        self.max_trajectory_length = self.config.get('max_trajectory_length', 30)
        
        # 颜色生成器
        self.track_colors = {}
        self.color_generator = self._create_color_generator()
        
    def _create_color_generator(self):
        """
        创建颜色生成器
        
        Yields:
            BGR颜色元组
        """
        hue_step = 0.618033988749895  # 黄金比例
        hue = 0
        
        while True:
            # 使用HSV颜色空间生成鲜艳的颜色
            rgb = colorsys.hsv_to_rgb(hue, 0.8, 0.9)
            bgr = (int(rgb[2] * 255), int(rgb[1] * 255), int(rgb[0] * 255))
            yield bgr
            hue = (hue + hue_step) % 1.0
            
    def _get_track_color(self, track_id: int) -> Tuple[int, int, int]:
        """
        获取跟踪目标的颜色
        
        Args:
            track_id: 跟踪ID
            
        Returns:
            BGR颜色元组
        """
        if track_id not in self.track_colors:
            self.track_colors[track_id] = next(self.color_generator)
        return self.track_colors[track_id]
        
    def draw_detections(self, image: np.ndarray, detections: List[Dict[str, Any]]) -> np.ndarray:
        """
        绘制检测结果
        
        Args:
            image: 输入图像
            detections: 检测结果列表
            
        Returns:
            绘制后的图像
        """
        if not self.show_detections or not detections:
            return image
            
        result_image = image.copy()
        
        for detection in detections:
            # 获取边界框
            bbox = detection.get('bbox', [])
            if len(bbox) != 4:
                continue
                
            x1, y1, x2, y2 = map(int, bbox)
            
            # 绘制检测框
            cv2.rectangle(result_image, (x1, y1), (x2, y2), 
                         self.detection_color, self.thickness)
            
            # 准备标签文本
            label_parts = []
            
            # 类别名称
            class_name = detection.get('class_name', 'Unknown')
            label_parts.append(class_name)
            
            # 置信度
            if self.show_confidence and 'confidence' in detection:
                confidence = detection['confidence']
                label_parts.append(f'{confidence:.2f}')
                
            label = ' '.join(label_parts)
            
            # 计算文本尺寸
            (text_width, text_height), baseline = cv2.getTextSize(
                label, self.font, self.font_scale, self.text_thickness
            )
            
            # 绘制文本背景
            cv2.rectangle(result_image, 
                         (x1, y1 - text_height - baseline - 5),
                         (x1 + text_width + 5, y1),
                         self.detection_color, -1)
            
            # 绘制文本
            cv2.putText(result_image, label,
                       (x1 + 2, y1 - baseline - 2),
                       self.font, self.font_scale, self.text_color,
                       self.text_thickness)
                       
        return result_image
        
    def draw_tracks(self, image: np.ndarray, tracks: List[Any]) -> np.ndarray:
        """
        绘制跟踪结果
        
        Args:
            image: 输入图像
            tracks: 跟踪结果列表
            
        Returns:
            绘制后的图像
        """
        if not self.show_tracks or not tracks:
            return image
            
        result_image = image.copy()
        
        for track in tracks:
            # 检查跟踪状态
            if not hasattr(track, 'is_confirmed') or not track.is_confirmed():
                continue
                
            # 获取跟踪ID和边界框
            track_id = track.track_id
            bbox = track.to_tlbr()  # [x1, y1, x2, y2]
            
            if len(bbox) != 4:
                continue
                
            x1, y1, x2, y2 = map(int, bbox)
            
            # 获取跟踪颜色
            color = self._get_track_color(track_id)
            
            # 绘制跟踪框
            cv2.rectangle(result_image, (x1, y1), (x2, y2), color, self.thickness)
            
            # 绘制跟踪ID
            if self.show_ids:
                label = f'ID:{track_id}'
                
                # 计算文本尺寸
                (text_width, text_height), baseline = cv2.getTextSize(
                    label, self.font, self.font_scale, self.text_thickness
                )
                
                # 绘制文本背景
                cv2.rectangle(result_image,
                             (x1, y2 + 5),
                             (x1 + text_width + 5, y2 + text_height + baseline + 10),
                             color, -1)
                
                # 绘制文本
                cv2.putText(result_image, label,
                           (x1 + 2, y2 + text_height + baseline + 7),
                           self.font, self.font_scale, self.text_color,
                           self.text_thickness)
                           
            # 更新轨迹历史
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            
            if track_id not in self.trajectory_history:
                self.trajectory_history[track_id] = []
                
            self.trajectory_history[track_id].append((center_x, center_y))
            
            # 限制轨迹长度
            if len(self.trajectory_history[track_id]) > self.max_trajectory_length:
                self.trajectory_history[track_id].pop(0)
                
        return result_image
        
    def draw_trajectories(self, image: np.ndarray) -> np.ndarray:
        """
        绘制轨迹
        
        Args:
            image: 输入图像
            
        Returns:
            绘制后的图像
        """
        if not self.show_trajectories:
            return image
            
        result_image = image.copy()
        
        for track_id, trajectory in self.trajectory_history.items():
            if len(trajectory) < 2:
                continue
                
            color = self._get_track_color(track_id)
            
            # 绘制轨迹线
            for i in range(1, len(trajectory)):
                # 计算透明度（越新的点越不透明）
                alpha = i / len(trajectory)
                thickness = max(1, int(self.thickness * alpha))
                
                cv2.line(result_image, trajectory[i-1], trajectory[i], 
                        color, thickness)
                        
            # 绘制当前位置点
            if trajectory:
                cv2.circle(result_image, trajectory[-1], 4, color, -1)
                
        return result_image
        
    def draw_fps(self, image: np.ndarray, fps: float) -> np.ndarray:
        """
        绘制FPS信息
        
        Args:
            image: 输入图像
            fps: 帧率
            
        Returns:
            绘制后的图像
        """
        if not self.show_fps:
            return image
            
        result_image = image.copy()
        
        # FPS文本
        fps_text = f'FPS: {fps:.1f}'
        
        # 计算文本尺寸
        (text_width, text_height), baseline = cv2.getTextSize(
            fps_text, self.font, self.font_scale, self.text_thickness
        )
        
        # 绘制文本背景
        cv2.rectangle(result_image,
                     (10, 10),
                     (20 + text_width, 20 + text_height + baseline),
                     self.background_color, -1)
        
        # 绘制文本
        cv2.putText(result_image, fps_text,
                   (15, 15 + text_height),
                   self.font, self.font_scale, self.text_color,
                   self.text_thickness)
                   
        return result_image
        
    def draw_statistics(self, image: np.ndarray, stats: Dict[str, Any]) -> np.ndarray:
        """
        绘制统计信息
        
        Args:
            image: 输入图像
            stats: 统计信息
            
        Returns:
            绘制后的图像
        """
        if not self.show_stats or not stats:
            return image
            
        result_image = image.copy()
        
        # 准备统计文本
        stat_lines = []
        
        if 'detection_count' in stats:
            stat_lines.append(f"Detections: {stats['detection_count']}")
            
        if 'track_count' in stats:
            stat_lines.append(f"Tracks: {stats['track_count']}")
            
        if 'processing_time' in stats:
            stat_lines.append(f"Time: {stats['processing_time']:.1f}ms")
            
        if not stat_lines:
            return result_image
            
        # 计算文本区域尺寸
        max_width = 0
        total_height = 0
        line_heights = []
        
        for line in stat_lines:
            (text_width, text_height), baseline = cv2.getTextSize(
                line, self.font, self.font_scale, self.text_thickness
            )
            max_width = max(max_width, text_width)
            line_height = text_height + baseline + 5
            line_heights.append(line_height)
            total_height += line_height
            
        # 绘制背景
        start_y = image.shape[0] - total_height - 20
        cv2.rectangle(result_image,
                     (10, start_y - 10),
                     (20 + max_width, image.shape[0] - 10),
                     self.background_color, -1)
        
        # 绘制统计文本
        current_y = start_y
        for i, line in enumerate(stat_lines):
            cv2.putText(result_image, line,
                       (15, current_y + line_heights[i] - 5),
                       self.font, self.font_scale, self.text_color,
                       self.text_thickness)
            current_y += line_heights[i]
            
        return result_image
        
    def draw_all(self, image: np.ndarray, 
                detections: Optional[List[Dict[str, Any]]] = None,
                tracks: Optional[List[Any]] = None,
                fps: Optional[float] = None,
                stats: Optional[Dict[str, Any]] = None) -> np.ndarray:
        """
        绘制所有可视化元素
        
        Args:
            image: 输入图像
            detections: 检测结果
            tracks: 跟踪结果
            fps: 帧率
            stats: 统计信息
            
        Returns:
            绘制后的图像
        """
        result_image = image.copy()
        
        # 绘制检测结果
        if detections:
            result_image = self.draw_detections(result_image, detections)
            
        # 绘制跟踪结果
        if tracks:
            result_image = self.draw_tracks(result_image, tracks)
            
        # 绘制轨迹
        result_image = self.draw_trajectories(result_image)
        
        # 绘制FPS
        if fps is not None:
            result_image = self.draw_fps(result_image, fps)
            
        # 绘制统计信息
        if stats:
            result_image = self.draw_statistics(result_image, stats)
            
        return result_image
        
    def create_legend(self, width: int = 300, height: int = 200) -> np.ndarray:
        """
        创建图例
        
        Args:
            width: 图例宽度
            height: 图例高度
            
        Returns:
            图例图像
        """
        legend = np.zeros((height, width, 3), dtype=np.uint8)
        
        # 标题
        title = "Legend"
        cv2.putText(legend, title, (10, 30),
                   self.font, 0.8, self.text_color, 2)
        
        y_offset = 60
        
        # 检测框图例
        if self.show_detections:
            cv2.rectangle(legend, (10, y_offset), (40, y_offset + 20),
                         self.detection_color, 2)
            cv2.putText(legend, "Detection", (50, y_offset + 15),
                       self.font, self.font_scale, self.text_color,
                       self.text_thickness)
            y_offset += 35
            
        # 跟踪框图例
        if self.show_tracks:
            cv2.rectangle(legend, (10, y_offset), (40, y_offset + 20),
                         self.tracking_color, 2)
            cv2.putText(legend, "Tracking", (50, y_offset + 15),
                       self.font, self.font_scale, self.text_color,
                       self.text_thickness)
            y_offset += 35
            
        # 轨迹图例
        if self.show_trajectories:
            cv2.line(legend, (10, y_offset + 10), (40, y_offset + 10),
                    self.tracking_color, 3)
            cv2.putText(legend, "Trajectory", (50, y_offset + 15),
                       self.font, self.font_scale, self.text_color,
                       self.text_thickness)
                       
        return legend
        
    def reset_trajectories(self) -> None:
        """
        重置轨迹历史
        """
        self.trajectory_history.clear()
        self.logger.debug("轨迹历史已重置")
        
    def cleanup_old_tracks(self, active_track_ids: List[int]) -> None:
        """
        清理不活跃的跟踪轨迹
        
        Args:
            active_track_ids: 当前活跃的跟踪ID列表
        """
        # 移除不活跃的轨迹
        inactive_ids = set(self.trajectory_history.keys()) - set(active_track_ids)
        for track_id in inactive_ids:
            del self.trajectory_history[track_id]
            if track_id in self.track_colors:
                del self.track_colors[track_id]
                
        self.logger.debug(f"清理了 {len(inactive_ids)} 个不活跃轨迹")
        
    def save_visualization(self, image: np.ndarray, output_path: str) -> bool:
        """
        保存可视化结果
        
        Args:
            image: 可视化图像
            output_path: 输出路径
            
        Returns:
            是否保存成功
        """
        try:
            cv2.imwrite(output_path, image)
            self.logger.info(f"可视化结果已保存到: {output_path}")
            return True
        except Exception as e:
            self.logger.error(f"保存可视化结果失败: {e}")
            return False
            
    def update_config(self, config: Dict[str, Any]) -> None:
        """
        更新配置
        
        Args:
            config: 新配置
        """
        self.config.update(config)
        
        # 更新显示选项
        self.show_detections = self.config.get('show_detections', True)
        self.show_tracks = self.config.get('show_tracks', True)
        self.show_trajectories = self.config.get('show_trajectories', True)
        self.show_ids = self.config.get('show_ids', True)
        self.show_confidence = self.config.get('show_confidence', True)
        self.show_fps = self.config.get('show_fps', True)
        self.show_stats = self.config.get('show_stats', True)
        
        self.logger.info("可视化配置已更新")