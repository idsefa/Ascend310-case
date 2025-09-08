#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能聊天机器人 - API客户端使用示例

本示例展示如何通过HTTP REST API和WebSocket接口使用聊天机器人，包括：
1. HTTP REST API调用
2. WebSocket实时通信
3. 文件上传和下载
4. 流式语音处理
5. 批量请求处理
6. 错误处理和重试机制

运行要求：
- Python 3.8+
- requests, websockets, aiohttp等依赖
- 聊天机器人服务正在运行
"""

import asyncio
import json
import time
import logging
import base64
from pathlib import Path
from typing import Dict, Any, List, Optional
import requests
import websockets
import aiohttp
import aiofiles
from concurrent.futures import ThreadPoolExecutor


class ChatBotAPIClient:
    """聊天机器人API客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8000", ws_url: str = "ws://localhost:8000"):
        """初始化API客户端
        
        Args:
            base_url: HTTP API基础URL
            ws_url: WebSocket基础URL
        """
        self.base_url = base_url.rstrip('/')
        self.ws_url = ws_url.rstrip('/')
        self.session = None
        self.logger = logging.getLogger("ChatBotAPIClient")
        
        # 会话管理
        self.session_id = f"api_client_{int(time.time())}"
        self.request_timeout = 30
        self.retry_attempts = 3
        
        # 统计信息
        self.stats = {
            "requests_sent": 0,
            "requests_successful": 0,
            "requests_failed": 0,
            "total_response_time": 0,
            "websocket_messages": 0
        }
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.request_timeout))
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self.session:
            await self.session.close()
    
    async def send_chat_message(self, message: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """发送聊天消息
        
        Args:
            message: 聊天消息
            context: 上下文信息
            
        Returns:
            聊天响应
        """
        url = f"{self.base_url}/api/v1/chat"
        
        payload = {
            "message": message,
            "session_id": self.session_id,
            "user_id": "api_client_user",
            "context": context or {}
        }
        
        return await self._make_request("POST", url, json=payload)
    
    async def upload_audio_file(self, audio_file_path: str) -> Dict[str, Any]:
        """上传音频文件进行语音识别
        
        Args:
            audio_file_path: 音频文件路径
            
        Returns:
            语音识别结果
        """
        url = f"{self.base_url}/api/v1/speech/stt"
        
        if not Path(audio_file_path).exists():
            return {"error": f"音频文件不存在: {audio_file_path}"}
        
        try:
            async with aiofiles.open(audio_file_path, 'rb') as audio_file:
                audio_data = await audio_file.read()
            
            data = aiohttp.FormData()
            data.add_field('file', audio_data, filename=Path(audio_file_path).name, content_type='audio/wav')
            
            start_time = time.time()
            self.stats["requests_sent"] += 1
            
            async with self.session.post(url, data=data) as response:
                response_time = time.time() - start_time
                self.stats["total_response_time"] += response_time
                
                if response.status == 200:
                    result = await response.json()
                    result["response_time"] = response_time
                    self.stats["requests_successful"] += 1
                    return result
                else:
                    error_text = await response.text()
                    self.stats["requests_failed"] += 1
                    return {
                        "error": f"HTTP {response.status}: {error_text}",
                        "status_code": response.status
                    }
                    
        except Exception as e:
            self.stats["requests_failed"] += 1
            self.logger.error(f"音频上传失败: {e}")
            return {"error": str(e)}
    
    async def synthesize_speech(self, text: str, voice: str = "default", output_path: Optional[str] = None) -> Dict[str, Any]:
        """合成语音
        
        Args:
            text: 要合成的文本
            voice: 语音类型
            output_path: 输出文件路径
            
        Returns:
            合成结果
        """
        url = f"{self.base_url}/api/v1/speech/tts"
        
        payload = {
            "text": text,
            "voice": voice,
            "format": "wav"
        }
        
        try:
            start_time = time.time()
            self.stats["requests_sent"] += 1
            
            async with self.session.post(url, json=payload) as response:
                response_time = time.time() - start_time
                self.stats["total_response_time"] += response_time
                
                if response.status == 200:
                    audio_data = await response.read()
                    
                    result = {
                        "success": True,
                        "audio_size": len(audio_data),
                        "response_time": response_time
                    }
                    
                    # 保存音频文件
                    if output_path:
                        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                        async with aiofiles.open(output_path, 'wb') as output_file:
                            await output_file.write(audio_data)
                        result["output_path"] = output_path
                    else:
                        result["audio_data"] = base64.b64encode(audio_data).decode()
                    
                    self.stats["requests_successful"] += 1
                    return result
                else:
                    error_text = await response.text()
                    self.stats["requests_failed"] += 1
                    return {
                        "error": f"HTTP {response.status}: {error_text}",
                        "status_code": response.status
                    }
                    
        except Exception as e:
            self.stats["requests_failed"] += 1
            self.logger.error(f"语音合成失败: {e}")
            return {"error": str(e)}
    
    async def get_chat_history(self, limit: int = 50) -> Dict[str, Any]:
        """获取聊天历史
        
        Args:
            limit: 获取消息数量限制
            
        Returns:
            聊天历史
        """
        url = f"{self.base_url}/api/v1/chat/history/{self.session_id}"
        params = {"limit": limit}
        
        return await self._make_request("GET", url, params=params)
    
    async def get_health_status(self) -> Dict[str, Any]:
        """获取服务健康状态
        
        Returns:
            健康状态信息
        """
        url = f"{self.base_url}/api/v1/health"
        return await self._make_request("GET", url)
    
    async def get_system_metrics(self) -> Dict[str, Any]:
        """获取系统指标
        
        Returns:
            系统指标信息
        """
        url = f"{self.base_url}/api/v1/health/metrics"
        return await self._make_request("GET", url)
    
    async def _make_request(self, method: str, url: str, **kwargs) -> Dict[str, Any]:
        """发送HTTP请求（带重试机制）
        
        Args:
            method: HTTP方法
            url: 请求URL
            **kwargs: 请求参数
            
        Returns:
            响应结果
        """
        for attempt in range(self.retry_attempts):
            try:
                start_time = time.time()
                self.stats["requests_sent"] += 1
                
                async with self.session.request(method, url, **kwargs) as response:
                    response_time = time.time() - start_time
                    self.stats["total_response_time"] += response_time
                    
                    if response.status == 200:
                        result = await response.json()
                        result["response_time"] = response_time
                        self.stats["requests_successful"] += 1
                        return result
                    else:
                        error_text = await response.text()
                        if attempt == self.retry_attempts - 1:  # 最后一次尝试
                            self.stats["requests_failed"] += 1
                            return {
                                "error": f"HTTP {response.status}: {error_text}",
                                "status_code": response.status
                            }
                        else:
                            self.logger.warning(f"请求失败，正在重试 ({attempt + 1}/{self.retry_attempts}): {response.status}")
                            await asyncio.sleep(2 ** attempt)  # 指数退避
                            
            except Exception as e:
                if attempt == self.retry_attempts - 1:  # 最后一次尝试
                    self.stats["requests_failed"] += 1
                    self.logger.error(f"请求失败: {e}")
                    return {"error": str(e)}
                else:
                    self.logger.warning(f"请求异常，正在重试 ({attempt + 1}/{self.retry_attempts}): {e}")
                    await asyncio.sleep(2 ** attempt)
        
        return {"error": "所有重试尝试都失败了"}
    
    async def websocket_chat(self, messages: List[str], message_interval: float = 1.0) -> List[Dict[str, Any]]:
        """WebSocket聊天会话
        
        Args:
            messages: 消息列表
            message_interval: 消息发送间隔
            
        Returns:
            响应列表
        """
        ws_url = f"{self.ws_url}/ws/chat"
        responses = []
        
        try:
            async with websockets.connect(ws_url) as websocket:
                self.logger.info(f"WebSocket连接已建立: {ws_url}")
                
                # 发送连接消息
                connect_message = {
                    "type": "connect",
                    "session_id": self.session_id,
                    "user_id": "api_client_user"
                }
                await websocket.send(json.dumps(connect_message))
                
                # 发送聊天消息
                for i, message in enumerate(messages):
                    chat_message = {
                        "type": "chat",
                        "message": message,
                        "session_id": self.session_id,
                        "timestamp": time.time()
                    }
                    
                    await websocket.send(json.dumps(chat_message))
                    self.stats["websocket_messages"] += 1
                    self.logger.info(f"发送消息 {i+1}/{len(messages)}: {message}")
                    
                    # 等待响应
                    try:
                        response_text = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                        response_data = json.loads(response_text)
                        responses.append({
                            "message_index": i,
                            "user_message": message,
                            "response": response_data,
                            "timestamp": time.time()
                        })
                        
                        self.logger.info(f"收到响应 {i+1}: {response_data.get('response', 'N/A')}")
                        
                    except asyncio.TimeoutError:
                        self.logger.warning(f"消息 {i+1} 响应超时")
                        responses.append({
                            "message_index": i,
                            "user_message": message,
                            "error": "响应超时",
                            "timestamp": time.time()
                        })
                    
                    # 消息间隔
                    if i < len(messages) - 1:
                        await asyncio.sleep(message_interval)
                
                # 发送断开连接消息
                disconnect_message = {
                    "type": "disconnect",
                    "session_id": self.session_id
                }
                await websocket.send(json.dumps(disconnect_message))
                
        except Exception as e:
            self.logger.error(f"WebSocket聊天失败: {e}")
            responses.append({"error": str(e)})
        
        return responses
    
    async def websocket_audio_streaming(self, audio_file_path: str) -> List[Dict[str, Any]]:
        """WebSocket音频流处理
        
        Args:
            audio_file_path: 音频文件路径
            
        Returns:
            流式识别结果
        """
        ws_url = f"{self.ws_url}/ws/audio"
        results = []
        
        if not Path(audio_file_path).exists():
            return [{"error": f"音频文件不存在: {audio_file_path}"}]
        
        try:
            async with websockets.connect(ws_url) as websocket:
                self.logger.info(f"音频流WebSocket连接已建立: {ws_url}")
                
                # 读取音频文件
                async with aiofiles.open(audio_file_path, 'rb') as audio_file:
                    audio_data = await audio_file.read()
                
                # 分块发送音频数据
                chunk_size = 1024  # 1KB chunks
                total_chunks = len(audio_data) // chunk_size + (1 if len(audio_data) % chunk_size else 0)
                
                for i in range(0, len(audio_data), chunk_size):
                    chunk = audio_data[i:i + chunk_size]
                    chunk_index = i // chunk_size
                    
                    audio_message = {
                        "type": "audio_chunk",
                        "data": chunk.hex(),
                        "chunk_index": chunk_index,
                        "total_chunks": total_chunks,
                        "session_id": self.session_id,
                        "is_final": chunk_index == total_chunks - 1
                    }
                    
                    await websocket.send(json.dumps(audio_message))
                    self.stats["websocket_messages"] += 1
                    
                    # 尝试接收转录结果
                    try:
                        response_text = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                        response_data = json.loads(response_text)
                        results.append({
                            "chunk_index": chunk_index,
                            "response": response_data,
                            "timestamp": time.time()
                        })
                        
                        if response_data.get("type") == "transcription":
                            self.logger.info(f"转录结果 {chunk_index}: {response_data.get('text', 'N/A')}")
                        
                    except asyncio.TimeoutError:
                        # 没有立即响应是正常的
                        pass
                    
                    # 控制发送速度
                    await asyncio.sleep(0.1)
                
                # 等待最终结果
                try:
                    final_response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                    final_data = json.loads(final_response)
                    results.append({
                        "type": "final",
                        "response": final_data,
                        "timestamp": time.time()
                    })
                    
                except asyncio.TimeoutError:
                    self.logger.warning("等待最终转录结果超时")
                
        except Exception as e:
            self.logger.error(f"音频流处理失败: {e}")
            results.append({"error": str(e)})
        
        return results
    
    async def batch_chat_requests(self, messages: List[str], max_concurrent: int = 5) -> List[Dict[str, Any]]:
        """批量聊天请求
        
        Args:
            messages: 消息列表
            max_concurrent: 最大并发数
            
        Returns:
            批量响应结果
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def send_single_message(message: str, index: int) -> Dict[str, Any]:
            async with semaphore:
                result = await self.send_chat_message(message)
                return {
                    "index": index,
                    "message": message,
                    "result": result,
                    "timestamp": time.time()
                }
        
        # 创建并发任务
        tasks = [
            send_single_message(message, i)
            for i, message in enumerate(messages)
        ]
        
        # 执行批量请求
        self.logger.info(f"开始批量处理 {len(messages)} 个请求，最大并发数: {max_concurrent}")
        start_time = time.time()
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = time.time() - start_time
        self.logger.info(f"批量请求完成，总耗时: {total_time:.3f}秒")
        
        # 处理异常结果
        processed_results = []
        for result in results:
            if isinstance(result, Exception):
                processed_results.append({
                    "error": str(result),
                    "timestamp": time.time()
                })
            else:
                processed_results.append(result)
        
        return processed_results
    
    def get_client_stats(self) -> Dict[str, Any]:
        """获取客户端统计信息
        
        Returns:
            客户端统计信息
        """
        total_requests = self.stats["requests_sent"]
        avg_response_time = (
            self.stats["total_response_time"] / total_requests
            if total_requests > 0 else 0
        )
        
        success_rate = (
            self.stats["requests_successful"] / total_requests
            if total_requests > 0 else 0
        )
        
        return {
            "session_id": self.session_id,
            "total_requests": total_requests,
            "successful_requests": self.stats["requests_successful"],
            "failed_requests": self.stats["requests_failed"],
            "success_rate": success_rate,
            "average_response_time": avg_response_time,
            "websocket_messages": self.stats["websocket_messages"]
        }


async def demonstrate_api_usage():
    """演示API使用方法"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger("APIClientDemo")
    logger.info("开始API客户端使用演示")
    
    # 检查服务是否可用
    try:
        response = requests.get("http://localhost:8000/api/v1/health", timeout=5)
        if response.status_code != 200:
            logger.error("聊天机器人服务不可用，请先启动服务")
            return
    except requests.exceptions.RequestException:
        logger.error("无法连接到聊天机器人服务，请检查服务是否运行在 http://localhost:8000")
        return
    
    async with ChatBotAPIClient() as client:
        print("\n" + "="*60)
        print("昇腾310B智能聊天机器人 - API客户端使用演示")
        print("="*60)
        
        # 演示1: 基本聊天API
        print("\n1. HTTP REST API聊天演示")
        print("-" * 40)
        
        chat_messages = [
            "你好！",
            "你能做什么？",
            "帮我查询天气信息",
            "谢谢你的帮助"
        ]
        
        for message in chat_messages:
            print(f"\n用户: {message}")
            result = await client.send_chat_message(message)
            
            if "error" in result:
                print(f"错误: {result['error']}")
            else:
                print(f"机器人: {result.get('response', 'N/A')}")
                print(f"响应时间: {result.get('response_time', 0):.3f}秒")
        
        # 演示2: 语音API
        print("\n\n2. 语音API演示")
        print("-" * 40)
        
        # 创建示例音频文件（如果不存在）
        sample_audio_path = "examples/sample_audio.wav"
        if not Path(sample_audio_path).exists():
            print("创建示例音频文件...")
            Path(sample_audio_path).parent.mkdir(parents=True, exist_ok=True)
            # 创建1秒的静音音频文件
            import wave
            with wave.open(sample_audio_path, 'wb') as wav_file:
                wav_file.setnchannels(1)  # 单声道
                wav_file.setsampwidth(2)  # 16位
                wav_file.setframerate(16000)  # 16kHz
                wav_file.writeframes(b'\x00' * 32000)  # 1秒静音
        
        # 语音识别
        print("\n语音识别测试:")
        asr_result = await client.upload_audio_file(sample_audio_path)
        if "error" in asr_result:
            print(f"语音识别错误: {asr_result['error']}")
        else:
            print(f"识别结果: {asr_result.get('text', 'N/A')}")
            print(f"置信度: {asr_result.get('confidence', 0):.2f}")
            print(f"处理时间: {asr_result.get('response_time', 0):.3f}秒")
        
        # 语音合成
        print("\n语音合成测试:")
        tts_text = "这是一个语音合成测试"
        output_path = "output/synthesized_speech.wav"
        tts_result = await client.synthesize_speech(tts_text, output_path=output_path)
        
        if "error" in tts_result:
            print(f"语音合成错误: {tts_result['error']}")
        else:
            print(f"合成文本: {tts_text}")
            print(f"音频大小: {tts_result.get('audio_size', 0)} bytes")
            print(f"输出文件: {tts_result.get('output_path', 'N/A')}")
            print(f"处理时间: {tts_result.get('response_time', 0):.3f}秒")
        
        # 演示3: WebSocket聊天
        print("\n\n3. WebSocket实时聊天演示")
        print("-" * 40)
        
        ws_messages = [
            "开始WebSocket聊天",
            "这是实时通信测试",
            "WebSocket性能如何？"
        ]
        
        ws_responses = await client.websocket_chat(ws_messages, message_interval=0.5)
        
        for response in ws_responses:
            if "error" in response:
                print(f"WebSocket错误: {response['error']}")
            else:
                print(f"\n消息 {response.get('message_index', 0) + 1}:")
                print(f"  用户: {response.get('user_message', 'N/A')}")
                resp_data = response.get('response', {})
                print(f"  机器人: {resp_data.get('response', 'N/A')}")
        
        # 演示4: 批量请求
        print("\n\n4. 批量请求演示")
        print("-" * 40)
        
        batch_messages = [
            f"批量请求测试 {i+1}"
            for i in range(10)
        ]
        
        batch_start = time.time()
        batch_results = await client.batch_chat_requests(batch_messages, max_concurrent=3)
        batch_time = time.time() - batch_start
        
        successful_requests = sum(1 for r in batch_results if "error" not in r.get("result", {}))
        
        print(f"批量请求结果:")
        print(f"  总请求数: {len(batch_messages)}")
        print(f"  成功请求数: {successful_requests}")
        print(f"  总耗时: {batch_time:.3f}秒")
        print(f"  平均每请求: {batch_time / len(batch_messages):.3f}秒")
        
        # 演示5: 系统状态查询
        print("\n\n5. 系统状态查询演示")
        print("-" * 40)
        
        # 健康状态
        health_status = await client.get_health_status()
        if "error" not in health_status:
            print(f"服务状态: {health_status.get('status', 'unknown')}")
            print(f"服务版本: {health_status.get('version', 'unknown')}")
            print(f"运行时间: {health_status.get('uptime', 0):.0f}秒")
        
        # 系统指标
        metrics = await client.get_system_metrics()
        if "error" not in metrics:
            print(f"\n系统指标:")
            print(f"  总请求数: {metrics.get('requests_total', 0)}")
            print(f"  平均响应时间: {metrics.get('average_response_time', 0):.3f}秒")
            print(f"  错误率: {metrics.get('error_rate', 0):.2%}")
            print(f"  活跃会话: {metrics.get('active_sessions', 0)}")
        
        # 演示6: 聊天历史
        print("\n\n6. 聊天历史查询演示")
        print("-" * 40)
        
        history = await client.get_chat_history(limit=10)
        if "error" not in history:
            messages = history.get('messages', [])
            print(f"聊天历史 (最近 {len(messages)} 条):")
            for i, msg in enumerate(messages[-5:], 1):  # 显示最后5条
                role = "用户" if msg.get('role') == 'user' else "机器人"
                print(f"  {i}. {role}: {msg.get('content', 'N/A')}")
        
        # 客户端统计
        print("\n\n7. 客户端统计信息")
        print("-" * 40)
        
        client_stats = client.get_client_stats()
        for key, value in client_stats.items():
            if key == "success_rate":
                print(f"  {key}: {value:.2%}")
            elif key == "average_response_time":
                print(f"  {key}: {value:.3f}秒")
            else:
                print(f"  {key}: {value}")
        
        print("\n" + "="*60)
        print("API客户端使用演示完成！")
        print("="*60)


if __name__ == "__main__":
    # 运行API使用演示
    asyncio.run(demonstrate_api_usage())