#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语音识别（ASR）模块

支持实时语音转文字，集成多种语音识别引擎。
"""

import asyncio
import time
import wave
import threading
from typing import Dict, List, Any, Optional, Callable
from enum import Enum
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyaudio
from loguru import logger

try:
    import speech_recognition as sr
except ImportError:
    sr = None
    logger.warning("speech_recognition未安装，部分功能不可用")

try:
    import webrtcvad
except ImportError:
    webrtcvad = None
    logger.warning("webrtcvad未安装，语音活动检测不可用")


class ASREngine(Enum):
    """语音识别引擎类型"""
    GOOGLE = "google"
    SPHINX = "sphinx"
    WHISPER = "whisper"
    BAIDU = "baidu"
    TENCENT = "tencent"
    CUSTOM = "custom"


class AudioFormat(Enum):
    """音频格式"""
    WAV = "wav"
    MP3 = "mp3"
    FLAC = "flac"
    OGG = "ogg"


@dataclass
class AudioConfig:
    """音频配置"""
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    format: int = pyaudio.paInt16
    input_device_index: Optional[int] = None
    

@dataclass
class ASRResult:
    """语音识别结果"""
    text: str
    confidence: float
    language: str
    duration: float
    timestamp: float
    alternatives: List[Dict[str, Any]] = None
    metadata: Dict[str, Any] = None


class VoiceActivityDetector:
    """语音活动检测器"""
    
    def __init__(self, sample_rate: int = 16000, frame_duration: int = 30):
        self.sample_rate = sample_rate
        self.frame_duration = frame_duration
        self.frame_size = int(sample_rate * frame_duration / 1000)
        
        if webrtcvad:
            self.vad = webrtcvad.Vad(2)  # 中等敏感度
        else:
            self.vad = None
            logger.warning("WebRTC VAD不可用，使用简单能量检测")
    
    def is_speech(self, audio_data: bytes) -> bool:
        """检测是否为语音"""
        if self.vad and len(audio_data) == self.frame_size * 2:  # 16-bit audio
            try:
                return self.vad.is_speech(audio_data, self.sample_rate)
            except Exception as e:
                logger.warning(f"VAD检测失败: {e}")
        
        # 简单能量检测
        audio_array = np.frombuffer(audio_data, dtype=np.int16)
        energy = np.sum(audio_array.astype(np.float32) ** 2) / len(audio_array)
        threshold = 1000000  # 可调整的阈值
        
        return energy > threshold


class AudioRecorder:
    """音频录制器"""
    
    def __init__(self, config: AudioConfig):
        self.config = config
        self.audio = pyaudio.PyAudio()
        self.stream = None
        self.is_recording = False
        self.audio_buffer = []
        self.vad = VoiceActivityDetector(config.sample_rate)
        
    def start_recording(self):
        """开始录音"""
        if self.is_recording:
            return
        
        try:
            self.stream = self.audio.open(
                format=self.config.format,
                channels=self.config.channels,
                rate=self.config.sample_rate,
                input=True,
                input_device_index=self.config.input_device_index,
                frames_per_buffer=self.config.chunk_size
            )
            
            self.is_recording = True
            self.audio_buffer = []
            logger.info("开始录音")
            
        except Exception as e:
            logger.error(f"启动录音失败: {e}")
            raise
    
    def stop_recording(self) -> bytes:
        """停止录音并返回音频数据"""
        if not self.is_recording:
            return b''
        
        self.is_recording = False
        
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
        
        audio_data = b''.join(self.audio_buffer)
        self.audio_buffer = []
        
        logger.info(f"录音结束，音频长度: {len(audio_data)} bytes")
        return audio_data
    
    def read_chunk(self) -> Optional[bytes]:
        """读取音频块"""
        if not self.is_recording or not self.stream:
            return None
        
        try:
            data = self.stream.read(self.config.chunk_size, exception_on_overflow=False)
            self.audio_buffer.append(data)
            return data
        except Exception as e:
            logger.error(f"读取音频块失败: {e}")
            return None
    
    def save_audio(self, audio_data: bytes, filename: str):
        """保存音频文件"""
        try:
            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(self.config.channels)
                wf.setsampwidth(self.audio.get_sample_size(self.config.format))
                wf.setframerate(self.config.sample_rate)
                wf.writeframes(audio_data)
            
            logger.info(f"音频已保存: {filename}")
            
        except Exception as e:
            logger.error(f"保存音频失败: {e}")
    
    def __del__(self):
        """析构函数"""
        if self.is_recording:
            self.stop_recording()
        
        if hasattr(self, 'audio'):
            self.audio.terminate()


class ASREngine_Base:
    """语音识别引擎基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.language = config.get('language', 'zh-CN')
    
    async def recognize(self, audio_data: bytes, audio_config: AudioConfig) -> ASRResult:
        """识别语音"""
        raise NotImplementedError
    
    def is_available(self) -> bool:
        """检查引擎是否可用"""
        return True


class GoogleASR(ASREngine_Base):
    """Google语音识别引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.recognizer = sr.Recognizer() if sr else None
    
    async def recognize(self, audio_data: bytes, audio_config: AudioConfig) -> ASRResult:
        """使用Google API识别语音"""
        if not self.recognizer:
            raise RuntimeError("speech_recognition库未安装")
        
        start_time = time.time()
        
        try:
            # 创建AudioData对象
            audio = sr.AudioData(
                audio_data,
                audio_config.sample_rate,
                self.recognizer.energy_threshold
            )
            
            # 识别语音
            text = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.recognizer.recognize_google(
                    audio,
                    language=self.language
                )
            )
            
            duration = time.time() - start_time
            
            return ASRResult(
                text=text,
                confidence=0.9,  # Google API不返回置信度
                language=self.language,
                duration=duration,
                timestamp=time.time()
            )
            
        except sr.UnknownValueError:
            return ASRResult(
                text="",
                confidence=0.0,
                language=self.language,
                duration=time.time() - start_time,
                timestamp=time.time()
            )
        except Exception as e:
            logger.error(f"Google ASR识别失败: {e}")
            raise
    
    def is_available(self) -> bool:
        """检查Google ASR是否可用"""
        return self.recognizer is not None


class SphinxASR(ASREngine_Base):
    """Sphinx语音识别引擎（离线）"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.recognizer = sr.Recognizer() if sr else None
    
    async def recognize(self, audio_data: bytes, audio_config: AudioConfig) -> ASRResult:
        """使用Sphinx识别语音"""
        if not self.recognizer:
            raise RuntimeError("speech_recognition库未安装")
        
        start_time = time.time()
        
        try:
            # 创建AudioData对象
            audio = sr.AudioData(
                audio_data,
                audio_config.sample_rate,
                self.recognizer.energy_threshold
            )
            
            # 识别语音
            text = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.recognizer.recognize_sphinx(audio)
            )
            
            duration = time.time() - start_time
            
            return ASRResult(
                text=text,
                confidence=0.8,  # Sphinx置信度估计
                language=self.language,
                duration=duration,
                timestamp=time.time()
            )
            
        except sr.UnknownValueError:
            return ASRResult(
                text="",
                confidence=0.0,
                language=self.language,
                duration=time.time() - start_time,
                timestamp=time.time()
            )
        except Exception as e:
            logger.error(f"Sphinx ASR识别失败: {e}")
            raise
    
    def is_available(self) -> bool:
        """检查Sphinx ASR是否可用"""
        return self.recognizer is not None


class ASRManager:
    """语音识别管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.audio_config = AudioConfig(**config.get('audio', {}))
        self.recorder = AudioRecorder(self.audio_config)
        
        # 初始化识别引擎
        self.engines = {}
        self._init_engines()
        
        # 当前使用的引擎
        engine_name = config.get('engine', 'sphinx')
        self.current_engine = self.engines.get(engine_name)
        
        if not self.current_engine or not self.current_engine.is_available():
            # 回退到可用的引擎
            for engine in self.engines.values():
                if engine.is_available():
                    self.current_engine = engine
                    logger.info(f"使用语音识别引擎: {type(engine).__name__}")
                    break
        
        if not self.current_engine:
            logger.warning("没有可用的语音识别引擎")
        
        # 回调函数
        self.on_result: Optional[Callable[[ASRResult], None]] = None
        self.on_error: Optional[Callable[[Exception], None]] = None
        
        # 实时识别状态
        self.is_listening = False
        self.listen_thread = None
    
    def _init_engines(self):
        """初始化识别引擎"""
        engine_configs = self.config.get('engines', {})
        
        # Google ASR
        if 'google' in engine_configs:
            self.engines['google'] = GoogleASR(engine_configs['google'])
        
        # Sphinx ASR
        if 'sphinx' in engine_configs:
            self.engines['sphinx'] = SphinxASR(engine_configs['sphinx'])
        
        # 默认引擎
        if not self.engines:
            self.engines['sphinx'] = SphinxASR({})
    
    async def recognize_file(self, file_path: str) -> ASRResult:
        """识别音频文件"""
        if not self.current_engine:
            raise RuntimeError("没有可用的语音识别引擎")
        
        try:
            # 读取音频文件
            with wave.open(file_path, 'rb') as wf:
                audio_data = wf.readframes(wf.getnframes())
            
            # 识别语音
            result = await self.current_engine.recognize(audio_data, self.audio_config)
            
            logger.info(f"文件识别结果: {result.text}")
            return result
            
        except Exception as e:
            logger.error(f"文件识别失败: {e}")
            if self.on_error:
                self.on_error(e)
            raise
    
    async def recognize_audio(self, audio_data: bytes) -> ASRResult:
        """识别音频数据"""
        if not self.current_engine:
            raise RuntimeError("没有可用的语音识别引擎")
        
        try:
            result = await self.current_engine.recognize(audio_data, self.audio_config)
            
            if self.on_result:
                self.on_result(result)
            
            return result
            
        except Exception as e:
            logger.error(f"音频识别失败: {e}")
            if self.on_error:
                self.on_error(e)
            raise
    
    def start_listening(self, callback: Optional[Callable[[ASRResult], None]] = None):
        """开始实时语音识别"""
        if self.is_listening:
            return
        
        if callback:
            self.on_result = callback
        
        self.is_listening = True
        self.listen_thread = threading.Thread(target=self._listen_loop)
        self.listen_thread.start()
        
        logger.info("开始实时语音识别")
    
    def stop_listening(self):
        """停止实时语音识别"""
        if not self.is_listening:
            return
        
        self.is_listening = False
        
        if self.listen_thread:
            self.listen_thread.join(timeout=5.0)
        
        self.recorder.stop_recording()
        logger.info("停止实时语音识别")
    
    def _listen_loop(self):
        """监听循环"""
        self.recorder.start_recording()
        
        speech_buffer = []
        silence_count = 0
        max_silence = 30  # 最大静音帧数
        
        while self.is_listening:
            try:
                # 读取音频块
                chunk = self.recorder.read_chunk()
                if not chunk:
                    continue
                
                # 检测语音活动
                is_speech = self.recorder.vad.is_speech(chunk)
                
                if is_speech:
                    speech_buffer.append(chunk)
                    silence_count = 0
                else:
                    silence_count += 1
                
                # 如果检测到语音结束
                if speech_buffer and silence_count > max_silence:
                    audio_data = b''.join(speech_buffer)
                    speech_buffer = []
                    silence_count = 0
                    
                    # 异步识别
                    asyncio.run_coroutine_threadsafe(
                        self.recognize_audio(audio_data),
                        asyncio.get_event_loop()
                    )
                
                time.sleep(0.01)  # 避免CPU占用过高
                
            except Exception as e:
                logger.error(f"监听循环错误: {e}")
                if self.on_error:
                    self.on_error(e)
    
    def get_available_engines(self) -> List[str]:
        """获取可用的识别引擎"""
        return [name for name, engine in self.engines.items() if engine.is_available()]
    
    def switch_engine(self, engine_name: str) -> bool:
        """切换识别引擎"""
        if engine_name in self.engines and self.engines[engine_name].is_available():
            self.current_engine = self.engines[engine_name]
            logger.info(f"切换到语音识别引擎: {engine_name}")
            return True
        
        logger.warning(f"引擎不可用: {engine_name}")
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'current_engine': type(self.current_engine).__name__ if self.current_engine else None,
            'available_engines': self.get_available_engines(),
            'is_listening': self.is_listening,
            'audio_config': {
                'sample_rate': self.audio_config.sample_rate,
                'channels': self.audio_config.channels,
                'chunk_size': self.audio_config.chunk_size
            }
        }
    
    def __del__(self):
        """析构函数"""
        self.stop_listening()