#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
主窗口界面
实现隔空弹琴系统的图形用户界面

Author: AI Assistant
Date: 2024
"""

import sys
import cv2
import numpy as np
import threading
import time
from typing import Dict, Any, Optional, Tuple
from pathlib import Path

try:
    from PyQt5.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QLabel, QSlider, QPushButton, QComboBox, QSpinBox, QCheckBox,
        QGroupBox, QGridLayout, QTextEdit, QProgressBar, QFrame,
        QSplitter, QTabWidget, QScrollArea, QMessageBox
    )
    from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread, pyqtSlot
    from PyQt5.QtGui import QPixmap, QImage, QFont, QPalette, QColor
except ImportError:
    try:
        from PySide2.QtWidgets import (
            QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
            QLabel, QSlider, QPushButton, QComboBox, QSpinBox, QCheckBox,
            QGroupBox, QGridLayout, QTextEdit, QProgressBar, QFrame,
            QSplitter, QTabWidget, QScrollArea, QMessageBox
        )
        from PySide2.QtCore import Qt, QTimer, Signal as pyqtSignal, QThread, Slot as pyqtSlot
        from PySide2.QtGui import QPixmap, QImage, QFont, QPalette, QColor
    except ImportError:
        print("警告: PyQt5或PySide2未安装，GUI功能不可用")
        # 创建模拟类以避免导入错误
        class QMainWindow: pass
        class QWidget: pass
        class QThread: pass
        pyqtSignal = lambda *args: lambda f: f
        pyqtSlot = lambda *args: lambda f: f

from ..utils.logger_setup import LoggerMixin


class VideoDisplayWidget(QLabel):
    """视频显示组件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(640, 480)
        self.setStyleSheet("""
            QLabel {
                border: 2px solid #3498db;
                border-radius: 8px;
                background-color: #2c3e50;
                color: white;
                font-size: 14px;
            }
        """)
        self.setText("视频显示区域\n等待摄像头连接...")
        self.setAlignment(Qt.AlignCenter)
        self.setScaledContents(True)
    
    def update_frame(self, frame: np.ndarray):
        """更新显示帧
        
        Args:
            frame: OpenCV图像帧
        """
        try:
            # 转换BGR到RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            
            # 创建QImage
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            
            # 转换为QPixmap并显示
            pixmap = QPixmap.fromImage(qt_image)
            self.setPixmap(pixmap)
            
        except Exception as e:
            print(f"更新视频帧失败: {e}")


class GestureInfoWidget(QWidget):
    """手势信息显示组件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        
        # 手势历史
        self.gesture_history = []
        self.max_history = 10
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout()
        
        # 当前手势
        current_group = QGroupBox("当前手势")
        current_layout = QGridLayout()
        
        self.current_gesture_label = QLabel("无")
        self.current_gesture_label.setStyleSheet("""
            QLabel {
                font-size: 24px;
                font-weight: bold;
                color: #e74c3c;
                padding: 10px;
                border: 2px solid #e74c3c;
                border-radius: 8px;
                background-color: #ecf0f1;
            }
        """)
        self.current_gesture_label.setAlignment(Qt.AlignCenter)
        
        self.current_note_label = QLabel("音符: -")
        self.current_note_label.setStyleSheet("font-size: 16px; color: #2980b9;")
        
        self.confidence_label = QLabel("置信度: 0%")
        self.confidence_label.setStyleSheet("font-size: 14px; color: #27ae60;")
        
        current_layout.addWidget(self.current_gesture_label, 0, 0, 1, 2)
        current_layout.addWidget(self.current_note_label, 1, 0)
        current_layout.addWidget(self.confidence_label, 1, 1)
        current_group.setLayout(current_layout)
        
        # 手势历史
        history_group = QGroupBox("手势历史")
        history_layout = QVBoxLayout()
        
        self.history_text = QTextEdit()
        self.history_text.setMaximumHeight(150)
        self.history_text.setReadOnly(True)
        self.history_text.setStyleSheet("""
            QTextEdit {
                background-color: #34495e;
                color: white;
                border: 1px solid #7f8c8d;
                border-radius: 4px;
                font-family: 'Courier New';
                font-size: 12px;
            }
        """)
        
        history_layout.addWidget(self.history_text)
        history_group.setLayout(history_layout)
        
        layout.addWidget(current_group)
        layout.addWidget(history_group)
        layout.addStretch()
        
        self.setLayout(layout)
    
    def update_gesture(self, gesture: str, note: str, confidence: float):
        """更新手势信息
        
        Args:
            gesture: 手势名称
            note: 对应音符
            confidence: 置信度
        """
        # 更新当前手势
        self.current_gesture_label.setText(gesture)
        self.current_note_label.setText(f"音符: {note}")
        self.confidence_label.setText(f"置信度: {confidence:.1f}%")
        
        # 添加到历史
        timestamp = time.strftime("%H:%M:%S")
        history_entry = f"[{timestamp}] {gesture} -> {note} ({confidence:.1f}%)"
        
        self.gesture_history.append(history_entry)
        if len(self.gesture_history) > self.max_history:
            self.gesture_history.pop(0)
        
        # 更新历史显示
        self.history_text.setPlainText("\n".join(self.gesture_history))
        self.history_text.moveCursor(self.history_text.textCursor().End)


class ControlPanelWidget(QWidget):
    """控制面板组件"""
    
    # 信号定义
    start_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    volume_changed = pyqtSignal(float)
    camera_changed = pyqtSignal(int)
    settings_changed = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.is_running = False
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout()
        
        # 系统控制
        control_group = QGroupBox("系统控制")
        control_layout = QVBoxLayout()
        
        self.start_button = QPushButton("启动系统")
        self.start_button.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                border: none;
                padding: 12px;
                font-size: 16px;
                font-weight: bold;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #2ecc71;
            }
            QPushButton:pressed {
                background-color: #229954;
            }
        """)
        self.start_button.clicked.connect(self.toggle_system)
        
        control_layout.addWidget(self.start_button)
        control_group.setLayout(control_layout)
        
        # 音频控制
        audio_group = QGroupBox("音频控制")
        audio_layout = QGridLayout()
        
        # 音量控制
        audio_layout.addWidget(QLabel("音量:"), 0, 0)
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.valueChanged.connect(self.on_volume_changed)
        
        self.volume_label = QLabel("80%")
        audio_layout.addWidget(self.volume_slider, 0, 1)
        audio_layout.addWidget(self.volume_label, 0, 2)
        
        audio_group.setLayout(audio_layout)
        
        # 摄像头设置
        camera_group = QGroupBox("摄像头设置")
        camera_layout = QGridLayout()
        
        camera_layout.addWidget(QLabel("摄像头:"), 0, 0)
        self.camera_combo = QComboBox()
        self.camera_combo.addItems(["摄像头 0", "摄像头 1", "摄像头 2"])
        self.camera_combo.currentIndexChanged.connect(self.on_camera_changed)
        camera_layout.addWidget(self.camera_combo, 0, 1)
        
        camera_layout.addWidget(QLabel("分辨率:"), 1, 0)
        self.resolution_combo = QComboBox()
        self.resolution_combo.addItems(["640x480", "1280x720", "1920x1080"])
        camera_layout.addWidget(self.resolution_combo, 1, 1)
        
        camera_group.setLayout(camera_layout)
        
        # 检测设置
        detection_group = QGroupBox("检测设置")
        detection_layout = QGridLayout()
        
        detection_layout.addWidget(QLabel("置信度阈值:"), 0, 0)
        self.confidence_slider = QSlider(Qt.Horizontal)
        self.confidence_slider.setRange(10, 95)
        self.confidence_slider.setValue(70)
        self.confidence_label = QLabel("70%")
        self.confidence_slider.valueChanged.connect(
            lambda v: self.confidence_label.setText(f"{v}%")
        )
        detection_layout.addWidget(self.confidence_slider, 0, 1)
        detection_layout.addWidget(self.confidence_label, 0, 2)
        
        detection_layout.addWidget(QLabel("检测频率:"), 1, 0)
        self.fps_spinbox = QSpinBox()
        self.fps_spinbox.setRange(1, 60)
        self.fps_spinbox.setValue(30)
        self.fps_spinbox.setSuffix(" FPS")
        detection_layout.addWidget(self.fps_spinbox, 1, 1)
        
        self.show_landmarks = QCheckBox("显示关键点")
        self.show_landmarks.setChecked(True)
        detection_layout.addWidget(self.show_landmarks, 2, 0, 1, 2)
        
        detection_group.setLayout(detection_layout)
        
        layout.addWidget(control_group)
        layout.addWidget(audio_group)
        layout.addWidget(camera_group)
        layout.addWidget(detection_group)
        layout.addStretch()
        
        self.setLayout(layout)
    
    def toggle_system(self):
        """切换系统运行状态"""
        if self.is_running:
            self.stop_requested.emit()
            self.start_button.setText("启动系统")
            self.start_button.setStyleSheet("""
                QPushButton {
                    background-color: #27ae60;
                    color: white;
                    border: none;
                    padding: 12px;
                    font-size: 16px;
                    font-weight: bold;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #2ecc71;
                }
                QPushButton:pressed {
                    background-color: #229954;
                }
            """)
            self.is_running = False
        else:
            self.start_requested.emit()
            self.start_button.setText("停止系统")
            self.start_button.setStyleSheet("""
                QPushButton {
                    background-color: #e74c3c;
                    color: white;
                    border: none;
                    padding: 12px;
                    font-size: 16px;
                    font-weight: bold;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #c0392b;
                }
                QPushButton:pressed {
                    background-color: #a93226;
                }
            """)
            self.is_running = True
    
    def on_volume_changed(self, value):
        """音量改变事件"""
        self.volume_label.setText(f"{value}%")
        self.volume_changed.emit(value / 100.0)
    
    def on_camera_changed(self, index):
        """摄像头改变事件"""
        self.camera_changed.emit(index)
    
    def get_settings(self) -> Dict[str, Any]:
        """获取当前设置
        
        Returns:
            设置字典
        """
        return {
            'volume': self.volume_slider.value() / 100.0,
            'camera_index': self.camera_combo.currentIndex(),
            'resolution': self.resolution_combo.currentText(),
            'confidence_threshold': self.confidence_slider.value() / 100.0,
            'fps': self.fps_spinbox.value(),
            'show_landmarks': self.show_landmarks.isChecked()
        }


class PerformanceWidget(QWidget):
    """性能监控组件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        
        # 性能数据
        self.fps_history = []
        self.latency_history = []
        self.max_history = 60  # 保存60个数据点
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout()
        
        # 实时性能
        realtime_group = QGroupBox("实时性能")
        realtime_layout = QGridLayout()
        
        # FPS显示
        realtime_layout.addWidget(QLabel("FPS:"), 0, 0)
        self.fps_label = QLabel("0.0")
        self.fps_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #2980b9;")
        realtime_layout.addWidget(self.fps_label, 0, 1)
        
        # 延迟显示
        realtime_layout.addWidget(QLabel("延迟:"), 1, 0)
        self.latency_label = QLabel("0.0 ms")
        self.latency_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #e67e22;")
        realtime_layout.addWidget(self.latency_label, 1, 1)
        
        # CPU使用率
        realtime_layout.addWidget(QLabel("CPU:"), 2, 0)
        self.cpu_label = QLabel("0%")
        self.cpu_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #27ae60;")
        realtime_layout.addWidget(self.cpu_label, 2, 1)
        
        # 内存使用
        realtime_layout.addWidget(QLabel("内存:"), 3, 0)
        self.memory_label = QLabel("0 MB")
        self.memory_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #8e44ad;")
        realtime_layout.addWidget(self.memory_label, 3, 1)
        
        realtime_group.setLayout(realtime_layout)
        
        # 统计信息
        stats_group = QGroupBox("统计信息")
        stats_layout = QGridLayout()
        
        stats_layout.addWidget(QLabel("处理帧数:"), 0, 0)
        self.frames_processed_label = QLabel("0")
        stats_layout.addWidget(self.frames_processed_label, 0, 1)
        
        stats_layout.addWidget(QLabel("识别次数:"), 1, 0)
        self.gestures_recognized_label = QLabel("0")
        stats_layout.addWidget(self.gestures_recognized_label, 1, 1)
        
        stats_layout.addWidget(QLabel("音符播放:"), 2, 0)
        self.notes_played_label = QLabel("0")
        stats_layout.addWidget(self.notes_played_label, 2, 1)
        
        stats_layout.addWidget(QLabel("平均FPS:"), 3, 0)
        self.avg_fps_label = QLabel("0.0")
        stats_layout.addWidget(self.avg_fps_label, 3, 1)
        
        # 重置按钮
        reset_button = QPushButton("重置统计")
        reset_button.clicked.connect(self.reset_stats)
        stats_layout.addWidget(reset_button, 4, 0, 1, 2)
        
        stats_group.setLayout(stats_layout)
        
        layout.addWidget(realtime_group)
        layout.addWidget(stats_group)
        layout.addStretch()
        
        self.setLayout(layout)
    
    def update_performance(self, fps: float, latency: float, cpu: float, memory: float):
        """更新性能数据
        
        Args:
            fps: 帧率
            latency: 延迟（毫秒）
            cpu: CPU使用率（百分比）
            memory: 内存使用（MB）
        """
        # 更新显示
        self.fps_label.setText(f"{fps:.1f}")
        self.latency_label.setText(f"{latency:.1f} ms")
        self.cpu_label.setText(f"{cpu:.1f}%")
        self.memory_label.setText(f"{memory:.1f} MB")
        
        # 更新历史数据
        self.fps_history.append(fps)
        self.latency_history.append(latency)
        
        if len(self.fps_history) > self.max_history:
            self.fps_history.pop(0)
            self.latency_history.pop(0)
        
        # 更新平均FPS
        if self.fps_history:
            avg_fps = sum(self.fps_history) / len(self.fps_history)
            self.avg_fps_label.setText(f"{avg_fps:.1f}")
    
    def update_stats(self, frames_processed: int, gestures_recognized: int, notes_played: int):
        """更新统计信息
        
        Args:
            frames_processed: 处理的帧数
            gestures_recognized: 识别的手势数
            notes_played: 播放的音符数
        """
        self.frames_processed_label.setText(str(frames_processed))
        self.gestures_recognized_label.setText(str(gestures_recognized))
        self.notes_played_label.setText(str(notes_played))
    
    def reset_stats(self):
        """重置统计信息"""
        self.fps_history.clear()
        self.latency_history.clear()
        
        # 重置显示
        self.frames_processed_label.setText("0")
        self.gestures_recognized_label.setText("0")
        self.notes_played_label.setText("0")
        self.avg_fps_label.setText("0.0")


class MainWindow(QMainWindow, LoggerMixin):
    """主窗口类"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__()
        self.config = config
        self.init_ui()
        
        # 定时器用于更新界面
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_display)
        self.update_timer.start(33)  # 30 FPS更新
        
        # 系统组件引用（由外部设置）
        self.video_capture = None
        self.gesture_recognizer = None
        self.audio_engine = None
        
        self.logger.info("主窗口初始化完成")
    
    def init_ui(self):
        """初始化用户界面"""
        self.setWindowTitle("隔空弹琴系统 - Ascend 310B")
        self.setGeometry(100, 100, 1400, 900)
        
        # 设置应用样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #ecf0f1;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #bdc3c7;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
        """)
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 创建主布局
        main_layout = QHBoxLayout()
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧：视频显示和手势信息
        left_widget = QWidget()
        left_layout = QVBoxLayout()
        
        # 视频显示
        self.video_display = VideoDisplayWidget()
        left_layout.addWidget(self.video_display, 2)
        
        # 手势信息
        self.gesture_info = GestureInfoWidget()
        left_layout.addWidget(self.gesture_info, 1)
        
        left_widget.setLayout(left_layout)
        
        # 右侧：控制面板和性能监控
        right_widget = QTabWidget()
        
        # 控制面板标签页
        self.control_panel = ControlPanelWidget()
        right_widget.addTab(self.control_panel, "控制面板")
        
        # 性能监控标签页
        self.performance_widget = PerformanceWidget()
        right_widget.addTab(self.performance_widget, "性能监控")
        
        # 添加到分割器
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([1000, 400])  # 设置初始大小比例
        
        main_layout.addWidget(splitter)
        central_widget.setLayout(main_layout)
        
        # 连接信号
        self.control_panel.start_requested.connect(self.on_start_system)
        self.control_panel.stop_requested.connect(self.on_stop_system)
        self.control_panel.volume_changed.connect(self.on_volume_changed)
        self.control_panel.camera_changed.connect(self.on_camera_changed)
    
    def set_system_components(self, video_capture, gesture_recognizer, audio_engine):
        """设置系统组件引用
        
        Args:
            video_capture: 视频捕获组件
            gesture_recognizer: 手势识别组件
            audio_engine: 音频引擎组件
        """
        self.video_capture = video_capture
        self.gesture_recognizer = gesture_recognizer
        self.audio_engine = audio_engine
    
    @pyqtSlot()
    def on_start_system(self):
        """启动系统"""
        self.logger.info("用户请求启动系统")
        # 这里会被主系统处理
    
    @pyqtSlot()
    def on_stop_system(self):
        """停止系统"""
        self.logger.info("用户请求停止系统")
        # 这里会被主系统处理
    
    @pyqtSlot(float)
    def on_volume_changed(self, volume):
        """音量改变"""
        if self.audio_engine:
            self.audio_engine.set_volume(volume)
        self.logger.debug(f"音量设置为: {volume:.2f}")
    
    @pyqtSlot(int)
    def on_camera_changed(self, camera_index):
        """摄像头改变"""
        self.logger.info(f"切换到摄像头: {camera_index}")
        # 这里会被主系统处理
    
    def update_display(self):
        """更新显示内容"""
        try:
            # 更新视频显示
            if self.video_capture and hasattr(self.video_capture, 'get_latest_frame'):
                frame = self.video_capture.get_latest_frame()
                if frame is not None:
                    self.video_display.update_frame(frame)
            
            # 更新手势信息
            if self.gesture_recognizer and hasattr(self.gesture_recognizer, 'get_latest_result'):
                result = self.gesture_recognizer.get_latest_result()
                if result:
                    gesture = result.get('gesture', '无')
                    note = result.get('note', '-')
                    confidence = result.get('confidence', 0.0) * 100
                    self.gesture_info.update_gesture(gesture, note, confidence)
            
            # 更新性能信息
            self._update_performance_display()
            
        except Exception as e:
            self.logger.error(f"更新显示失败: {e}")
    
    def _update_performance_display(self):
        """更新性能显示"""
        try:
            # 获取各组件的性能数据
            fps = 0.0
            latency = 0.0
            
            if self.video_capture and hasattr(self.video_capture, 'get_performance_stats'):
                video_stats = self.video_capture.get_performance_stats()
                fps = video_stats.get('fps', 0.0)
            
            if self.gesture_recognizer and hasattr(self.gesture_recognizer, 'get_performance_stats'):
                gesture_stats = self.gesture_recognizer.get_performance_stats()
                latency = gesture_stats.get('average_latency', 0.0) * 1000  # 转换为毫秒
            
            # 模拟CPU和内存使用率（实际项目中可以使用psutil获取）
            cpu_usage = 45.0  # 模拟值
            memory_usage = 256.0  # 模拟值
            
            self.performance_widget.update_performance(fps, latency, cpu_usage, memory_usage)
            
            # 更新统计信息
            frames_processed = video_stats.get('frames_processed', 0) if self.video_capture else 0
            gestures_recognized = gesture_stats.get('gestures_recognized', 0) if self.gesture_recognizer else 0
            notes_played = 0
            
            if self.audio_engine and hasattr(self.audio_engine, 'get_performance_stats'):
                audio_stats = self.audio_engine.get_performance_stats()
                notes_played = audio_stats.get('notes_played', 0)
            
            self.performance_widget.update_stats(frames_processed, gestures_recognized, notes_played)
            
        except Exception as e:
            self.logger.error(f"更新性能显示失败: {e}")
    
    def show_message(self, title: str, message: str, msg_type: str = "info"):
        """显示消息对话框
        
        Args:
            title: 标题
            message: 消息内容
            msg_type: 消息类型（info, warning, error）
        """
        msg_box = QMessageBox()
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        
        if msg_type == "warning":
            msg_box.setIcon(QMessageBox.Warning)
        elif msg_type == "error":
            msg_box.setIcon(QMessageBox.Critical)
        else:
            msg_box.setIcon(QMessageBox.Information)
        
        msg_box.exec_()
    
    def closeEvent(self, event):
        """窗口关闭事件"""
        self.logger.info("主窗口关闭")
        
        # 停止定时器
        if self.update_timer:
            self.update_timer.stop()
        
        event.accept()


def create_application() -> QApplication:
    """创建Qt应用程序
    
    Returns:
        QApplication实例
    """
    app = QApplication(sys.argv)
    app.setApplicationName("隔空弹琴系统")
    app.setApplicationVersion("1.0.0")
    
    # 设置应用图标（如果有的话）
    # app.setWindowIcon(QIcon("icon.png"))
    
    return app