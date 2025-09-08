#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
音频引擎
负责音符映射、音效生成和音频播放

Author: AI Assistant
Date: 2024
"""

import numpy as np
import threading
import queue
import time
from typing import Dict, Any, Optional, List, Union
from pathlib import Path
from loguru import logger

try:
    import pyaudio
except ImportError:
    logger.warning("PyAudio未安装，音频功能受限")
    pyaudio = None

try:
    import soundfile as sf
except ImportError:
    logger.warning("SoundFile未安装，音频文件功能受限")
    sf = None

try:
    import mido
except ImportError:
    logger.warning("Mido未安装，MIDI功能受限")
    mido = None

from ..utils.logger_setup import LoggerMixin, log_performance


class AudioEngine(LoggerMixin):
    """音频引擎类"""
    
    def __init__(self, config: Dict[str, Any]):
        """初始化音频引擎
        
        Args:
            config: 音频配置字典
        """
        self.config = config
        
        # 音频参数
        self.sample_rate = config.get('sample_rate', 44100)
        self.channels = config.get('channels', 2)
        self.buffer_size = config.get('buffer_size', 1024)
        self.volume = config.get('volume', 0.8)
        
        # 音符映射
        self.note_mapping = config.get('note_mapping', {})
        
        # 音效参数
        effects_config = config.get('effects', {})
        self.attack = effects_config.get('attack', 0.1)
        self.decay = effects_config.get('decay', 0.2)
        self.sustain = effects_config.get('sustain', 0.7)
        self.release = effects_config.get('release', 0.5)
        self.reverb = effects_config.get('reverb', 0.3)
        
        # PyAudio相关
        self.audio = None
        self.output_stream = None
        self.output_device = config.get('output_device', None)
        
        # 音频缓冲和播放控制
        self.audio_queue = queue.Queue(maxsize=100)
        self.playback_thread = None
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        
        # 当前播放状态
        self.current_notes = set()
        self.note_start_times = {}
        
        # 音频缓存
        self.audio_cache = {}
        
        # 性能统计
        self.notes_played = 0
        self.total_latency = 0.0
        
        # 初始化
        self._initialize_audio()
        self._pregenerate_notes()
        
    def _initialize_audio(self):
        """初始化音频系统"""
        try:
            if pyaudio is None:
                self.logger.warning("PyAudio不可用，使用模拟音频模式")
                self._init_simulation_mode()
                return
            
            self.logger.info("初始化音频系统...")
            
            # 初始化PyAudio
            self.audio = pyaudio.PyAudio()
            
            # 获取输出设备信息
            if self.output_device is None:
                self.output_device = self.audio.get_default_output_device_info()['index']
            
            device_info = self.audio.get_device_info_by_index(self.output_device)
            self.logger.info(f"音频输出设备: {device_info['name']}")
            
            # 创建输出流
            self.output_stream = self.audio.open(
                format=pyaudio.paFloat32,
                channels=self.channels,
                rate=self.sample_rate,
                output=True,
                output_device_index=self.output_device,
                frames_per_buffer=self.buffer_size,
                stream_callback=self._audio_callback
            )
            
            # 启动播放线程
            self._start_playback_thread()
            
            self.logger.info("音频系统初始化完成")
            
        except Exception as e:
            self.logger.error(f"音频系统初始化失败: {e}")
            self._init_simulation_mode()
    
    def _init_simulation_mode(self):
        """初始化模拟音频模式"""
        self.logger.info("初始化模拟音频模式")
        self.simulation_mode = True
        self._start_playback_thread()
    
    def _start_playback_thread(self):
        """启动音频播放线程"""
        self.stop_event.clear()
        self.playback_thread = threading.Thread(
            target=self._playback_loop,
            name="AudioPlayback",
            daemon=True
        )
        self.playback_thread.start()
        self.logger.info("音频播放线程启动")
    
    def _audio_callback(self, in_data, frame_count, time_info, status):
        """音频回调函数"""
        try:
            # 从队列获取音频数据
            audio_data = np.zeros((frame_count, self.channels), dtype=np.float32)
            
            try:
                queued_data = self.audio_queue.get_nowait()
                if len(queued_data) >= frame_count:
                    audio_data = queued_data[:frame_count]
                else:
                    audio_data[:len(queued_data)] = queued_data
            except queue.Empty:
                pass  # 使用静音数据
            
            return (audio_data.tobytes(), pyaudio.paContinue)
            
        except Exception as e:
            self.logger.error(f"音频回调错误: {e}")
            return (np.zeros((frame_count, self.channels), dtype=np.float32).tobytes(), 
                   pyaudio.paContinue)
    
    def _playback_loop(self):
        """音频播放循环"""
        self.logger.info("音频播放线程启动")
        
        while not self.stop_event.is_set():
            try:
                time.sleep(0.01)  # 10ms间隔
                
                # 处理音符释放
                self._process_note_releases()
                
            except Exception as e:
                self.logger.error(f"音频播放循环错误: {e}")
                time.sleep(0.1)
        
        self.logger.info("音频播放线程结束")
    
    def _pregenerate_notes(self):
        """预生成音符音频数据"""
        self.logger.info("预生成音符音频数据...")
        
        for gesture, note in self.note_mapping.items():
            if note and note != 'null':
                if isinstance(note, list):  # 和弦
                    for single_note in note:
                        self._generate_note_audio(single_note)
                else:  # 单音符
                    self._generate_note_audio(note)
        
        self.logger.info(f"预生成了 {len(self.audio_cache)} 个音符")
    
    def _generate_note_audio(self, note: str, duration: float = 2.0) -> np.ndarray:
        """生成音符音频数据
        
        Args:
            note: 音符名称（如 'C4', 'D#5'）
            duration: 音符持续时间（秒）
            
        Returns:
            音频数据数组
        """
        if note in self.audio_cache:
            return self.audio_cache[note]
        
        try:
            # 解析音符
            frequency = self._note_to_frequency(note)
            
            # 生成音频波形
            audio_data = self._synthesize_note(frequency, duration)
            
            # 缓存音频数据
            self.audio_cache[note] = audio_data
            
            return audio_data
            
        except Exception as e:
            self.logger.error(f"生成音符 {note} 失败: {e}")
            return np.zeros((int(self.sample_rate * duration), self.channels), dtype=np.float32)
    
    def _note_to_frequency(self, note: str) -> float:
        """将音符名称转换为频率
        
        Args:
            note: 音符名称（如 'C4', 'D#5'）
            
        Returns:
            频率（Hz）
        """
        # 音符到半音数的映射
        note_to_semitone = {
            'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3,
            'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8,
            'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11
        }
        
        # 解析音符名称
        if len(note) < 2:
            raise ValueError(f"无效的音符名称: {note}")
        
        note_name = note[:-1]
        octave = int(note[-1])
        
        if note_name not in note_to_semitone:
            raise ValueError(f"未知的音符: {note_name}")
        
        # 计算频率 (A4 = 440Hz)
        semitones_from_a4 = (octave - 4) * 12 + note_to_semitone[note_name] - 9
        frequency = 440.0 * (2 ** (semitones_from_a4 / 12.0))
        
        return frequency
    
    def _synthesize_note(self, frequency: float, duration: float) -> np.ndarray:
        """合成音符波形
        
        Args:
            frequency: 频率（Hz）
            duration: 持续时间（秒）
            
        Returns:
            音频数据数组
        """
        # 生成时间轴
        t = np.linspace(0, duration, int(self.sample_rate * duration), False)
        
        # 基础正弦波
        wave = np.sin(2 * np.pi * frequency * t)
        
        # 添加谐波（使音色更丰富）
        wave += 0.3 * np.sin(2 * np.pi * frequency * 2 * t)  # 二次谐波
        wave += 0.1 * np.sin(2 * np.pi * frequency * 3 * t)  # 三次谐波
        
        # 应用ADSR包络
        envelope = self._generate_adsr_envelope(len(wave))
        wave *= envelope
        
        # 应用音量
        wave *= self.volume
        
        # 转换为立体声
        if self.channels == 2:
            stereo_wave = np.column_stack([wave, wave])
        else:
            stereo_wave = wave.reshape(-1, 1)
        
        # 添加混响效果
        if self.reverb > 0:
            stereo_wave = self._apply_reverb(stereo_wave)
        
        return stereo_wave.astype(np.float32)
    
    def _generate_adsr_envelope(self, length: int) -> np.ndarray:
        """生成ADSR包络
        
        Args:
            length: 音频长度（采样点数）
            
        Returns:
            包络数组
        """
        envelope = np.ones(length)
        
        # 计算各阶段的采样点数
        attack_samples = int(self.attack * self.sample_rate)
        decay_samples = int(self.decay * self.sample_rate)
        release_samples = int(self.release * self.sample_rate)
        sustain_samples = length - attack_samples - decay_samples - release_samples
        
        if sustain_samples < 0:
            # 如果音符太短，简化包络
            attack_samples = length // 4
            release_samples = length // 4
            decay_samples = 0
            sustain_samples = length - attack_samples - release_samples
        
        idx = 0
        
        # Attack阶段
        if attack_samples > 0:
            envelope[idx:idx+attack_samples] = np.linspace(0, 1, attack_samples)
            idx += attack_samples
        
        # Decay阶段
        if decay_samples > 0:
            envelope[idx:idx+decay_samples] = np.linspace(1, self.sustain, decay_samples)
            idx += decay_samples
        
        # Sustain阶段
        if sustain_samples > 0:
            envelope[idx:idx+sustain_samples] = self.sustain
            idx += sustain_samples
        
        # Release阶段
        if release_samples > 0:
            envelope[idx:idx+release_samples] = np.linspace(self.sustain, 0, release_samples)
        
        return envelope
    
    def _apply_reverb(self, audio: np.ndarray) -> np.ndarray:
        """应用简单的混响效果
        
        Args:
            audio: 输入音频
            
        Returns:
            应用混响后的音频
        """
        # 简单的延迟混响
        delay_samples = int(0.1 * self.sample_rate)  # 100ms延迟
        
        if delay_samples >= len(audio):
            return audio
        
        reverb_audio = audio.copy()
        
        # 添加延迟信号
        reverb_audio[delay_samples:] += audio[:-delay_samples] * self.reverb * 0.5
        
        # 添加更长的延迟
        delay_samples2 = int(0.2 * self.sample_rate)  # 200ms延迟
        if delay_samples2 < len(audio):
            reverb_audio[delay_samples2:] += audio[:-delay_samples2] * self.reverb * 0.3
        
        return reverb_audio
    
    @log_performance
    def play_gesture_sound(self, gesture: str):
        """播放手势对应的音效
        
        Args:
            gesture: 手势名称
        """
        start_time = time.time()
        
        try:
            note = self.note_mapping.get(gesture)
            
            if not note or note == 'null':
                # 休止或无效手势
                self._stop_all_notes()
                return
            
            if isinstance(note, list):
                # 和弦
                self._play_chord(note)
            else:
                # 单音符
                self._play_note(note)
            
            # 更新性能统计
            latency = time.time() - start_time
            self.notes_played += 1
            self.total_latency += latency
            
            self.logger.debug(f"播放手势音效: {gesture} -> {note}, 延迟: {latency:.4f}s")
            
        except Exception as e:
            self.logger.error(f"播放手势音效失败: {e}")
    
    def _play_note(self, note: str):
        """播放单个音符
        
        Args:
            note: 音符名称
        """
        with self._lock:
            # 停止当前播放的音符
            self._stop_all_notes()
            
            # 开始播放新音符
            self.current_notes.add(note)
            self.note_start_times[note] = time.time()
            
            # 获取音频数据
            audio_data = self._generate_note_audio(note)
            
            # 添加到播放队列
            self._queue_audio_data(audio_data)
    
    def _play_chord(self, notes: List[str]):
        """播放和弦
        
        Args:
            notes: 音符列表
        """
        with self._lock:
            # 停止当前播放的音符
            self._stop_all_notes()
            
            # 混合和弦音符
            mixed_audio = None
            current_time = time.time()
            
            for note in notes:
                self.current_notes.add(note)
                self.note_start_times[note] = current_time
                
                audio_data = self._generate_note_audio(note)
                
                if mixed_audio is None:
                    mixed_audio = audio_data.copy()
                else:
                    # 确保长度一致
                    min_length = min(len(mixed_audio), len(audio_data))
                    mixed_audio = mixed_audio[:min_length] + audio_data[:min_length]
            
            if mixed_audio is not None:
                # 归一化防止削波
                max_amplitude = np.max(np.abs(mixed_audio))
                if max_amplitude > 1.0:
                    mixed_audio /= max_amplitude
                
                # 添加到播放队列
                self._queue_audio_data(mixed_audio)
    
    def _queue_audio_data(self, audio_data: np.ndarray):
        """将音频数据添加到播放队列
        
        Args:
            audio_data: 音频数据
        """
        if hasattr(self, 'simulation_mode') and self.simulation_mode:
            # 模拟模式，只记录日志
            self.logger.debug(f"模拟播放音频数据，长度: {len(audio_data)}")
            return
        
        try:
            # 分块添加到队列
            chunk_size = self.buffer_size
            for i in range(0, len(audio_data), chunk_size):
                chunk = audio_data[i:i+chunk_size]
                
                try:
                    self.audio_queue.put_nowait(chunk)
                except queue.Full:
                    # 队列满时丢弃最老的数据
                    try:
                        self.audio_queue.get_nowait()
                        self.audio_queue.put_nowait(chunk)
                    except queue.Empty:
                        pass
        
        except Exception as e:
            self.logger.error(f"音频数据入队失败: {e}")
    
    def _stop_all_notes(self):
        """停止所有当前播放的音符"""
        self.current_notes.clear()
        self.note_start_times.clear()
    
    def _process_note_releases(self):
        """处理音符释放"""
        current_time = time.time()
        notes_to_remove = []
        
        for note in self.current_notes:
            start_time = self.note_start_times.get(note, current_time)
            if current_time - start_time > 2.0:  # 2秒后自动释放
                notes_to_remove.append(note)
        
        for note in notes_to_remove:
            self.current_notes.discard(note)
            self.note_start_times.pop(note, None)
    
    def set_volume(self, volume: float):
        """设置音量
        
        Args:
            volume: 音量（0.0-1.0）
        """
        self.volume = max(0.0, min(1.0, volume))
        self.logger.info(f"音量设置为: {self.volume:.2f}")
    
    def get_volume(self) -> float:
        """获取当前音量
        
        Returns:
            当前音量
        """
        return self.volume
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息
        
        Returns:
            性能统计字典
        """
        avg_latency = (self.total_latency / self.notes_played 
                      if self.notes_played > 0 else 0.0)
        
        return {
            'notes_played': self.notes_played,
            'total_latency': self.total_latency,
            'average_latency': avg_latency,
            'current_notes': list(self.current_notes),
            'audio_cache_size': len(self.audio_cache),
            'queue_size': self.audio_queue.qsize() if hasattr(self.audio_queue, 'qsize') else 0
        }
    
    def reset_performance_stats(self):
        """重置性能统计"""
        self.notes_played = 0
        self.total_latency = 0.0
        self.logger.info("音频引擎性能统计已重置")
    
    def save_audio_cache(self, directory: str):
        """保存音频缓存到文件
        
        Args:
            directory: 保存目录
        """
        if sf is None:
            self.logger.warning("SoundFile不可用，无法保存音频文件")
            return
        
        save_dir = Path(directory)
        save_dir.mkdir(parents=True, exist_ok=True)
        
        for note, audio_data in self.audio_cache.items():
            filename = save_dir / f"{note}.wav"
            try:
                sf.write(str(filename), audio_data, self.sample_rate)
                self.logger.info(f"音频缓存已保存: {filename}")
            except Exception as e:
                self.logger.error(f"保存音频文件失败 {filename}: {e}")
    
    def cleanup(self):
        """清理资源"""
        self.logger.info("清理音频引擎资源...")
        
        # 停止播放线程
        self.stop_event.set()
        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread.join(timeout=2.0)
        
        # 关闭音频流
        if self.output_stream:
            self.output_stream.stop_stream()
            self.output_stream.close()
        
        # 终止PyAudio
        if self.audio:
            self.audio.terminate()
        
        # 清空队列
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        
        self.logger.info("音频引擎资源清理完成")
    
    def __del__(self):
        """析构函数"""
        self.cleanup()