#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API服务器模块

提供RESTful API接口和WebSocket连接，支持Web界面交互。
"""

import asyncio
import json
import time
from typing import Dict, List, Any, Optional
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from loguru import logger

from ..dialogue import DialogueManager
from ..utils import PerformanceLogger, MetricsLogger


# API模型定义
class ChatRequest(BaseModel):
    """聊天请求模型"""
    message: str = Field(..., description="用户消息", min_length=1, max_length=1000)
    user_id: str = Field(..., description="用户ID")
    session_id: Optional[str] = Field(None, description="会话ID")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")


class ChatResponse(BaseModel):
    """聊天响应模型"""
    turn_id: str = Field(..., description="对话轮次ID")
    response: str = Field(..., description="机器人回复")
    session_id: str = Field(..., description="会话ID")
    intent: str = Field(..., description="识别的意图")
    confidence: float = Field(..., description="置信度")
    entities: List[Dict[str, Any]] = Field(default_factory=list, description="识别的实体")
    latency: float = Field(..., description="响应延迟(秒)")
    timestamp: float = Field(..., description="时间戳")


class HistoryRequest(BaseModel):
    """历史记录请求模型"""
    user_id: str = Field(..., description="用户ID")
    session_id: str = Field(..., description="会话ID")
    limit: Optional[int] = Field(10, description="返回条数限制", ge=1, le=100)


class SystemStatus(BaseModel):
    """系统状态模型"""
    status: str = Field(..., description="系统状态")
    uptime: float = Field(..., description="运行时间(秒)")
    active_sessions: int = Field(..., description="活跃会话数")
    total_requests: int = Field(..., description="总请求数")
    avg_response_time: float = Field(..., description="平均响应时间(秒)")
    model_info: Dict[str, Any] = Field(..., description="模型信息")


class WebSocketManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.user_sessions: Dict[str, str] = {}  # user_id -> connection_id
    
    async def connect(self, websocket: WebSocket, user_id: str) -> str:
        """建立WebSocket连接"""
        await websocket.accept()
        
        connection_id = f"{user_id}_{int(time.time())}"
        self.active_connections[connection_id] = websocket
        self.user_sessions[user_id] = connection_id
        
        logger.info(f"WebSocket连接建立: {connection_id}")
        return connection_id
    
    def disconnect(self, connection_id: str):
        """断开WebSocket连接"""
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
        
        # 清理用户会话映射
        for user_id, conn_id in list(self.user_sessions.items()):
            if conn_id == connection_id:
                del self.user_sessions[user_id]
                break
        
        logger.info(f"WebSocket连接断开: {connection_id}")
    
    async def send_message(self, connection_id: str, message: Dict[str, Any]):
        """发送消息到指定连接"""
        if connection_id in self.active_connections:
            try:
                websocket = self.active_connections[connection_id]
                await websocket.send_text(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.error(f"发送WebSocket消息失败: {e}")
                self.disconnect(connection_id)
    
    async def broadcast(self, message: Dict[str, Any]):
        """广播消息到所有连接"""
        disconnected = []
        
        for connection_id, websocket in self.active_connections.items():
            try:
                await websocket.send_text(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.error(f"广播消息失败: {e}")
                disconnected.append(connection_id)
        
        # 清理断开的连接
        for connection_id in disconnected:
            self.disconnect(connection_id)


def create_app(config: Dict[str, Any], dialogue_manager: DialogueManager) -> FastAPI:
    """创建FastAPI应用"""
    
    # 创建FastAPI实例
    app = FastAPI(
        title="昇腾310B智能聊天机器人API",
        description="基于昇腾310B平台的智能聊天机器人API服务",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # 配置CORS
    web_config = config.get('web', {})
    cors_origins = web_config.get('cors_origins', ['*'])
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 初始化组件
    websocket_manager = WebSocketManager()
    performance_logger = PerformanceLogger("api")
    metrics_logger = MetricsLogger("api")
    
    # 应用启动时间
    app_start_time = time.time()
    
    # 静态文件和模板
    static_path = Path(web_config.get('static_files', './web/static'))
    templates_path = Path(web_config.get('templates', './web/templates'))
    
    if static_path.exists():
        app.mount("/static", StaticFiles(directory=str(static_path)), name="static")
    
    if templates_path.exists():
        templates = Jinja2Templates(directory=str(templates_path))
    else:
        templates = None
    
    # API路由
    api_prefix = config.get('api', {}).get('prefix', '/api/v1')
    
    @app.get("/", response_class=HTMLResponse)
    async def root(request: Request):
        """主页"""
        if templates:
            return templates.TemplateResponse("index.html", {"request": request})
        else:
            return HTMLResponse(
                content="<h1>昇腾310B智能聊天机器人</h1><p>API服务正在运行</p>"
            )
    
    @app.post(f"{api_prefix}/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest):
        """聊天接口"""
        start_time = time.time()
        
        try:
            # 处理消息
            result = await dialogue_manager.process_message(
                user_input=request.message,
                user_id=request.user_id,
                session_id=request.session_id,
                metadata=request.metadata
            )
            
            # 记录性能
            latency = time.time() - start_time
            performance_logger.log_request(
                endpoint="/chat",
                method="POST",
                status_code=200,
                response_time=latency,
                user_id=request.user_id
            )
            
            return ChatResponse(**result)
            
        except Exception as e:
            logger.error(f"聊天接口错误: {e}")
            performance_logger.log_error("chat", e, {
                "user_id": request.user_id,
                "message_length": len(request.message)
            })
            
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post(f"{api_prefix}/history")
    async def get_history(request: HistoryRequest):
        """获取对话历史"""
        try:
            history = dialogue_manager.get_conversation_history(
                user_id=request.user_id,
                session_id=request.session_id,
                limit=request.limit
            )
            
            return {
                "history": history,
                "total": len(history)
            }
            
        except Exception as e:
            logger.error(f"获取历史记录错误: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.delete(f"{api_prefix}/history/{{user_id}}/{{session_id}}")
    async def clear_history(user_id: str, session_id: str):
        """清除对话历史"""
        try:
            success = dialogue_manager.clear_conversation(user_id, session_id)
            
            if success:
                return {"message": "对话历史已清除"}
            else:
                raise HTTPException(status_code=404, detail="会话不存在")
                
        except Exception as e:
            logger.error(f"清除历史记录错误: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get(f"{api_prefix}/status", response_model=SystemStatus)
    async def get_status():
        """获取系统状态"""
        try:
            dialogue_stats = dialogue_manager.get_stats()
            model_info = dialogue_manager.inference_engine.get_model_info()
            
            uptime = time.time() - app_start_time
            
            return SystemStatus(
                status="running",
                uptime=uptime,
                active_sessions=dialogue_stats.get('active_sessions', 0),
                total_requests=dialogue_stats.get('total_turns', 0),
                avg_response_time=dialogue_stats.get('avg_response_time', 0.0),
                model_info=model_info
            )
            
        except Exception as e:
            logger.error(f"获取系统状态错误: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get(f"{api_prefix}/health")
    async def health_check():
        """健康检查"""
        return {
            "status": "healthy",
            "timestamp": time.time(),
            "version": "1.0.0"
        }
    
    @app.websocket(f"{api_prefix}/ws/{{user_id}}")
    async def websocket_endpoint(websocket: WebSocket, user_id: str):
        """WebSocket聊天接口"""
        connection_id = await websocket_manager.connect(websocket, user_id)
        
        try:
            # 发送欢迎消息
            await websocket_manager.send_message(connection_id, {
                "type": "system",
                "message": "WebSocket连接已建立",
                "timestamp": time.time()
            })
            
            while True:
                # 接收消息
                data = await websocket.receive_text()
                message_data = json.loads(data)
                
                if message_data.get("type") == "chat":
                    # 处理聊天消息
                    result = await dialogue_manager.process_message(
                        user_input=message_data.get("message", ""),
                        user_id=user_id,
                        session_id=message_data.get("session_id"),
                        metadata=message_data.get("metadata")
                    )
                    
                    # 发送响应
                    await websocket_manager.send_message(connection_id, {
                        "type": "chat_response",
                        "data": result
                    })
                
                elif message_data.get("type") == "ping":
                    # 心跳检测
                    await websocket_manager.send_message(connection_id, {
                        "type": "pong",
                        "timestamp": time.time()
                    })
                
        except WebSocketDisconnect:
            logger.info(f"WebSocket客户端断开连接: {user_id}")
        except Exception as e:
            logger.error(f"WebSocket错误: {e}")
        finally:
            websocket_manager.disconnect(connection_id)
    
    # 异常处理
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """HTTP异常处理"""
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.detail,
                "status_code": exc.status_code,
                "timestamp": time.time()
            }
        )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """通用异常处理"""
        logger.error(f"未处理的异常: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "error": "内部服务器错误",
                "status_code": 500,
                "timestamp": time.time()
            }
        )
    
    # 中间件
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        """请求日志中间件"""
        start_time = time.time()
        
        response = await call_next(request)
        
        process_time = time.time() - start_time
        
        # 记录请求日志
        logger.info(
            f"{request.method} {request.url.path} - "
            f"状态: {response.status_code} - "
            f"耗时: {process_time:.3f}s"
        )
        
        # 添加响应头
        response.headers["X-Process-Time"] = str(process_time)
        
        return response
    
    return app