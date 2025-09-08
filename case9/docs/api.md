# 昇腾310B智能聊天机器人 - API文档

本文档详细介绍了昇腾310B智能聊天机器人的API接口，包括REST API和WebSocket接口的使用方法、参数说明和响应格式。

## 📋 目录

- [基础信息](#基础信息)
- [认证方式](#认证方式)
- [REST API](#rest-api)
  - [聊天接口](#聊天接口)
  - [语音接口](#语音接口)
  - [健康检查](#健康检查)
  - [系统管理](#系统管理)
- [WebSocket API](#websocket-api)
  - [聊天WebSocket](#聊天websocket)
  - [语音流WebSocket](#语音流websocket)
- [错误处理](#错误处理)
- [限流策略](#限流策略)
- [SDK和示例](#sdk和示例)

## 🌐 基础信息

### 服务地址
- **HTTP API**: `http://localhost:8000`
- **WebSocket**: `ws://localhost:8000`
- **HTTPS API**: `https://your-domain.com` (生产环境)
- **WSS**: `wss://your-domain.com` (生产环境)

### API版本
- **当前版本**: v1
- **API前缀**: `/api/v1`

### 内容类型
- **请求**: `application/json`
- **响应**: `application/json`
- **文件上传**: `multipart/form-data`

## 🔐 认证方式

### API Key认证（推荐）
```http
Authorization: Bearer YOUR_API_KEY
```

### 会话认证
```http
X-Session-ID: your_session_id
X-User-ID: your_user_id
```

### 获取API Key
```bash
# 注册获取API Key
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "your_username", "email": "your_email"}'
```

## 🔄 REST API

### 聊天接口

#### 发送聊天消息

**端点**: `POST /api/v1/chat`

**描述**: 发送聊天消息并获取AI回复

**请求参数**:
```json
{
  "message": "你好，请介绍一下自己",
  "session_id": "session_123",
  "user_id": "user_456",
  "context": {
    "previous_topic": "greeting",
    "user_preferences": {
      "language": "zh-CN",
      "response_style": "friendly"
    }
  },
  "options": {
    "max_tokens": 2048,
    "temperature": 0.7,
    "stream": false
  }
}
```

**参数说明**:
- `message` (string, 必需): 用户输入的消息
- `session_id` (string, 可选): 会话ID，用于多轮对话
- `user_id` (string, 可选): 用户ID
- `context` (object, 可选): 上下文信息
- `options` (object, 可选): 生成选项

**响应示例**:
```json
{
  "success": true,
  "data": {
    "response": "你好！我是基于昇腾310B芯片的智能聊天机器人，专门为提供高效、准确的对话服务而设计。我可以帮助您解答问题、进行对话交流、提供信息查询等服务。有什么我可以帮助您的吗？",
    "session_id": "session_123",
    "message_id": "msg_789",
    "timestamp": "2024-01-15T10:30:00Z",
    "metadata": {
      "model_used": "ascend-chat-v1",
      "inference_time": 0.245,
      "tokens_used": 156,
      "confidence": 0.95
    },
    "context": {
      "updated_topic": "introduction",
      "conversation_turn": 1
    }
  },
  "request_id": "req_abc123",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

#### 流式聊天

**端点**: `POST /api/v1/chat/stream`

**描述**: 流式返回聊天响应

**请求参数**: 同上，但 `options.stream` 设为 `true`

**响应格式**: Server-Sent Events (SSE)
```
data: {"type": "start", "session_id": "session_123"}

data: {"type": "token", "content": "你好"}

data: {"type": "token", "content": "！我是"}

data: {"type": "end", "metadata": {"total_tokens": 156}}
```

#### 获取聊天历史

**端点**: `GET /api/v1/chat/history/{session_id}`

**描述**: 获取指定会话的聊天历史

**查询参数**:
- `limit` (int, 可选): 返回消息数量限制，默认50
- `offset` (int, 可选): 偏移量，默认0
- `order` (string, 可选): 排序方式，`asc`或`desc`，默认`desc`

**响应示例**:
```json
{
  "success": true,
  "data": {
    "session_id": "session_123",
    "messages": [
      {
        "message_id": "msg_789",
        "role": "user",
        "content": "你好，请介绍一下自己",
        "timestamp": "2024-01-15T10:29:00Z"
      },
      {
        "message_id": "msg_790",
        "role": "assistant",
        "content": "你好！我是基于昇腾310B芯片的智能聊天机器人...",
        "timestamp": "2024-01-15T10:30:00Z",
        "metadata": {
          "inference_time": 0.245,
          "tokens_used": 156
        }
      }
    ],
    "total_count": 2,
    "has_more": false
  }
}
```

#### 清除聊天历史

**端点**: `DELETE /api/v1/chat/history/{session_id}`

**描述**: 清除指定会话的聊天历史

**响应示例**:
```json
{
  "success": true,
  "message": "聊天历史已清除",
  "data": {
    "session_id": "session_123",
    "cleared_messages": 15
  }
}
```

### 语音接口

#### 语音转文字 (ASR)

**端点**: `POST /api/v1/speech/stt`

**描述**: 将音频文件转换为文字

**请求格式**: `multipart/form-data`

**请求参数**:
- `file` (file, 必需): 音频文件 (支持 wav, mp3, flac, m4a)
- `language` (string, 可选): 语言代码，默认 `zh-CN`
- `sample_rate` (int, 可选): 采样率，默认 16000
- `format` (string, 可选): 音频格式，默认自动检测

**cURL示例**:
```bash
curl -X POST http://localhost:8000/api/v1/speech/stt \
  -F "file=@audio.wav" \
  -F "language=zh-CN"
```

**响应示例**:
```json
{
  "success": true,
  "data": {
    "text": "你好，请介绍一下昇腾310B芯片的特点",
    "confidence": 0.96,
    "language": "zh-CN",
    "duration": 3.2,
    "segments": [
      {
        "text": "你好",
        "start": 0.0,
        "end": 0.5,
        "confidence": 0.98
      },
      {
        "text": "请介绍一下昇腾310B芯片的特点",
        "start": 0.6,
        "end": 3.2,
        "confidence": 0.95
      }
    ],
    "metadata": {
      "model_used": "ascend-asr-v1",
      "processing_time": 0.156
    }
  }
}
```

#### 文字转语音 (TTS)

**端点**: `POST /api/v1/speech/tts`

**描述**: 将文字转换为语音

**请求参数**:
```json
{
  "text": "昇腾310B是华为推出的高性能AI推理芯片",
  "voice": "zh-CN-female-1",
  "speed": 1.0,
  "pitch": 0.0,
  "volume": 1.0,
  "format": "wav",
  "sample_rate": 16000
}
```

**参数说明**:
- `text` (string, 必需): 要合成的文字
- `voice` (string, 可选): 语音类型，默认 `zh-CN-female-1`
- `speed` (float, 可选): 语速，范围 0.5-2.0，默认 1.0
- `pitch` (float, 可选): 音调，范围 -1.0-1.0，默认 0.0
- `volume` (float, 可选): 音量，范围 0.0-1.0，默认 1.0
- `format` (string, 可选): 音频格式，支持 wav/mp3，默认 wav
- `sample_rate` (int, 可选): 采样率，默认 16000

**响应**: 音频文件流 (Content-Type: audio/wav 或 audio/mpeg)

**cURL示例**:
```bash
curl -X POST http://localhost:8000/api/v1/speech/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "你好，欢迎使用昇腾智能聊天机器人"}' \
  --output speech.wav
```

#### 获取支持的语音列表

**端点**: `GET /api/v1/speech/voices`

**描述**: 获取支持的TTS语音列表

**响应示例**:
```json
{
  "success": true,
  "data": {
    "voices": [
      {
        "id": "zh-CN-female-1",
        "name": "中文女声1",
        "language": "zh-CN",
        "gender": "female",
        "sample_rate": [16000, 22050, 44100]
      },
      {
        "id": "zh-CN-male-1",
        "name": "中文男声1",
        "language": "zh-CN",
        "gender": "male",
        "sample_rate": [16000, 22050, 44100]
      },
      {
        "id": "en-US-female-1",
        "name": "English Female 1",
        "language": "en-US",
        "gender": "female",
        "sample_rate": [16000, 22050, 44100]
      }
    ]
  }
}
```

### 健康检查

#### 基础健康检查

**端点**: `GET /api/v1/health`

**描述**: 检查服务基础健康状态

**响应示例**:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "version": "1.0.0",
  "uptime": 86400,
  "services": {
    "database": "healthy",
    "redis": "healthy",
    "ascend_device": "healthy",
    "model_service": "healthy"
  }
}
```

#### 详细健康检查

**端点**: `GET /api/v1/health/detailed`

**描述**: 获取详细的系统健康信息

**响应示例**:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "system": {
    "cpu_usage": 45.2,
    "memory_usage": 68.5,
    "disk_usage": 32.1,
    "load_average": [1.2, 1.5, 1.8]
  },
  "ascend": {
    "device_count": 1,
    "devices": [
      {
        "device_id": 0,
        "status": "healthy",
        "temperature": 45,
        "memory_usage": 2048,
        "memory_total": 8192,
        "utilization": 75.3
      }
    ]
  },
  "models": {
    "loaded_models": [
      {
        "name": "ascend-chat-v1",
        "status": "ready",
        "memory_usage": 1024,
        "last_inference": "2024-01-15T10:29:45Z"
      }
    ]
  },
  "performance": {
    "requests_per_second": 12.5,
    "average_response_time": 0.245,
    "error_rate": 0.001
  }
}
```

#### 系统指标

**端点**: `GET /api/v1/health/metrics`

**描述**: 获取系统性能指标

**查询参数**:
- `period` (string, 可选): 时间周期，`1h`/`24h`/`7d`，默认 `1h`
- `format` (string, 可选): 返回格式，`json`/`prometheus`，默认 `json`

**响应示例**:
```json
{
  "success": true,
  "data": {
    "period": "1h",
    "metrics": {
      "requests_total": 1250,
      "requests_successful": 1248,
      "requests_failed": 2,
      "average_response_time": 0.245,
      "p95_response_time": 0.456,
      "p99_response_time": 0.678,
      "throughput_rps": 12.5,
      "error_rate": 0.0016,
      "active_sessions": 45,
      "total_tokens_processed": 125000,
      "ascend_utilization": 75.3,
      "memory_usage_mb": 2048
    },
    "time_series": [
      {
        "timestamp": "2024-01-15T09:30:00Z",
        "requests_per_minute": 750,
        "response_time": 0.234,
        "error_count": 0
      }
    ]
  }
}
```

### 系统管理

#### 模型管理

**端点**: `GET /api/v1/models`

**描述**: 获取可用模型列表

**响应示例**:
```json
{
  "success": true,
  "data": {
    "models": [
      {
        "id": "ascend-chat-v1",
        "name": "昇腾聊天模型 v1",
        "version": "1.0.0",
        "type": "chat",
        "status": "loaded",
        "capabilities": ["text_generation", "conversation"],
        "max_tokens": 4096,
        "languages": ["zh-CN", "en-US"],
        "memory_usage": 1024,
        "load_time": "2024-01-15T08:00:00Z"
      },
      {
        "id": "ascend-asr-v1",
        "name": "昇腾语音识别模型 v1",
        "version": "1.0.0",
        "type": "asr",
        "status": "loaded",
        "capabilities": ["speech_to_text"],
        "languages": ["zh-CN", "en-US"],
        "sample_rates": [16000, 22050, 44100]
      }
    ]
  }
}
```

**端点**: `POST /api/v1/models/{model_id}/load`

**描述**: 加载指定模型

**端点**: `POST /api/v1/models/{model_id}/unload`

**描述**: 卸载指定模型

#### 配置管理

**端点**: `GET /api/v1/config`

**描述**: 获取系统配置

**端点**: `PUT /api/v1/config`

**描述**: 更新系统配置

## 🔌 WebSocket API

### 聊天WebSocket

**端点**: `ws://localhost:8000/ws/chat`

**描述**: 实时聊天WebSocket连接

#### 连接建立

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/chat');

ws.onopen = function(event) {
    // 发送连接消息
    ws.send(JSON.stringify({
        type: 'connect',
        session_id: 'session_123',
        user_id: 'user_456',
        auth_token: 'your_token'
    }));
};
```

#### 消息格式

**发送聊天消息**:
```json
{
  "type": "chat",
  "message": "你好，请介绍一下昇腾310B",
  "session_id": "session_123",
  "message_id": "msg_client_001",
  "timestamp": 1705312200000,
  "options": {
    "stream": true,
    "max_tokens": 2048
  }
}
```

**接收响应消息**:
```json
{
  "type": "chat_response",
  "message_id": "msg_server_001",
  "response_to": "msg_client_001",
  "session_id": "session_123",
  "content": "昇腾310B是华为推出的高性能AI推理芯片...",
  "is_complete": true,
  "timestamp": 1705312201000,
  "metadata": {
    "inference_time": 0.245,
    "tokens_used": 156
  }
}
```

**流式响应**:
```json
{
  "type": "chat_stream",
  "message_id": "msg_server_001",
  "response_to": "msg_client_001",
  "session_id": "session_123",
  "content": "昇腾",
  "is_complete": false,
  "stream_index": 0
}
```

#### 其他消息类型

**心跳消息**:
```json
{
  "type": "ping",
  "timestamp": 1705312200000
}
```

**心跳响应**:
```json
{
  "type": "pong",
  "timestamp": 1705312200000
}
```

**错误消息**:
```json
{
  "type": "error",
  "error_code": "RATE_LIMIT_EXCEEDED",
  "message": "请求频率超过限制",
  "retry_after": 60
}
```

**断开连接**:
```json
{
  "type": "disconnect",
  "reason": "client_request",
  "session_id": "session_123"
}
```

### 语音流WebSocket

**端点**: `ws://localhost:8000/ws/audio`

**描述**: 实时语音处理WebSocket连接

#### 音频流发送

```json
{
  "type": "audio_start",
  "session_id": "session_123",
  "config": {
    "sample_rate": 16000,
    "channels": 1,
    "format": "pcm16",
    "language": "zh-CN"
  }
}
```

```json
{
  "type": "audio_chunk",
  "session_id": "session_123",
  "data": "base64_encoded_audio_data",
  "chunk_index": 0,
  "timestamp": 1705312200000
}
```

```json
{
  "type": "audio_end",
  "session_id": "session_123",
  "total_chunks": 10
}
```

#### 识别结果接收

```json
{
  "type": "transcription_partial",
  "session_id": "session_123",
  "text": "你好请介绍",
  "confidence": 0.85,
  "is_final": false
}
```

```json
{
  "type": "transcription_final",
  "session_id": "session_123",
  "text": "你好，请介绍一下昇腾310B芯片",
  "confidence": 0.96,
  "is_final": true,
  "duration": 3.2
}
```

## ❌ 错误处理

### HTTP状态码

- `200 OK`: 请求成功
- `201 Created`: 资源创建成功
- `400 Bad Request`: 请求参数错误
- `401 Unauthorized`: 未授权
- `403 Forbidden`: 禁止访问
- `404 Not Found`: 资源不存在
- `429 Too Many Requests`: 请求频率超限
- `500 Internal Server Error`: 服务器内部错误
- `503 Service Unavailable`: 服务不可用

### 错误响应格式

```json
{
  "success": false,
  "error": {
    "code": "INVALID_PARAMETER",
    "message": "参数 'message' 不能为空",
    "details": {
      "field": "message",
      "value": "",
      "constraint": "required"
    }
  },
  "request_id": "req_abc123",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 常见错误代码

| 错误代码 | 描述 | 解决方案 |
|---------|------|----------|
| `INVALID_PARAMETER` | 参数无效 | 检查请求参数格式和值 |
| `MISSING_PARAMETER` | 缺少必需参数 | 添加必需的请求参数 |
| `UNAUTHORIZED` | 未授权访问 | 提供有效的API Key或认证信息 |
| `RATE_LIMIT_EXCEEDED` | 请求频率超限 | 降低请求频率或升级配额 |
| `MODEL_NOT_AVAILABLE` | 模型不可用 | 等待模型加载或选择其他模型 |
| `INFERENCE_TIMEOUT` | 推理超时 | 减少输入长度或重试请求 |
| `AUDIO_FORMAT_ERROR` | 音频格式错误 | 使用支持的音频格式 |
| `SESSION_EXPIRED` | 会话过期 | 重新建立会话连接 |
| `QUOTA_EXCEEDED` | 配额超限 | 升级服务计划或等待配额重置 |
| `INTERNAL_ERROR` | 内部服务错误 | 重试请求或联系技术支持 |

## 🚦 限流策略

### 限流规则

| 接口类型 | 限制 | 时间窗口 | 超限处理 |
|---------|------|----------|----------|
| 聊天API | 100次/分钟 | 1分钟 | 返回429状态码 |
| 语音API | 50次/分钟 | 1分钟 | 返回429状态码 |
| WebSocket | 5个连接/用户 | 持续 | 拒绝新连接 |
| 文件上传 | 10MB/请求 | 单次 | 返回413状态码 |
| 批量请求 | 20个/批次 | 单次 | 返回400状态码 |

### 限流响应头

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1705312260
Retry-After: 60
```

### 限流响应示例

```json
{
  "success": false,
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "message": "请求频率超过限制，请稍后重试",
    "details": {
      "limit": 100,
      "remaining": 0,
      "reset_time": "2024-01-15T10:31:00Z",
      "retry_after": 60
    }
  }
}
```

## 📚 SDK和示例

### Python SDK

```python
from ascend_chatbot import ChatBotClient

# 初始化客户端
client = ChatBotClient(
    api_key="your_api_key",
    base_url="http://localhost:8000"
)

# 发送聊天消息
response = await client.chat(
    message="你好，请介绍一下昇腾310B",
    session_id="session_123"
)

print(response.content)
```

### JavaScript SDK

```javascript
import { ChatBotClient } from '@ascend/chatbot-sdk';

// 初始化客户端
const client = new ChatBotClient({
    apiKey: 'your_api_key',
    baseUrl: 'http://localhost:8000'
});

// 发送聊天消息
const response = await client.chat({
    message: '你好，请介绍一下昇腾310B',
    sessionId: 'session_123'
});

console.log(response.content);
```

### cURL示例

```bash
# 聊天API
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your_api_key" \
  -d '{
    "message": "你好，请介绍一下昇腾310B",
    "session_id": "session_123"
  }'

# 语音识别
curl -X POST http://localhost:8000/api/v1/speech/stt \
  -H "Authorization: Bearer your_api_key" \
  -F "file=@audio.wav" \
  -F "language=zh-CN"

# 语音合成
curl -X POST http://localhost:8000/api/v1/speech/tts \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your_api_key" \
  -d '{"text": "你好，欢迎使用昇腾智能聊天机器人"}' \
  --output speech.wav
```

### Postman集合

我们提供了完整的Postman API集合，包含所有接口的示例请求：

- [下载Postman集合](./postman/ascend-chatbot-api.json)
- [在线API文档](https://documenter.getpostman.com/view/your-collection-id)

## 📖 更多资源

- [快速开始指南](./quickstart.md)
- [部署文档](./deployment.md)
- [性能优化](./performance.md)
- [故障排除](./troubleshooting.md)
- [更新日志](./changelog.md)

## 📞 技术支持

如有API使用问题，请：
- 查看[FAQ文档](./faq.md)
- 提交[GitHub Issue](https://github.com/your-repo/issues)
- 发送邮件至 api-support@example.com
- 加入技术交流群：123456789

---

**注意**: 本API文档基于v1版本，如有更新请关注[更新日志](./changelog.md)。生产环境使用时请确保使用HTTPS协议和有效的SSL证书。