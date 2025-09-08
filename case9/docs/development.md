# 昇腾310B智能聊天机器人 - 开发指南

本文档详细介绍了昇腾310B智能聊天机器人的开发环境搭建、开发流程、代码规范和最佳实践。

## 📋 目录

- [开发环境搭建](#开发环境搭建)
- [项目结构](#项目结构)
- [开发流程](#开发流程)
- [代码规范](#代码规范)
- [测试指南](#测试指南)
- [调试技巧](#调试技巧)
- [性能分析](#性能分析)
- [贡献指南](#贡献指南)

## 🛠️ 开发环境搭建

### 1. 系统要求

#### 硬件要求
- **CPU**: 4核心以上
- **内存**: 8GB以上（推荐16GB）
- **存储**: 50GB可用空间
- **昇腾设备**: 昇腾310B AI处理器（可选，用于本地测试）

#### 软件要求
- **操作系统**: Ubuntu 20.04+, macOS 11+, Windows 10+
- **Python**: 3.8+ (推荐3.10)
- **Git**: 2.25+
- **Docker**: 20.10+ (可选)
- **IDE**: VS Code, PyCharm, 或其他支持Python的IDE

### 2. 环境安装

#### 克隆项目
```bash
# 克隆主仓库
git clone https://github.com/your-org/ascend310-chatbot.git
cd ascend310-chatbot

# 克隆子模块（如果有）
git submodule update --init --recursive
```

#### Python环境配置
```bash
# 创建虚拟环境
python3 -m venv venv

# 激活虚拟环境
# Linux/macOS
source venv/bin/activate
# Windows
venv\Scripts\activate

# 升级pip
pip install --upgrade pip

# 安装开发依赖
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

#### 开发工具安装
```bash
# 安装代码格式化工具
pip install black isort flake8 mypy

# 安装预提交钩子
pip install pre-commit
pre-commit install

# 安装文档生成工具
pip install sphinx sphinx-rtd-theme
```

#### 昇腾开发环境（可选）
```bash
# 下载昇腾CANN工具包
wget https://ascend-repo.obs.cn-east-2.myhuaweicloud.com/CANN/CANN%206.0.1/Ascend-cann-toolkit_6.0.1_linux-x86_64.run

# 安装CANN
chmod +x Ascend-cann-toolkit_6.0.1_linux-x86_64.run
./Ascend-cann-toolkit_6.0.1_linux-x86_64.run --install

# 设置环境变量
echo 'source /usr/local/Ascend/ascend-toolkit/set_env.sh' >> ~/.bashrc
source ~/.bashrc

# 安装昇腾Python包
pip install acl
```

### 3. IDE配置

#### VS Code配置
创建 `.vscode/settings.json`：
```json
{
    "python.defaultInterpreterPath": "./venv/bin/python",
    "python.linting.enabled": true,
    "python.linting.flake8Enabled": true,
    "python.linting.mypyEnabled": true,
    "python.formatting.provider": "black",
    "python.sortImports.args": ["--profile", "black"],
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
        "source.organizeImports": true
    },
    "files.exclude": {
        "**/__pycache__": true,
        "**/*.pyc": true,
        "**/node_modules": true,
        "**/.pytest_cache": true,
        "**/.mypy_cache": true
    },
    "python.testing.pytestEnabled": true,
    "python.testing.pytestArgs": [
        "tests"
    ],
    "python.testing.unittestEnabled": false
}
```

创建 `.vscode/launch.json`：
```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python: Main Application",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/src/main.py",
            "console": "integratedTerminal",
            "env": {
                "PYTHONPATH": "${workspaceFolder}/src",
                "ENV": "development"
            },
            "args": []
        },
        {
            "name": "Python: Test Current File",
            "type": "python",
            "request": "launch",
            "module": "pytest",
            "args": [
                "${file}",
                "-v"
            ],
            "console": "integratedTerminal",
            "env": {
                "PYTHONPATH": "${workspaceFolder}/src"
            }
        }
    ]
}
```

#### 推荐VS Code扩展
```json
{
    "recommendations": [
        "ms-python.python",
        "ms-python.flake8",
        "ms-python.mypy-type-checker",
        "ms-python.black-formatter",
        "ms-python.isort",
        "ms-vscode.vscode-json",
        "redhat.vscode-yaml",
        "ms-vscode.vscode-docker",
        "github.copilot",
        "github.copilot-chat"
    ]
}
```

### 4. 环境配置

#### 开发环境配置
复制并编辑环境配置文件：
```bash
# 复制环境配置模板
cp .env.example .env.dev

# 编辑开发环境配置
vim .env.dev
```

```bash
# .env.dev
ENV=development
DEBUG=true
LOG_LEVEL=debug

# 服务器配置
HOST=127.0.0.1
PORT=8000
WORKERS=1

# 数据库配置（使用SQLite进行开发）
DATABASE_URL=sqlite:///./data/chatbot_dev.db

# Redis配置（可选，使用内存缓存）
REDIS_URL=redis://localhost:6379/0

# 昇腾配置
ASCEND_DEVICE_COUNT=0  # 开发环境可以设为0，使用CPU模拟
ASCEND_MODEL_PATH=./models
ASCEND_ENABLE_PROFILING=true

# API密钥（开发环境）
API_KEY=dev_api_key_123
SECRET_KEY=dev_secret_key_456
```

#### 数据库初始化
```bash
# 创建数据目录
mkdir -p data logs models

# 初始化数据库
python src/scripts/init_db.py

# 加载测试数据
python src/scripts/load_test_data.py
```

## 📁 项目结构

```
ascend310-chatbot/
├── src/                          # 源代码目录
│   ├── __init__.py
│   ├── main.py                   # 应用入口
│   ├── config/                   # 配置模块
│   │   ├── __init__.py
│   │   ├── settings.py           # 配置管理
│   │   └── logging.py            # 日志配置
│   ├── core/                     # 核心模块
│   │   ├── __init__.py
│   │   ├── inference/            # 推理引擎
│   │   ├── nlp/                  # 自然语言处理
│   │   ├── speech/               # 语音处理
│   │   └── dialogue/             # 对话管理
│   ├── api/                      # API接口
│   │   ├── __init__.py
│   │   ├── routes/               # 路由定义
│   │   ├── middleware/           # 中间件
│   │   └── schemas/              # 数据模型
│   ├── web/                      # Web界面
│   │   ├── static/               # 静态文件
│   │   ├── templates/            # 模板文件
│   │   └── assets/               # 前端资源
│   ├── utils/                    # 工具模块
│   │   ├── __init__.py
│   │   ├── database.py           # 数据库工具
│   │   ├── cache.py              # 缓存工具
│   │   └── helpers.py            # 辅助函数
│   └── scripts/                  # 脚本工具
│       ├── init_db.py            # 数据库初始化
│       ├── load_test_data.py     # 测试数据加载
│       └── model_converter.py    # 模型转换
├── tests/                        # 测试代码
│   ├── __init__.py
│   ├── conftest.py               # 测试配置
│   ├── unit/                     # 单元测试
│   ├── integration/              # 集成测试
│   └── performance/              # 性能测试
├── docs/                         # 文档目录
│   ├── api.md                    # API文档
│   ├── deployment.md             # 部署指南
│   └── development.md            # 开发指南
├── examples/                     # 示例代码
│   ├── basic_usage.py            # 基础使用示例
│   ├── advanced_features.py      # 高级功能示例
│   └── api_client_example.py     # API客户端示例
├── scripts/                      # 部署脚本
│   ├── deploy.sh                 # Linux部署脚本
│   └── deploy.ps1                # Windows部署脚本
├── config/                       # 配置文件
│   ├── base.yaml                 # 基础配置
│   ├── development.yaml          # 开发环境配置
│   └── production.yaml           # 生产环境配置
├── docker/                       # Docker相关文件
│   ├── Dockerfile                # 主应用镜像
│   ├── docker-compose.yml        # 开发环境编排
│   └── docker-compose.prod.yml   # 生产环境编排
├── .github/                      # GitHub配置
│   └── workflows/                # CI/CD工作流
├── requirements.txt              # 生产依赖
├── requirements-dev.txt          # 开发依赖
├── pytest.ini                   # 测试配置
├── .env.example                  # 环境变量模板
├── .gitignore                    # Git忽略文件
├── .pre-commit-config.yaml       # 预提交钩子配置
└── README.md                     # 项目说明
```

### 核心模块说明

#### 1. 推理引擎 (core/inference/)
```
inference/
├── __init__.py
├── engine.py                     # 推理引擎主类
├── model_manager.py              # 模型管理器
├── optimizer.py                  # 推理优化器
├── ascend/                       # 昇腾相关实现
│   ├── __init__.py
│   ├── acl_engine.py             # ACL推理引擎
│   └── model_loader.py           # 昇腾模型加载器
└── cpu/                          # CPU实现（开发环境）
    ├── __init__.py
    └── cpu_engine.py             # CPU推理引擎
```

#### 2. 自然语言处理 (core/nlp/)
```
nlp/
├── __init__.py
├── processor.py                  # NLP处理器
├── intent_classifier.py          # 意图分类器
├── entity_extractor.py           # 实体提取器
├── text_preprocessor.py          # 文本预处理
└── tokenizer.py                  # 分词器
```

#### 3. 语音处理 (core/speech/)
```
speech/
├── __init__.py
├── asr_engine.py                 # 语音识别引擎
├── tts_engine.py                 # 语音合成引擎
├── audio_processor.py            # 音频处理器
└── vad.py                        # 语音活动检测
```

#### 4. 对话管理 (core/dialogue/)
```
dialogue/
├── __init__.py
├── manager.py                    # 对话管理器
├── context.py                    # 上下文管理
├── session.py                    # 会话管理
└── history.py                    # 对话历史
```

## 🔄 开发流程

### 1. 功能开发流程

#### 创建功能分支
```bash
# 从main分支创建功能分支
git checkout main
git pull origin main
git checkout -b feature/your-feature-name
```

#### 开发步骤
1. **需求分析**: 明确功能需求和技术方案
2. **设计文档**: 编写技术设计文档（如需要）
3. **编写测试**: 先写测试用例（TDD）
4. **实现功能**: 编写功能代码
5. **运行测试**: 确保所有测试通过
6. **代码审查**: 自我审查代码质量
7. **提交代码**: 提交到功能分支

#### 代码提交
```bash
# 添加文件到暂存区
git add .

# 提交代码（遵循提交信息规范）
git commit -m "feat: add new chat feature"

# 推送到远程分支
git push origin feature/your-feature-name
```

#### 创建Pull Request
1. 在GitHub上创建Pull Request
2. 填写PR描述，包括：
   - 功能说明
   - 测试结果
   - 相关Issue链接
3. 请求代码审查
4. 根据反馈修改代码
5. 合并到main分支

### 2. 提交信息规范

使用[Conventional Commits](https://www.conventionalcommits.org/)规范：

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

#### 提交类型
- `feat`: 新功能
- `fix`: 修复bug
- `docs`: 文档更新
- `style`: 代码格式化
- `refactor`: 代码重构
- `test`: 测试相关
- `chore`: 构建过程或辅助工具的变动

#### 示例
```bash
# 新功能
git commit -m "feat(nlp): add intent classification module"

# 修复bug
git commit -m "fix(api): resolve memory leak in chat endpoint"

# 文档更新
git commit -m "docs: update API documentation"

# 重构
git commit -m "refactor(inference): optimize model loading performance"
```

### 3. 分支管理策略

#### 分支类型
- `main`: 主分支，包含稳定的生产代码
- `develop`: 开发分支，包含最新的开发代码
- `feature/*`: 功能分支，用于开发新功能
- `hotfix/*`: 热修复分支，用于紧急修复
- `release/*`: 发布分支，用于准备新版本发布

#### 分支命名规范
```bash
# 功能分支
feature/chat-optimization
feature/asr-enhancement

# 修复分支
hotfix/memory-leak-fix
hotfix/api-error-handling

# 发布分支
release/v1.2.0
release/v1.2.1
```

## 📝 代码规范

### 1. Python代码规范

#### 代码风格
使用[Black](https://black.readthedocs.io/)进行代码格式化：
```bash
# 格式化所有Python文件
black src/ tests/

# 检查格式
black --check src/ tests/
```

#### 导入排序
使用[isort](https://pycqa.github.io/isort/)进行导入排序：
```bash
# 排序导入
isort src/ tests/

# 检查导入排序
isort --check-only src/ tests/
```

#### 代码检查
使用[flake8](https://flake8.pycqa.org/)进行代码检查：
```bash
# 检查代码质量
flake8 src/ tests/
```

#### 类型检查
使用[mypy](https://mypy.readthedocs.io/)进行类型检查：
```bash
# 类型检查
mypy src/
```

### 2. 代码组织规范

#### 文件结构
```python
# example_module.py
"""模块文档字符串

详细描述模块的功能和用途。
"""

import os
import sys
from typing import Dict, List, Optional

import numpy as np
import torch
from fastapi import FastAPI

from src.core.base import BaseClass
from src.utils.helpers import helper_function


# 常量定义
DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3


class ExampleClass(BaseClass):
    """示例类
    
    Args:
        param1: 参数1描述
        param2: 参数2描述
    
    Attributes:
        attr1: 属性1描述
        attr2: 属性2描述
    """
    
    def __init__(self, param1: str, param2: Optional[int] = None) -> None:
        super().__init__()
        self.attr1 = param1
        self.attr2 = param2 or 0
    
    def public_method(self, input_data: Dict[str, str]) -> List[str]:
        """公共方法
        
        Args:
            input_data: 输入数据字典
            
        Returns:
            处理结果列表
            
        Raises:
            ValueError: 当输入数据无效时
        """
        if not input_data:
            raise ValueError("Input data cannot be empty")
        
        result = self._private_method(input_data)
        return result
    
    def _private_method(self, data: Dict[str, str]) -> List[str]:
        """私有方法"""
        return list(data.values())


def utility_function(param: str) -> str:
    """工具函数
    
    Args:
        param: 输入参数
        
    Returns:
        处理后的字符串
    """
    return param.strip().lower()
```

#### 命名规范
- **类名**: 使用PascalCase（如：`ChatbotEngine`）
- **函数名**: 使用snake_case（如：`process_message`）
- **变量名**: 使用snake_case（如：`user_input`）
- **常量名**: 使用UPPER_SNAKE_CASE（如：`MAX_TOKENS`）
- **私有成员**: 以单下划线开头（如：`_private_method`）
- **特殊方法**: 双下划线包围（如：`__init__`）

### 3. 文档规范

#### 文档字符串
使用Google风格的文档字符串：
```python
def complex_function(
    param1: str,
    param2: List[int],
    param3: Optional[Dict[str, Any]] = None
) -> Tuple[bool, str]:
    """执行复杂操作的函数
    
    这个函数执行一系列复杂的操作，包括数据验证、
    处理和结果生成。
    
    Args:
        param1: 输入字符串，不能为空
        param2: 整数列表，用于计算
        param3: 可选的配置字典，默认为None
    
    Returns:
        包含操作结果的元组：
        - bool: 操作是否成功
        - str: 结果消息或错误信息
    
    Raises:
        ValueError: 当param1为空或param2为空列表时
        TypeError: 当参数类型不正确时
    
    Example:
        >>> success, message = complex_function("test", [1, 2, 3])
        >>> print(f"Success: {success}, Message: {message}")
        Success: True, Message: Operation completed
    
    Note:
        这个函数可能会消耗大量内存，请谨慎使用。
    """
    if not param1:
        raise ValueError("param1 cannot be empty")
    
    if not param2:
        raise ValueError("param2 cannot be empty")
    
    # 实现逻辑
    return True, "Operation completed"
```

### 4. 错误处理规范

#### 异常定义
```python
# src/core/exceptions.py
"""自定义异常类"""

class ChatbotError(Exception):
    """聊天机器人基础异常"""
    pass

class ModelLoadError(ChatbotError):
    """模型加载异常"""
    pass

class InferenceError(ChatbotError):
    """推理异常"""
    pass

class ConfigurationError(ChatbotError):
    """配置异常"""
    pass
```

#### 异常处理
```python
import logging
from typing import Optional

from src.core.exceptions import ModelLoadError, InferenceError

logger = logging.getLogger(__name__)

def load_model(model_path: str) -> Optional[object]:
    """加载模型
    
    Args:
        model_path: 模型文件路径
        
    Returns:
        加载的模型对象，失败时返回None
        
    Raises:
        ModelLoadError: 模型加载失败时
    """
    try:
        # 模型加载逻辑
        model = load_model_from_path(model_path)
        logger.info(f"Model loaded successfully from {model_path}")
        return model
    except FileNotFoundError as e:
        error_msg = f"Model file not found: {model_path}"
        logger.error(error_msg)
        raise ModelLoadError(error_msg) from e
    except Exception as e:
        error_msg = f"Failed to load model from {model_path}: {str(e)}"
        logger.error(error_msg)
        raise ModelLoadError(error_msg) from e

def safe_inference(model: object, input_data: str) -> Optional[str]:
    """安全推理
    
    Args:
        model: 模型对象
        input_data: 输入数据
        
    Returns:
        推理结果，失败时返回None
    """
    try:
        result = model.predict(input_data)
        return result
    except InferenceError:
        logger.error("Inference failed", exc_info=True)
        return None
    except Exception as e:
        logger.error(f"Unexpected error during inference: {str(e)}", exc_info=True)
        return None
```

## 🧪 测试指南

### 1. 测试结构

```
tests/
├── __init__.py
├── conftest.py                   # 测试配置和夹具
├── unit/                         # 单元测试
│   ├── __init__.py
│   ├── test_inference.py         # 推理模块测试
│   ├── test_nlp.py               # NLP模块测试
│   ├── test_speech.py            # 语音模块测试
│   └── test_api.py               # API测试
├── integration/                  # 集成测试
│   ├── __init__.py
│   ├── test_chat_flow.py         # 聊天流程测试
│   └── test_api_integration.py   # API集成测试
├── performance/                  # 性能测试
│   ├── __init__.py
│   └── test_performance.py       # 性能基准测试
└── fixtures/                     # 测试数据
    ├── models/                   # 测试模型
    ├── audio/                    # 测试音频
    └── data/                     # 测试数据
```

### 2. 测试编写规范

#### 单元测试示例
```python
# tests/unit/test_nlp.py
import pytest
from unittest.mock import Mock, patch

from src.core.nlp.processor import NLPProcessor
from src.core.nlp.intent_classifier import IntentClassifier
from src.core.exceptions import ConfigurationError

class TestNLPProcessor:
    """NLP处理器测试类"""
    
    @pytest.fixture
    def processor(self):
        """创建NLP处理器实例"""
        return NLPProcessor()
    
    @pytest.fixture
    def sample_text(self):
        """示例文本"""
        return "你好，我想查询天气信息"
    
    def test_process_text_success(self, processor, sample_text):
        """测试文本处理成功"""
        result = processor.process_text(sample_text)
        
        assert result is not None
        assert "intent" in result
        assert "entities" in result
        assert result["intent"] == "weather_query"
    
    def test_process_empty_text(self, processor):
        """测试空文本处理"""
        with pytest.raises(ValueError, match="Text cannot be empty"):
            processor.process_text("")
    
    def test_process_text_with_mock(self, processor, sample_text):
        """使用Mock测试文本处理"""
        with patch.object(processor, '_extract_intent') as mock_intent:
            mock_intent.return_value = "mocked_intent"
            
            result = processor.process_text(sample_text)
            
            mock_intent.assert_called_once_with(sample_text)
            assert result["intent"] == "mocked_intent"
    
    @pytest.mark.parametrize("input_text,expected_intent", [
        ("今天天气怎么样", "weather_query"),
        ("播放音乐", "music_play"),
        ("设置闹钟", "alarm_set"),
    ])
    def test_intent_classification(self, processor, input_text, expected_intent):
        """参数化测试意图分类"""
        result = processor.process_text(input_text)
        assert result["intent"] == expected_intent

class TestIntentClassifier:
    """意图分类器测试类"""
    
    def test_classifier_initialization(self):
        """测试分类器初始化"""
        classifier = IntentClassifier(model_path="test_model")
        assert classifier.model_path == "test_model"
    
    def test_classifier_load_model_error(self):
        """测试模型加载错误"""
        with pytest.raises(ConfigurationError):
            classifier = IntentClassifier(model_path="nonexistent_model")
            classifier.load_model()
```

#### 集成测试示例
```python
# tests/integration/test_chat_flow.py
import pytest
import asyncio
from fastapi.testclient import TestClient

from src.main import app
from src.core.chatbot import Chatbot

class TestChatFlow:
    """聊天流程集成测试"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端"""
        return TestClient(app)
    
    @pytest.fixture
    def chatbot(self):
        """创建聊天机器人实例"""
        return Chatbot()
    
    def test_complete_chat_flow(self, client):
        """测试完整聊天流程"""
        # 1. 创建会话
        response = client.post("/api/v1/sessions")
        assert response.status_code == 200
        session_id = response.json()["session_id"]
        
        # 2. 发送消息
        message_data = {
            "message": "你好",
            "session_id": session_id
        }
        response = client.post("/api/v1/chat", json=message_data)
        assert response.status_code == 200
        
        chat_response = response.json()
        assert "response" in chat_response
        assert "session_id" in chat_response
        
        # 3. 获取对话历史
        response = client.get(f"/api/v1/sessions/{session_id}/history")
        assert response.status_code == 200
        
        history = response.json()
        assert len(history["messages"]) >= 2  # 用户消息 + 机器人回复
    
    @pytest.mark.asyncio
    async def test_async_chat_flow(self, chatbot):
        """测试异步聊天流程"""
        session_id = await chatbot.create_session()
        
        response = await chatbot.process_message(
            message="你好",
            session_id=session_id
        )
        
        assert response is not None
        assert len(response) > 0
    
    def test_multiple_sessions(self, client):
        """测试多会话处理"""
        sessions = []
        
        # 创建多个会话
        for i in range(3):
            response = client.post("/api/v1/sessions")
            assert response.status_code == 200
            sessions.append(response.json()["session_id"])
        
        # 在每个会话中发送消息
        for session_id in sessions:
            message_data = {
                "message": f"测试消息 {session_id}",
                "session_id": session_id
            }
            response = client.post("/api/v1/chat", json=message_data)
            assert response.status_code == 200
```

### 3. 测试运行

#### 运行所有测试
```bash
# 运行所有测试
pytest

# 运行特定目录的测试
pytest tests/unit/
pytest tests/integration/

# 运行特定文件的测试
pytest tests/unit/test_nlp.py

# 运行特定测试函数
pytest tests/unit/test_nlp.py::TestNLPProcessor::test_process_text_success
```

#### 测试覆盖率
```bash
# 运行测试并生成覆盖率报告
pytest --cov=src --cov-report=html --cov-report=term

# 查看覆盖率报告
open htmlcov/index.html
```

#### 性能测试
```bash
# 运行性能测试
pytest tests/performance/ -v

# 运行基准测试
pytest tests/performance/test_performance.py --benchmark-only
```

### 4. 测试数据管理

#### 测试夹具
```python
# tests/conftest.py
import pytest
import tempfile
import shutil
from pathlib import Path

from src.config.settings import Settings
from src.utils.database import Database

@pytest.fixture(scope="session")
def test_settings():
    """测试配置"""
    return Settings(
        env="testing",
        database_url="sqlite:///:memory:",
        redis_url="redis://localhost:6379/15",
        log_level="DEBUG"
    )

@pytest.fixture(scope="session")
def test_database(test_settings):
    """测试数据库"""
    db = Database(test_settings.database_url)
    db.create_tables()
    yield db
    db.close()

@pytest.fixture
def temp_dir():
    """临时目录"""
    temp_path = tempfile.mkdtemp()
    yield Path(temp_path)
    shutil.rmtree(temp_path)

@pytest.fixture
def sample_audio_file(temp_dir):
    """示例音频文件"""
    audio_file = temp_dir / "sample.wav"
    # 创建示例音频文件
    create_sample_audio(audio_file)
    return audio_file

@pytest.fixture
def mock_model():
    """模拟模型"""
    class MockModel:
        def predict(self, input_data):
            return f"Mock response for: {input_data}"
        
        def load(self, model_path):
            return True
    
    return MockModel()
```

## 🐛 调试技巧

### 1. 日志调试

#### 配置开发环境日志
```python
# src/config/logging.py
import logging
import sys
from pathlib import Path

def setup_logging(log_level: str = "INFO", log_file: str = None):
    """设置日志配置"""
    
    # 创建根日志器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # 清除现有处理器
    root_logger.handlers.clear()
    
    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    # 文件处理器（如果指定）
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
        )
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)
    
    # 设置第三方库日志级别
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
```

#### 使用日志进行调试
```python
# src/core/inference/engine.py
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class InferenceEngine:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        logger.info(f"Initializing inference engine with config: {config}")
    
    def predict(self, input_data: str) -> str:
        logger.debug(f"Starting prediction for input: {input_data[:100]}...")
        
        try:
            # 预处理
            processed_input = self._preprocess(input_data)
            logger.debug(f"Preprocessed input length: {len(processed_input)}")
            
            # 推理
            result = self._inference(processed_input)
            logger.debug(f"Raw inference result: {result[:100]}...")
            
            # 后处理
            final_result = self._postprocess(result)
            logger.info(f"Prediction completed, result length: {len(final_result)}")
            
            return final_result
            
        except Exception as e:
            logger.error(f"Prediction failed: {str(e)}", exc_info=True)
            raise
    
    def _preprocess(self, input_data: str) -> str:
        logger.debug("Preprocessing input data")
        # 预处理逻辑
        return input_data.strip()
    
    def _inference(self, input_data: str) -> str:
        logger.debug("Running inference")
        # 推理逻辑
        return f"Response to: {input_data}"
    
    def _postprocess(self, result: str) -> str:
        logger.debug("Postprocessing result")
        # 后处理逻辑
        return result
```

### 2. 断点调试

#### 使用pdb调试
```python
# 在代码中插入断点
import pdb; pdb.set_trace()

# 或使用breakpoint()（Python 3.7+）
breakpoint()

# 常用pdb命令
# n (next): 执行下一行
# s (step): 进入函数
# c (continue): 继续执行
# l (list): 显示当前代码
# p <variable>: 打印变量值
# pp <variable>: 美化打印变量值
# q (quit): 退出调试器
```

#### 使用ipdb调试（推荐）
```bash
# 安装ipdb
pip install ipdb
```

```python
# 使用ipdb
import ipdb; ipdb.set_trace()

# 或设置环境变量
export PYTHONBREAKPOINT=ipdb.set_trace
breakpoint()  # 现在会使用ipdb
```

### 3. 性能调试

#### 使用cProfile分析性能
```bash
# 运行性能分析
python -m cProfile -o profile_output.prof src/main.py

# 查看分析结果
python -c "import pstats; pstats.Stats('profile_output.prof').sort_stats('cumulative').print_stats(20)"
```

#### 使用line_profiler分析行级性能
```bash
# 安装line_profiler
pip install line_profiler
```

```python
# 在需要分析的函数上添加装饰器
@profile
def slow_function():
    # 函数实现
    pass
```

```bash
# 运行行级性能分析
kernprof -l -v src/main.py
```

#### 使用memory_profiler分析内存使用
```bash
# 安装memory_profiler
pip install memory_profiler
```

```python
# 在需要分析的函数上添加装饰器
from memory_profiler import profile

@profile
def memory_intensive_function():
    # 函数实现
    pass
```

```bash
# 运行内存分析
python -m memory_profiler src/main.py
```

### 4. 远程调试

#### 使用debugpy进行远程调试
```bash
# 安装debugpy
pip install debugpy
```

```python
# 在代码中启用远程调试
import debugpy

# 启动调试服务器
debugpy.listen(("0.0.0.0", 5678))
print("Waiting for debugger attach")
debugpy.wait_for_client()
breakpoint()
```

#### VS Code远程调试配置
```json
{
    "name": "Python: Remote Attach",
    "type": "python",
    "request": "attach",
    "connect": {
        "host": "localhost",
        "port": 5678
    },
    "pathMappings": [
        {
            "localRoot": "${workspaceFolder}",
            "remoteRoot": "/app"
        }
    ]
}
```

## 📊 性能分析

### 1. 基准测试

#### 创建基准测试
```python
# tests/performance/test_benchmarks.py
import time
import pytest
from memory_profiler import memory_usage

from src.core.inference.engine import InferenceEngine
from src.core.nlp.processor import NLPProcessor

class TestPerformanceBenchmarks:
    """性能基准测试"""
    
    @pytest.fixture
    def inference_engine(self):
        """推理引擎实例"""
        return InferenceEngine(config={})
    
    @pytest.fixture
    def nlp_processor(self):
        """NLP处理器实例"""
        return NLPProcessor()
    
    def test_inference_latency(self, inference_engine, benchmark):
        """测试推理延迟"""
        input_text = "这是一个测试输入" * 100
        
        result = benchmark(inference_engine.predict, input_text)
        assert result is not None
    
    def test_nlp_processing_throughput(self, nlp_processor):
        """测试NLP处理吞吐量"""
        test_texts = [f"测试文本 {i}" for i in range(1000)]
        
        start_time = time.time()
        results = [nlp_processor.process_text(text) for text in test_texts]
        end_time = time.time()
        
        throughput = len(test_texts) / (end_time - start_time)
        print(f"NLP处理吞吐量: {throughput:.2f} texts/second")
        
        assert len(results) == len(test_texts)
        assert throughput > 10  # 期望吞吐量大于10 texts/second
    
    def test_memory_usage(self, inference_engine):
        """测试内存使用"""
        def run_inference():
            for i in range(100):
                result = inference_engine.predict(f"测试输入 {i}")
            return result
        
        mem_usage = memory_usage(run_inference, interval=0.1)
        max_memory = max(mem_usage)
        
        print(f"最大内存使用: {max_memory:.2f} MB")
        assert max_memory < 1000  # 期望内存使用小于1GB
```

#### 运行基准测试
```bash
# 安装pytest-benchmark
pip install pytest-benchmark

# 运行基准测试
pytest tests/performance/ --benchmark-only

# 生成基准测试报告
pytest tests/performance/ --benchmark-only --benchmark-json=benchmark.json

# 比较基准测试结果
pytest-benchmark compare benchmark.json
```

### 2. 性能监控

#### 应用性能监控
```python
# src/utils/monitoring.py
import time
import psutil
import threading
from typing import Dict, Any
from dataclasses import dataclass
from collections import defaultdict

@dataclass
class PerformanceMetrics:
    """性能指标数据类"""
    timestamp: float
    cpu_percent: float
    memory_percent: float
    memory_mb: float
    request_count: int
    response_time_ms: float
    error_count: int

class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self):
        self.metrics = []
        self.request_times = defaultdict(list)
        self.error_counts = defaultdict(int)
        self.request_counts = defaultdict(int)
        self._monitoring = False
        self._monitor_thread = None
    
    def start_monitoring(self, interval: float = 1.0):
        """开始监控"""
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            args=(interval,)
        )
        self._monitor_thread.start()
    
    def stop_monitoring(self):
        """停止监控"""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join()
    
    def _monitor_loop(self, interval: float):
        """监控循环"""
        while self._monitoring:
            metrics = self._collect_metrics()
            self.metrics.append(metrics)
            time.sleep(interval)
    
    def _collect_metrics(self) -> PerformanceMetrics:
        """收集性能指标"""
        process = psutil.Process()
        
        return PerformanceMetrics(
            timestamp=time.time(),
            cpu_percent=process.cpu_percent(),
            memory_percent=process.memory_percent(),
            memory_mb=process.memory_info().rss / 1024 / 1024,
            request_count=sum(self.request_counts.values()),
            response_time_ms=self._calculate_avg_response_time(),
            error_count=sum(self.error_counts.values())
        )
    
    def record_request(self, endpoint: str, response_time: float, success: bool = True):
        """记录请求"""
        self.request_times[endpoint].append(response_time)
        self.request_counts[endpoint] += 1
        
        if not success:
            self.error_counts[endpoint] += 1
    
    def _calculate_avg_response_time(self) -> float:
        """计算平均响应时间"""
        all_times = []
        for times in self.request_times.values():
            all_times.extend(times)
        
        return sum(all_times) / len(all_times) if all_times else 0.0
    
    def get_summary(self) -> Dict[str, Any]:
        """获取性能摘要"""
        if not self.metrics:
            return {}
        
        latest = self.metrics[-1]
        
        return {
            "current_cpu_percent": latest.cpu_percent,
            "current_memory_mb": latest.memory_mb,
            "total_requests": latest.request_count,
            "avg_response_time_ms": latest.response_time_ms,
            "total_errors": latest.error_count,
            "error_rate": latest.error_count / max(latest.request_count, 1),
            "uptime_seconds": time.time() - self.metrics[0].timestamp if self.metrics else 0
        }

# 全局监控器实例
performance_monitor = PerformanceMonitor()
```

#### 集成到API中
```python
# src/api/middleware/monitoring.py
import time
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from src.utils.monitoring import performance_monitor

class PerformanceMiddleware(BaseHTTPMiddleware):
    """性能监控中间件"""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            success = response.status_code < 400
        except Exception as e:
            success = False
            response = Response(status_code=500)
        
        end_time = time.time()
        response_time = (end_time - start_time) * 1000  # 转换为毫秒
        
        # 记录请求性能
        performance_monitor.record_request(
            endpoint=request.url.path,
            response_time=response_time,
            success=success
        )
        
        # 添加性能头
        response.headers["X-Response-Time"] = f"{response_time:.2f}ms"
        
        return response
```

## 🤝 贡献指南

### 1. 贡献流程

#### 准备工作
1. Fork项目到你的GitHub账户
2. 克隆你的Fork到本地
3. 添加上游仓库为远程仓库

```bash
# 克隆你的Fork
git clone https://github.com/your-username/ascend310-chatbot.git
cd ascend310-chatbot

# 添加上游仓库
git remote add upstream https://github.com/original-org/ascend310-chatbot.git

# 验证远程仓库
git remote -v
```

#### 开发流程
1. 同步最新代码
2. 创建功能分支
3. 开发和测试
4. 提交代码
5. 创建Pull Request

```bash
# 同步最新代码
git checkout main
git pull upstream main
git push origin main

# 创建功能分支
git checkout -b feature/your-feature-name

# 开发完成后提交
git add .
git commit -m "feat: add your feature description"
git push origin feature/your-feature-name
```

### 2. 代码审查

#### Pull Request要求
- **标题**: 清晰描述变更内容
- **描述**: 详细说明变更原因和实现方式
- **测试**: 包含相应的测试用例
- **文档**: 更新相关文档
- **检查**: 通过所有CI检查

#### PR模板
```markdown
## 变更描述
简要描述这个PR的变更内容。

## 变更类型
- [ ] Bug修复
- [ ] 新功能
- [ ] 性能优化
- [ ] 代码重构
- [ ] 文档更新
- [ ] 测试改进

## 测试
- [ ] 添加了新的测试用例
- [ ] 所有现有测试通过
- [ ] 手动测试通过

## 检查清单
- [ ] 代码遵循项目规范
- [ ] 添加了必要的文档
- [ ] 更新了CHANGELOG
- [ ] 没有引入破坏性变更

## 相关Issue
关闭 #issue_number

## 截图（如适用）
如果有UI变更，请提供截图。
```

### 3. 发布流程

#### 版本号规范
使用[语义化版本](https://semver.org/)：
- **主版本号**: 不兼容的API修改
- **次版本号**: 向下兼容的功能性新增
- **修订号**: 向下兼容的问题修正

#### 发布步骤
```bash
# 1. 更新版本号
vim src/__init__.py  # 更新__version__
vim pyproject.toml   # 更新version

# 2. 更新CHANGELOG
vim CHANGELOG.md

# 3. 提交版本变更
git add .
git commit -m "chore: bump version to v1.2.0"

# 4. 创建标签
git tag -a v1.2.0 -m "Release version 1.2.0"

# 5. 推送到远程
git push origin main
git push origin v1.2.0
```

---

## 📚 相关资源

- [Python官方文档](https://docs.python.org/3/)
- [FastAPI文档](https://fastapi.tiangolo.com/)
- [昇腾开发者文档](https://www.hiascend.com/developer)
- [pytest文档](https://docs.pytest.org/)
- [Docker文档](https://docs.docker.com/)

## 📞 获取帮助

如果在开发过程中遇到问题，可以通过以下方式获取帮助：

- **文档**: 查看项目文档和API参考
- **Issue**: 在GitHub仓库搜索或创建Issue
- **讨论**: 参与GitHub Discussions
- **邮件**: 发送邮件到 dev@your-domain.com
- **社区**: 加入开发者社区群组

---

**注意**: 本文档会随着项目发展持续更新，请定期查看最新版本。开发前请仔细阅读相关章节，遵循项目规范和最佳实践。