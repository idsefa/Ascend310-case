#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能聊天机器人 - 基础使用示例

本示例展示如何使用智能聊天机器人的基本功能，包括：
1. 文本聊天
2. 语音交互
3. 多轮对话
4. 上下文管理

运行要求：
- Python 3.8+
- 已安装项目依赖
- 昇腾310B设备（或模拟环境）
"""

import asyncio
import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional

# 导入项目模块
try:
    from src.config.config_manager import ConfigManager
    from src.inference.ascend_engine import AscendInferenceEngine
    from src.nlp.processor import NLPProcessor
    from src.dialogue.manager import DialogueManager
    from src.speech.asr_engine import ASREngine
    from src.speech.tts_engine import TTSEngine
    from src.utils.logger import setup_logger
except ImportError as e:
    print(f"导入模块失败: {e}")
    print("请确保已正确安装项目依赖")
    exit(1)


class ChatBotExample:
    """聊天机器人示例类"""
    
    def __init__(self, config_path: str = "config/config.yaml"):
        """初始化聊天机器人示例
        
        Args:
            config_path: 配置文件路径
        """
        self.logger = setup_logger("ChatBotExample")
        self.config_manager = ConfigManager(config_path)
        
        # 初始化组件
        self.inference_engine = None
        self.nlp_processor = None
        self.dialogue_manager = None
        self.asr_engine = None
        self.tts_engine = None
        
        # 会话状态
        self.session_id = f"example_session_{int(time.time())}"
        self.conversation_history = []
    
    async def initialize(self):
        """初始化所有组件"""
        self.logger.info("正在初始化聊天机器人组件...")
        
        try:
            # 初始化推理引擎
            self.logger.info("初始化昇腾推理引擎...")
            self.inference_engine = AscendInferenceEngine(self.config_manager.get_config())
            await self.inference_engine.initialize()
            
            # 初始化NLP处理器
            self.logger.info("初始化NLP处理器...")
            self.nlp_processor = NLPProcessor(self.config_manager.get_config())
            await self.nlp_processor.initialize()
            
            # 初始化对话管理器
            self.logger.info("初始化对话管理器...")
            self.dialogue_manager = DialogueManager(
                self.config_manager.get_config(),
                self.inference_engine,
                self.nlp_processor
            )
            await self.dialogue_manager.initialize()
            
            # 初始化语音组件（可选）
            if self.config_manager.get_config().get("speech", {}).get("enabled", False):
                self.logger.info("初始化语音识别引擎...")
                self.asr_engine = ASREngine(self.config_manager.get_config())
                await self.asr_engine.initialize()
                
                self.logger.info("初始化语音合成引擎...")
                self.tts_engine = TTSEngine(self.config_manager.get_config())
                await self.tts_engine.initialize()
            
            self.logger.info("所有组件初始化完成！")
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            raise
    
    async def text_chat(self, message: str) -> Dict[str, Any]:
        """文本聊天
        
        Args:
            message: 用户输入的文本消息
            
        Returns:
            包含响应信息的字典
        """
        self.logger.info(f"处理文本消息: {message}")
        
        try:
            # 处理消息
            start_time = time.time()
            
            result = await self.dialogue_manager.process_message(
                message=message,
                session_id=self.session_id,
                user_id="example_user"
            )
            
            processing_time = time.time() - start_time
            
            # 记录对话历史
            self.conversation_history.append({
                "role": "user",
                "content": message,
                "timestamp": time.time()
            })
            
            self.conversation_history.append({
                "role": "assistant",
                "content": result["response"],
                "timestamp": time.time(),
                "intent": result.get("intent"),
                "confidence": result.get("confidence")
            })
            
            # 添加处理时间信息
            result["processing_time"] = processing_time
            
            self.logger.info(f"文本处理完成，耗时: {processing_time:.3f}秒")
            
            return result
            
        except Exception as e:
            self.logger.error(f"文本聊天处理失败: {e}")
            return {
                "response": "抱歉，处理您的消息时出现了错误。",
                "error": str(e)
            }
    
    async def voice_chat(self, audio_file_path: str) -> Dict[str, Any]:
        """语音聊天
        
        Args:
            audio_file_path: 音频文件路径
            
        Returns:
            包含响应信息的字典
        """
        if not self.asr_engine or not self.tts_engine:
            return {
                "error": "语音功能未启用，请检查配置"
            }
        
        self.logger.info(f"处理语音文件: {audio_file_path}")
        
        try:
            # 1. 语音识别
            self.logger.info("正在进行语音识别...")
            asr_start = time.time()
            
            with open(audio_file_path, 'rb') as audio_file:
                audio_data = audio_file.read()
            
            asr_result = await self.asr_engine.recognize(audio_data)
            asr_time = time.time() - asr_start
            
            if not asr_result or not asr_result.get("text"):
                return {
                    "error": "语音识别失败，请重试"
                }
            
            recognized_text = asr_result["text"]
            self.logger.info(f"识别结果: {recognized_text} (耗时: {asr_time:.3f}秒)")
            
            # 2. 文本处理
            self.logger.info("正在处理识别的文本...")
            chat_result = await self.text_chat(recognized_text)
            
            if "error" in chat_result:
                return chat_result
            
            # 3. 语音合成
            self.logger.info("正在合成语音响应...")
            tts_start = time.time()
            
            audio_response = await self.tts_engine.synthesize(
                text=chat_result["response"],
                voice="default"
            )
            
            tts_time = time.time() - tts_start
            
            # 保存合成的音频
            output_path = f"output/response_{int(time.time())}.wav"
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'wb') as output_file:
                output_file.write(audio_response)
            
            self.logger.info(f"语音合成完成，保存到: {output_path} (耗时: {tts_time:.3f}秒)")
            
            return {
                "recognized_text": recognized_text,
                "response": chat_result["response"],
                "audio_output_path": output_path,
                "asr_time": asr_time,
                "tts_time": tts_time,
                "total_time": asr_time + chat_result.get("processing_time", 0) + tts_time,
                "intent": chat_result.get("intent"),
                "confidence": {
                    "asr": asr_result.get("confidence", 0),
                    "nlp": chat_result.get("confidence", 0)
                }
            }
            
        except Exception as e:
            self.logger.error(f"语音聊天处理失败: {e}")
            return {
                "error": f"语音处理失败: {str(e)}"
            }
    
    async def multi_turn_conversation(self, messages: list) -> list:
        """多轮对话示例
        
        Args:
            messages: 消息列表
            
        Returns:
            对话结果列表
        """
        self.logger.info(f"开始多轮对话，共 {len(messages)} 轮")
        
        results = []
        
        for i, message in enumerate(messages, 1):
            self.logger.info(f"第 {i} 轮对话")
            
            result = await self.text_chat(message)
            results.append({
                "turn": i,
                "user_message": message,
                "bot_response": result.get("response"),
                "intent": result.get("intent"),
                "processing_time": result.get("processing_time"),
                "error": result.get("error")
            })
            
            # 短暂延迟，模拟真实对话
            await asyncio.sleep(0.5)
        
        self.logger.info("多轮对话完成")
        return results
    
    def get_conversation_history(self) -> list:
        """获取对话历史"""
        return self.conversation_history.copy()
    
    def get_session_context(self) -> Dict[str, Any]:
        """获取会话上下文"""
        if self.dialogue_manager:
            return self.dialogue_manager.get_session_context(self.session_id)
        return {}
    
    async def cleanup(self):
        """清理资源"""
        self.logger.info("正在清理资源...")
        
        try:
            if self.dialogue_manager:
                await self.dialogue_manager.cleanup()
            
            if self.inference_engine:
                await self.inference_engine.cleanup()
            
            if self.nlp_processor:
                await self.nlp_processor.cleanup()
            
            if self.asr_engine:
                await self.asr_engine.cleanup()
            
            if self.tts_engine:
                await self.tts_engine.cleanup()
            
            self.logger.info("资源清理完成")
            
        except Exception as e:
            self.logger.error(f"资源清理失败: {e}")


async def main():
    """主函数 - 演示基本使用方法"""
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger("BasicUsageExample")
    logger.info("开始昇腾310B智能聊天机器人基础使用示例")
    
    # 创建聊天机器人实例
    chatbot = ChatBotExample()
    
    try:
        # 初始化
        await chatbot.initialize()
        
        print("\n" + "="*50)
        print("昇腾310B智能聊天机器人 - 基础使用示例")
        print("="*50)
        
        # 示例1: 简单文本聊天
        print("\n1. 简单文本聊天示例")
        print("-" * 30)
        
        simple_messages = [
            "你好！",
            "你能做什么？",
            "帮我查询今天的天气",
            "谢谢你的帮助"
        ]
        
        for message in simple_messages:
            print(f"\n用户: {message}")
            result = await chatbot.text_chat(message)
            
            if "error" in result:
                print(f"错误: {result['error']}")
            else:
                print(f"机器人: {result['response']}")
                print(f"意图: {result.get('intent', 'unknown')}")
                print(f"处理时间: {result.get('processing_time', 0):.3f}秒")
        
        # 示例2: 多轮对话
        print("\n\n2. 多轮对话示例")
        print("-" * 30)
        
        conversation_messages = [
            "我想预订机票",
            "从北京到上海",
            "明天出发",
            "经济舱",
            "确认预订"
        ]
        
        conversation_results = await chatbot.multi_turn_conversation(conversation_messages)
        
        for result in conversation_results:
            if result.get("error"):
                print(f"\n第{result['turn']}轮 - 错误: {result['error']}")
            else:
                print(f"\n第{result['turn']}轮:")
                print(f"  用户: {result['user_message']}")
                print(f"  机器人: {result['bot_response']}")
                print(f"  意图: {result.get('intent', 'unknown')}")
                print(f"  处理时间: {result.get('processing_time', 0):.3f}秒")
        
        # 示例3: 语音聊天（如果启用）
        print("\n\n3. 语音聊天示例")
        print("-" * 30)
        
        # 检查是否有示例音频文件
        sample_audio_path = "examples/sample_audio.wav"
        if Path(sample_audio_path).exists():
            print(f"\n处理语音文件: {sample_audio_path}")
            voice_result = await chatbot.voice_chat(sample_audio_path)
            
            if "error" in voice_result:
                print(f"语音处理错误: {voice_result['error']}")
            else:
                print(f"识别文本: {voice_result['recognized_text']}")
                print(f"机器人响应: {voice_result['response']}")
                print(f"音频输出: {voice_result['audio_output_path']}")
                print(f"总处理时间: {voice_result['total_time']:.3f}秒")
                print(f"  - ASR时间: {voice_result['asr_time']:.3f}秒")
                print(f"  - TTS时间: {voice_result['tts_time']:.3f}秒")
        else:
            print("未找到示例音频文件，跳过语音聊天示例")
            print("您可以将音频文件放置在 examples/sample_audio.wav 来测试语音功能")
        
        # 示例4: 查看对话历史和上下文
        print("\n\n4. 对话历史和上下文")
        print("-" * 30)
        
        history = chatbot.get_conversation_history()
        print(f"\n对话历史 (共 {len(history)} 条):")
        for i, entry in enumerate(history[-6:], 1):  # 显示最后6条
            role = "用户" if entry["role"] == "user" else "机器人"
            print(f"  {i}. {role}: {entry['content']}")
        
        context = chatbot.get_session_context()
        print(f"\n当前会话上下文:")
        for key, value in context.items():
            print(f"  {key}: {value}")
        
        # 性能统计
        print("\n\n5. 性能统计")
        print("-" * 30)
        
        processing_times = [
            result.get('processing_time', 0)
            for result in conversation_results
            if result.get('processing_time')
        ]
        
        if processing_times:
            avg_time = sum(processing_times) / len(processing_times)
            max_time = max(processing_times)
            min_time = min(processing_times)
            
            print(f"\n处理时间统计:")
            print(f"  平均时间: {avg_time:.3f}秒")
            print(f"  最大时间: {max_time:.3f}秒")
            print(f"  最小时间: {min_time:.3f}秒")
            print(f"  总对话轮数: {len(processing_times)}")
        
        print("\n" + "="*50)
        print("基础使用示例完成！")
        print("="*50)
        
    except KeyboardInterrupt:
        logger.info("用户中断程序")
    except Exception as e:
        logger.error(f"示例运行失败: {e}")
        raise
    finally:
        # 清理资源
        await chatbot.cleanup()
        logger.info("示例程序结束")


if __name__ == "__main__":
    # 运行示例
    asyncio.run(main())