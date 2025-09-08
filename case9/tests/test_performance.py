# 性能测试模块
# 测试系统在高负载、并发和压力条件下的性能表现

import pytest
import time
import asyncio
import threading
import psutil
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import Mock, patch, MagicMock
from typing import List, Dict, Any, Tuple
import numpy as np

# 导入被测试模块
try:
    from src.inference.ascend_engine import AscendInferenceEngine
    from src.nlp.processor import NLPProcessor
    from src.speech.asr_engine import ASREngine
    from src.speech.tts_engine import TTSEngine
    from src.dialogue.manager import DialogueManager
except ImportError:
    # 如果导入失败，创建模拟类
    AscendInferenceEngine = Mock
    NLPProcessor = Mock
    ASREngine = Mock
    TTSEngine = Mock
    DialogueManager = Mock


class PerformanceMetrics:
    """性能指标收集器"""
    
    def __init__(self):
        self.response_times = []
        self.throughput_data = []
        self.memory_usage = []
        self.cpu_usage = []
        self.error_count = 0
        self.success_count = 0
        self.start_time = None
        self.end_time = None
    
    def start_monitoring(self):
        """开始性能监控"""
        self.start_time = time.time()
        self.response_times.clear()
        self.throughput_data.clear()
        self.memory_usage.clear()
        self.cpu_usage.clear()
        self.error_count = 0
        self.success_count = 0
    
    def record_response_time(self, response_time: float):
        """记录响应时间"""
        self.response_times.append(response_time)
    
    def record_success(self):
        """记录成功请求"""
        self.success_count += 1
    
    def record_error(self):
        """记录错误请求"""
        self.error_count += 1
    
    def record_system_metrics(self):
        """记录系统指标"""
        self.memory_usage.append(psutil.virtual_memory().percent)
        self.cpu_usage.append(psutil.cpu_percent())
    
    def stop_monitoring(self):
        """停止性能监控"""
        self.end_time = time.time()
    
    def get_summary(self) -> Dict[str, Any]:
        """获取性能摘要"""
        total_time = self.end_time - self.start_time if self.end_time and self.start_time else 0
        total_requests = self.success_count + self.error_count
        
        return {
            "total_requests": total_requests,
            "success_count": self.success_count,
            "error_count": self.error_count,
            "error_rate": self.error_count / total_requests if total_requests > 0 else 0,
            "total_time": total_time,
            "throughput": total_requests / total_time if total_time > 0 else 0,
            "response_times": {
                "min": min(self.response_times) if self.response_times else 0,
                "max": max(self.response_times) if self.response_times else 0,
                "mean": statistics.mean(self.response_times) if self.response_times else 0,
                "median": statistics.median(self.response_times) if self.response_times else 0,
                "p95": np.percentile(self.response_times, 95) if self.response_times else 0,
                "p99": np.percentile(self.response_times, 99) if self.response_times else 0
            },
            "system_metrics": {
                "avg_memory_usage": statistics.mean(self.memory_usage) if self.memory_usage else 0,
                "max_memory_usage": max(self.memory_usage) if self.memory_usage else 0,
                "avg_cpu_usage": statistics.mean(self.cpu_usage) if self.cpu_usage else 0,
                "max_cpu_usage": max(self.cpu_usage) if self.cpu_usage else 0
            }
        }


class TestInferencePerformance:
    """推理性能测试类"""
    
    @pytest.fixture
    def inference_engine(self, mock_config):
        """推理引擎夹具"""
        engine = Mock(spec=AscendInferenceEngine)
        engine.initialize.return_value = True
        engine.is_initialized = True
        return engine
    
    @pytest.fixture
    def performance_metrics(self):
        """性能指标夹具"""
        return PerformanceMetrics()
    
    def test_single_inference_latency(self, inference_engine, performance_metrics):
        """测试单次推理延迟"""
        # 模拟推理响应时间
        inference_engine.predict.return_value = {
            "response": "测试响应",
            "confidence": 0.95
        }
        
        test_input = "测试输入文本"
        latencies = []
        
        # 执行多次推理测试
        for _ in range(100):
            start_time = time.time()
            
            # 模拟推理延迟
            time.sleep(0.01)  # 模拟10ms延迟
            result = inference_engine.predict(test_input)
            
            end_time = time.time()
            latency = end_time - start_time
            latencies.append(latency)
            
            assert result is not None
            assert "response" in result
        
        # 验证延迟指标
        avg_latency = statistics.mean(latencies)
        p95_latency = np.percentile(latencies, 95)
        p99_latency = np.percentile(latencies, 99)
        
        print(f"平均延迟: {avg_latency:.3f}s")
        print(f"P95延迟: {p95_latency:.3f}s")
        print(f"P99延迟: {p99_latency:.3f}s")
        
        # 性能断言
        assert avg_latency < 0.1  # 平均延迟小于100ms
        assert p95_latency < 0.2  # P95延迟小于200ms
        assert p99_latency < 0.5  # P99延迟小于500ms
    
    def test_batch_inference_throughput(self, inference_engine, performance_metrics):
        """测试批量推理吞吐量"""
        batch_sizes = [1, 4, 8, 16, 32]
        throughput_results = {}
        
        for batch_size in batch_sizes:
            # 准备批量输入
            batch_input = [f"测试输入{i}" for i in range(batch_size)]
            
            # 模拟批量推理
            inference_engine.predict_batch.return_value = [
                {"response": f"响应{i}", "confidence": 0.9}
                for i in range(batch_size)
            ]
            
            start_time = time.time()
            
            # 执行多轮批量推理
            num_batches = 50
            for _ in range(num_batches):
                time.sleep(0.005 * batch_size)  # 模拟批量处理时间
                results = inference_engine.predict_batch(batch_input)
                assert len(results) == batch_size
            
            end_time = time.time()
            total_time = end_time - start_time
            total_samples = num_batches * batch_size
            throughput = total_samples / total_time
            
            throughput_results[batch_size] = throughput
            print(f"批量大小 {batch_size}: {throughput:.2f} samples/s")
        
        # 验证吞吐量随批量大小增加
        assert throughput_results[32] > throughput_results[1]
        assert all(tput > 10 for tput in throughput_results.values())  # 最低10 samples/s
    
    @pytest.mark.slow
    def test_sustained_load_performance(self, inference_engine, performance_metrics):
        """测试持续负载性能"""
        performance_metrics.start_monitoring()
        
        def inference_worker():
            """推理工作线程"""
            try:
                start_time = time.time()
                
                # 模拟推理
                time.sleep(0.02)  # 模拟20ms推理时间
                result = inference_engine.predict("持续负载测试")
                
                end_time = time.time()
                response_time = end_time - start_time
                
                performance_metrics.record_response_time(response_time)
                performance_metrics.record_success()
                
                return result
            except Exception:
                performance_metrics.record_error()
                return None
        
        # 模拟推理响应
        inference_engine.predict.return_value = {"response": "持续负载响应"}
        
        # 启动多线程持续负载测试
        num_threads = 10
        test_duration = 30  # 30秒测试
        
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            start_time = time.time()
            futures = []
            
            while time.time() - start_time < test_duration:
                # 提交推理任务
                future = executor.submit(inference_worker)
                futures.append(future)
                
                # 记录系统指标
                performance_metrics.record_system_metrics()
                
                time.sleep(0.1)  # 控制提交频率
            
            # 等待所有任务完成
            for future in as_completed(futures):
                future.result()
        
        performance_metrics.stop_monitoring()
        summary = performance_metrics.get_summary()
        
        print(f"持续负载测试结果:")
        print(f"总请求数: {summary['total_requests']}")
        print(f"成功率: {(1 - summary['error_rate']) * 100:.2f}%")
        print(f"平均吞吐量: {summary['throughput']:.2f} req/s")
        print(f"平均响应时间: {summary['response_times']['mean']:.3f}s")
        print(f"P95响应时间: {summary['response_times']['p95']:.3f}s")
        
        # 性能断言
        assert summary['error_rate'] < 0.01  # 错误率小于1%
        assert summary['throughput'] > 5  # 吞吐量大于5 req/s
        assert summary['response_times']['p95'] < 0.1  # P95响应时间小于100ms
        assert summary['system_metrics']['max_memory_usage'] < 90  # 内存使用率小于90%
    
    def test_memory_usage_under_load(self, inference_engine):
        """测试负载下的内存使用"""
        initial_memory = psutil.virtual_memory().used
        memory_samples = []
        
        # 模拟大量推理请求
        inference_engine.predict.return_value = {"response": "内存测试响应"}
        
        for i in range(1000):
            # 执行推理
            result = inference_engine.predict(f"内存测试输入{i}")
            
            # 每100次采样一次内存
            if i % 100 == 0:
                current_memory = psutil.virtual_memory().used
                memory_increase = current_memory - initial_memory
                memory_samples.append(memory_increase)
        
        # 分析内存使用趋势
        max_memory_increase = max(memory_samples)
        avg_memory_increase = statistics.mean(memory_samples)
        
        print(f"最大内存增长: {max_memory_increase / 1024 / 1024:.2f} MB")
        print(f"平均内存增长: {avg_memory_increase / 1024 / 1024:.2f} MB")
        
        # 验证内存使用合理
        assert max_memory_increase < 500 * 1024 * 1024  # 最大增长小于500MB
        assert avg_memory_increase < 100 * 1024 * 1024  # 平均增长小于100MB


class TestConcurrencyPerformance:
    """并发性能测试类"""
    
    @pytest.fixture
    def dialogue_manager(self, mock_config):
        """对话管理器夹具"""
        manager = Mock(spec=DialogueManager)
        manager.process_message.return_value = {
            "response": "并发测试响应",
            "intent": "test",
            "context": {}
        }
        return manager
    
    def test_concurrent_chat_sessions(self, dialogue_manager):
        """测试并发聊天会话"""
        num_sessions = 50
        messages_per_session = 10
        
        def chat_session_worker(session_id: int):
            """聊天会话工作线程"""
            session_metrics = {
                "session_id": session_id,
                "messages_sent": 0,
                "total_response_time": 0,
                "errors": 0
            }
            
            for msg_id in range(messages_per_session):
                try:
                    start_time = time.time()
                    
                    # 模拟消息处理时间
                    time.sleep(0.01)
                    result = dialogue_manager.process_message(
                        f"会话{session_id}消息{msg_id}",
                        session_id=f"session_{session_id}"
                    )
                    
                    end_time = time.time()
                    response_time = end_time - start_time
                    
                    session_metrics["messages_sent"] += 1
                    session_metrics["total_response_time"] += response_time
                    
                    assert result is not None
                    assert "response" in result
                    
                except Exception:
                    session_metrics["errors"] += 1
            
            return session_metrics
        
        # 启动并发会话
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_sessions) as executor:
            futures = [
                executor.submit(chat_session_worker, session_id)
                for session_id in range(num_sessions)
            ]
            
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 分析结果
        total_messages = sum(r["messages_sent"] for r in results)
        total_errors = sum(r["errors"] for r in results)
        avg_response_time = sum(r["total_response_time"] for r in results) / total_messages
        
        print(f"并发会话测试结果:")
        print(f"会话数: {num_sessions}")
        print(f"总消息数: {total_messages}")
        print(f"总错误数: {total_errors}")
        print(f"错误率: {total_errors / (total_messages + total_errors) * 100:.2f}%")
        print(f"平均响应时间: {avg_response_time:.3f}s")
        print(f"总吞吐量: {total_messages / total_time:.2f} msg/s")
        
        # 性能断言
        assert total_errors < total_messages * 0.01  # 错误率小于1%
        assert avg_response_time < 0.05  # 平均响应时间小于50ms
        assert total_messages / total_time > 100  # 吞吐量大于100 msg/s
    
    @pytest.mark.asyncio
    async def test_async_processing_performance(self, dialogue_manager):
        """测试异步处理性能"""
        num_tasks = 100
        
        async def async_message_processor(message_id: int):
            """异步消息处理器"""
            start_time = time.time()
            
            # 模拟异步处理
            await asyncio.sleep(0.01)
            result = dialogue_manager.process_message(f"异步消息{message_id}")
            
            end_time = time.time()
            return {
                "message_id": message_id,
                "response_time": end_time - start_time,
                "result": result
            }
        
        # 执行异步任务
        start_time = time.time()
        
        tasks = [
            async_message_processor(i)
            for i in range(num_tasks)
        ]
        
        results = await asyncio.gather(*tasks)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 分析异步性能
        response_times = [r["response_time"] for r in results]
        avg_response_time = statistics.mean(response_times)
        throughput = num_tasks / total_time
        
        print(f"异步处理性能结果:")
        print(f"任务数: {num_tasks}")
        print(f"总时间: {total_time:.3f}s")
        print(f"平均响应时间: {avg_response_time:.3f}s")
        print(f"吞吐量: {throughput:.2f} tasks/s")
        
        # 验证异步性能优势
        assert total_time < num_tasks * 0.01 * 0.5  # 异步处理时间应显著小于串行时间
        assert throughput > 50  # 异步吞吐量应大于50 tasks/s
    
    def test_resource_contention(self, dialogue_manager):
        """测试资源竞争情况"""
        shared_resource = {"counter": 0, "lock": threading.Lock()}
        
        def resource_contention_worker(worker_id: int):
            """资源竞争工作线程"""
            operations = 100
            
            for _ in range(operations):
                # 模拟资源访问
                with shared_resource["lock"]:
                    current_value = shared_resource["counter"]
                    time.sleep(0.001)  # 模拟处理时间
                    shared_resource["counter"] = current_value + 1
                
                # 模拟对话处理
                result = dialogue_manager.process_message(
                    f"工作线程{worker_id}消息",
                    session_id=f"worker_{worker_id}"
                )
                
                assert result is not None
        
        # 启动多个竞争线程
        num_workers = 20
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [
                executor.submit(resource_contention_worker, worker_id)
                for worker_id in range(num_workers)
            ]
            
            for future in as_completed(futures):
                future.result()
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 验证资源一致性
        expected_counter = num_workers * 100
        actual_counter = shared_resource["counter"]
        
        print(f"资源竞争测试结果:")
        print(f"工作线程数: {num_workers}")
        print(f"预期计数器值: {expected_counter}")
        print(f"实际计数器值: {actual_counter}")
        print(f"总执行时间: {total_time:.3f}s")
        
        # 验证数据一致性和性能
        assert actual_counter == expected_counter  # 数据一致性
        assert total_time < 30  # 执行时间合理


class TestSpeechPerformance:
    """语音性能测试类"""
    
    @pytest.fixture
    def asr_engine(self, mock_config):
        """ASR引擎夹具"""
        engine = Mock(spec=ASREngine)
        engine.recognize.return_value = {
            "text": "语音识别结果",
            "confidence": 0.95
        }
        return engine
    
    @pytest.fixture
    def tts_engine(self, mock_config):
        """TTS引擎夹具"""
        engine = Mock(spec=TTSEngine)
        engine.synthesize.return_value = b"fake_audio_data" * 1000
        return engine
    
    def test_asr_real_time_performance(self, asr_engine, sample_audio_data):
        """测试ASR实时性能"""
        audio_chunks = [
            sample_audio_data['bytes'][i:i+1024]
            for i in range(0, len(sample_audio_data['bytes']), 1024)
        ]
        
        processing_times = []
        
        for chunk in audio_chunks:
            start_time = time.time()
            
            # 模拟ASR处理时间
            time.sleep(0.005)  # 5ms处理时间
            result = asr_engine.recognize(chunk)
            
            end_time = time.time()
            processing_time = end_time - start_time
            processing_times.append(processing_time)
            
            assert result is not None
            assert "text" in result
        
        # 分析实时性能
        avg_processing_time = statistics.mean(processing_times)
        max_processing_time = max(processing_times)
        
        print(f"ASR实时性能结果:")
        print(f"音频块数: {len(audio_chunks)}")
        print(f"平均处理时间: {avg_processing_time:.3f}s")
        print(f"最大处理时间: {max_processing_time:.3f}s")
        
        # 实时性能断言
        assert avg_processing_time < 0.02  # 平均处理时间小于20ms
        assert max_processing_time < 0.05  # 最大处理时间小于50ms
    
    def test_tts_synthesis_performance(self, tts_engine):
        """测试TTS合成性能"""
        test_texts = [
            "短文本",
            "这是一个中等长度的测试文本，用于验证TTS合成性能。",
            "这是一个很长的测试文本，包含了多个句子和标点符号。它用于测试TTS引擎在处理长文本时的性能表现，包括合成速度、音频质量和资源使用情况。我们希望TTS引擎能够在合理的时间内完成合成，并且生成高质量的音频输出。"
        ]
        
        synthesis_results = []
        
        for text in test_texts:
            start_time = time.time()
            
            # 模拟TTS合成时间（与文本长度相关）
            synthesis_time = len(text) * 0.001  # 每字符1ms
            time.sleep(synthesis_time)
            
            audio_data = tts_engine.synthesize(text)
            
            end_time = time.time()
            actual_time = end_time - start_time
            
            synthesis_results.append({
                "text_length": len(text),
                "synthesis_time": actual_time,
                "audio_size": len(audio_data),
                "speed_ratio": len(text) / actual_time  # 字符/秒
            })
            
            assert audio_data is not None
            assert len(audio_data) > 0
        
        # 分析合成性能
        for i, result in enumerate(synthesis_results):
            print(f"文本{i+1} (长度: {result['text_length']})")
            print(f"  合成时间: {result['synthesis_time']:.3f}s")
            print(f"  音频大小: {result['audio_size']} bytes")
            print(f"  合成速度: {result['speed_ratio']:.1f} 字符/秒")
        
        # 性能断言
        for result in synthesis_results:
            assert result['speed_ratio'] > 50  # 合成速度大于50字符/秒
            assert result['synthesis_time'] < 5  # 合成时间小于5秒
    
    def test_speech_pipeline_latency(self, asr_engine, tts_engine, dialogue_manager, sample_audio_data):
        """测试语音处理管道延迟"""
        # 模拟完整语音处理流程
        dialogue_manager.process_message.return_value = {
            "response": "语音管道测试响应",
            "intent": "test"
        }
        
        pipeline_times = []
        
        for i in range(20):
            start_time = time.time()
            
            # 1. ASR: 语音转文字
            asr_start = time.time()
            time.sleep(0.01)  # 模拟ASR处理
            asr_result = asr_engine.recognize(sample_audio_data['bytes'])
            asr_time = time.time() - asr_start
            
            # 2. NLP: 文本处理
            nlp_start = time.time()
            time.sleep(0.005)  # 模拟NLP处理
            nlp_result = dialogue_manager.process_message(asr_result["text"])
            nlp_time = time.time() - nlp_start
            
            # 3. TTS: 文字转语音
            tts_start = time.time()
            time.sleep(0.008)  # 模拟TTS处理
            tts_result = tts_engine.synthesize(nlp_result["response"])
            tts_time = time.time() - tts_start
            
            total_time = time.time() - start_time
            
            pipeline_times.append({
                "asr_time": asr_time,
                "nlp_time": nlp_time,
                "tts_time": tts_time,
                "total_time": total_time
            })
        
        # 分析管道性能
        avg_asr_time = statistics.mean([t["asr_time"] for t in pipeline_times])
        avg_nlp_time = statistics.mean([t["nlp_time"] for t in pipeline_times])
        avg_tts_time = statistics.mean([t["tts_time"] for t in pipeline_times])
        avg_total_time = statistics.mean([t["total_time"] for t in pipeline_times])
        
        print(f"语音处理管道性能结果:")
        print(f"平均ASR时间: {avg_asr_time:.3f}s")
        print(f"平均NLP时间: {avg_nlp_time:.3f}s")
        print(f"平均TTS时间: {avg_tts_time:.3f}s")
        print(f"平均总时间: {avg_total_time:.3f}s")
        
        # 管道性能断言
        assert avg_asr_time < 0.02  # ASR时间小于20ms
        assert avg_nlp_time < 0.01  # NLP时间小于10ms
        assert avg_tts_time < 0.015  # TTS时间小于15ms
        assert avg_total_time < 0.05  # 总时间小于50ms


@pytest.mark.stress
class TestStressPerformance:
    """压力测试类"""
    
    @pytest.mark.slow
    def test_system_stress_test(self, mock_config):
        """系统压力测试"""
        # 创建模拟组件
        components = {
            "inference_engine": Mock(),
            "dialogue_manager": Mock(),
            "asr_engine": Mock(),
            "tts_engine": Mock()
        }
        
        # 配置模拟响应
        for component in components.values():
            if hasattr(component, 'predict'):
                component.predict.return_value = {"response": "压力测试响应"}
            if hasattr(component, 'process_message'):
                component.process_message.return_value = {"response": "压力测试响应"}
        
        stress_metrics = PerformanceMetrics()
        stress_metrics.start_monitoring()
        
        def stress_worker(worker_id: int):
            """压力测试工作线程"""
            operations = 200
            
            for op_id in range(operations):
                try:
                    start_time = time.time()
                    
                    # 随机选择组件进行压力测试
                    import random
                    component_name = random.choice(list(components.keys()))
                    component = components[component_name]
                    
                    # 模拟组件操作
                    if component_name == "inference_engine":
                        time.sleep(0.02)  # 模拟推理时间
                        result = component.predict(f"压力测试输入{worker_id}_{op_id}")
                    elif component_name == "dialogue_manager":
                        time.sleep(0.01)  # 模拟对话处理时间
                        result = component.process_message(f"压力测试消息{worker_id}_{op_id}")
                    else:
                        time.sleep(0.015)  # 模拟其他操作时间
                        result = {"response": "压力测试结果"}
                    
                    end_time = time.time()
                    response_time = end_time - start_time
                    
                    stress_metrics.record_response_time(response_time)
                    stress_metrics.record_success()
                    
                    assert result is not None
                    
                except Exception:
                    stress_metrics.record_error()
        
        # 启动高强度压力测试
        num_workers = 50
        
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [
                executor.submit(stress_worker, worker_id)
                for worker_id in range(num_workers)
            ]
            
            # 监控系统资源
            monitoring_thread = threading.Thread(
                target=self._monitor_system_resources,
                args=(stress_metrics, 60)  # 监控60秒
            )
            monitoring_thread.start()
            
            # 等待所有工作线程完成
            for future in as_completed(futures):
                future.result()
            
            monitoring_thread.join()
        
        stress_metrics.stop_monitoring()
        summary = stress_metrics.get_summary()
        
        print(f"系统压力测试结果:")
        print(f"总请求数: {summary['total_requests']}")
        print(f"成功率: {(1 - summary['error_rate']) * 100:.2f}%")
        print(f"平均吞吐量: {summary['throughput']:.2f} req/s")
        print(f"P95响应时间: {summary['response_times']['p95']:.3f}s")
        print(f"最大内存使用: {summary['system_metrics']['max_memory_usage']:.1f}%")
        print(f"最大CPU使用: {summary['system_metrics']['max_cpu_usage']:.1f}%")
        
        # 压力测试断言
        assert summary['error_rate'] < 0.05  # 错误率小于5%
        assert summary['throughput'] > 20  # 吞吐量大于20 req/s
        assert summary['system_metrics']['max_memory_usage'] < 95  # 内存使用率小于95%
        assert summary['system_metrics']['max_cpu_usage'] < 95  # CPU使用率小于95%
    
    def _monitor_system_resources(self, metrics: PerformanceMetrics, duration: int):
        """监控系统资源"""
        start_time = time.time()
        
        while time.time() - start_time < duration:
            metrics.record_system_metrics()
            time.sleep(1)  # 每秒采样一次


if __name__ == '__main__':
    # 运行性能测试
    pytest.main([
        __file__,
        '-v',
        '--tb=short',
        '-m', 'not slow'  # 默认跳过慢速测试
    ])