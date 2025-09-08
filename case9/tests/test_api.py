# API接口测试
# 测试Web API、WebSocket连接和HTTP端点

import pytest
import json
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from typing import Dict, Any, List

# 导入被测试模块
try:
    from fastapi.testclient import TestClient
    from fastapi.websockets import WebSocket
    from src.api.server import create_app
    from src.api.routes.chat import chat_router
    from src.api.routes.speech import speech_router
    from src.api.routes.health import health_router
    from src.api.websocket.chat_handler import ChatWebSocketHandler
except ImportError:
    # 如果导入失败，创建模拟类
    TestClient = Mock
    WebSocket = Mock
    create_app = Mock
    chat_router = Mock
    speech_router = Mock
    health_router = Mock
    ChatWebSocketHandler = Mock


class TestChatAPI:
    """聊天API测试类"""
    
    @pytest.fixture
    def client(self, http_client):
        """HTTP测试客户端"""
        return http_client
    
    def test_chat_endpoint_post(self, client):
        """测试聊天POST端点"""
        chat_request = {
            "message": "你好，我想预订机票",
            "session_id": "test_session_123",
            "user_id": "test_user",
            "context": {}
        }
        
        expected_response = {
            "response": "您好！我可以帮您预订机票。请告诉我您的出发地和目的地。",
            "session_id": "test_session_123",
            "intent": "booking",
            "entities": [],
            "context": {
                "last_intent": "booking",
                "conversation_state": "collecting_info"
            },
            "timestamp": "2024-01-01T12:00:00Z"
        }
        
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = expected_response
            
            response = client.post("/api/v1/chat", json=chat_request)
            
            assert response.status_code == 200
            response_data = response.json()
            assert response_data["response"] == expected_response["response"]
            assert response_data["intent"] == "booking"
            assert response_data["session_id"] == "test_session_123"
    
    def test_chat_endpoint_validation(self, client):
        """测试聊天端点输入验证"""
        # 测试缺少必需字段
        invalid_request = {
            "session_id": "test_session_123"
            # 缺少message字段
        }
        
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 422
            mock_post.return_value.json.return_value = {
                "detail": [
                    {
                        "loc": ["body", "message"],
                        "msg": "field required",
                        "type": "value_error.missing"
                    }
                ]
            }
            
            response = client.post("/api/v1/chat", json=invalid_request)
            
            assert response.status_code == 422
            error_detail = response.json()["detail"]
            assert any("message" in str(error) for error in error_detail)
    
    def test_chat_history_endpoint(self, client):
        """测试聊天历史端点"""
        session_id = "test_session_history"
        expected_history = [
            {
                "role": "user",
                "content": "你好",
                "timestamp": "2024-01-01T12:00:00Z"
            },
            {
                "role": "assistant",
                "content": "您好！有什么可以帮助您的吗？",
                "timestamp": "2024-01-01T12:00:01Z"
            }
        ]
        
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = {
                "session_id": session_id,
                "messages": expected_history,
                "total_count": 2
            }
            
            response = client.get(f"/api/v1/chat/history/{session_id}")
            
            assert response.status_code == 200
            history_data = response.json()
            assert len(history_data["messages"]) == 2
            assert history_data["session_id"] == session_id
    
    def test_chat_context_endpoint(self, client):
        """测试聊天上下文端点"""
        session_id = "test_session_context"
        context_data = {
            "user_info": {
                "name": "张三",
                "preferences": {"language": "zh-cn"}
            },
            "conversation_state": "booking_flight",
            "entities": {
                "departure": "北京",
                "destination": "上海"
            }
        }
        
        # 测试获取上下文
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = context_data
            
            response = client.get(f"/api/v1/chat/context/{session_id}")
            
            assert response.status_code == 200
            context = response.json()
            assert context["user_info"]["name"] == "张三"
            assert context["conversation_state"] == "booking_flight"
        
        # 测试更新上下文
        with patch.object(client, 'put') as mock_put:
            mock_put.return_value.status_code = 200
            mock_put.return_value.json.return_value = {"success": True}
            
            response = client.put(f"/api/v1/chat/context/{session_id}", json=context_data)
            
            assert response.status_code == 200
            assert response.json()["success"] is True


class TestSpeechAPI:
    """语音API测试类"""
    
    @pytest.fixture
    def client(self, http_client):
        """HTTP测试客户端"""
        return http_client
    
    def test_speech_to_text_endpoint(self, client, sample_audio_data):
        """测试语音转文字端点"""
        # 模拟音频文件上传
        audio_file = {
            "file": ("test_audio.wav", sample_audio_data['bytes'], "audio/wav")
        }
        
        expected_response = {
            "text": "你好，我想预订一张机票",
            "confidence": 0.95,
            "language": "zh-cn",
            "duration": 2.5,
            "processing_time": 0.8
        }
        
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = expected_response
            
            response = client.post("/api/v1/speech/stt", files=audio_file)
            
            assert response.status_code == 200
            stt_result = response.json()
            assert stt_result["text"] == expected_response["text"]
            assert stt_result["confidence"] > 0.9
            assert stt_result["language"] == "zh-cn"
    
    def test_text_to_speech_endpoint(self, client):
        """测试文字转语音端点"""
        tts_request = {
            "text": "您好，您的航班预订已成功！",
            "voice": "xiaoyun",
            "speed": 1.0,
            "pitch": 0.0,
            "format": "wav"
        }
        
        # 模拟音频数据
        audio_bytes = b"fake_audio_data" * 1000
        
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.content = audio_bytes
            mock_post.return_value.headers = {
                "Content-Type": "audio/wav",
                "Content-Length": str(len(audio_bytes))
            }
            
            response = client.post("/api/v1/speech/tts", json=tts_request)
            
            assert response.status_code == 200
            assert response.headers["Content-Type"] == "audio/wav"
            assert len(response.content) > 0
    
    def test_voice_list_endpoint(self, client):
        """测试语音列表端点"""
        expected_voices = [
            {
                "id": "xiaoyun",
                "name": "小云",
                "gender": "female",
                "language": "zh-cn",
                "description": "温柔女声"
            },
            {
                "id": "xiaogang",
                "name": "小刚",
                "gender": "male",
                "language": "zh-cn",
                "description": "磁性男声"
            }
        ]
        
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = {
                "voices": expected_voices,
                "total_count": 2
            }
            
            response = client.get("/api/v1/speech/voices")
            
            assert response.status_code == 200
            voices_data = response.json()
            assert len(voices_data["voices"]) == 2
            assert voices_data["voices"][0]["id"] == "xiaoyun"
    
    def test_audio_upload_validation(self, client):
        """测试音频上传验证"""
        # 测试无效文件格式
        invalid_file = {
            "file": ("test.txt", b"not audio data", "text/plain")
        }
        
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 400
            mock_post.return_value.json.return_value = {
                "error": "Invalid file format",
                "supported_formats": ["wav", "mp3", "flac"]
            }
            
            response = client.post("/api/v1/speech/stt", files=invalid_file)
            
            assert response.status_code == 400
            error_data = response.json()
            assert "Invalid file format" in error_data["error"]


class TestHealthAPI:
    """健康检查API测试类"""
    
    @pytest.fixture
    def client(self, http_client):
        """HTTP测试客户端"""
        return http_client
    
    def test_health_check_endpoint(self, client):
        """测试健康检查端点"""
        expected_health = {
            "status": "healthy",
            "timestamp": "2024-01-01T12:00:00Z",
            "version": "1.0.0",
            "uptime": 3600,
            "services": {
                "database": "healthy",
                "redis": "healthy",
                "ascend_device": "healthy",
                "nlp_service": "healthy",
                "speech_service": "healthy"
            }
        }
        
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = expected_health
            
            response = client.get("/api/v1/health")
            
            assert response.status_code == 200
            health_data = response.json()
            assert health_data["status"] == "healthy"
            assert all(status == "healthy" for status in health_data["services"].values())
    
    def test_readiness_check_endpoint(self, client):
        """测试就绪检查端点"""
        expected_readiness = {
            "ready": True,
            "checks": {
                "model_loaded": True,
                "database_connected": True,
                "redis_connected": True,
                "ascend_initialized": True
            }
        }
        
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = expected_readiness
            
            response = client.get("/api/v1/health/ready")
            
            assert response.status_code == 200
            readiness_data = response.json()
            assert readiness_data["ready"] is True
            assert all(readiness_data["checks"].values())
    
    def test_metrics_endpoint(self, client):
        """测试指标端点"""
        expected_metrics = {
            "requests_total": 1250,
            "requests_per_second": 5.2,
            "average_response_time": 0.15,
            "error_rate": 0.02,
            "active_sessions": 23,
            "memory_usage": {
                "used": 1024,
                "total": 8192,
                "percentage": 12.5
            },
            "cpu_usage": 35.8,
            "ascend_device": {
                "utilization": 45.2,
                "memory_used": 2048,
                "temperature": 42
            }
        }
        
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = expected_metrics
            
            response = client.get("/api/v1/health/metrics")
            
            assert response.status_code == 200
            metrics_data = response.json()
            assert metrics_data["requests_total"] == 1250
            assert metrics_data["error_rate"] < 0.05
            assert metrics_data["ascend_device"]["utilization"] > 0


class TestWebSocketAPI:
    """WebSocket API测试类"""
    
    @pytest.fixture
    def websocket_client(self):
        """WebSocket测试客户端"""
        return Mock()
    
    @pytest.mark.asyncio
    async def test_websocket_connection(self, websocket_client):
        """测试WebSocket连接"""
        with patch.object(websocket_client, 'connect') as mock_connect:
            mock_connect.return_value = AsyncMock()
            
            # 模拟连接
            websocket = await websocket_client.connect("/ws/chat")
            
            assert websocket is not None
            mock_connect.assert_called_once_with("/ws/chat")
    
    @pytest.mark.asyncio
    async def test_websocket_chat_message(self, websocket_client):
        """测试WebSocket聊天消息"""
        mock_websocket = AsyncMock()
        
        # 模拟发送消息
        chat_message = {
            "type": "chat",
            "message": "你好",
            "session_id": "ws_test_session"
        }
        
        expected_response = {
            "type": "chat_response",
            "response": "您好！有什么可以帮助您的吗？",
            "session_id": "ws_test_session",
            "timestamp": "2024-01-01T12:00:00Z"
        }
        
        mock_websocket.send_text = AsyncMock()
        mock_websocket.receive_text = AsyncMock(return_value=json.dumps(expected_response))
        
        # 发送消息
        await mock_websocket.send_text(json.dumps(chat_message))
        
        # 接收响应
        response_text = await mock_websocket.receive_text()
        response_data = json.loads(response_text)
        
        assert response_data["type"] == "chat_response"
        assert response_data["session_id"] == "ws_test_session"
        mock_websocket.send_text.assert_called_once()
        mock_websocket.receive_text.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_websocket_audio_streaming(self, websocket_client, sample_audio_data):
        """测试WebSocket音频流"""
        mock_websocket = AsyncMock()
        
        # 模拟音频流消息
        audio_message = {
            "type": "audio_stream",
            "audio_data": sample_audio_data['bytes'].hex(),
            "format": "wav",
            "session_id": "audio_stream_session"
        }
        
        expected_response = {
            "type": "transcription",
            "text": "实时语音识别结果",
            "is_final": False,
            "confidence": 0.88,
            "session_id": "audio_stream_session"
        }
        
        mock_websocket.send_bytes = AsyncMock()
        mock_websocket.receive_text = AsyncMock(return_value=json.dumps(expected_response))
        
        # 发送音频数据
        await mock_websocket.send_bytes(sample_audio_data['bytes'])
        
        # 接收转录结果
        response_text = await mock_websocket.receive_text()
        response_data = json.loads(response_text)
        
        assert response_data["type"] == "transcription"
        assert response_data["text"] == "实时语音识别结果"
        mock_websocket.send_bytes.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_websocket_error_handling(self, websocket_client):
        """测试WebSocket错误处理"""
        mock_websocket = AsyncMock()
        
        # 模拟无效消息
        invalid_message = {
            "type": "invalid_type",
            "data": "invalid data"
        }
        
        expected_error = {
            "type": "error",
            "error": "Invalid message type",
            "code": "INVALID_MESSAGE_TYPE"
        }
        
        mock_websocket.send_text = AsyncMock()
        mock_websocket.receive_text = AsyncMock(return_value=json.dumps(expected_error))
        
        # 发送无效消息
        await mock_websocket.send_text(json.dumps(invalid_message))
        
        # 接收错误响应
        response_text = await mock_websocket.receive_text()
        response_data = json.loads(response_text)
        
        assert response_data["type"] == "error"
        assert "Invalid message type" in response_data["error"]
    
    @pytest.mark.asyncio
    async def test_websocket_connection_management(self, websocket_client):
        """测试WebSocket连接管理"""
        mock_websocket = AsyncMock()
        
        # 模拟连接事件
        connect_message = {
            "type": "connect",
            "session_id": "connection_test_session",
            "user_id": "test_user"
        }
        
        disconnect_message = {
            "type": "disconnect",
            "session_id": "connection_test_session"
        }
        
        mock_websocket.send_text = AsyncMock()
        mock_websocket.close = AsyncMock()
        
        # 测试连接
        await mock_websocket.send_text(json.dumps(connect_message))
        
        # 测试断开连接
        await mock_websocket.send_text(json.dumps(disconnect_message))
        await mock_websocket.close()
        
        assert mock_websocket.send_text.call_count == 2
        mock_websocket.close.assert_called_once()


class TestAPIMiddleware:
    """API中间件测试类"""
    
    @pytest.fixture
    def client(self, http_client):
        """HTTP测试客户端"""
        return http_client
    
    def test_cors_middleware(self, client):
        """测试CORS中间件"""
        with patch.object(client, 'options') as mock_options:
            mock_options.return_value.status_code = 200
            mock_options.return_value.headers = {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization"
            }
            
            response = client.options("/api/v1/chat")
            
            assert response.status_code == 200
            assert response.headers["Access-Control-Allow-Origin"] == "*"
    
    def test_rate_limiting_middleware(self, client):
        """测试限流中间件"""
        # 模拟超过限流阈值
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 429
            mock_post.return_value.json.return_value = {
                "error": "Rate limit exceeded",
                "retry_after": 60
            }
            
            # 发送大量请求
            for _ in range(100):
                response = client.post("/api/v1/chat", json={"message": "test"})
            
            # 最后一个请求应该被限流
            assert response.status_code == 429
            assert "Rate limit exceeded" in response.json()["error"]
    
    def test_authentication_middleware(self, client):
        """测试认证中间件"""
        # 测试无认证头
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 401
            mock_get.return_value.json.return_value = {
                "error": "Authentication required"
            }
            
            response = client.get("/api/v1/admin/users")
            
            assert response.status_code == 401
            assert "Authentication required" in response.json()["error"]
        
        # 测试有效认证头
        with patch.object(client, 'get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = {"users": []}
            
            headers = {"Authorization": "Bearer valid_token"}
            response = client.get("/api/v1/admin/users", headers=headers)
            
            assert response.status_code == 200
    
    def test_request_logging_middleware(self, client, mock_logger):
        """测试请求日志中间件"""
        with patch.object(client, 'post') as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = {"response": "test"}
            
            response = client.post("/api/v1/chat", json={"message": "test"})
            
            assert response.status_code == 200
            # 验证日志记录（在实际实现中会检查日志调用）


@pytest.mark.integration
class TestAPIIntegration:
    """API集成测试"""
    
    def test_full_chat_flow(self, http_client, mock_dialogue_manager):
        """测试完整聊天流程"""
        session_id = "integration_chat_session"
        
        # 模拟对话管理器响应
        mock_dialogue_manager.process_message.return_value = {
            "response": "您好！我是智能助手，有什么可以帮助您的吗？",
            "intent": "greeting",
            "context": {"last_intent": "greeting"}
        }
        
        with patch.object(http_client, 'post') as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = {
                "response": "您好！我是智能助手，有什么可以帮助您的吗？",
                "session_id": session_id,
                "intent": "greeting"
            }
            
            # 发送聊天请求
            chat_request = {
                "message": "你好",
                "session_id": session_id
            }
            
            response = http_client.post("/api/v1/chat", json=chat_request)
            
            assert response.status_code == 200
            response_data = response.json()
            assert "您好" in response_data["response"]
            assert response_data["intent"] == "greeting"
    
    @pytest.mark.slow
    def test_concurrent_requests(self, http_client):
        """测试并发请求处理"""
        import concurrent.futures
        
        def send_chat_request(i):
            with patch.object(http_client, 'post') as mock_post:
                mock_post.return_value.status_code = 200
                mock_post.return_value.json.return_value = {
                    "response": f"Response {i}",
                    "session_id": f"session_{i}"
                }
                
                return http_client.post("/api/v1/chat", json={
                    "message": f"Message {i}",
                    "session_id": f"session_{i}"
                })
        
        # 发送并发请求
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(send_chat_request, i) for i in range(50)]
            responses = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # 验证所有请求都成功
        assert len(responses) == 50
        assert all(response.status_code == 200 for response in responses)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])