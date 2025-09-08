#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能聊天机器人 - 高级功能示例

本示例展示智能聊天机器人的高级功能，包括：
1. 自定义模型加载和切换
2. 实时语音流处理
3. 多模态交互
4. 插件系统使用
5. 性能监控和优化
6. 分布式部署

运行要求：
- Python 3.8+
- 已安装项目依赖
- 昇腾310B设备
- 足够的系统资源
"""

import asyncio
import logging
import time
import json
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from concurrent.futures import ThreadPoolExecutor
import websockets
import numpy as np

# 导入项目模块
try:
    from src.config.config_manager import ConfigManager
    from src.inference.ascend_engine import AscendInferenceEngine
    from src.inference.model_manager import ModelManager
    from src.nlp.processor import NLPProcessor
    from src.dialogue.manager import DialogueManager
    from src.speech.asr_engine import ASREngine
    from src.speech.tts_engine import TTSEngine
    from src.utils.logger import setup_logger
    from src.utils.performance_monitor import PerformanceMonitor
    from src.plugins.plugin_manager import PluginManager
except ImportError as e:
    print(f"导入模块失败: {e}")
    print("请确保已正确安装项目依赖")
    exit(1)


class AdvancedChatBot:
    """高级聊天机器人示例类"""
    
    def __init__(self, config_path: str = "config/config.yaml"):
        """初始化高级聊天机器人
        
        Args:
            config_path: 配置文件路径
        """
        self.logger = setup_logger("AdvancedChatBot")
        self.config_manager = ConfigManager(config_path)
        
        # 核心组件
        self.model_manager = None
        self.inference_engine = None
        self.nlp_processor = None
        self.dialogue_manager = None
        self.asr_engine = None
        self.tts_engine = None
        
        # 高级功能组件
        self.performance_monitor = None
        self.plugin_manager = None
        
        # 状态管理
        self.active_sessions = {}
        self.model_cache = {}
        self.streaming_sessions = {}
        
        # 性能统计
        self.stats = {
            "requests_processed": 0,
            "total_processing_time": 0,
            "model_switches": 0,
            "streaming_sessions": 0
        }
    
    async def initialize(self):
        """初始化所有组件"""
        self.logger.info("正在初始化高级聊天机器人组件...")
        
        try:
            # 初始化性能监控器
            self.logger.info("初始化性能监控器...")
            self.performance_monitor = PerformanceMonitor()
            await self.performance_monitor.start()
            
            # 初始化模型管理器
            self.logger.info("初始化模型管理器...")
            self.model_manager = ModelManager(self.config_manager.get_config())
            await self.model_manager.initialize()
            
            # 初始化推理引擎
            self.logger.info("初始化昇腾推理引擎...")
            self.inference_engine = AscendInferenceEngine(self.config_manager.get_config())
            await self.inference_engine.initialize()
            
            # 初始化其他组件
            await self._initialize_core_components()
            
            # 初始化插件系统
            self.logger.info("初始化插件系统...")
            self.plugin_manager = PluginManager(self.config_manager.get_config())
            await self.plugin_manager.load_plugins()
            
            self.logger.info("高级聊天机器人初始化完成！")
            
        except Exception as e:
            self.logger.error(f"高级组件初始化失败: {e}")
            raise
    
    async def _initialize_core_components(self):
        """初始化核心组件"""
        # NLP处理器
        self.nlp_processor = NLPProcessor(self.config_manager.get_config())
        await self.nlp_processor.initialize()
        
        # 对话管理器
        self.dialogue_manager = DialogueManager(
            self.config_manager.get_config(),
            self.inference_engine,
            self.nlp_processor
        )
        await self.dialogue_manager.initialize()
        
        # 语音组件
        self.asr_engine = ASREngine(self.config_manager.get_config())
        await self.asr_engine.initialize()
        
        self.tts_engine = TTSEngine(self.config_manager.get_config())
        await self.tts_engine.initialize()
    
    async def switch_model(self, model_name: str, model_config: Dict[str, Any]) -> bool:
        """动态切换模型
        
        Args:
            model_name: 模型名称
            model_config: 模型配置
            
        Returns:
            切换是否成功
        """
        self.logger.info(f"正在切换到模型: {model_name}")
        
        try:
            # 检查模型是否已缓存
            if model_name in self.model_cache:
                self.logger.info(f"使用缓存的模型: {model_name}")
                model = self.model_cache[model_name]
            else:
                # 加载新模型
                self.logger.info(f"加载新模型: {model_name}")
                model = await self.model_manager.load_model(model_name, model_config)
                
                # 缓存模型（如果缓存未满）
                if len(self.model_cache) < 3:  # 最多缓存3个模型
                    self.model_cache[model_name] = model
                else:
                    # 移除最旧的模型
                    oldest_model = next(iter(self.model_cache))
                    await self.model_manager.unload_model(oldest_model)
                    del self.model_cache[oldest_model]
                    self.model_cache[model_name] = model
            
            # 更新推理引擎
            await self.inference_engine.switch_model(model)
            
            self.stats["model_switches"] += 1
            self.logger.info(f"模型切换成功: {model_name}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"模型切换失败: {e}")
            return False
    
    async def process_multimodal_input(self, 
                                     text: Optional[str] = None,
                                     audio_data: Optional[bytes] = None,
                                     image_data: Optional[bytes] = None,
                                     session_id: str = "default") -> Dict[str, Any]:
        """处理多模态输入
        
        Args:
            text: 文本输入
            audio_data: 音频数据
            image_data: 图像数据
            session_id: 会话ID
            
        Returns:
            处理结果
        """
        self.logger.info(f"处理多模态输入 - 会话: {session_id}")
        
        start_time = time.time()
        result = {
            "session_id": session_id,
            "modalities_processed": [],
            "responses": {},
            "processing_times": {}
        }
        
        try:
            # 处理音频输入
            if audio_data:
                self.logger.info("处理音频输入...")
                audio_start = time.time()
                
                asr_result = await self.asr_engine.recognize(audio_data)
                if asr_result and asr_result.get("text"):
                    text = asr_result["text"]
                    result["modalities_processed"].append("audio")
                    result["responses"]["asr"] = asr_result
                    result["processing_times"]["asr"] = time.time() - audio_start
            
            # 处理图像输入（如果支持）
            if image_data:
                self.logger.info("处理图像输入...")
                image_start = time.time()
                
                # 这里可以添加图像识别逻辑
                # image_result = await self.vision_processor.analyze(image_data)
                image_result = {"description": "图像处理功能待实现"}
                
                result["modalities_processed"].append("image")
                result["responses"]["vision"] = image_result
                result["processing_times"]["vision"] = time.time() - image_start
            
            # 处理文本输入
            if text:
                self.logger.info(f"处理文本输入: {text}")
                text_start = time.time()
                
                chat_result = await self.dialogue_manager.process_message(
                    message=text,
                    session_id=session_id
                )
                
                result["modalities_processed"].append("text")
                result["responses"]["chat"] = chat_result
                result["processing_times"]["chat"] = time.time() - text_start
                
                # 生成语音响应
                if chat_result.get("response"):
                    tts_start = time.time()
                    audio_response = await self.tts_engine.synthesize(
                        text=chat_result["response"]
                    )
                    result["responses"]["tts"] = {
                        "audio_data": audio_response,
                        "text": chat_result["response"]
                    }
                    result["processing_times"]["tts"] = time.time() - tts_start
            
            result["total_processing_time"] = time.time() - start_time
            result["success"] = True
            
            # 更新统计
            self.stats["requests_processed"] += 1
            self.stats["total_processing_time"] += result["total_processing_time"]
            
            self.logger.info(f"多模态处理完成，耗时: {result['total_processing_time']:.3f}秒")
            
            return result
            
        except Exception as e:
            self.logger.error(f"多模态处理失败: {e}")
            result["success"] = False
            result["error"] = str(e)
            return result
    
    async def start_streaming_session(self, session_id: str, websocket) -> None:
        """启动流式处理会话
        
        Args:
            session_id: 会话ID
            websocket: WebSocket连接
        """
        self.logger.info(f"启动流式会话: {session_id}")
        
        self.streaming_sessions[session_id] = {
            "websocket": websocket,
            "start_time": time.time(),
            "message_count": 0,
            "audio_buffer": b"",
            "is_active": True
        }
        
        self.stats["streaming_sessions"] += 1
        
        try:
            async for message in websocket:
                if not self.streaming_sessions[session_id]["is_active"]:
                    break
                
                await self._handle_streaming_message(session_id, message)
                
        except websockets.exceptions.ConnectionClosed:
            self.logger.info(f"流式会话连接关闭: {session_id}")
        except Exception as e:
            self.logger.error(f"流式会话错误: {e}")
        finally:
            await self._cleanup_streaming_session(session_id)
    
    async def _handle_streaming_message(self, session_id: str, message: str) -> None:
        """处理流式消息
        
        Args:
            session_id: 会话ID
            message: 消息内容
        """
        try:
            data = json.loads(message)
            message_type = data.get("type")
            
            session = self.streaming_sessions[session_id]
            websocket = session["websocket"]
            
            if message_type == "text":
                # 处理文本消息
                text_content = data.get("content")
                result = await self.dialogue_manager.process_message(
                    message=text_content,
                    session_id=session_id
                )
                
                response = {
                    "type": "text_response",
                    "content": result["response"],
                    "intent": result.get("intent"),
                    "timestamp": time.time()
                }
                
                await websocket.send(json.dumps(response))
                
            elif message_type == "audio_chunk":
                # 处理音频流
                audio_chunk = bytes.fromhex(data.get("data", ""))
                session["audio_buffer"] += audio_chunk
                
                # 当缓冲区达到一定大小时进行识别
                if len(session["audio_buffer"]) >= 16000:  # 1秒的音频数据
                    asr_result = await self.asr_engine.recognize_streaming(
                        session["audio_buffer"]
                    )
                    
                    if asr_result and asr_result.get("text"):
                        response = {
                            "type": "transcription",
                            "text": asr_result["text"],
                            "is_final": asr_result.get("is_final", False),
                            "confidence": asr_result.get("confidence", 0),
                            "timestamp": time.time()
                        }
                        
                        await websocket.send(json.dumps(response))
                        
                        # 如果是最终结果，处理对话
                        if asr_result.get("is_final"):
                            chat_result = await self.dialogue_manager.process_message(
                                message=asr_result["text"],
                                session_id=session_id
                            )
                            
                            chat_response = {
                                "type": "chat_response",
                                "response": chat_result["response"],
                                "intent": chat_result.get("intent"),
                                "timestamp": time.time()
                            }
                            
                            await websocket.send(json.dumps(chat_response))
                    
                    # 清空缓冲区
                    session["audio_buffer"] = b""
                    
            elif message_type == "ping":
                # 心跳响应
                await websocket.send(json.dumps({"type": "pong", "timestamp": time.time()}))
            
            session["message_count"] += 1
            
        except Exception as e:
            self.logger.error(f"处理流式消息失败: {e}")
            error_response = {
                "type": "error",
                "message": str(e),
                "timestamp": time.time()
            }
            await session["websocket"].send(json.dumps(error_response))
    
    async def _cleanup_streaming_session(self, session_id: str) -> None:
        """清理流式会话
        
        Args:
            session_id: 会话ID
        """
        if session_id in self.streaming_sessions:
            session = self.streaming_sessions[session_id]
            session["is_active"] = False
            
            duration = time.time() - session["start_time"]
            self.logger.info(
                f"流式会话结束: {session_id}, "
                f"持续时间: {duration:.2f}秒, "
                f"消息数: {session['message_count']}"
            )
            
            del self.streaming_sessions[session_id]
    
    async def run_plugin(self, plugin_name: str, **kwargs) -> Dict[str, Any]:
        """运行插件
        
        Args:
            plugin_name: 插件名称
            **kwargs: 插件参数
            
        Returns:
            插件执行结果
        """
        self.logger.info(f"运行插件: {plugin_name}")
        
        try:
            if not self.plugin_manager:
                return {"error": "插件管理器未初始化"}
            
            result = await self.plugin_manager.execute_plugin(plugin_name, **kwargs)
            
            self.logger.info(f"插件执行完成: {plugin_name}")
            return result
            
        except Exception as e:
            self.logger.error(f"插件执行失败: {e}")
            return {"error": str(e)}
    
    async def optimize_performance(self) -> Dict[str, Any]:
        """性能优化
        
        Returns:
            优化结果
        """
        self.logger.info("开始性能优化...")
        
        optimization_results = {
            "model_optimization": {},
            "memory_optimization": {},
            "cache_optimization": {},
            "recommendations": []
        }
        
        try:
            # 模型优化
            if self.inference_engine:
                model_stats = await self.inference_engine.get_performance_stats()
                
                if model_stats.get("avg_latency", 0) > 0.1:  # 100ms
                    await self.inference_engine.optimize_model()
                    optimization_results["model_optimization"]["status"] = "optimized"
                    optimization_results["recommendations"].append("模型已优化以降低延迟")
                else:
                    optimization_results["model_optimization"]["status"] = "no_action_needed"
            
            # 内存优化
            memory_usage = await self.performance_monitor.get_memory_usage()
            if memory_usage > 0.8:  # 80%
                # 清理模型缓存
                if len(self.model_cache) > 1:
                    oldest_model = next(iter(self.model_cache))
                    await self.model_manager.unload_model(oldest_model)
                    del self.model_cache[oldest_model]
                    optimization_results["memory_optimization"]["freed_models"] = 1
                    optimization_results["recommendations"].append("已释放缓存模型以节省内存")
            
            # 缓存优化
            if hasattr(self.dialogue_manager, 'optimize_cache'):
                cache_stats = await self.dialogue_manager.optimize_cache()
                optimization_results["cache_optimization"] = cache_stats
            
            self.logger.info("性能优化完成")
            return optimization_results
            
        except Exception as e:
            self.logger.error(f"性能优化失败: {e}")
            optimization_results["error"] = str(e)
            return optimization_results
    
    def get_system_stats(self) -> Dict[str, Any]:
        """获取系统统计信息
        
        Returns:
            系统统计信息
        """
        avg_processing_time = (
            self.stats["total_processing_time"] / self.stats["requests_processed"]
            if self.stats["requests_processed"] > 0 else 0
        )
        
        return {
            "requests_processed": self.stats["requests_processed"],
            "average_processing_time": avg_processing_time,
            "model_switches": self.stats["model_switches"],
            "active_streaming_sessions": len(self.streaming_sessions),
            "total_streaming_sessions": self.stats["streaming_sessions"],
            "cached_models": list(self.model_cache.keys()),
            "active_sessions": len(self.active_sessions),
            "uptime": time.time() - getattr(self, 'start_time', time.time())
        }
    
    async def cleanup(self):
        """清理资源"""
        self.logger.info("正在清理高级聊天机器人资源...")
        
        try:
            # 停止所有流式会话
            for session_id in list(self.streaming_sessions.keys()):
                await self._cleanup_streaming_session(session_id)
            
            # 卸载缓存的模型
            for model_name in list(self.model_cache.keys()):
                await self.model_manager.unload_model(model_name)
            
            # 清理插件
            if self.plugin_manager:
                await self.plugin_manager.cleanup()
            
            # 停止性能监控
            if self.performance_monitor:
                await self.performance_monitor.stop()
            
            # 清理核心组件
            if self.dialogue_manager:
                await self.dialogue_manager.cleanup()
            
            if self.inference_engine:
                await self.inference_engine.cleanup()
            
            self.logger.info("高级聊天机器人资源清理完成")
            
        except Exception as e:
            self.logger.error(f"资源清理失败: {e}")


async def demonstrate_advanced_features():
    """演示高级功能"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger("AdvancedFeaturesDemo")
    logger.info("开始昇腾310B智能聊天机器人高级功能演示")
    
    chatbot = AdvancedChatBot()
    
    try:
        # 初始化
        await chatbot.initialize()
        chatbot.start_time = time.time()
        
        print("\n" + "="*60)
        print("昇腾310B智能聊天机器人 - 高级功能演示")
        print("="*60)
        
        # 演示1: 模型切换
        print("\n1. 动态模型切换演示")
        print("-" * 40)
        
        models_to_test = [
            {"name": "general_chat", "config": {"type": "general", "size": "medium"}},
            {"name": "task_specific", "config": {"type": "task", "size": "large"}},
            {"name": "lightweight", "config": {"type": "lite", "size": "small"}}
        ]
        
        for model_info in models_to_test:
            success = await chatbot.switch_model(model_info["name"], model_info["config"])
            print(f"模型切换 {model_info['name']}: {'成功' if success else '失败'}")
            
            if success:
                # 测试当前模型
                result = await chatbot.process_multimodal_input(
                    text=f"使用{model_info['name']}模型进行测试",
                    session_id="model_test_session"
                )
                print(f"  响应: {result.get('responses', {}).get('chat', {}).get('response', 'N/A')}")
                print(f"  处理时间: {result.get('total_processing_time', 0):.3f}秒")
        
        # 演示2: 多模态处理
        print("\n\n2. 多模态输入处理演示")
        print("-" * 40)
        
        # 模拟音频数据
        sample_audio = b"\x00" * 16000  # 1秒的静音音频
        
        multimodal_result = await chatbot.process_multimodal_input(
            text="这是文本输入",
            audio_data=sample_audio,
            session_id="multimodal_session"
        )
        
        print(f"处理的模态: {multimodal_result.get('modalities_processed', [])}")
        print(f"总处理时间: {multimodal_result.get('total_processing_time', 0):.3f}秒")
        
        for modality, time_taken in multimodal_result.get('processing_times', {}).items():
            print(f"  {modality}处理时间: {time_taken:.3f}秒")
        
        # 演示3: 插件系统
        print("\n\n3. 插件系统演示")
        print("-" * 40)
        
        plugins_to_test = [
            {"name": "weather_plugin", "params": {"city": "北京"}},
            {"name": "translation_plugin", "params": {"text": "Hello", "target_lang": "zh"}},
            {"name": "calculator_plugin", "params": {"expression": "2 + 2 * 3"}}
        ]
        
        for plugin_info in plugins_to_test:
            result = await chatbot.run_plugin(plugin_info["name"], **plugin_info["params"])
            print(f"插件 {plugin_info['name']}: {result}")
        
        # 演示4: 性能优化
        print("\n\n4. 性能优化演示")
        print("-" * 40)
        
        optimization_result = await chatbot.optimize_performance()
        print(f"优化结果: {optimization_result}")
        
        # 演示5: 系统统计
        print("\n\n5. 系统统计信息")
        print("-" * 40)
        
        stats = chatbot.get_system_stats()
        for key, value in stats.items():
            print(f"  {key}: {value}")
        
        # 演示6: 并发处理
        print("\n\n6. 并发处理演示")
        print("-" * 40)
        
        async def concurrent_request(request_id: int):
            """并发请求处理"""
            result = await chatbot.process_multimodal_input(
                text=f"并发请求 {request_id}",
                session_id=f"concurrent_session_{request_id}"
            )
            return request_id, result.get('total_processing_time', 0)
        
        # 启动并发请求
        concurrent_tasks = [concurrent_request(i) for i in range(10)]
        concurrent_results = await asyncio.gather(*concurrent_tasks)
        
        total_time = sum(result[1] for result in concurrent_results)
        avg_time = total_time / len(concurrent_results)
        
        print(f"并发请求数: {len(concurrent_results)}")
        print(f"平均处理时间: {avg_time:.3f}秒")
        print(f"总处理时间: {total_time:.3f}秒")
        
        print("\n" + "="*60)
        print("高级功能演示完成！")
        print("="*60)
        
    except KeyboardInterrupt:
        logger.info("用户中断程序")
    except Exception as e:
        logger.error(f"演示运行失败: {e}")
        raise
    finally:
        # 清理资源
        await chatbot.cleanup()
        logger.info("高级功能演示程序结束")


if __name__ == "__main__":
    # 运行高级功能演示
    asyncio.run(demonstrate_advanced_features())