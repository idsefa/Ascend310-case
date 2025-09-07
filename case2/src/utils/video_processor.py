import cv2
import numpy as np
from typing import Optional, Tuple, Iterator, Dict, Any, List
import threading
import queue
import time
import logging
from pathlib import Path

class VideoProcessor:
    """
    视频处理工具类
    
    支持视频文件读取、摄像头捕获、视频写入等功能
    """
    
    def __init__(self, source: str, output_path: Optional[str] = None, **kwargs):
        """
        初始化视频处理器
        
        Args:
            source: 视频源（文件路径、摄像头索引或RTSP流）
            output_path: 输出视频路径
            **kwargs: 其他配置参数
        """
        self.source = source
        self.output_path = output_path
        self.cap = None
        self.writer = None
        
        # 配置参数
        self.fps = kwargs.get('fps', 30)
        self.frame_width = kwargs.get('frame_width', None)
        self.frame_height = kwargs.get('frame_height', None)
        self.codec = kwargs.get('codec', 'mp4v')
        self.buffer_size = kwargs.get('buffer_size', 10)
        self.skip_frames = kwargs.get('skip_frames', 0)
        
        # 状态变量
        self.is_opened = False
        self.frame_count = 0
        self.total_frames = 0
        self.current_fps = 0
        self.start_time = None
        
        # 缓冲区（用于多线程处理）
        self.frame_buffer = queue.Queue(maxsize=self.buffer_size)
        self.buffer_thread = None
        self.stop_buffering = False
        
        # 日志
        self.logger = logging.getLogger(__name__)
        
    def open(self) -> bool:
        """
        打开视频源
        
        Returns:
            是否成功打开
        """
        try:
            # 判断输入源类型
            if self.source.isdigit():
                # 摄像头
                self.cap = cv2.VideoCapture(int(self.source))
            elif self.source.startswith(('rtsp://', 'http://', 'https://')):
                # 网络流
                self.cap = cv2.VideoCapture(self.source)
            else:
                # 视频文件
                if not Path(self.source).exists():
                    self.logger.error(f"视频文件不存在: {self.source}")
                    return False
                self.cap = cv2.VideoCapture(self.source)
                
            if not self.cap.isOpened():
                self.logger.error(f"无法打开视频源: {self.source}")
                return False
                
            # 获取视频信息
            self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
            self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            # 设置分辨率
            if self.frame_width and self.frame_height:
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
            else:
                self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                
            # 初始化视频写入器
            if self.output_path:
                self._init_writer()
                
            self.is_opened = True
            self.start_time = time.time()
            
            self.logger.info(f"视频源已打开: {self.source}")
            self.logger.info(f"分辨率: {self.frame_width}x{self.frame_height}, FPS: {self.fps}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"打开视频源失败: {e}")
            return False
            
    def _init_writer(self) -> None:
        """
        初始化视频写入器
        """
        if not self.output_path:
            return
            
        try:
            # 创建输出目录
            output_dir = Path(self.output_path).parent
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # 设置编码器
            fourcc = cv2.VideoWriter_fourcc(*self.codec)
            
            # 创建写入器
            self.writer = cv2.VideoWriter(
                self.output_path,
                fourcc,
                self.fps,
                (self.frame_width, self.frame_height)
            )
            
            if not self.writer.isOpened():
                self.logger.error(f"无法创建视频写入器: {self.output_path}")
                self.writer = None
            else:
                self.logger.info(f"视频写入器已创建: {self.output_path}")
                
        except Exception as e:
            self.logger.error(f"初始化视频写入器失败: {e}")
            self.writer = None
            
    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """
        读取一帧
        
        Returns:
            (是否成功, 帧图像)
        """
        if not self.is_opened or not self.cap:
            return False, None
            
        try:
            # 跳过指定帧数
            for _ in range(self.skip_frames):
                ret, _ = self.cap.read()
                if not ret:
                    return False, None
                    
            ret, frame = self.cap.read()
            
            if ret:
                self.frame_count += 1
                self._update_fps()
                return True, frame
            else:
                return False, None
                
        except Exception as e:
            self.logger.error(f"读取帧失败: {e}")
            return False, None
            
    def write_frame(self, frame: np.ndarray) -> bool:
        """
        写入一帧
        
        Args:
            frame: 帧图像
            
        Returns:
            是否成功写入
        """
        if not self.writer:
            return False
            
        try:
            # 调整帧尺寸
            if frame.shape[:2] != (self.frame_height, self.frame_width):
                frame = cv2.resize(frame, (self.frame_width, self.frame_height))
                
            self.writer.write(frame)
            return True
            
        except Exception as e:
            self.logger.error(f"写入帧失败: {e}")
            return False
            
    def start_buffering(self) -> None:
        """
        启动缓冲线程
        """
        if self.buffer_thread and self.buffer_thread.is_alive():
            return
            
        self.stop_buffering = False
        self.buffer_thread = threading.Thread(target=self._buffer_frames)
        self.buffer_thread.daemon = True
        self.buffer_thread.start()
        
        self.logger.info("帧缓冲线程已启动")
        
    def _buffer_frames(self) -> None:
        """
        缓冲帧的线程函数
        """
        while not self.stop_buffering and self.is_opened:
            try:
                ret, frame = self.read_frame()
                if ret and frame is not None:
                    # 如果缓冲区满了，丢弃最老的帧
                    if self.frame_buffer.full():
                        try:
                            self.frame_buffer.get_nowait()
                        except queue.Empty:
                            pass
                            
                    self.frame_buffer.put((ret, frame), timeout=0.1)
                else:
                    # 视频结束
                    self.frame_buffer.put((False, None))
                    break
                    
            except Exception as e:
                self.logger.error(f"缓冲帧失败: {e}")
                break
                
    def get_buffered_frame(self, timeout: float = 1.0) -> Tuple[bool, Optional[np.ndarray]]:
        """
        从缓冲区获取帧
        
        Args:
            timeout: 超时时间
            
        Returns:
            (是否成功, 帧图像)
        """
        try:
            return self.frame_buffer.get(timeout=timeout)
        except queue.Empty:
            return False, None
            
    def stop_buffering_thread(self) -> None:
        """
        停止缓冲线程
        """
        self.stop_buffering = True
        if self.buffer_thread and self.buffer_thread.is_alive():
            self.buffer_thread.join(timeout=2.0)
            
    def _update_fps(self) -> None:
        """
        更新FPS统计
        """
        if self.start_time and self.frame_count > 0:
            elapsed = time.time() - self.start_time
            self.current_fps = self.frame_count / elapsed
            
    def get_progress(self) -> float:
        """
        获取处理进度（仅对视频文件有效）
        
        Returns:
            进度百分比 (0-100)
        """
        if self.total_frames > 0:
            return (self.frame_count / self.total_frames) * 100
        return 0.0
        
    def seek_frame(self, frame_number: int) -> bool:
        """
        跳转到指定帧
        
        Args:
            frame_number: 目标帧号
            
        Returns:
            是否成功跳转
        """
        if not self.cap or not self.is_opened:
            return False
            
        try:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            self.frame_count = frame_number
            return True
        except Exception as e:
            self.logger.error(f"跳转帧失败: {e}")
            return False
            
    def get_frame_info(self) -> Dict[str, Any]:
        """
        获取当前帧信息
        
        Returns:
            帧信息字典
        """
        return {
            'frame_count': self.frame_count,
            'total_frames': self.total_frames,
            'fps': self.fps,
            'current_fps': self.current_fps,
            'progress': self.get_progress(),
            'width': self.frame_width,
            'height': self.frame_height,
            'source': self.source
        }
        
    def resize_frame(self, frame: np.ndarray, 
                    target_size: Tuple[int, int],
                    keep_aspect_ratio: bool = True) -> np.ndarray:
        """
        调整帧尺寸
        
        Args:
            frame: 输入帧
            target_size: 目标尺寸 (width, height)
            keep_aspect_ratio: 是否保持宽高比
            
        Returns:
            调整后的帧
        """
        if not keep_aspect_ratio:
            return cv2.resize(frame, target_size)
            
        # 保持宽高比的缩放
        h, w = frame.shape[:2]
        target_w, target_h = target_size
        
        # 计算缩放比例
        scale = min(target_w / w, target_h / h)
        new_w, new_h = int(w * scale), int(h * scale)
        
        # 缩放图像
        resized = cv2.resize(frame, (new_w, new_h))
        
        # 创建目标尺寸的画布
        canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        
        # 计算居中位置
        y_offset = (target_h - new_h) // 2
        x_offset = (target_w - new_w) // 2
        
        # 将缩放后的图像放置到画布中心
        canvas[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = resized
        
        return canvas
        
    def close(self) -> None:
        """
        关闭视频处理器
        """
        self.is_opened = False
        
        # 停止缓冲线程
        self.stop_buffering_thread()
        
        # 关闭视频捕获
        if self.cap:
            self.cap.release()
            self.cap = None
            
        # 关闭视频写入器
        if self.writer:
            self.writer.release()
            self.writer = None
            
        self.logger.info("视频处理器已关闭")
        
    def __enter__(self):
        """
        上下文管理器入口
        """
        self.open()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        上下文管理器出口
        """
        self.close()
        
    def __iter__(self) -> Iterator[np.ndarray]:
        """
        迭代器接口
        """
        while self.is_opened:
            ret, frame = self.read_frame()
            if ret and frame is not None:
                yield frame
            else:
                break
                
    def __del__(self):
        """
        析构函数
        """
        self.close()