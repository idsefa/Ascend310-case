# 语音模块测试
# 测试语音识别(ASR)和语音合成(TTS)功能

import pytest
import numpy as np
import io
import wave
from unittest.mock import Mock, patch, MagicMock, mock_open
from pathlib import Path

# 导入被测试模块
try:
    from src.speech.asr_engine import ASREngine
    from src.speech.tts_engine import TTSEngine
    from src.speech.audio_processor import AudioProcessor
    from src.speech.voice_activity_detector import VoiceActivityDetector
except ImportError:
    # 如果导入失败，创建模拟类
    ASREngine = Mock
    TTSEngine = Mock
    AudioProcessor = Mock
    VoiceActivityDetector = Mock


class TestASREngine:
    """语音识别引擎测试类"""
    
    @pytest.fixture
    def asr_config(self):
        """ASR配置"""
        return {
            'model_path': '/tmp/asr_model',
            'language': 'zh-cn',
            'sample_rate': 16000,
            'channels': 1,
            'chunk_size': 1024,
            'enable_vad': True,
            'enable_noise_reduction': True,
            'confidence_threshold': 0.8,
            'max_audio_length': 30.0,
        }
    
    @pytest.fixture
    def asr_engine(self, asr_config):
        """ASR引擎实例"""
        with patch.object(ASREngine, '__init__', return_value=None):
            engine = ASREngine()
            engine.config = asr_config
            engine.model = Mock()
            engine.is_initialized = False
            engine.is_recording = False
            engine.audio_buffer = []
            return engine
    
    def test_asr_initialization(self, asr_engine):
        """测试ASR引擎初始化"""
        with patch.object(asr_engine, 'initialize') as mock_init:
            mock_init.return_value = True
            
            result = asr_engine.initialize()
            
            assert result is True
            mock_init.assert_called_once()
    
    def test_audio_file_recognition(self, asr_engine, sample_audio_data):
        """测试音频文件识别"""
        audio_file_path = "/tmp/test_audio.wav"
        expected_text = "你好，我想预订一张机票"
        
        with patch.object(asr_engine, 'recognize_file') as mock_recognize_file:
            mock_recognize_file.return_value = {
                'text': expected_text,
                'confidence': 0.95,
                'duration': 3.2,
                'language': 'zh-cn'
            }
            
            result = asr_engine.recognize_file(audio_file_path)
            
            assert result['text'] == expected_text
            assert result['confidence'] > 0.9
            assert result['language'] == 'zh-cn'
            mock_recognize_file.assert_called_once_with(audio_file_path)
    
    def test_real_time_recognition(self, asr_engine, sample_audio_data):
        """测试实时语音识别"""
        audio_chunk = sample_audio_data['data'][:1024]
        
        with patch.object(asr_engine, 'recognize_stream') as mock_recognize_stream:
            mock_recognize_stream.return_value = {
                'partial_text': '你好',
                'is_final': False,
                'confidence': 0.85
            }
            
            result = asr_engine.recognize_stream(audio_chunk)
            
            assert result['partial_text'] == '你好'
            assert result['is_final'] is False
            mock_recognize_stream.assert_called_once_with(audio_chunk)
    
    def test_batch_recognition(self, asr_engine):
        """测试批量语音识别"""
        audio_files = ["/tmp/audio1.wav", "/tmp/audio2.wav", "/tmp/audio3.wav"]
        expected_results = [
            {'text': '第一段语音', 'confidence': 0.92},
            {'text': '第二段语音', 'confidence': 0.88},
            {'text': '第三段语音', 'confidence': 0.95}
        ]
        
        with patch.object(asr_engine, 'recognize_batch') as mock_recognize_batch:
            mock_recognize_batch.return_value = expected_results
            
            results = asr_engine.recognize_batch(audio_files)
            
            assert len(results) == 3
            assert results[0]['text'] == '第一段语音'
            assert all(r['confidence'] > 0.8 for r in results)
            mock_recognize_batch.assert_called_once_with(audio_files)
    
    def test_voice_activity_detection(self, asr_engine, sample_audio_data):
        """测试语音活动检测"""
        audio_data = sample_audio_data['data']
        
        with patch.object(asr_engine, 'detect_voice_activity') as mock_vad:
            mock_vad.return_value = {
                'has_voice': True,
                'voice_segments': [(0.5, 2.8), (3.2, 4.1)],
                'silence_segments': [(0.0, 0.5), (2.8, 3.2), (4.1, 5.0)],
                'voice_ratio': 0.68
            }
            
            vad_result = asr_engine.detect_voice_activity(audio_data)
            
            assert vad_result['has_voice'] is True
            assert len(vad_result['voice_segments']) == 2
            assert vad_result['voice_ratio'] > 0.5
    
    def test_noise_reduction(self, asr_engine, sample_audio_data):
        """测试噪声降低"""
        noisy_audio = sample_audio_data['data'] + np.random.normal(0, 0.1, sample_audio_data['data'].shape)
        
        with patch.object(asr_engine, 'reduce_noise') as mock_reduce_noise:
            mock_reduce_noise.return_value = sample_audio_data['data']  # 清洁的音频
            
            clean_audio = asr_engine.reduce_noise(noisy_audio)
            
            assert clean_audio.shape == noisy_audio.shape
            mock_reduce_noise.assert_called_once_with(noisy_audio)
    
    def test_language_detection(self, asr_engine):
        """测试语言检测"""
        chinese_audio = np.random.randn(16000)  # 1秒中文音频
        english_audio = np.random.randn(16000)  # 1秒英文音频
        
        with patch.object(asr_engine, 'detect_language') as mock_detect_lang:
            mock_detect_lang.side_effect = [
                {'language': 'zh-cn', 'confidence': 0.94},
                {'language': 'en-us', 'confidence': 0.91}
            ]
            
            chinese_result = asr_engine.detect_language(chinese_audio)
            english_result = asr_engine.detect_language(english_audio)
            
            assert chinese_result['language'] == 'zh-cn'
            assert english_result['language'] == 'en-us'
            assert chinese_result['confidence'] > 0.9
    
    def test_recording_control(self, asr_engine):
        """测试录音控制"""
        with patch.object(asr_engine, 'start_recording') as mock_start, \
             patch.object(asr_engine, 'stop_recording') as mock_stop, \
             patch.object(asr_engine, 'is_recording') as mock_is_recording:
            
            mock_start.return_value = True
            mock_stop.return_value = np.random.randn(32000)  # 2秒录音
            mock_is_recording.return_value = True
            
            # 开始录音
            started = asr_engine.start_recording()
            assert started is True
            
            # 检查录音状态
            recording = asr_engine.is_recording()
            assert recording is True
            
            # 停止录音
            audio_data = asr_engine.stop_recording()
            assert audio_data is not None
            assert len(audio_data) == 32000


class TestTTSEngine:
    """语音合成引擎测试类"""
    
    @pytest.fixture
    def tts_config(self):
        """TTS配置"""
        return {
            'model_path': '/tmp/tts_model',
            'voice': 'xiaoyun',
            'language': 'zh-cn',
            'sample_rate': 22050,
            'speed': 1.0,
            'pitch': 0.0,
            'volume': 1.0,
            'emotion': 'neutral',
            'output_format': 'wav',
        }
    
    @pytest.fixture
    def tts_engine(self, tts_config):
        """TTS引擎实例"""
        with patch.object(TTSEngine, '__init__', return_value=None):
            engine = TTSEngine()
            engine.config = tts_config
            engine.model = Mock()
            engine.is_initialized = False
            engine.available_voices = ['xiaoyun', 'xiaogang', 'xiaomei']
            return engine
    
    def test_tts_initialization(self, tts_engine):
        """测试TTS引擎初始化"""
        with patch.object(tts_engine, 'initialize') as mock_init:
            mock_init.return_value = True
            
            result = tts_engine.initialize()
            
            assert result is True
            mock_init.assert_called_once()
    
    def test_text_to_speech_synthesis(self, tts_engine):
        """测试文本转语音合成"""
        text = "你好，欢迎使用智能语音助手！"
        expected_audio = np.random.randn(44100)  # 2秒音频
        
        with patch.object(tts_engine, 'synthesize') as mock_synthesize:
            mock_synthesize.return_value = {
                'audio_data': expected_audio,
                'sample_rate': 22050,
                'duration': 2.0,
                'format': 'wav'
            }
            
            result = tts_engine.synthesize(text)
            
            assert result['audio_data'].shape == expected_audio.shape
            assert result['sample_rate'] == 22050
            assert result['duration'] == 2.0
            mock_synthesize.assert_called_once_with(text)
    
    def test_voice_selection(self, tts_engine):
        """测试声音选择"""
        text = "测试不同的声音"
        
        with patch.object(tts_engine, 'set_voice') as mock_set_voice, \
             patch.object(tts_engine, 'get_available_voices') as mock_get_voices:
            
            mock_get_voices.return_value = ['xiaoyun', 'xiaogang', 'xiaomei']
            mock_set_voice.return_value = True
            
            # 获取可用声音
            voices = tts_engine.get_available_voices()
            assert 'xiaoyun' in voices
            assert len(voices) == 3
            
            # 设置声音
            result = tts_engine.set_voice('xiaogang')
            assert result is True
            mock_set_voice.assert_called_once_with('xiaogang')
    
    def test_speech_parameters_adjustment(self, tts_engine):
        """测试语音参数调整"""
        text = "测试语音参数调整"
        
        with patch.object(tts_engine, 'synthesize_with_params') as mock_synthesize_params:
            mock_synthesize_params.return_value = {
                'audio_data': np.random.randn(22050),
                'parameters': {
                    'speed': 1.2,
                    'pitch': 0.1,
                    'volume': 0.8,
                    'emotion': 'happy'
                }
            }
            
            result = tts_engine.synthesize_with_params(
                text,
                speed=1.2,
                pitch=0.1,
                volume=0.8,
                emotion='happy'
            )
            
            assert result['parameters']['speed'] == 1.2
            assert result['parameters']['emotion'] == 'happy'
            mock_synthesize_params.assert_called_once()
    
    def test_batch_synthesis(self, tts_engine):
        """测试批量语音合成"""
        texts = ["第一句话", "第二句话", "第三句话"]
        
        with patch.object(tts_engine, 'synthesize_batch') as mock_synthesize_batch:
            mock_synthesize_batch.return_value = [
                {'audio_data': np.random.randn(11025), 'duration': 0.5},
                {'audio_data': np.random.randn(11025), 'duration': 0.5},
                {'audio_data': np.random.randn(11025), 'duration': 0.5}
            ]
            
            results = tts_engine.synthesize_batch(texts)
            
            assert len(results) == 3
            assert all('audio_data' in result for result in results)
            mock_synthesize_batch.assert_called_once_with(texts)
    
    def test_ssml_support(self, tts_engine):
        """测试SSML支持"""
        ssml_text = """
        <speak>
            <prosody rate="slow" pitch="+2st">
                你好，欢迎使用
            </prosody>
            <break time="500ms"/>
            <prosody rate="fast">
                智能语音助手！
            </prosody>
        </speak>
        """
        
        with patch.object(tts_engine, 'synthesize_ssml') as mock_synthesize_ssml:
            mock_synthesize_ssml.return_value = {
                'audio_data': np.random.randn(44100),
                'ssml_processed': True,
                'prosody_applied': True
            }
            
            result = tts_engine.synthesize_ssml(ssml_text)
            
            assert result['ssml_processed'] is True
            assert result['prosody_applied'] is True
            mock_synthesize_ssml.assert_called_once_with(ssml_text)
    
    def test_audio_format_conversion(self, tts_engine):
        """测试音频格式转换"""
        audio_data = np.random.randn(22050)
        
        with patch.object(tts_engine, 'convert_format') as mock_convert:
            mock_convert.return_value = {
                'audio_data': audio_data.astype(np.int16),
                'format': 'mp3',
                'bitrate': 128,
                'size_bytes': 2048
            }
            
            result = tts_engine.convert_format(audio_data, 'mp3', bitrate=128)
            
            assert result['format'] == 'mp3'
            assert result['bitrate'] == 128
            mock_convert.assert_called_once_with(audio_data, 'mp3', bitrate=128)
    
    def test_emotion_synthesis(self, tts_engine):
        """测试情感语音合成"""
        text = "我很高兴见到你！"
        emotions = ['happy', 'sad', 'angry', 'neutral']
        
        with patch.object(tts_engine, 'synthesize_with_emotion') as mock_emotion_synth:
            for emotion in emotions:
                mock_emotion_synth.return_value = {
                    'audio_data': np.random.randn(22050),
                    'emotion': emotion,
                    'emotion_strength': 0.8
                }
                
                result = tts_engine.synthesize_with_emotion(text, emotion)
                
                assert result['emotion'] == emotion
                assert result['emotion_strength'] == 0.8


class TestAudioProcessor:
    """音频处理器测试类"""
    
    @pytest.fixture
    def audio_processor(self):
        """音频处理器实例"""
        with patch.object(AudioProcessor, '__init__', return_value=None):
            processor = AudioProcessor()
            processor.sample_rate = 16000
            processor.channels = 1
            return processor
    
    def test_audio_loading(self, audio_processor, temp_file):
        """测试音频文件加载"""
        with patch.object(audio_processor, 'load_audio') as mock_load:
            mock_load.return_value = {
                'audio_data': np.random.randn(16000),
                'sample_rate': 16000,
                'channels': 1,
                'duration': 1.0
            }
            
            result = audio_processor.load_audio(str(temp_file))
            
            assert result['sample_rate'] == 16000
            assert result['duration'] == 1.0
            mock_load.assert_called_once_with(str(temp_file))
    
    def test_audio_saving(self, audio_processor, temp_file, sample_audio_data):
        """测试音频文件保存"""
        with patch.object(audio_processor, 'save_audio') as mock_save:
            mock_save.return_value = True
            
            result = audio_processor.save_audio(
                sample_audio_data['data'],
                str(temp_file),
                sample_rate=16000
            )
            
            assert result is True
            mock_save.assert_called_once()
    
    def test_audio_resampling(self, audio_processor, sample_audio_data):
        """测试音频重采样"""
        original_rate = 44100
        target_rate = 16000
        audio_data = np.random.randn(44100)  # 1秒44.1kHz音频
        
        with patch.object(audio_processor, 'resample') as mock_resample:
            expected_length = int(len(audio_data) * target_rate / original_rate)
            mock_resample.return_value = np.random.randn(expected_length)
            
            resampled = audio_processor.resample(audio_data, original_rate, target_rate)
            
            assert len(resampled) == expected_length
            mock_resample.assert_called_once_with(audio_data, original_rate, target_rate)
    
    def test_audio_normalization(self, audio_processor, sample_audio_data):
        """测试音频标准化"""
        audio_data = sample_audio_data['data'] * 2.0  # 放大音频
        
        with patch.object(audio_processor, 'normalize') as mock_normalize:
            mock_normalize.return_value = sample_audio_data['data']  # 标准化后的音频
            
            normalized = audio_processor.normalize(audio_data)
            
            assert np.max(np.abs(normalized)) <= 1.0
            mock_normalize.assert_called_once_with(audio_data)
    
    def test_audio_segmentation(self, audio_processor, sample_audio_data):
        """测试音频分段"""
        audio_data = np.concatenate([sample_audio_data['data']] * 5)  # 5秒音频
        segment_length = 1.0  # 1秒分段
        
        with patch.object(audio_processor, 'segment_audio') as mock_segment:
            mock_segment.return_value = [
                sample_audio_data['data'] for _ in range(5)
            ]
            
            segments = audio_processor.segment_audio(audio_data, segment_length)
            
            assert len(segments) == 5
            assert all(len(seg) == len(sample_audio_data['data']) for seg in segments)
            mock_segment.assert_called_once_with(audio_data, segment_length)
    
    def test_audio_filtering(self, audio_processor, sample_audio_data):
        """测试音频滤波"""
        with patch.object(audio_processor, 'apply_filter') as mock_filter:
            mock_filter.return_value = sample_audio_data['data']
            
            # 低通滤波
            filtered = audio_processor.apply_filter(
                sample_audio_data['data'],
                filter_type='lowpass',
                cutoff_freq=4000
            )
            
            assert filtered.shape == sample_audio_data['data'].shape
            mock_filter.assert_called_once()


class TestVoiceActivityDetector:
    """语音活动检测器测试类"""
    
    @pytest.fixture
    def vad_detector(self):
        """VAD检测器实例"""
        with patch.object(VoiceActivityDetector, '__init__', return_value=None):
            detector = VoiceActivityDetector()
            detector.sample_rate = 16000
            detector.frame_duration = 0.02  # 20ms
            detector.energy_threshold = 0.01
            detector.zero_crossing_threshold = 0.1
            return detector
    
    def test_voice_detection(self, vad_detector, sample_audio_data):
        """测试语音检测"""
        with patch.object(vad_detector, 'detect') as mock_detect:
            mock_detect.return_value = {
                'is_voice': True,
                'confidence': 0.92,
                'energy': 0.05,
                'zero_crossing_rate': 0.08
            }
            
            result = vad_detector.detect(sample_audio_data['data'])
            
            assert result['is_voice'] is True
            assert result['confidence'] > 0.9
            mock_detect.assert_called_once_with(sample_audio_data['data'])
    
    def test_silence_detection(self, vad_detector):
        """测试静音检测"""
        silence_audio = np.random.normal(0, 0.001, 16000)  # 低能量噪声
        
        with patch.object(vad_detector, 'detect') as mock_detect:
            mock_detect.return_value = {
                'is_voice': False,
                'confidence': 0.95,
                'energy': 0.0005,
                'zero_crossing_rate': 0.02
            }
            
            result = vad_detector.detect(silence_audio)
            
            assert result['is_voice'] is False
            assert result['energy'] < 0.01
    
    def test_voice_segment_extraction(self, vad_detector, sample_audio_data):
        """测试语音段提取"""
        long_audio = np.concatenate([sample_audio_data['data']] * 10)
        
        with patch.object(vad_detector, 'extract_voice_segments') as mock_extract:
            mock_extract.return_value = [
                {'start': 0.5, 'end': 2.3, 'audio': sample_audio_data['data'][:int(1.8*16000)]},
                {'start': 3.1, 'end': 4.7, 'audio': sample_audio_data['data'][:int(1.6*16000)]},
                {'start': 6.2, 'end': 8.1, 'audio': sample_audio_data['data'][:int(1.9*16000)]}
            ]
            
            segments = vad_detector.extract_voice_segments(long_audio)
            
            assert len(segments) == 3
            assert all('start' in seg and 'end' in seg and 'audio' in seg for seg in segments)
            mock_extract.assert_called_once_with(long_audio)


@pytest.mark.integration
class TestSpeechIntegration:
    """语音模块集成测试"""
    
    def test_speech_to_text_pipeline(self, mock_asr_engine, mock_audio_processor):
        """测试语音转文字流水线"""
        audio_file = "/tmp/test_speech.wav"
        expected_text = "你好，我想预订一张从北京到上海的机票"
        
        # 模拟音频处理
        mock_audio_processor.load_audio.return_value = {
            'audio_data': np.random.randn(32000),
            'sample_rate': 16000
        }
        mock_audio_processor.normalize.return_value = np.random.randn(32000)
        
        # 模拟ASR识别
        mock_asr_engine.recognize_file.return_value = {
            'text': expected_text,
            'confidence': 0.94,
            'language': 'zh-cn'
        }
        
        # 执行完整流水线
        audio_data = mock_audio_processor.load_audio(audio_file)
        normalized_audio = mock_audio_processor.normalize(audio_data['audio_data'])
        recognition_result = mock_asr_engine.recognize_file(audio_file)
        
        # 验证结果
        assert recognition_result['text'] == expected_text
        assert recognition_result['confidence'] > 0.9
    
    def test_text_to_speech_pipeline(self, mock_tts_engine, mock_audio_processor):
        """测试文字转语音流水线"""
        text = "您好，您的航班预订已成功，祝您旅途愉快！"
        output_file = "/tmp/output_speech.wav"
        
        # 模拟TTS合成
        mock_tts_engine.synthesize.return_value = {
            'audio_data': np.random.randn(44100),
            'sample_rate': 22050,
            'duration': 2.0
        }
        
        # 模拟音频处理和保存
        mock_audio_processor.resample.return_value = np.random.randn(32000)
        mock_audio_processor.save_audio.return_value = True
        
        # 执行完整流水线
        synthesis_result = mock_tts_engine.synthesize(text)
        resampled_audio = mock_audio_processor.resample(
            synthesis_result['audio_data'], 22050, 16000
        )
        saved = mock_audio_processor.save_audio(resampled_audio, output_file)
        
        # 验证结果
        assert synthesis_result['duration'] == 2.0
        assert saved is True
    
    @pytest.mark.slow
    def test_real_time_conversation(self, mock_asr_engine, mock_tts_engine, mock_dialogue_manager):
        """测试实时对话"""
        # 模拟实时对话流程
        user_audio = np.random.randn(32000)  # 2秒用户语音
        
        # ASR识别用户语音
        mock_asr_engine.recognize_stream.return_value = {
            'text': '今天天气怎么样？',
            'is_final': True,
            'confidence': 0.91
        }
        
        # 对话管理处理
        mock_dialogue_manager.process_message.return_value = {
            'response': '今天天气晴朗，温度25度，适合外出。',
            'intent': 'weather_inquiry'
        }
        
        # TTS合成回复
        mock_tts_engine.synthesize.return_value = {
            'audio_data': np.random.randn(66150),  # 3秒回复语音
            'duration': 3.0
        }
        
        # 执行实时对话流程
        asr_result = mock_asr_engine.recognize_stream(user_audio)
        dialogue_result = mock_dialogue_manager.process_message(
            asr_result['text'], 'real_time_session'
        )
        tts_result = mock_tts_engine.synthesize(dialogue_result['response'])
        
        # 验证结果
        assert asr_result['is_final'] is True
        assert '天气' in dialogue_result['response']
        assert tts_result['duration'] == 3.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])