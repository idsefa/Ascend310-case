#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语音合成（TTS）模块

将文字转换为语音输出，支持多种语音合成引擎。
"""

import asyncio
import time
import tempfile
import threading
from typing import Dict, List, Any, Optional, Callable
from enum import Enum
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from loguru import logger

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None
    logger.warning("pyttsx3未安装，离线TTS不可用")

try:
    import pygame
except ImportError:
    pygame = None
    logger.warning("pygame未安装，音频播放功能受限")

try:
    from gtts import gTTS
except ImportError:
    gTTS = None
    logger.warning("gtts未安装，Google TTS不可用")

try:
    import pyaudio
except ImportError:
    pyaudio = None
    logger.warning("pyaudio未安装，音频播放功能受限")


class TTSEngine(Enum):
    """语音合成引擎类型"""
    PYTTSX3 = "pyttsx3"
    GTTS = "gtts"
    ESPEAK = "espeak"
    FESTIVAL = "festival"
    AZURE = "azure"
    BAIDU = "baidu"
    TENCENT = "tencent"
    CUSTOM = "custom"


class AudioFormat(Enum):
    """音频格式"""
    WAV = "wav"
    MP3 = "mp3"
    OGG = "ogg"
    FLAC = "flac"


class VoiceGender(Enum):
    """声音性别"""
    MALE = "male"
    FEMALE = "female"
    NEUTRAL = "neutral"


@dataclass
class VoiceConfig:
    """声音配置"""
    voice_id: str = "default"
    language: str = "zh-CN"
    gender: VoiceGender = VoiceGender.FEMALE
    rate: int = 150  # 语速 (words per minute)
    volume: float = 0.8  # 音量 (0.0-1.0)
    pitch: int = 0  # 音调 (-50 to 50)
    

@dataclass
class TTSResult:
    """语音合成结果"""
    text: str
    audio_file: Optional[str]
    audio_data: Optional[bytes]
    duration: float
    voice_config: VoiceConfig
    timestamp: float
    metadata: Dict[str, Any] = None


class AudioPlayer:
    """音频播放器"""
    
    def __init__(self):
        self.is_playing = False
        self.current_thread = None
        
        # 初始化pygame mixer
        if pygame:
            try:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
                self.use_pygame = True
            except Exception as e:
                logger.warning(f"pygame初始化失败: {e}")
                self.use_pygame = False
        else:
            self.use_pygame = False
        
        # 初始化pyaudio
        if pyaudio:
            try:
                self.audio = pyaudio.PyAudio()
                self.use_pyaudio = True
            except Exception as e:
                logger.warning(f"pyaudio初始化失败: {e}")
                self.use_pyaudio = False
        else:
            self.use_pyaudio = False
    
    def play_file(self, file_path: str, blocking: bool = True) -> bool:
        """播放音频文件"""
        if not Path(file_path).exists():
            logger.error(f"音频文件不存在: {file_path}")
            return False
        
        if self.use_pygame:
            return self._play_with_pygame(file_path, blocking)
        else:
            logger.warning("没有可用的音频播放器")
            return False
    
    def _play_with_pygame(self, file_path: str, blocking: bool) -> bool:
        """使用pygame播放音频"""
        try:
            if blocking:
                pygame.mixer.music.load(file_path)
                pygame.mixer.music.play()
                
                while pygame.mixer.music.get_busy():
                    time.sleep(0.1)
                
                return True
            else:
                # 非阻塞播放
                def play_async():
                    pygame.mixer.music.load(file_path)
                    pygame.mixer.music.play()
                    
                    while pygame.mixer.music.get_busy():
                        time.sleep(0.1)
                
                self.current_thread = threading.Thread(target=play_async)
                self.current_thread.start()
                return True
                
        except Exception as e:
            logger.error(f"pygame播放失败: {e}")
            return False
    
    def stop(self):
        """停止播放"""
        if self.use_pygame:
            pygame.mixer.music.stop()
        
        if self.current_thread and self.current_thread.is_alive():
            self.current_thread.join(timeout=1.0)
    
    def is_busy(self) -> bool:
        """检查是否正在播放"""
        if self.use_pygame:
            return pygame.mixer.music.get_busy()
        return False
    
    def __del__(self):
        """析构函数"""
        self.stop()
        
        if hasattr(self, 'audio') and self.audio:
            self.audio.terminate()


class TTSEngine_Base:
    """语音合成引擎基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.voice_config = VoiceConfig(**config.get('voice', {}))
    
    async def synthesize(self, text: str, output_file: Optional[str] = None) -> TTSResult:
        """合成语音"""
        raise NotImplementedError
    
    def is_available(self) -> bool:
        """检查引擎是否可用"""
        return True
    
    def get_voices(self) -> List[Dict[str, Any]]:
        """获取可用声音列表"""
        return []
    
    def set_voice_config(self, config: VoiceConfig):
        """设置声音配置"""
        self.voice_config = config


class Pyttsx3TTS(TTSEngine_Base):
    """Pyttsx3离线TTS引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        if pyttsx3:
            try:
                self.engine = pyttsx3.init()
                self._configure_engine()
            except Exception as e:
                logger.error(f"Pyttsx3初始化失败: {e}")
                self.engine = None
        else:
            self.engine = None
    
    def _configure_engine(self):
        """配置TTS引擎"""
        if not self.engine:
            return
        
        try:
            # 设置语速
            self.engine.setProperty('rate', self.voice_config.rate)
            
            # 设置音量
            self.engine.setProperty('volume', self.voice_config.volume)
            
            # 设置声音
            voices = self.engine.getProperty('voices')
            if voices:
                # 根据性别选择声音
                target_voice = None
                for voice in voices:
                    if self.voice_config.gender == VoiceGender.FEMALE:
                        if 'female' in voice.name.lower() or 'woman' in voice.name.lower():
                            target_voice = voice
                            break
                    elif self.voice_config.gender == VoiceGender.MALE:
                        if 'male' in voice.name.lower() or 'man' in voice.name.lower():
                            target_voice = voice
                            break
                
                if target_voice:
                    self.engine.setProperty('voice', target_voice.id)
                elif voices:
                    self.engine.setProperty('voice', voices[0].id)
            
        except Exception as e:
            logger.warning(f"配置Pyttsx3引擎失败: {e}")
    
    async def synthesize(self, text: str, output_file: Optional[str] = None) -> TTSResult:
        """合成语音"""
        if not self.engine:
            raise RuntimeError("Pyttsx3引擎不可用")
        
        start_time = time.time()
        
        try:
            if output_file:
                # 保存到文件
                await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self._save_to_file(text, output_file)
                )
                audio_file = output_file
                audio_data = None
            else:
                # 直接播放
                await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.engine.say(text) or self.engine.runAndWait()
                )
                audio_file = None
                audio_data = None
            
            duration = time.time() - start_time
            
            return TTSResult(
                text=text,
                audio_file=audio_file,
                audio_data=audio_data,
                duration=duration,
                voice_config=self.voice_config,
                timestamp=time.time()
            )
            
        except Exception as e:
            logger.error(f"Pyttsx3合成失败: {e}")
            raise
    
    def _save_to_file(self, text: str, output_file: str):
        """保存语音到文件"""
        self.engine.save_to_file(text, output_file)
        self.engine.runAndWait()
    
    def is_available(self) -> bool:
        """检查引擎是否可用"""
        return self.engine is not None
    
    def get_voices(self) -> List[Dict[str, Any]]:
        """获取可用声音列表"""
        if not self.engine:
            return []
        
        try:
            voices = self.engine.getProperty('voices')
            return [
                {
                    'id': voice.id,
                    'name': voice.name,
                    'language': getattr(voice, 'languages', ['unknown'])[0] if hasattr(voice, 'languages') else 'unknown',
                    'gender': 'unknown'
                }
                for voice in voices
            ]
        except Exception as e:
            logger.error(f"获取声音列表失败: {e}")
            return []


class GoogleTTS(TTSEngine_Base):
    """Google TTS引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.available = gTTS is not None
    
    async def synthesize(self, text: str, output_file: Optional[str] = None) -> TTSResult:
        """合成语音"""
        if not self.available:
            raise RuntimeError("gTTS库不可用")
        
        start_time = time.time()
        
        try:
            # 创建临时文件
            if not output_file:
                temp_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
                output_file = temp_file.name
                temp_file.close()
            
            # 合成语音
            tts = gTTS(
                text=text,
                lang=self.voice_config.language.split('-')[0],  # 'zh-CN' -> 'zh'
                slow=False
            )
            
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: tts.save(output_file)
            )
            
            duration = time.time() - start_time
            
            return TTSResult(
                text=text,
                audio_file=output_file,
                audio_data=None,
                duration=duration,
                voice_config=self.voice_config,
                timestamp=time.time()
            )
            
        except Exception as e:
            logger.error(f"Google TTS合成失败: {e}")
            raise
    
    def is_available(self) -> bool:
        """检查引擎是否可用"""
        return self.available


class TTSManager:
    """语音合成管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.player = AudioPlayer()
        
        # 初始化TTS引擎
        self.engines = {}
        self._init_engines()
        
        # 当前使用的引擎
        engine_name = config.get('engine', 'pyttsx3')
        self.current_engine = self.engines.get(engine_name)
        
        if not self.current_engine or not self.current_engine.is_available():
            # 回退到可用的引擎
            for engine in self.engines.values():
                if engine.is_available():
                    self.current_engine = engine
                    logger.info(f"使用TTS引擎: {type(engine).__name__}")
                    break
        
        if not self.current_engine:
            logger.warning("没有可用的TTS引擎")
        
        # 回调函数
        self.on_synthesis_complete: Optional[Callable[[TTSResult], None]] = None
        self.on_error: Optional[Callable[[Exception], None]] = None
        
        # 语音队列
        self.speech_queue = asyncio.Queue()
        self.is_processing = False
    
    def _init_engines(self):
        """初始化TTS引擎"""
        engine_configs = self.config.get('engines', {})
        
        # Pyttsx3 TTS
        if 'pyttsx3' in engine_configs:
            self.engines['pyttsx3'] = Pyttsx3TTS(engine_configs['pyttsx3'])
        
        # Google TTS
        if 'gtts' in engine_configs:
            self.engines['gtts'] = GoogleTTS(engine_configs['gtts'])
        
        # 默认引擎
        if not self.engines:
            self.engines['pyttsx3'] = Pyttsx3TTS({})
    
    async def synthesize(self, text: str, play_immediately: bool = True, save_file: Optional[str] = None) -> TTSResult:
        """合成语音"""
        if not self.current_engine:
            raise RuntimeError("没有可用的TTS引擎")
        
        try:
            # 合成语音
            result = await self.current_engine.synthesize(text, save_file)
            
            # 立即播放
            if play_immediately and result.audio_file:
                self.player.play_file(result.audio_file, blocking=False)
            
            # 回调
            if self.on_synthesis_complete:
                self.on_synthesis_complete(result)
            
            logger.info(f"语音合成完成: {text[:50]}...")
            return result
            
        except Exception as e:
            logger.error(f"语音合成失败: {e}")
            if self.on_error:
                self.on_error(e)
            raise
    
    async def speak(self, text: str, interrupt: bool = True) -> TTSResult:
        """朗读文本"""
        if interrupt:
            self.stop_speaking()
        
        return await self.synthesize(text, play_immediately=True)
    
    def stop_speaking(self):
        """停止朗读"""
        self.player.stop()
    
    def is_speaking(self) -> bool:
        """检查是否正在朗读"""
        return self.player.is_busy()
    
    async def add_to_queue(self, text: str):
        """添加到语音队列"""
        await self.speech_queue.put(text)
        
        if not self.is_processing:
            await self._process_queue()
    
    async def _process_queue(self):
        """处理语音队列"""
        self.is_processing = True
        
        try:
            while not self.speech_queue.empty():
                text = await self.speech_queue.get()
                await self.speak(text)
                
                # 等待播放完成
                while self.is_speaking():
                    await asyncio.sleep(0.1)
                
        except Exception as e:
            logger.error(f"处理语音队列失败: {e}")
        finally:
            self.is_processing = False
    
    def clear_queue(self):
        """清空语音队列"""
        while not self.speech_queue.empty():
            try:
                self.speech_queue.get_nowait()
            except asyncio.QueueEmpty:
                break
    
    def get_available_engines(self) -> List[str]:
        """获取可用的TTS引擎"""
        return [name for name, engine in self.engines.items() if engine.is_available()]
    
    def switch_engine(self, engine_name: str) -> bool:
        """切换TTS引擎"""
        if engine_name in self.engines and self.engines[engine_name].is_available():
            self.current_engine = self.engines[engine_name]
            logger.info(f"切换到TTS引擎: {engine_name}")
            return True
        
        logger.warning(f"TTS引擎不可用: {engine_name}")
        return False
    
    def get_voices(self) -> List[Dict[str, Any]]:
        """获取当前引擎的可用声音"""
        if self.current_engine:
            return self.current_engine.get_voices()
        return []
    
    def set_voice_config(self, config: VoiceConfig):
        """设置声音配置"""
        if self.current_engine:
            self.current_engine.set_voice_config(config)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'current_engine': type(self.current_engine).__name__ if self.current_engine else None,
            'available_engines': self.get_available_engines(),
            'is_speaking': self.is_speaking(),
            'queue_size': self.speech_queue.qsize(),
            'voice_config': {
                'language': self.current_engine.voice_config.language if self.current_engine else None,
                'rate': self.current_engine.voice_config.rate if self.current_engine else None,
                'volume': self.current_engine.voice_config.volume if self.current_engine else None
            }
        }
    
    def __del__(self):
        """析构函数"""
        self.stop_speaking()
        self.clear_queue()