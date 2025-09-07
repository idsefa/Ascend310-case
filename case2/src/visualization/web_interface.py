#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web界面

提供基于Web的远程控制和监控界面
"""

import os
import json
import base64
import threading
import time
from typing import Dict, Any, Optional, List
import logging
from pathlib import Path

try:
    from flask import Flask, render_template, request, jsonify, Response
    from flask_socketio import SocketIO, emit
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False
    Flask = None
    SocketIO = None

import cv2
import numpy as np

class WebInterface:
    """
    Web界面类
    
    提供基于Flask的Web控制界面
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化Web界面
        
        Args:
            config: Web配置
        """
        if not FLASK_AVAILABLE:
            raise ImportError("Flask和Flask-SocketIO未安装，无法使用Web界面")
            
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # Web服务器配置
        self.host = self.config.get('host', '0.0.0.0')
        self.port = self.config.get('port', 5000)
        self.debug = self.config.get('debug', False)
        
        # Flask应用
        self.app = Flask(__name__, 
                        template_folder=self._get_template_folder(),
                        static_folder=self._get_static_folder())
        self.app.config['SECRET_KEY'] = self.config.get('secret_key', 'ascend_tracking_secret')
        
        # SocketIO
        self.socketio = SocketIO(self.app, cors_allowed_origins="*")
        
        # 状态变量
        self.is_running = False
        self.current_frame = None
        self.stats = {
            'fps': 0.0,
            'detection_count': 0,
            'track_count': 0,
            'processing_time': 0.0
        }
        
        # 回调函数
        self.start_callback = None
        self.stop_callback = None
        self.config_callback = None
        
        # 设置路由
        self._setup_routes()
        self._setup_socketio_events()
        
        # 创建模板文件
        self._create_templates()
        
    def _get_template_folder(self) -> str:
        """
        获取模板文件夹路径
        
        Returns:
            模板文件夹路径
        """
        current_dir = Path(__file__).parent
        template_dir = current_dir / 'templates'
        template_dir.mkdir(exist_ok=True)
        return str(template_dir)
        
    def _get_static_folder(self) -> str:
        """
        获取静态文件夹路径
        
        Returns:
            静态文件夹路径
        """
        current_dir = Path(__file__).parent
        static_dir = current_dir / 'static'
        static_dir.mkdir(exist_ok=True)
        return str(static_dir)
        
    def _setup_routes(self):
        """
        设置Flask路由
        """
        @self.app.route('/')
        def index():
            return render_template('index.html')
            
        @self.app.route('/api/status')
        def get_status():
            return jsonify({
                'is_running': self.is_running,
                'stats': self.stats
            })
            
        @self.app.route('/api/start', methods=['POST'])
        def start_tracking():
            try:
                data = request.get_json() or {}
                source = data.get('source', 0)
                
                if self.start_callback:
                    threading.Thread(target=self.start_callback, 
                                   args=(source,), daemon=True).start()
                    
                self.is_running = True
                return jsonify({'success': True, 'message': '跟踪已开始'})
            except Exception as e:
                return jsonify({'success': False, 'message': str(e)})
                
        @self.app.route('/api/stop', methods=['POST'])
        def stop_tracking():
            try:
                if self.stop_callback:
                    self.stop_callback()
                    
                self.is_running = False
                return jsonify({'success': True, 'message': '跟踪已停止'})
            except Exception as e:
                return jsonify({'success': False, 'message': str(e)})
                
        @self.app.route('/api/config', methods=['GET', 'POST'])
        def handle_config():
            if request.method == 'GET':
                return jsonify(self.config)
            else:
                try:
                    new_config = request.get_json()
                    self.config.update(new_config)
                    
                    if self.config_callback:
                        self.config_callback(self.config)
                        
                    return jsonify({'success': True, 'message': '配置已更新'})
                except Exception as e:
                    return jsonify({'success': False, 'message': str(e)})
                    
        @self.app.route('/video_feed')
        def video_feed():
            return Response(self._generate_frames(),
                          mimetype='multipart/x-mixed-replace; boundary=frame')
                          
    def _setup_socketio_events(self):
        """
        设置SocketIO事件
        """
        @self.socketio.on('connect')
        def handle_connect():
            self.logger.info(f"客户端连接: {request.sid}")
            emit('status_update', {
                'is_running': self.is_running,
                'stats': self.stats
            })
            
        @self.socketio.on('disconnect')
        def handle_disconnect():
            self.logger.info(f"客户端断开: {request.sid}")
            
        @self.socketio.on('start_tracking')
        def handle_start_tracking(data):
            try:
                source = data.get('source', 0)
                
                if self.start_callback:
                    threading.Thread(target=self.start_callback, 
                                   args=(source,), daemon=True).start()
                    
                self.is_running = True
                emit('tracking_started', {'success': True})
            except Exception as e:
                emit('tracking_started', {'success': False, 'error': str(e)})
                
        @self.socketio.on('stop_tracking')
        def handle_stop_tracking():
            try:
                if self.stop_callback:
                    self.stop_callback()
                    
                self.is_running = False
                emit('tracking_stopped', {'success': True})
            except Exception as e:
                emit('tracking_stopped', {'success': False, 'error': str(e)})
                
        @self.socketio.on('update_config')
        def handle_update_config(data):
            try:
                self.config.update(data)
                
                if self.config_callback:
                    self.config_callback(self.config)
                    
                emit('config_updated', {'success': True})
            except Exception as e:
                emit('config_updated', {'success': False, 'error': str(e)})
                
    def _generate_frames(self):
        """
        生成视频帧
        
        Yields:
            编码后的视频帧
        """
        while True:
            if self.current_frame is not None:
                try:
                    # 编码图像为JPEG
                    ret, buffer = cv2.imencode('.jpg', self.current_frame, 
                                             [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                except Exception as e:
                    self.logger.error(f"帧编码失败: {e}")
                    
            time.sleep(0.033)  # ~30 FPS
            
    def _create_templates(self):
        """
        创建HTML模板文件
        """
        template_dir = Path(self._get_template_folder())
        
        # 主页模板
        index_html = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>昇腾310B目标跟踪系统</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        .header {
            background-color: #2c3e50;
            color: white;
            padding: 20px;
            text-align: center;
        }
        .content {
            display: flex;
            min-height: 600px;
        }
        .sidebar {
            width: 300px;
            background-color: #ecf0f1;
            padding: 20px;
            border-right: 1px solid #bdc3c7;
        }
        .main-content {
            flex: 1;
            padding: 20px;
        }
        .video-container {
            text-align: center;
            margin-bottom: 20px;
        }
        .video-stream {
            max-width: 100%;
            border: 2px solid #34495e;
            border-radius: 4px;
        }
        .control-panel {
            background-color: #f8f9fa;
            padding: 15px;
            border-radius: 4px;
            margin-bottom: 20px;
        }
        .stats-panel {
            background-color: #e8f5e8;
            padding: 15px;
            border-radius: 4px;
            margin-bottom: 20px;
        }
        .config-panel {
            background-color: #fff3cd;
            padding: 15px;
            border-radius: 4px;
        }
        .btn {
            background-color: #3498db;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            margin: 5px;
        }
        .btn:hover {
            background-color: #2980b9;
        }
        .btn.danger {
            background-color: #e74c3c;
        }
        .btn.danger:hover {
            background-color: #c0392b;
        }
        .btn:disabled {
            background-color: #95a5a6;
            cursor: not-allowed;
        }
        .form-group {
            margin-bottom: 15px;
        }
        .form-group label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
        }
        .form-group input, .form-group select {
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            box-sizing: border-box;
        }
        .status-indicator {
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            margin-right: 8px;
        }
        .status-running {
            background-color: #27ae60;
        }
        .status-stopped {
            background-color: #e74c3c;
        }
        .log-area {
            background-color: #2c3e50;
            color: #ecf0f1;
            padding: 10px;
            border-radius: 4px;
            height: 150px;
            overflow-y: auto;
            font-family: monospace;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>昇腾310B目标跟踪系统</h1>
            <p>实时目标检测与多目标跟踪</p>
        </div>
        
        <div class="content">
            <div class="sidebar">
                <div class="control-panel">
                    <h3>控制面板</h3>
                    <div class="form-group">
                        <label for="videoSource">视频源:</label>
                        <select id="videoSource">
                            <option value="0">摄像头</option>
                            <option value="video">视频文件</option>
                            <option value="rtsp">RTSP流</option>
                        </select>
                    </div>
                    <div class="form-group" id="sourceInput" style="display: none;">
                        <label for="sourceValue">源地址:</label>
                        <input type="text" id="sourceValue" placeholder="输入文件路径或RTSP地址">
                    </div>
                    <button id="startBtn" class="btn">开始跟踪</button>
                    <button id="stopBtn" class="btn danger" disabled>停止跟踪</button>
                </div>
                
                <div class="stats-panel">
                    <h3>统计信息</h3>
                    <p><span class="status-indicator" id="statusIndicator"></span>状态: <span id="statusText">已停止</span></p>
                    <p>FPS: <span id="fpsValue">0.0</span></p>
                    <p>检测数量: <span id="detectionCount">0</span></p>
                    <p>跟踪数量: <span id="trackCount">0</span></p>
                    <p>处理时间: <span id="processingTime">0.0</span>ms</p>
                </div>
                
                <div class="config-panel">
                    <h3>显示配置</h3>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="showDetections" checked> 显示检测框
                        </label>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="showTracks" checked> 显示跟踪框
                        </label>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="showTrajectories" checked> 显示轨迹
                        </label>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="showFps" checked> 显示FPS
                        </label>
                    </div>
                    <button id="updateConfigBtn" class="btn">更新配置</button>
                </div>
            </div>
            
            <div class="main-content">
                <div class="video-container">
                    <img id="videoStream" class="video-stream" src="/video_feed" alt="视频流">
                </div>
                
                <div class="log-area" id="logArea">
                    <div id="logContent">等待连接...</div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // Socket.IO连接
        const socket = io();
        
        // DOM元素
        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const videoSource = document.getElementById('videoSource');
        const sourceInput = document.getElementById('sourceInput');
        const sourceValue = document.getElementById('sourceValue');
        const statusIndicator = document.getElementById('statusIndicator');
        const statusText = document.getElementById('statusText');
        const fpsValue = document.getElementById('fpsValue');
        const detectionCount = document.getElementById('detectionCount');
        const trackCount = document.getElementById('trackCount');
        const processingTime = document.getElementById('processingTime');
        const updateConfigBtn = document.getElementById('updateConfigBtn');
        const logContent = document.getElementById('logContent');
        
        // 事件监听
        startBtn.addEventListener('click', startTracking);
        stopBtn.addEventListener('click', stopTracking);
        videoSource.addEventListener('change', onSourceChange);
        updateConfigBtn.addEventListener('click', updateConfig);
        
        // Socket.IO事件
        socket.on('connect', function() {
            addLog('已连接到服务器');
        });
        
        socket.on('disconnect', function() {
            addLog('与服务器断开连接');
        });
        
        socket.on('status_update', function(data) {
            updateStatus(data.is_running, data.stats);
        });
        
        socket.on('tracking_started', function(data) {
            if (data.success) {
                addLog('跟踪已开始');
                updateButtons(true);
            } else {
                addLog('启动失败: ' + data.error);
            }
        });
        
        socket.on('tracking_stopped', function(data) {
            if (data.success) {
                addLog('跟踪已停止');
                updateButtons(false);
            } else {
                addLog('停止失败: ' + data.error);
            }
        });
        
        socket.on('config_updated', function(data) {
            if (data.success) {
                addLog('配置已更新');
            } else {
                addLog('配置更新失败: ' + data.error);
            }
        });
        
        // 函数定义
        function startTracking() {
            let source = videoSource.value;
            if (source === 'video' || source === 'rtsp') {
                source = sourceValue.value;
                if (!source) {
                    alert('请输入源地址');
                    return;
                }
            } else {
                source = parseInt(source);
            }
            
            socket.emit('start_tracking', {source: source});
        }
        
        function stopTracking() {
            socket.emit('stop_tracking');
        }
        
        function onSourceChange() {
            const source = videoSource.value;
            if (source === 'video' || source === 'rtsp') {
                sourceInput.style.display = 'block';
                sourceValue.placeholder = source === 'video' ? '输入视频文件路径' : '输入RTSP地址';
            } else {
                sourceInput.style.display = 'none';
            }
        }
        
        function updateConfig() {
            const config = {
                visualization: {
                    show_detections: document.getElementById('showDetections').checked,
                    show_tracks: document.getElementById('showTracks').checked,
                    show_trajectories: document.getElementById('showTrajectories').checked,
                    show_fps: document.getElementById('showFps').checked
                }
            };
            
            socket.emit('update_config', config);
        }
        
        function updateStatus(isRunning, stats) {
            // 更新状态指示器
            statusIndicator.className = 'status-indicator ' + (isRunning ? 'status-running' : 'status-stopped');
            statusText.textContent = isRunning ? '运行中' : '已停止';
            
            // 更新统计信息
            fpsValue.textContent = stats.fps.toFixed(1);
            detectionCount.textContent = stats.detection_count;
            trackCount.textContent = stats.track_count;
            processingTime.textContent = stats.processing_time.toFixed(1);
            
            // 更新按钮状态
            updateButtons(isRunning);
        }
        
        function updateButtons(isRunning) {
            startBtn.disabled = isRunning;
            stopBtn.disabled = !isRunning;
        }
        
        function addLog(message) {
            const timestamp = new Date().toLocaleTimeString();
            const logLine = `[${timestamp}] ${message}\n`;
            logContent.textContent += logLine;
            
            // 自动滚动到底部
            const logArea = document.getElementById('logArea');
            logArea.scrollTop = logArea.scrollHeight;
            
            // 限制日志行数
            const lines = logContent.textContent.split('\n');
            if (lines.length > 100) {
                logContent.textContent = lines.slice(-50).join('\n');
            }
        }
        
        // 定期更新统计信息
        setInterval(function() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    updateStatus(data.is_running, data.stats);
                })
                .catch(error => {
                    console.error('获取状态失败:', error);
                });
        }, 1000);
    </script>
</body>
</html>
"""
        
        with open(template_dir / 'index.html', 'w', encoding='utf-8') as f:
            f.write(index_html)
            
    def update_frame(self, frame: np.ndarray):
        """
        更新显示帧
        
        Args:
            frame: 新的视频帧
        """
        self.current_frame = frame.copy()
        
    def update_statistics(self, stats: Dict[str, Any]):
        """
        更新统计信息
        
        Args:
            stats: 统计信息
        """
        self.stats.update(stats)
        
        # 通过SocketIO广播统计信息
        self.socketio.emit('status_update', {
            'is_running': self.is_running,
            'stats': self.stats
        })
        
    def set_callbacks(self, start_callback=None, stop_callback=None, config_callback=None):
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
        
    def run(self, threaded: bool = True):
        """
        运行Web服务器
        
        Args:
            threaded: 是否在线程中运行
        """
        if threaded:
            server_thread = threading.Thread(
                target=self._run_server,
                daemon=True
            )
            server_thread.start()
            self.logger.info(f"Web服务器已启动: http://{self.host}:{self.port}")
        else:
            self._run_server()
            
    def _run_server(self):
        """
        运行服务器
        """
        try:
            self.socketio.run(self.app, 
                            host=self.host, 
                            port=self.port, 
                            debug=self.debug,
                            use_reloader=False)
        except Exception as e:
            self.logger.error(f"Web服务器启动失败: {e}")
            
    def stop(self):
        """
        停止Web服务器
        """
        # Flask/SocketIO没有直接的停止方法
        # 通常通过外部信号或进程管理来停止
        self.logger.info("Web服务器停止请求")
        
    def broadcast_message(self, event: str, data: Dict[str, Any]):
        """
        广播消息给所有客户端
        
        Args:
            event: 事件名称
            data: 数据
        """
        self.socketio.emit(event, data)
        
    def get_client_count(self) -> int:
        """
        获取连接的客户端数量
        
        Returns:
            客户端数量
        """
        # SocketIO没有直接获取客户端数量的方法
        # 这里返回一个估计值
        return len(getattr(self.socketio.server, 'manager', {}).get('rooms', {}).get('/', []))