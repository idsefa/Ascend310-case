# pytest配置和夹具文件
# 提供全局测试配置、夹具和工具函数

import os
import sys
import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from typing import Generator, Dict, Any, Optional

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 导入项目模块
try:
    from src.utils.config import ConfigManager
    from src.utils.logger import setup_logger
except ImportError:
    # 如果导入失败，创建模拟对象
    ConfigManager = Mock
    setup_logger = Mock


# ============================================================================
# 全局配置
# ============================================================================

@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """设置测试环境"""
    # 设置环境变量
    os.environ['CHATBOT_ENV'] = 'testing'
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    os.environ['REDIS_URL'] = 'redis://localhost:6379/1'
    os.environ['LOG_LEVEL'] = 'DEBUG'
    os.environ['ENABLE_CACHE'] = 'false'
    os.environ['ENABLE_RATE_LIMITING'] = 'false'
    
    # 创建测试目录
    test_dirs = [
        project_root / 'tests' / 'temp',
        project_root / 'tests' / 'logs',
        project_root / 'tests' / 'data',
        project_root / 'tests' / 'fixtures',
    ]
    
    for test_dir in test_dirs:
        test_dir.mkdir(parents=True, exist_ok=True)
    
    yield
    
    # 清理测试环境
    temp_dir = project_root / 'tests' / 'temp'
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ============================================================================
# 配置相关夹具
# ============================================================================

@pytest.fixture
def test_config() -> Dict[str, Any]:
    """测试配置"""
    return {
        'app': {
            'name': 'test_chatbot',
            'version': '1.0.0',
            'debug': True,
            'host': '127.0.0.1',
            'port': 8000,
        },
        'database': {
            'url': 'sqlite:///:memory:',
            'echo': False,
        },
        'redis': {
            'url': 'redis://localhost:6379/1',
            'decode_responses': True,
        },
        'logging': {
            'level': 'DEBUG',
            'format': 'json',
        },
        'ascend': {
            'device_id': 0,
            'model_path': '/tmp/test_model',
        },
        'nlp': {
            'max_length': 512,
            'batch_size': 1,
        },
        'speech': {
            'sample_rate': 16000,
            'channels': 1,
        },
    }


@pytest.fixture
def config_manager(test_config):
    """配置管理器夹具"""
    with patch('src.utils.config.ConfigManager') as mock_config:
        mock_instance = Mock()
        mock_instance.get.side_effect = lambda key, default=None: test_config.get(key, default)
        mock_instance.config = test_config
        mock_config.return_value = mock_instance
        yield mock_instance


# ============================================================================
# 临时文件和目录
# ============================================================================

@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """临时目录夹具"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield Path(tmp_dir)


@pytest.fixture
def temp_file() -> Generator[Path, None, None]:
    """临时文件夹具"""
    with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
        tmp_path = Path(tmp_file.name)
    
    yield tmp_path
    
    # 清理
    if tmp_path.exists():
        tmp_path.unlink()


@pytest.fixture
def test_data_dir() -> Path:
    """测试数据目录"""
    return project_root / 'tests' / 'data'


@pytest.fixture
def fixtures_dir() -> Path:
    """测试夹具目录"""
    return project_root / 'tests' / 'fixtures'


# ============================================================================
# 模拟对象
# ============================================================================

@pytest.fixture
def mock_logger():
    """模拟日志器"""
    logger = Mock()
    logger.debug = Mock()
    logger.info = Mock()
    logger.warning = Mock()
    logger.error = Mock()
    logger.critical = Mock()
    return logger


@pytest.fixture
def mock_redis():
    """模拟Redis客户端"""
    redis_mock = Mock()
    redis_mock.get = Mock(return_value=None)
    redis_mock.set = Mock(return_value=True)
    redis_mock.delete = Mock(return_value=1)
    redis_mock.exists = Mock(return_value=False)
    redis_mock.ping = Mock(return_value=True)
    return redis_mock


@pytest.fixture
def mock_database():
    """模拟数据库连接"""
    db_mock = Mock()
    db_mock.execute = Mock()
    db_mock.fetch_one = Mock(return_value=None)
    db_mock.fetch_all = Mock(return_value=[])
    db_mock.commit = Mock()
    db_mock.rollback = Mock()
    return db_mock


@pytest.fixture
def mock_ascend_engine():
    """模拟昇腾推理引擎"""
    engine_mock = Mock()
    engine_mock.load_model = Mock(return_value=True)
    engine_mock.predict = Mock(return_value={'response': 'test response'})
    engine_mock.get_device_info = Mock(return_value={'device_id': 0, 'status': 'ready'})
    engine_mock.is_available = Mock(return_value=True)
    return engine_mock


@pytest.fixture
def mock_nlp_processor():
    """模拟NLP处理器"""
    nlp_mock = Mock()
    nlp_mock.preprocess = Mock(return_value='processed text')
    nlp_mock.postprocess = Mock(return_value='postprocessed text')
    nlp_mock.extract_intent = Mock(return_value='greeting')
    nlp_mock.extract_entities = Mock(return_value=[])
    return nlp_mock


@pytest.fixture
def mock_dialogue_manager():
    """模拟对话管理器"""
    dialogue_mock = Mock()
    dialogue_mock.process_message = Mock(return_value={'response': 'Hello!', 'context': {}})
    dialogue_mock.get_context = Mock(return_value={})
    dialogue_mock.clear_context = Mock()
    return dialogue_mock


@pytest.fixture
def mock_asr_engine():
    """模拟语音识别引擎"""
    asr_mock = Mock()
    asr_mock.recognize = Mock(return_value='recognized text')
    asr_mock.is_available = Mock(return_value=True)
    asr_mock.start_recording = Mock()
    asr_mock.stop_recording = Mock()
    return asr_mock


@pytest.fixture
def mock_tts_engine():
    """模拟语音合成引擎"""
    tts_mock = Mock()
    tts_mock.synthesize = Mock(return_value=b'audio_data')
    tts_mock.is_available = Mock(return_value=True)
    tts_mock.play = Mock()
    return tts_mock


# ============================================================================
# HTTP客户端
# ============================================================================

@pytest.fixture
def http_client():
    """HTTP测试客户端"""
    try:
        from fastapi.testclient import TestClient
        from src.api.server import create_app
        
        app = create_app()
        client = TestClient(app)
        return client
    except ImportError:
        # 如果FastAPI不可用，返回模拟客户端
        client_mock = Mock()
        client_mock.get = Mock()
        client_mock.post = Mock()
        client_mock.put = Mock()
        client_mock.delete = Mock()
        return client_mock


@pytest.fixture
def websocket_client():
    """WebSocket测试客户端"""
    try:
        from fastapi.testclient import TestClient
        from src.api.server import create_app
        
        app = create_app()
        client = TestClient(app)
        return client
    except ImportError:
        return Mock()


# ============================================================================
# 测试数据
# ============================================================================

@pytest.fixture
def sample_text_data():
    """示例文本数据"""
    return {
        'simple': 'Hello, how are you?',
        'complex': 'I would like to book a flight from Beijing to Shanghai for tomorrow morning.',
        'chinese': '你好，我想预订明天早上从北京到上海的航班。',
        'empty': '',
        'long': 'This is a very long text ' * 100,
        'special_chars': 'Hello! @#$%^&*()_+ 你好 🚀',
    }


@pytest.fixture
def sample_audio_data():
    """示例音频数据"""
    # 生成简单的音频数据（正弦波）
    import numpy as np
    
    sample_rate = 16000
    duration = 1.0  # 1秒
    frequency = 440  # A4音符
    
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    audio_data = np.sin(2 * np.pi * frequency * t)
    
    return {
        'sample_rate': sample_rate,
        'duration': duration,
        'data': audio_data.astype(np.float32),
        'bytes': (audio_data * 32767).astype(np.int16).tobytes(),
    }


@pytest.fixture
def sample_chat_messages():
    """示例聊天消息"""
    return [
        {'role': 'user', 'content': 'Hello'},
        {'role': 'assistant', 'content': 'Hi there! How can I help you?'},
        {'role': 'user', 'content': 'What is the weather like?'},
        {'role': 'assistant', 'content': 'I\'m sorry, I don\'t have access to current weather information.'},
    ]


@pytest.fixture
def sample_api_requests():
    """示例API请求数据"""
    return {
        'chat': {
            'message': 'Hello, how are you?',
            'session_id': 'test_session_123',
            'user_id': 'test_user',
        },
        'speech_to_text': {
            'audio_data': 'base64_encoded_audio_data',
            'format': 'wav',
            'sample_rate': 16000,
        },
        'text_to_speech': {
            'text': 'Hello, this is a test message.',
            'voice': 'default',
            'speed': 1.0,
        },
    }


# ============================================================================
# 性能测试工具
# ============================================================================

@pytest.fixture
def performance_monitor():
    """性能监控器"""
    import time
    import psutil
    
    class PerformanceMonitor:
        def __init__(self):
            self.start_time = None
            self.end_time = None
            self.start_memory = None
            self.end_memory = None
            self.process = psutil.Process()
        
        def start(self):
            self.start_time = time.time()
            self.start_memory = self.process.memory_info().rss
        
        def stop(self):
            self.end_time = time.time()
            self.end_memory = self.process.memory_info().rss
        
        @property
        def duration(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None
        
        @property
        def memory_usage(self):
            if self.start_memory and self.end_memory:
                return self.end_memory - self.start_memory
            return None
    
    return PerformanceMonitor()


# ============================================================================
# 标记和跳过条件
# ============================================================================

def pytest_configure(config):
    """pytest配置钩子"""
    # 注册自定义标记
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m "not slow"')"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
    config.addinivalue_line(
        "markers", "requires_gpu: marks tests that require GPU"
    )


def pytest_collection_modifyitems(config, items):
    """修改测试项目集合"""
    # 为慢速测试添加标记
    slow_marker = pytest.mark.slow
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(slow_marker)
        
        # 跳过需要GPU的测试（如果没有GPU）
        if "requires_gpu" in item.keywords:
            try:
                import torch
                if not torch.cuda.is_available():
                    skip_gpu = pytest.mark.skip(reason="GPU not available")
                    item.add_marker(skip_gpu)
            except ImportError:
                skip_gpu = pytest.mark.skip(reason="PyTorch not available")
                item.add_marker(skip_gpu)


# ============================================================================
# 测试报告钩子
# ============================================================================

def pytest_runtest_makereport(item, call):
    """生成测试报告"""
    if "incremental" in item.keywords:
        if call.excinfo is not None:
            parent = item.parent
            parent._previousfailed = item


def pytest_runtest_setup(item):
    """测试设置钩子"""
    if "incremental" in item.keywords:
        previousfailed = getattr(item.parent, "_previousfailed", None)
        if previousfailed is not None:
            pytest.xfail("previous test failed (%s)" % previousfailed.name)


# ============================================================================
# 清理钩子
# ============================================================================

@pytest.fixture(autouse=True)
def cleanup_after_test():
    """测试后清理"""
    yield
    
    # 清理临时文件
    temp_dir = project_root / 'tests' / 'temp'
    if temp_dir.exists():
        for item in temp_dir.iterdir():
            if item.is_file():
                item.unlink()
            elif item.is_dir():
                shutil.rmtree(item, ignore_errors=True)