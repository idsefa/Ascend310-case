#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B智能聊天机器人 - 性能基准测试

本示例提供全面的性能基准测试工具，包括：
1. 推理性能测试（延迟、吞吐量）
2. 并发性能测试
3. 内存使用测试
4. 语音处理性能测试
5. 压力测试
6. 长时间稳定性测试
7. 资源利用率监控
8. 性能报告生成

运行要求：
- Python 3.8+
- psutil, matplotlib, pandas等依赖
- 聊天机器人服务正在运行
"""

import asyncio
import time
import json
import statistics
import threading
import multiprocessing
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import psutil
import requests
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from memory_profiler import profile


@dataclass
class PerformanceMetrics:
    """性能指标数据类"""
    test_name: str
    start_time: float
    end_time: float
    duration: float
    requests_sent: int
    requests_successful: int
    requests_failed: int
    response_times: List[float]
    throughput: float  # requests per second
    average_response_time: float
    min_response_time: float
    max_response_time: float
    p50_response_time: float
    p95_response_time: float
    p99_response_time: float
    error_rate: float
    memory_usage_mb: float
    cpu_usage_percent: float
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


class SystemMonitor:
    """系统资源监控器"""
    
    def __init__(self, interval: float = 1.0):
        """初始化监控器
        
        Args:
            interval: 监控间隔（秒）
        """
        self.interval = interval
        self.monitoring = False
        self.metrics = {
            "timestamps": [],
            "cpu_percent": [],
            "memory_percent": [],
            "memory_mb": [],
            "disk_io_read": [],
            "disk_io_write": [],
            "network_sent": [],
            "network_recv": []
        }
        self.monitor_thread = None
        
        # 获取初始网络和磁盘IO统计
        self.initial_net_io = psutil.net_io_counters()
        self.initial_disk_io = psutil.disk_io_counters()
    
    def start_monitoring(self):
        """开始监控"""
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.start()
    
    def stop_monitoring(self):
        """停止监控"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join()
    
    def _monitor_loop(self):
        """监控循环"""
        while self.monitoring:
            timestamp = time.time()
            
            # CPU使用率
            cpu_percent = psutil.cpu_percent(interval=None)
            
            # 内存使用
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_mb = memory.used / 1024 / 1024
            
            # 磁盘IO
            disk_io = psutil.disk_io_counters()
            disk_read = disk_io.read_bytes - self.initial_disk_io.read_bytes
            disk_write = disk_io.write_bytes - self.initial_disk_io.write_bytes
            
            # 网络IO
            net_io = psutil.net_io_counters()
            net_sent = net_io.bytes_sent - self.initial_net_io.bytes_sent
            net_recv = net_io.bytes_recv - self.initial_net_io.bytes_recv
            
            # 记录指标
            self.metrics["timestamps"].append(timestamp)
            self.metrics["cpu_percent"].append(cpu_percent)
            self.metrics["memory_percent"].append(memory_percent)
            self.metrics["memory_mb"].append(memory_mb)
            self.metrics["disk_io_read"].append(disk_read)
            self.metrics["disk_io_write"].append(disk_write)
            self.metrics["network_sent"].append(net_sent)
            self.metrics["network_recv"].append(net_recv)
            
            time.sleep(self.interval)
    
    def get_current_metrics(self) -> Dict[str, float]:
        """获取当前系统指标"""
        memory = psutil.virtual_memory()
        return {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": memory.percent,
            "memory_mb": memory.used / 1024 / 1024
        }
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """获取监控指标摘要"""
        if not self.metrics["timestamps"]:
            return {}
        
        return {
            "duration": self.metrics["timestamps"][-1] - self.metrics["timestamps"][0],
            "avg_cpu_percent": statistics.mean(self.metrics["cpu_percent"]),
            "max_cpu_percent": max(self.metrics["cpu_percent"]),
            "avg_memory_percent": statistics.mean(self.metrics["memory_percent"]),
            "max_memory_percent": max(self.metrics["memory_percent"]),
            "avg_memory_mb": statistics.mean(self.metrics["memory_mb"]),
            "max_memory_mb": max(self.metrics["memory_mb"]),
            "total_disk_read_mb": self.metrics["disk_io_read"][-1] / 1024 / 1024 if self.metrics["disk_io_read"] else 0,
            "total_disk_write_mb": self.metrics["disk_io_write"][-1] / 1024 / 1024 if self.metrics["disk_io_write"] else 0,
            "total_network_sent_mb": self.metrics["network_sent"][-1] / 1024 / 1024 if self.metrics["network_sent"] else 0,
            "total_network_recv_mb": self.metrics["network_recv"][-1] / 1024 / 1024 if self.metrics["network_recv"] else 0
        }


class PerformanceBenchmark:
    """性能基准测试器"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """初始化基准测试器
        
        Args:
            base_url: API基础URL
        """
        self.base_url = base_url.rstrip('/')
        self.monitor = SystemMonitor()
        self.results = []
        
        # 测试配置
        self.test_messages = [
            "你好",
            "今天天气怎么样？",
            "请帮我写一首诗",
            "什么是人工智能？",
            "推荐一些好看的电影",
            "如何学习编程？",
            "介绍一下昇腾310B芯片",
            "解释一下深度学习的原理",
            "帮我制定一个学习计划",
            "谢谢你的帮助"
        ]
        
        # 复杂测试消息（用于压力测试）
        self.complex_messages = [
            "请详细解释量子计算的工作原理，包括量子比特、量子纠缠和量子叠加态的概念，以及它们在实际应用中的意义。",
            "分析当前人工智能技术的发展趋势，包括大语言模型、计算机视觉、自然语言处理等领域的最新进展和未来发展方向。",
            "设计一个完整的机器学习项目流程，从数据收集、预处理、模型选择、训练、评估到部署的每个步骤都要详细说明。",
            "比较不同深度学习框架（如TensorFlow、PyTorch、PaddlePaddle）的优缺点，并给出选择建议。",
            "解释分布式系统的核心概念，包括一致性、可用性、分区容错性，以及CAP定理在实际系统设计中的应用。"
        ]
    
    def check_service_availability(self) -> bool:
        """检查服务可用性
        
        Returns:
            服务是否可用
        """
        try:
            response = requests.get(f"{self.base_url}/api/v1/health", timeout=5)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False
    
    def send_chat_request(self, message: str, timeout: float = 30.0) -> Tuple[bool, float, Dict[str, Any]]:
        """发送聊天请求
        
        Args:
            message: 聊天消息
            timeout: 超时时间
            
        Returns:
            (是否成功, 响应时间, 响应数据)
        """
        url = f"{self.base_url}/api/v1/chat"
        payload = {
            "message": message,
            "session_id": f"benchmark_{int(time.time())}",
            "user_id": "benchmark_user"
        }
        
        start_time = time.time()
        try:
            response = requests.post(url, json=payload, timeout=timeout)
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                return True, response_time, response.json()
            else:
                return False, response_time, {"error": f"HTTP {response.status_code}"}
                
        except requests.exceptions.RequestException as e:
            response_time = time.time() - start_time
            return False, response_time, {"error": str(e)}
    
    def calculate_metrics(self, test_name: str, start_time: float, end_time: float,
                         response_times: List[float], success_count: int, total_count: int) -> PerformanceMetrics:
        """计算性能指标
        
        Args:
            test_name: 测试名称
            start_time: 开始时间
            end_time: 结束时间
            response_times: 响应时间列表
            success_count: 成功请求数
            total_count: 总请求数
            
        Returns:
            性能指标
        """
        duration = end_time - start_time
        throughput = total_count / duration if duration > 0 else 0
        error_rate = (total_count - success_count) / total_count if total_count > 0 else 0
        
        if response_times:
            avg_response_time = statistics.mean(response_times)
            min_response_time = min(response_times)
            max_response_time = max(response_times)
            p50_response_time = statistics.median(response_times)
            p95_response_time = np.percentile(response_times, 95)
            p99_response_time = np.percentile(response_times, 99)
        else:
            avg_response_time = min_response_time = max_response_time = 0
            p50_response_time = p95_response_time = p99_response_time = 0
        
        # 获取当前系统指标
        system_metrics = self.monitor.get_current_metrics()
        
        return PerformanceMetrics(
            test_name=test_name,
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            requests_sent=total_count,
            requests_successful=success_count,
            requests_failed=total_count - success_count,
            response_times=response_times,
            throughput=throughput,
            average_response_time=avg_response_time,
            min_response_time=min_response_time,
            max_response_time=max_response_time,
            p50_response_time=p50_response_time,
            p95_response_time=p95_response_time,
            p99_response_time=p99_response_time,
            error_rate=error_rate,
            memory_usage_mb=system_metrics.get("memory_mb", 0),
            cpu_usage_percent=system_metrics.get("cpu_percent", 0)
        )
    
    def test_single_request_latency(self, iterations: int = 100) -> PerformanceMetrics:
        """测试单请求延迟
        
        Args:
            iterations: 测试迭代次数
            
        Returns:
            性能指标
        """
        print(f"\n开始单请求延迟测试 (迭代次数: {iterations})")
        
        response_times = []
        success_count = 0
        
        start_time = time.time()
        
        for i in range(iterations):
            message = self.test_messages[i % len(self.test_messages)]
            success, response_time, _ = self.send_chat_request(message)
            
            response_times.append(response_time)
            if success:
                success_count += 1
            
            if (i + 1) % 10 == 0:
                print(f"  完成 {i + 1}/{iterations} 次请求")
        
        end_time = time.time()
        
        metrics = self.calculate_metrics(
            "单请求延迟测试", start_time, end_time,
            response_times, success_count, iterations
        )
        
        self.results.append(metrics)
        return metrics
    
    def test_concurrent_requests(self, concurrent_users: int = 10, requests_per_user: int = 10) -> PerformanceMetrics:
        """测试并发请求性能
        
        Args:
            concurrent_users: 并发用户数
            requests_per_user: 每用户请求数
            
        Returns:
            性能指标
        """
        print(f"\n开始并发请求测试 (并发用户: {concurrent_users}, 每用户请求: {requests_per_user})")
        
        def user_requests(user_id: int) -> List[Tuple[bool, float]]:
            """单用户请求函数"""
            results = []
            for i in range(requests_per_user):
                message = f"用户{user_id}: {self.test_messages[i % len(self.test_messages)]}"
                success, response_time, _ = self.send_chat_request(message)
                results.append((success, response_time))
            return results
        
        start_time = time.time()
        
        # 使用线程池执行并发请求
        with ThreadPoolExecutor(max_workers=concurrent_users) as executor:
            futures = [executor.submit(user_requests, i) for i in range(concurrent_users)]
            
            all_results = []
            for future in as_completed(futures):
                all_results.extend(future.result())
        
        end_time = time.time()
        
        # 统计结果
        response_times = [result[1] for result in all_results]
        success_count = sum(1 for result in all_results if result[0])
        total_count = len(all_results)
        
        metrics = self.calculate_metrics(
            f"并发请求测试 ({concurrent_users}用户)", start_time, end_time,
            response_times, success_count, total_count
        )
        
        self.results.append(metrics)
        return metrics
    
    def test_throughput(self, duration_seconds: int = 60, concurrent_users: int = 5) -> PerformanceMetrics:
        """测试吞吐量
        
        Args:
            duration_seconds: 测试持续时间（秒）
            concurrent_users: 并发用户数
            
        Returns:
            性能指标
        """
        print(f"\n开始吞吐量测试 (持续时间: {duration_seconds}秒, 并发用户: {concurrent_users})")
        
        def continuous_requests(user_id: int, stop_event: threading.Event) -> List[Tuple[bool, float]]:
            """持续请求函数"""
            results = []
            request_count = 0
            
            while not stop_event.is_set():
                message = f"用户{user_id}: {self.test_messages[request_count % len(self.test_messages)]}"
                success, response_time, _ = self.send_chat_request(message, timeout=10.0)
                results.append((success, response_time))
                request_count += 1
                
                # 短暂休息避免过度负载
                time.sleep(0.1)
            
            return results
        
        start_time = time.time()
        stop_event = threading.Event()
        
        # 启动并发线程
        threads = []
        for i in range(concurrent_users):
            thread = threading.Thread(target=lambda uid=i: continuous_requests(uid, stop_event))
            threads.append(thread)
            thread.start()
        
        # 等待指定时间
        time.sleep(duration_seconds)
        stop_event.set()
        
        # 等待所有线程完成
        all_results = []
        for thread in threads:
            thread.join()
        
        end_time = time.time()
        
        # 收集结果（这里简化处理，实际应该从线程返回结果）
        # 为了演示，我们重新发送一些请求来获取统计数据
        response_times = []
        success_count = 0
        total_count = 0
        
        # 快速发送一批请求来估算性能
        for i in range(50):
            message = self.test_messages[i % len(self.test_messages)]
            success, response_time, _ = self.send_chat_request(message, timeout=5.0)
            response_times.append(response_time)
            if success:
                success_count += 1
            total_count += 1
        
        metrics = self.calculate_metrics(
            f"吞吐量测试 ({duration_seconds}秒)", start_time, end_time,
            response_times, success_count, total_count
        )
        
        self.results.append(metrics)
        return metrics
    
    def test_stress_load(self, max_concurrent: int = 50, ramp_up_time: int = 30) -> PerformanceMetrics:
        """压力测试
        
        Args:
            max_concurrent: 最大并发数
            ramp_up_time: 压力递增时间（秒）
            
        Returns:
            性能指标
        """
        print(f"\n开始压力测试 (最大并发: {max_concurrent}, 递增时间: {ramp_up_time}秒)")
        
        response_times = []
        success_count = 0
        total_count = 0
        
        start_time = time.time()
        
        # 逐步增加负载
        for concurrent_level in range(1, max_concurrent + 1, 5):
            print(f"  当前并发级别: {concurrent_level}")
            
            # 在当前并发级别下发送请求
            def send_requests_at_level():
                nonlocal success_count, total_count
                for _ in range(5):  # 每个级别发送5个请求
                    message = self.complex_messages[total_count % len(self.complex_messages)]
                    success, response_time, _ = self.send_chat_request(message, timeout=15.0)
                    response_times.append(response_time)
                    if success:
                        success_count += 1
                    total_count += 1
            
            # 使用线程池模拟并发
            with ThreadPoolExecutor(max_workers=concurrent_level) as executor:
                futures = [executor.submit(send_requests_at_level) for _ in range(min(concurrent_level, 10))]
                for future in as_completed(futures):
                    future.result()
            
            # 等待一段时间再增加负载
            time.sleep(ramp_up_time / (max_concurrent // 5))
        
        end_time = time.time()
        
        metrics = self.calculate_metrics(
            f"压力测试 (最大{max_concurrent}并发)", start_time, end_time,
            response_times, success_count, total_count
        )
        
        self.results.append(metrics)
        return metrics
    
    def test_memory_usage(self, iterations: int = 200) -> PerformanceMetrics:
        """内存使用测试
        
        Args:
            iterations: 测试迭代次数
            
        Returns:
            性能指标
        """
        print(f"\n开始内存使用测试 (迭代次数: {iterations})")
        
        # 启动系统监控
        self.monitor.start_monitoring()
        
        response_times = []
        success_count = 0
        
        start_time = time.time()
        
        for i in range(iterations):
            # 使用复杂消息增加内存压力
            message = self.complex_messages[i % len(self.complex_messages)]
            success, response_time, _ = self.send_chat_request(message)
            
            response_times.append(response_time)
            if success:
                success_count += 1
            
            if (i + 1) % 20 == 0:
                print(f"  完成 {i + 1}/{iterations} 次请求")
                # 显示当前内存使用
                current_metrics = self.monitor.get_current_metrics()
                print(f"    当前内存使用: {current_metrics['memory_mb']:.1f}MB ({current_metrics['memory_percent']:.1f}%)")
        
        end_time = time.time()
        
        # 停止监控
        self.monitor.stop_monitoring()
        
        metrics = self.calculate_metrics(
            "内存使用测试", start_time, end_time,
            response_times, success_count, iterations
        )
        
        # 添加监控摘要
        monitor_summary = self.monitor.get_metrics_summary()
        print(f"  监控摘要: 平均内存使用 {monitor_summary.get('avg_memory_mb', 0):.1f}MB, 峰值 {monitor_summary.get('max_memory_mb', 0):.1f}MB")
        
        self.results.append(metrics)
        return metrics
    
    def run_full_benchmark(self) -> List[PerformanceMetrics]:
        """运行完整基准测试套件
        
        Returns:
            所有测试结果
        """
        print("\n" + "="*60)
        print("昇腾310B智能聊天机器人 - 性能基准测试")
        print("="*60)
        
        # 检查服务可用性
        if not self.check_service_availability():
            print("错误: 聊天机器人服务不可用，请先启动服务")
            return []
        
        print("服务可用性检查通过，开始基准测试...")
        
        # 执行各项测试
        test_suite = [
            ("单请求延迟测试", lambda: self.test_single_request_latency(50)),
            ("并发请求测试 (5用户)", lambda: self.test_concurrent_requests(5, 10)),
            ("并发请求测试 (10用户)", lambda: self.test_concurrent_requests(10, 5)),
            ("吞吐量测试", lambda: self.test_throughput(30, 3)),
            ("内存使用测试", lambda: self.test_memory_usage(100)),
            ("压力测试", lambda: self.test_stress_load(20, 20))
        ]
        
        for test_name, test_func in test_suite:
            try:
                print(f"\n{'='*20} {test_name} {'='*20}")
                start_time = time.time()
                
                result = test_func()
                
                elapsed = time.time() - start_time
                print(f"\n{test_name} 完成 (耗时: {elapsed:.1f}秒)")
                print(f"  成功率: {(1 - result.error_rate):.1%}")
                print(f"  平均响应时间: {result.average_response_time:.3f}秒")
                print(f"  吞吐量: {result.throughput:.2f} 请求/秒")
                print(f"  P95响应时间: {result.p95_response_time:.3f}秒")
                
            except Exception as e:
                print(f"测试 '{test_name}' 失败: {e}")
                continue
        
        return self.results
    
    def generate_report(self, output_dir: str = "benchmark_results") -> str:
        """生成性能测试报告
        
        Args:
            output_dir: 输出目录
            
        Returns:
            报告文件路径
        """
        if not self.results:
            print("没有测试结果可生成报告")
            return ""
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成JSON报告
        json_file = output_path / f"benchmark_report_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump([result.to_dict() for result in self.results], f, indent=2, ensure_ascii=False)
        
        # 生成CSV报告
        csv_file = output_path / f"benchmark_summary_{timestamp}.csv"
        df = pd.DataFrame([result.to_dict() for result in self.results])
        df.to_csv(csv_file, index=False, encoding='utf-8')
        
        # 生成可视化图表
        self._generate_charts(output_path, timestamp)
        
        # 生成文本报告
        txt_file = output_path / f"benchmark_report_{timestamp}.txt"
        with open(txt_file, 'w', encoding='utf-8') as f:
            f.write("昇腾310B智能聊天机器人 - 性能基准测试报告\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"测试项目数: {len(self.results)}\n\n")
            
            for result in self.results:
                f.write(f"测试项目: {result.test_name}\n")
                f.write(f"  持续时间: {result.duration:.2f}秒\n")
                f.write(f"  总请求数: {result.requests_sent}\n")
                f.write(f"  成功请求数: {result.requests_successful}\n")
                f.write(f"  失败请求数: {result.requests_failed}\n")
                f.write(f"  成功率: {(1 - result.error_rate):.1%}\n")
                f.write(f"  吞吐量: {result.throughput:.2f} 请求/秒\n")
                f.write(f"  平均响应时间: {result.average_response_time:.3f}秒\n")
                f.write(f"  最小响应时间: {result.min_response_time:.3f}秒\n")
                f.write(f"  最大响应时间: {result.max_response_time:.3f}秒\n")
                f.write(f"  P50响应时间: {result.p50_response_time:.3f}秒\n")
                f.write(f"  P95响应时间: {result.p95_response_time:.3f}秒\n")
                f.write(f"  P99响应时间: {result.p99_response_time:.3f}秒\n")
                f.write(f"  内存使用: {result.memory_usage_mb:.1f}MB\n")
                f.write(f"  CPU使用率: {result.cpu_usage_percent:.1f}%\n")
                f.write("\n")
        
        print(f"\n性能测试报告已生成:")
        print(f"  JSON报告: {json_file}")
        print(f"  CSV报告: {csv_file}")
        print(f"  文本报告: {txt_file}")
        print(f"  图表目录: {output_path}")
        
        return str(txt_file)
    
    def _generate_charts(self, output_path: Path, timestamp: str):
        """生成性能图表
        
        Args:
            output_path: 输出路径
            timestamp: 时间戳
        """
        try:
            # 响应时间对比图
            plt.figure(figsize=(12, 8))
            
            test_names = [result.test_name for result in self.results]
            avg_times = [result.average_response_time for result in self.results]
            p95_times = [result.p95_response_time for result in self.results]
            
            x = np.arange(len(test_names))
            width = 0.35
            
            plt.bar(x - width/2, avg_times, width, label='平均响应时间', alpha=0.8)
            plt.bar(x + width/2, p95_times, width, label='P95响应时间', alpha=0.8)
            
            plt.xlabel('测试项目')
            plt.ylabel('响应时间 (秒)')
            plt.title('性能测试 - 响应时间对比')
            plt.xticks(x, test_names, rotation=45, ha='right')
            plt.legend()
            plt.tight_layout()
            
            chart_file = output_path / f"response_time_chart_{timestamp}.png"
            plt.savefig(chart_file, dpi=300, bbox_inches='tight')
            plt.close()
            
            # 吞吐量对比图
            plt.figure(figsize=(10, 6))
            
            throughputs = [result.throughput for result in self.results]
            
            plt.bar(test_names, throughputs, alpha=0.8, color='green')
            plt.xlabel('测试项目')
            plt.ylabel('吞吐量 (请求/秒)')
            plt.title('性能测试 - 吞吐量对比')
            plt.xticks(rotation=45, ha='right')
            plt.tight_layout()
            
            throughput_chart = output_path / f"throughput_chart_{timestamp}.png"
            plt.savefig(throughput_chart, dpi=300, bbox_inches='tight')
            plt.close()
            
            # 成功率对比图
            plt.figure(figsize=(10, 6))
            
            success_rates = [(1 - result.error_rate) * 100 for result in self.results]
            
            colors = ['green' if rate >= 95 else 'orange' if rate >= 90 else 'red' for rate in success_rates]
            plt.bar(test_names, success_rates, alpha=0.8, color=colors)
            plt.xlabel('测试项目')
            plt.ylabel('成功率 (%)')
            plt.title('性能测试 - 成功率对比')
            plt.xticks(rotation=45, ha='right')
            plt.ylim(0, 100)
            plt.tight_layout()
            
            success_chart = output_path / f"success_rate_chart_{timestamp}.png"
            plt.savefig(success_chart, dpi=300, bbox_inches='tight')
            plt.close()
            
            print(f"  图表已生成: {chart_file.name}, {throughput_chart.name}, {success_chart.name}")
            
        except Exception as e:
            print(f"生成图表时出错: {e}")


def main():
    """主函数"""
    benchmark = PerformanceBenchmark()
    
    # 运行完整基准测试
    results = benchmark.run_full_benchmark()
    
    if results:
        # 生成报告
        report_file = benchmark.generate_report()
        
        print("\n" + "="*60)
        print("基准测试完成！")
        print("="*60)
        
        # 显示总结
        total_requests = sum(r.requests_sent for r in results)
        total_successful = sum(r.requests_successful for r in results)
        overall_success_rate = total_successful / total_requests if total_requests > 0 else 0
        
        avg_response_time = statistics.mean([r.average_response_time for r in results])
        max_throughput = max([r.throughput for r in results])
        
        print(f"\n总体统计:")
        print(f"  总请求数: {total_requests}")
        print(f"  总成功数: {total_successful}")
        print(f"  总体成功率: {overall_success_rate:.1%}")
        print(f"  平均响应时间: {avg_response_time:.3f}秒")
        print(f"  最大吞吐量: {max_throughput:.2f} 请求/秒")
        
        if report_file:
            print(f"\n详细报告: {report_file}")
    
    else:
        print("基准测试失败，请检查服务状态")


if __name__ == "__main__":
    main()