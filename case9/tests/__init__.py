# 昇腾310B智能聊天机器人测试模块
# 提供全面的单元测试、集成测试和性能测试

"""
测试模块说明:

本测试套件包含以下测试类型:
1. 单元测试 (unit/) - 测试各个模块的独立功能
2. 集成测试 (integration/) - 测试模块间的交互
3. 性能测试 (performance/) - 测试系统性能和负载能力
4. 端到端测试 (e2e/) - 测试完整的用户场景

测试覆盖范围:
- 昇腾推理引擎
- 自然语言处理模块
- 对话管理系统
- 语音识别和合成
- Web API接口
- 数据库操作
- 配置管理

运行测试:
    # 运行所有测试
    pytest tests/
    
    # 运行特定类型的测试
    pytest tests/unit/
    pytest tests/integration/
    pytest tests/performance/
    
    # 运行特定模块的测试
    pytest tests/unit/test_nlp.py
    
    # 生成覆盖率报告
    pytest --cov=src tests/
    
    # 生成HTML覆盖率报告
    pytest --cov=src --cov-report=html tests/
"""

import os
import sys
import pytest
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 测试配置
TEST_CONFIG = {
    'test_data_dir': project_root / 'tests' / 'data',
    'fixtures_dir': project_root / 'tests' / 'fixtures',
    'temp_dir': project_root / 'tests' / 'temp',
    'log_level': 'DEBUG',
    'timeout': 30,  # 默认测试超时时间（秒）
}

# 测试环境变量
os.environ.setdefault('CHATBOT_ENV', 'testing')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/1')
os.environ.setdefault('LOG_LEVEL', 'DEBUG')
os.environ.setdefault('ENABLE_CACHE', 'false')
os.environ.setdefault('ENABLE_RATE_LIMITING', 'false')

# 版本信息
__version__ = '1.0.0'
__author__ = 'AI Assistant'
__description__ = '昇腾310B智能聊天机器人测试套件'

# 导出测试工具
__all__ = [
    'TEST_CONFIG',
    'pytest',
]