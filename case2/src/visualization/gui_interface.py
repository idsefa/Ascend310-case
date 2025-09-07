#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GUI界面

提供图形用户界面控制目标跟踪系统
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk
import threading
import queue
import time
from typing import Dict, Any, Optional, Callable
import logging

class GUIInterface:
    """
    GUI界面类
    
    提供图形用户界面控制和显示功能
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化GUI界面
        
        Args:
            config: GUI配置
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # 主窗口
        self.root = tk.Tk()
        self.root.title("昇腾310B目标跟踪系统")
        self.root.geometry("1200x800")
        
        # 状态变量
        self.is_running = False
        self.current_source = None
        self.frame_queue = queue.Queue(maxsize=10)
        
        # 回调函数
        self.start_callback = None
        self.stop_callback = None
        self.config_callback = None
        
        # 统计信息
        self.stats = {
            'fps': 0.0,
            'detection_count': 0,
            'track_count': 0,
            'processing_time': 0.0
        }
        
        # 创建界面
        self._create_widgets()
        self._setup_layout()
        self._bind_events()
        
        # 启动显示线程
        self.display_thread = threading.Thread(target=self._display_loop, daemon=True)
        self.display_thread.start()
        
    def _create_widgets(self):
        """
        创建界面组件
        """
        # 主框架
        self.main_frame = ttk.Frame(self.root)
        
        # 控制面板
        self.control_frame = ttk.LabelFrame(self.main_frame, text="控制面板", padding=10)
        
        # 视频源选择
        self.source_frame = ttk.Frame(self.control_frame)
        ttk.Label(self.source_frame, text="视频源:").pack(side=tk.LEFT, padx=5)
        
        self.source_var = tk.StringVar(value="摄像头")
        self.source_combo = ttk.Combobox(self.source_frame, textvariable=self.source_var,
                                        values=["摄像头", "视频文件", "RTSP流"],
                                        state="readonly", width=15)
        self.source_combo.pack(side=tk.LEFT, padx=5)
        
        self.browse_button = ttk.Button(self.source_frame, text="浏览", 
                                       command=self._browse_file)
        self.browse_button.pack(side=tk.LEFT, padx=5)
        
        # 控制按钮
        self.button_frame = ttk.Frame(self.control_frame)
        
        self.start_button = ttk.Button(self.button_frame, text="开始", 
                                      command=self._start_tracking)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(self.button_frame, text="停止", 
                                     command=self._stop_tracking, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        self.config_button = ttk.Button(self.button_frame, text="配置", 
                                       command=self._open_config)
        self.config_button.pack(side=tk.LEFT, padx=5)
        
        self.save_button = ttk.Button(self.button_frame, text="保存", 
                                     command=self._save_frame)
        self.save_button.pack(side=tk.LEFT, padx=5)
        
        # 显示选项
        self.display_frame = ttk.LabelFrame(self.control_frame, text="显示选项", padding=5)
        
        self.show_detections_var = tk.BooleanVar(value=True)
        self.show_detections_check = ttk.Checkbutton(self.display_frame, 
                                                    text="显示检测框",
                                                    variable=self.show_detections_var)
        self.show_detections_check.pack(anchor=tk.W)
        
        self.show_tracks_var = tk.BooleanVar(value=True)
        self.show_tracks_check = ttk.Checkbutton(self.display_frame, 
                                                 text="显示跟踪框",
                                                 variable=self.show_tracks_var)
        self.show_tracks_check.pack(anchor=tk.W)
        
        self.show_trajectories_var = tk.BooleanVar(value=True)
        self.show_trajectories_check = ttk.Checkbutton(self.display_frame, 
                                                       text="显示轨迹",
                                                       variable=self.show_trajectories_var)
        self.show_trajectories_check.pack(anchor=tk.W)
        
        self.show_fps_var = tk.BooleanVar(value=True)
        self.show_fps_check = ttk.Checkbutton(self.display_frame, 
                                              text="显示FPS",
                                              variable=self.show_fps_var)
        self.show_fps_check.pack(anchor=tk.W)
        
        # 统计信息面板
        self.stats_frame = ttk.LabelFrame(self.main_frame, text="统计信息", padding=10)
        
        self.fps_label = ttk.Label(self.stats_frame, text="FPS: 0.0")
        self.fps_label.pack(anchor=tk.W, pady=2)
        
        self.detection_label = ttk.Label(self.stats_frame, text="检测数量: 0")
        self.detection_label.pack(anchor=tk.W, pady=2)
        
        self.track_label = ttk.Label(self.stats_frame, text="跟踪数量: 0")
        self.track_label.pack(anchor=tk.W, pady=2)
        
        self.time_label = ttk.Label(self.stats_frame, text="处理时间: 0.0ms")
        self.time_label.pack(anchor=tk.W, pady=2)
        
        # 视频显示区域
        self.video_frame = ttk.LabelFrame(self.main_frame, text="视频显示", padding=5)
        
        self.video_label = ttk.Label(self.video_frame, text="等待视频输入...", 
                                     anchor=tk.CENTER)
        self.video_label.pack(expand=True, fill=tk.BOTH)
        
        # 日志区域
        self.log_frame = ttk.LabelFrame(self.main_frame, text="日志信息", padding=5)
        
        self.log_text = tk.Text(self.log_frame, height=8, wrap=tk.WORD)
        self.log_scrollbar = ttk.Scrollbar(self.log_frame, orient=tk.VERTICAL, 
                                          command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=self.log_scrollbar.set)
        
    def _setup_layout(self):
        """
        设置布局
        """
        # 主框架
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 左侧控制面板
        left_frame = ttk.Frame(self.main_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        # 控制面板布局
        self.control_frame.pack(fill=tk.X, pady=(0, 10))
        self.source_frame.pack(fill=tk.X, pady=5)
        self.button_frame.pack(fill=tk.X, pady=5)
        self.display_frame.pack(fill=tk.X, pady=5)
        
        # 统计信息面板
        self.stats_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 日志面板
        self.log_frame.pack(fill=tk.BOTH, expand=True)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 右侧视频显示
        self.video_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
    def _bind_events(self):
        """
        绑定事件
        """
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
        self.source_combo.bind("<<ComboboxSelected>>", self._on_source_changed)
        
        # 绑定显示选项变化事件
        self.show_detections_var.trace('w', self._on_display_option_changed)
        self.show_tracks_var.trace('w', self._on_display_option_changed)
        self.show_trajectories_var.trace('w', self._on_display_option_changed)
        self.show_fps_var.trace('w', self._on_display_option_changed)
        
    def _browse_file(self):
        """
        浏览文件
        """
        if self.source_var.get() == "视频文件":
            filename = filedialog.askopenfilename(
                title="选择视频文件",
                filetypes=[("视频文件", "*.mp4 *.avi *.mov *.mkv"), 
                          ("所有文件", "*.*")]
            )
            if filename:
                self.current_source = filename
                self.log(f"选择视频文件: {filename}")
        elif self.source_var.get() == "RTSP流":
            # 弹出输入对话框
            rtsp_url = tk.simpledialog.askstring("RTSP流地址", "请输入RTSP流地址:")
            if rtsp_url:
                self.current_source = rtsp_url
                self.log(f"设置RTSP流: {rtsp_url}")
                
    def _start_tracking(self):
        """
        开始跟踪
        """
        if self.is_running:
            return
            
        # 确定视频源
        source_type = self.source_var.get()
        if source_type == "摄像头":
            self.current_source = 0
        elif source_type == "视频文件" and not self.current_source:
            messagebox.showwarning("警告", "请先选择视频文件")
            return
        elif source_type == "RTSP流" and not self.current_source:
            messagebox.showwarning("警告", "请先设置RTSP流地址")
            return
            
        self.is_running = True
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        
        # 调用开始回调
        if self.start_callback:
            threading.Thread(target=self.start_callback, 
                           args=(self.current_source,), daemon=True).start()
            
        self.log(f"开始跟踪，视频源: {self.current_source}")
        
    def _stop_tracking(self):
        """
        停止跟踪
        """
        if not self.is_running:
            return
            
        self.is_running = False
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        
        # 调用停止回调
        if self.stop_callback:
            self.stop_callback()
            
        self.log("停止跟踪")
        
    def _open_config(self):
        """
        打开配置窗口
        """
        config_window = ConfigWindow(self.root, self.config)
        self.root.wait_window(config_window.window)
        
        # 获取更新的配置
        if hasattr(config_window, 'result_config'):
            self.config.update(config_window.result_config)
            if self.config_callback:
                self.config_callback(self.config)
            self.log("配置已更新")
            
    def _save_frame(self):
        """
        保存当前帧
        """
        if not hasattr(self, 'current_frame') or self.current_frame is None:
            messagebox.showwarning("警告", "没有可保存的帧")
            return
            
        filename = filedialog.asksaveasfilename(
            title="保存图像",
            defaultextension=".jpg",
            filetypes=[("JPEG文件", "*.jpg"), ("PNG文件", "*.png"), 
                      ("所有文件", "*.*")]
        )
        
        if filename:
            cv2.imwrite(filename, self.current_frame)
            self.log(f"图像已保存: {filename}")
            
    def _on_source_changed(self, event):
        """
        视频源改变事件
        """
        source_type = self.source_var.get()
        if source_type == "摄像头":
            self.browse_button.config(state=tk.DISABLED)
            self.current_source = 0
        else:
            self.browse_button.config(state=tk.NORMAL)
            self.current_source = None
            
    def _on_display_option_changed(self, *args):
        """
        显示选项改变事件
        """
        display_config = {
            'show_detections': self.show_detections_var.get(),
            'show_tracks': self.show_tracks_var.get(),
            'show_trajectories': self.show_trajectories_var.get(),
            'show_fps': self.show_fps_var.get()
        }
        
        if self.config_callback:
            self.config_callback({'visualization': display_config})
            
    def _display_loop(self):
        """
        显示循环
        """
        while True:
            try:
                if not self.frame_queue.empty():
                    frame = self.frame_queue.get_nowait()
                    self._update_video_display(frame)
                time.sleep(0.033)  # ~30 FPS
            except Exception as e:
                self.logger.error(f"显示循环错误: {e}")
                
    def _update_video_display(self, frame: np.ndarray):
        """
        更新视频显示
        
        Args:
            frame: 视频帧
        """
        try:
            self.current_frame = frame.copy()
            
            # 调整图像尺寸以适应显示区域
            display_width = 640
            display_height = 480
            
            h, w = frame.shape[:2]
            scale = min(display_width / w, display_height / h)
            new_w, new_h = int(w * scale), int(h * scale)
            
            resized_frame = cv2.resize(frame, (new_w, new_h))
            
            # 转换为RGB格式
            rgb_frame = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2RGB)
            
            # 转换为PIL图像
            pil_image = Image.fromarray(rgb_frame)
            
            # 转换为Tkinter图像
            tk_image = ImageTk.PhotoImage(pil_image)
            
            # 更新显示
            self.video_label.configure(image=tk_image, text="")
            self.video_label.image = tk_image  # 保持引用
            
        except Exception as e:
            self.logger.error(f"更新视频显示失败: {e}")
            
    def _on_closing(self):
        """
        窗口关闭事件
        """
        if self.is_running:
            self._stop_tracking()
        self.root.destroy()
        
    def update_frame(self, frame: np.ndarray):
        """
        更新显示帧
        
        Args:
            frame: 新的视频帧
        """
        try:
            if not self.frame_queue.full():
                self.frame_queue.put_nowait(frame)
        except queue.Full:
            pass  # 丢弃帧以避免阻塞
            
    def update_statistics(self, stats: Dict[str, Any]):
        """
        更新统计信息
        
        Args:
            stats: 统计信息
        """
        self.stats.update(stats)
        
        # 更新GUI显示
        self.root.after(0, self._update_stats_display)
        
    def _update_stats_display(self):
        """
        更新统计信息显示
        """
        self.fps_label.config(text=f"FPS: {self.stats.get('fps', 0):.1f}")
        self.detection_label.config(text=f"检测数量: {self.stats.get('detection_count', 0)}")
        self.track_label.config(text=f"跟踪数量: {self.stats.get('track_count', 0)}")
        self.time_label.config(text=f"处理时间: {self.stats.get('processing_time', 0):.1f}ms")
        
    def log(self, message: str):
        """
        添加日志消息
        
        Args:
            message: 日志消息
        """
        timestamp = time.strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {message}\n"
        
        self.root.after(0, lambda: self._append_log(log_message))
        
    def _append_log(self, message: str):
        """
        添加日志到文本框
        
        Args:
            message: 日志消息
        """
        self.log_text.insert(tk.END, message)
        self.log_text.see(tk.END)
        
        # 限制日志行数
        lines = int(self.log_text.index('end-1c').split('.')[0])
        if lines > 1000:
            self.log_text.delete('1.0', '500.0')
            
    def set_callbacks(self, start_callback: Callable = None, 
                     stop_callback: Callable = None,
                     config_callback: Callable = None):
        """
        设置回调函数
        
        Args:
            start_callback: 开始回调
            stop_callback: 停止回调
            config_callback: 配置回调
        """
        self.start_callback = start_callback
        self.stop_callback = stop_callback
        self.config_callback = config_callback
        
    def run(self):
        """
        运行GUI
        """
        self.root.mainloop()
        
class ConfigWindow:
    """
    配置窗口
    """
    
    def __init__(self, parent, config: Dict[str, Any]):
        """
        初始化配置窗口
        
        Args:
            parent: 父窗口
            config: 当前配置
        """
        self.config = config.copy()
        
        self.window = tk.Toplevel(parent)
        self.window.title("系统配置")
        self.window.geometry("500x400")
        self.window.transient(parent)
        self.window.grab_set()
        
        self._create_widgets()
        self._load_config()
        
    def _create_widgets(self):
        """
        创建配置界面组件
        """
        # 创建笔记本控件
        self.notebook = ttk.Notebook(self.window)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 检测配置页
        self.detection_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.detection_frame, text="检测配置")
        
        # 跟踪配置页
        self.tracking_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.tracking_frame, text="跟踪配置")
        
        # 显示配置页
        self.display_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.display_frame, text="显示配置")
        
        # 创建各页面内容
        self._create_detection_config()
        self._create_tracking_config()
        self._create_display_config()
        
        # 按钮框架
        self.button_frame = ttk.Frame(self.window)
        self.button_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(self.button_frame, text="确定", 
                  command=self._save_config).pack(side=tk.RIGHT, padx=5)
        ttk.Button(self.button_frame, text="取消", 
                  command=self.window.destroy).pack(side=tk.RIGHT)
        
    def _create_detection_config(self):
        """
        创建检测配置界面
        """
        # 置信度阈值
        ttk.Label(self.detection_frame, text="置信度阈值:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.confidence_var = tk.DoubleVar(value=0.5)
        confidence_scale = ttk.Scale(self.detection_frame, from_=0.1, to=1.0, 
                                   variable=self.confidence_var, orient=tk.HORIZONTAL)
        confidence_scale.grid(row=0, column=1, sticky=tk.EW, padx=5, pady=5)
        
        # NMS阈值
        ttk.Label(self.detection_frame, text="NMS阈值:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        self.nms_var = tk.DoubleVar(value=0.4)
        nms_scale = ttk.Scale(self.detection_frame, from_=0.1, to=1.0, 
                            variable=self.nms_var, orient=tk.HORIZONTAL)
        nms_scale.grid(row=1, column=1, sticky=tk.EW, padx=5, pady=5)
        
        self.detection_frame.columnconfigure(1, weight=1)
        
    def _create_tracking_config(self):
        """
        创建跟踪配置界面
        """
        # 最大年龄
        ttk.Label(self.tracking_frame, text="最大年龄:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.max_age_var = tk.IntVar(value=30)
        max_age_spin = ttk.Spinbox(self.tracking_frame, from_=1, to=100, 
                                  textvariable=self.max_age_var, width=10)
        max_age_spin.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        # 最小命中数
        ttk.Label(self.tracking_frame, text="最小命中数:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        self.min_hits_var = tk.IntVar(value=3)
        min_hits_spin = ttk.Spinbox(self.tracking_frame, from_=1, to=10, 
                                   textvariable=self.min_hits_var, width=10)
        min_hits_spin.grid(row=1, column=1, sticky=tk.W, padx=5, pady=5)
        
    def _create_display_config(self):
        """
        创建显示配置界面
        """
        # 线条粗细
        ttk.Label(self.display_frame, text="线条粗细:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.thickness_var = tk.IntVar(value=2)
        thickness_spin = ttk.Spinbox(self.display_frame, from_=1, to=10, 
                                    textvariable=self.thickness_var, width=10)
        thickness_spin.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        # 字体大小
        ttk.Label(self.display_frame, text="字体大小:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        self.font_scale_var = tk.DoubleVar(value=0.6)
        font_scale_spin = ttk.Spinbox(self.display_frame, from_=0.3, to=2.0, 
                                     increment=0.1, textvariable=self.font_scale_var, width=10)
        font_scale_spin.grid(row=1, column=1, sticky=tk.W, padx=5, pady=5)
        
    def _load_config(self):
        """
        加载当前配置
        """
        # 加载检测配置
        detection_config = self.config.get('detection', {})
        self.confidence_var.set(detection_config.get('confidence_threshold', 0.5))
        self.nms_var.set(detection_config.get('nms_threshold', 0.4))
        
        # 加载跟踪配置
        tracking_config = self.config.get('tracking', {})
        self.max_age_var.set(tracking_config.get('max_age', 30))
        self.min_hits_var.set(tracking_config.get('min_hits', 3))
        
        # 加载显示配置
        display_config = self.config.get('visualization', {})
        self.thickness_var.set(display_config.get('thickness', 2))
        self.font_scale_var.set(display_config.get('font_scale', 0.6))
        
    def _save_config(self):
        """
        保存配置
        """
        self.result_config = {
            'detection': {
                'confidence_threshold': self.confidence_var.get(),
                'nms_threshold': self.nms_var.get()
            },
            'tracking': {
                'max_age': self.max_age_var.get(),
                'min_hits': self.min_hits_var.get()
            },
            'visualization': {
                'thickness': self.thickness_var.get(),
                'font_scale': self.font_scale_var.get()
            }
        }
        
        self.window.destroy()