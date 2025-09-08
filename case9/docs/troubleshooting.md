# 🔧 故障排除指南

本文档提供昇腾310B智能聊天机器人常见问题的诊断和解决方案。

## 📋 目录

- [系统启动问题](#系统启动问题)
- [推理性能问题](#推理性能问题)
- [语音处理问题](#语音处理问题)
- [网络连接问题](#网络连接问题)
- [数据库问题](#数据库问题)
- [内存和资源问题](#内存和资源问题)
- [日志分析](#日志分析)
- [性能调优](#性能调优)
- [常用诊断命令](#常用诊断命令)

## 🚀 系统启动问题

### 问题1: 服务启动失败

**症状**: 服务无法启动，出现端口占用错误

**原因分析**:
- 端口被其他进程占用
- 配置文件错误
- 权限不足

**解决方案**:

```bash
# 1. 检查端口占用
netstat -tulpn | grep :8000
lsof -i :8000

# 2. 杀死占用进程
kill -9 <PID>

# 3. 检查配置文件
python -c "import yaml; yaml.safe_load(open('config/config.yaml'))"

# 4. 检查权限
ls -la config/
chmod 644 config/config.yaml
```

### 问题2: 昇腾设备初始化失败

**症状**: 无法检测到昇腾310B设备

**原因分析**:
- 驱动未正确安装
- 设备权限问题
- 固件版本不兼容

**解决方案**:

```bash
# 1. 检查设备状态
npu-smi info

# 2. 检查驱动版本
cat /usr/local/Ascend/driver/version.info

# 3. 重启NPU服务
sudo systemctl restart ascend-hccl
sudo systemctl restart ascend-devmm

# 4. 检查设备权限
ls -la /dev/davinci*
sudo chmod 666 /dev/davinci*
```

### 问题3: 模型加载失败

**症状**: 模型文件无法加载或加载超时

**原因分析**:
- 模型文件损坏
- 内存不足
- 模型格式不兼容

**解决方案**:

```python
# 1. 验证模型文件
import os
import hashlib

def verify_model_file(model_path, expected_hash=None):
    """验证模型文件完整性"""
    if not os.path.exists(model_path):
        print(f"模型文件不存在: {model_path}")
        return False
    
    # 检查文件大小
    file_size = os.path.getsize(model_path)
    print(f"模型文件大小: {file_size / 1024 / 1024:.2f} MB")
    
    # 计算文件哈希
    if expected_hash:
        with open(model_path, 'rb') as f:
            file_hash = hashlib.md5(f.read()).hexdigest()
        if file_hash != expected_hash:
            print(f"模型文件哈希不匹配: {file_hash} != {expected_hash}")
            return False
    
    return True

# 2. 检查内存使用
import psutil

def check_memory_usage():
    """检查内存使用情况"""
    memory = psutil.virtual_memory()
    print(f"总内存: {memory.total / 1024**3:.2f} GB")
    print(f"可用内存: {memory.available / 1024**3:.2f} GB")
    print(f"内存使用率: {memory.percent}%")
    
    if memory.percent > 90:
        print("警告: 内存使用率过高")
        return False
    return True
```

## ⚡ 推理性能问题

### 问题1: 推理延迟过高

**症状**: 单次推理时间超过预期

**诊断步骤**:

```python
import time
import asyncio
from typing import List, Dict

class PerformanceDiagnostic:
    """性能诊断工具"""
    
    def __init__(self):
        self.metrics = []
    
    async def diagnose_inference_latency(self, inference_engine, test_inputs: List[str]):
        """诊断推理延迟"""
        print("开始推理延迟诊断...")
        
        latencies = []
        for i, input_text in enumerate(test_inputs):
            start_time = time.time()
            
            try:
                result = await inference_engine.predict(input_text)
                end_time = time.time()
                
                latency = (end_time - start_time) * 1000  # 转换为毫秒
                latencies.append(latency)
                
                print(f"测试 {i+1}: {latency:.2f}ms")
                
            except Exception as e:
                print(f"测试 {i+1} 失败: {str(e)}")
        
        # 统计分析
        if latencies:
            avg_latency = sum(latencies) / len(latencies)
            max_latency = max(latencies)
            min_latency = min(latencies)
            
            print(f"\n延迟统计:")
            print(f"平均延迟: {avg_latency:.2f}ms")
            print(f"最大延迟: {max_latency:.2f}ms")
            print(f"最小延迟: {min_latency:.2f}ms")
            
            # 性能建议
            if avg_latency > 500:
                print("\n性能建议:")
                print("- 检查模型大小和复杂度")
                print("- 启用模型量化")
                print("- 增加批处理大小")
                print("- 检查硬件资源使用")
    
    def diagnose_memory_usage(self):
        """诊断内存使用"""
        import psutil
        import GPUtil
        
        # CPU内存
        memory = psutil.virtual_memory()
        print(f"CPU内存使用: {memory.percent}%")
        
        # GPU内存（如果有）
        try:
            gpus = GPUtil.getGPUs()
            for gpu in gpus:
                print(f"GPU {gpu.id} 内存使用: {gpu.memoryUtil*100:.1f}%")
        except:
            pass
        
        # NPU内存（昇腾设备）
        try:
            import subprocess
            result = subprocess.run(['npu-smi', 'info'], capture_output=True, text=True)
            print("NPU状态:")
            print(result.stdout)
        except:
            print("无法获取NPU状态")
    
    def diagnose_bottlenecks(self):
        """诊断性能瓶颈"""
        import threading
        import queue
        
        bottlenecks = []
        
        # 检查CPU使用率
        cpu_percent = psutil.cpu_percent(interval=1)
        if cpu_percent > 80:
            bottlenecks.append(f"CPU使用率过高: {cpu_percent}%")
        
        # 检查磁盘I/O
        disk_io = psutil.disk_io_counters()
        if disk_io:
            io_util = (disk_io.read_time + disk_io.write_time) / 1000  # 转换为秒
            if io_util > 0.8:
                bottlenecks.append(f"磁盘I/O繁忙: {io_util:.2f}s")
        
        # 检查网络延迟
        import ping3
        try:
            ping_time = ping3.ping('localhost')
            if ping_time and ping_time > 0.1:
                bottlenecks.append(f"网络延迟过高: {ping_time*1000:.2f}ms")
        except:
            pass
        
        if bottlenecks:
            print("发现性能瓶颈:")
            for bottleneck in bottlenecks:
                print(f"- {bottleneck}")
        else:
            print("未发现明显性能瓶颈")
```

### 问题2: 批处理性能不佳

**症状**: 批处理吞吐量低于预期

**解决方案**:

```python
class BatchOptimizer:
    """批处理优化器"""
    
    def __init__(self):
        self.optimal_batch_size = None
    
    async def find_optimal_batch_size(self, inference_engine, test_data: List[str]):
        """寻找最优批处理大小"""
        batch_sizes = [1, 2, 4, 8, 16, 32, 64]
        results = {}
        
        for batch_size in batch_sizes:
            print(f"测试批处理大小: {batch_size}")
            
            # 准备批处理数据
            batches = [test_data[i:i+batch_size] for i in range(0, len(test_data), batch_size)]
            
            start_time = time.time()
            total_processed = 0
            
            try:
                for batch in batches[:10]:  # 只测试前10个批次
                    await inference_engine.batch_predict(batch)
                    total_processed += len(batch)
                
                end_time = time.time()
                throughput = total_processed / (end_time - start_time)
                results[batch_size] = throughput
                
                print(f"吞吐量: {throughput:.2f} 请求/秒")
                
            except Exception as e:
                print(f"批处理大小 {batch_size} 测试失败: {str(e)}")
                results[batch_size] = 0
        
        # 找到最优批处理大小
        if results:
            optimal_size = max(results, key=results.get)
            self.optimal_batch_size = optimal_size
            print(f"\n推荐批处理大小: {optimal_size}")
            print(f"最大吞吐量: {results[optimal_size]:.2f} 请求/秒")
        
        return results
```

## 🎤 语音处理问题

### 问题1: ASR识别准确率低

**症状**: 语音转文字准确率不理想

**诊断和解决**:

```python
class ASRDiagnostic:
    """ASR诊断工具"""
    
    def diagnose_audio_quality(self, audio_file: str):
        """诊断音频质量"""
        import librosa
        import numpy as np
        
        # 加载音频
        y, sr = librosa.load(audio_file)
        
        # 检查采样率
        print(f"采样率: {sr} Hz")
        if sr != 16000:
            print("警告: 推荐使用16kHz采样率")
        
        # 检查音频长度
        duration = len(y) / sr
        print(f"音频长度: {duration:.2f} 秒")
        
        # 检查音量
        rms = np.sqrt(np.mean(y**2))
        print(f"RMS音量: {rms:.4f}")
        if rms < 0.01:
            print("警告: 音频音量过低")
        elif rms > 0.5:
            print("警告: 音频音量过高")
        
        # 检查噪声水平
        # 假设前0.5秒为静音段
        noise_segment = y[:int(0.5 * sr)]
        noise_level = np.std(noise_segment)
        print(f"噪声水平: {noise_level:.4f}")
        if noise_level > 0.05:
            print("警告: 背景噪声过高")
        
        # 检查频谱
        fft = np.fft.fft(y)
        freqs = np.fft.fftfreq(len(fft), 1/sr)
        magnitude = np.abs(fft)
        
        # 检查主要频率范围
        speech_range = (freqs >= 300) & (freqs <= 3400)
        speech_energy = np.sum(magnitude[speech_range])
        total_energy = np.sum(magnitude)
        speech_ratio = speech_energy / total_energy
        
        print(f"语音频段能量比: {speech_ratio:.2f}")
        if speech_ratio < 0.6:
            print("警告: 语音频段能量比过低")
    
    def preprocess_audio(self, audio_file: str, output_file: str):
        """音频预处理"""
        import librosa
        import soundfile as sf
        
        # 加载音频
        y, sr = librosa.load(audio_file)
        
        # 重采样到16kHz
        if sr != 16000:
            y = librosa.resample(y, orig_sr=sr, target_sr=16000)
            sr = 16000
        
        # 音量归一化
        y = librosa.util.normalize(y)
        
        # 降噪（简单的高通滤波）
        from scipy import signal
        b, a = signal.butter(5, 300, btype='high', fs=sr)
        y = signal.filtfilt(b, a, y)
        
        # 保存处理后的音频
        sf.write(output_file, y, sr)
        print(f"预处理完成，保存到: {output_file}")
```

### 问题2: TTS合成质量差

**症状**: 合成语音不自然或有杂音

**解决方案**:

```python
class TTSDiagnostic:
    """TTS诊断工具"""
    
    def analyze_synthesis_quality(self, text: str, audio_file: str):
        """分析合成质量"""
        import librosa
        import numpy as np
        
        # 加载合成音频
        y, sr = librosa.load(audio_file)
        
        # 检查音频特征
        print("TTS质量分析:")
        
        # 1. 音调变化
        pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
        pitch_values = []
        for t in range(pitches.shape[1]):
            index = magnitudes[:, t].argmax()
            pitch = pitches[index, t]
            if pitch > 0:
                pitch_values.append(pitch)
        
        if pitch_values:
            pitch_std = np.std(pitch_values)
            print(f"音调变化标准差: {pitch_std:.2f}")
            if pitch_std < 10:
                print("建议: 增加音调变化以提高自然度")
        
        # 2. 语速分析
        duration = len(y) / sr
        char_count = len(text)
        speech_rate = char_count / duration
        print(f"语速: {speech_rate:.1f} 字符/秒")
        
        if speech_rate > 8:
            print("建议: 降低语速")
        elif speech_rate < 3:
            print("建议: 提高语速")
        
        # 3. 音频质量
        rms = np.sqrt(np.mean(y**2))
        print(f"音频RMS: {rms:.4f}")
        
        # 检查削波
        clipping_ratio = np.sum(np.abs(y) > 0.95) / len(y)
        if clipping_ratio > 0.01:
            print(f"警告: 检测到音频削波 ({clipping_ratio*100:.2f}%)")
    
    def optimize_tts_parameters(self, tts_engine):
        """优化TTS参数"""
        test_texts = [
            "这是一个测试句子。",
            "今天天气很好，适合出门散步。",
            "人工智能技术正在快速发展。"
        ]
        
        # 测试不同参数组合
        speed_values = [0.8, 1.0, 1.2]
        pitch_values = [0.9, 1.0, 1.1]
        
        best_score = 0
        best_params = {}
        
        for speed in speed_values:
            for pitch in pitch_values:
                print(f"测试参数: 语速={speed}, 音调={pitch}")
                
                # 这里应该调用实际的TTS引擎
                # score = evaluate_synthesis_quality(tts_engine, test_texts, speed, pitch)
                # if score > best_score:
                #     best_score = score
                #     best_params = {'speed': speed, 'pitch': pitch}
        
        print(f"推荐参数: {best_params}")
```

## 🌐 网络连接问题

### 问题1: API响应超时

**症状**: 客户端请求超时

**诊断步骤**:

```bash
# 1. 检查服务状态
curl -I http://localhost:8000/health

# 2. 检查网络连接
ping localhost
telnet localhost 8000

# 3. 检查防火墙
sudo ufw status
sudo iptables -L

# 4. 检查服务日志
tail -f logs/app.log
journalctl -u chatbot-service -f
```

**解决方案**:

```python
class NetworkDiagnostic:
    """网络诊断工具"""
    
    async def test_api_endpoints(self, base_url: str):
        """测试API端点"""
        import aiohttp
        import asyncio
        
        endpoints = [
            '/health',
            '/api/v1/chat',
            '/api/v1/sessions',
            '/ws/chat'
        ]
        
        async with aiohttp.ClientSession() as session:
            for endpoint in endpoints:
                url = f"{base_url}{endpoint}"
                try:
                    start_time = time.time()
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                        end_time = time.time()
                        latency = (end_time - start_time) * 1000
                        
                        print(f"{endpoint}: {response.status} ({latency:.2f}ms)")
                        
                except asyncio.TimeoutError:
                    print(f"{endpoint}: 超时")
                except Exception as e:
                    print(f"{endpoint}: 错误 - {str(e)}")
    
    def test_websocket_connection(self, ws_url: str):
        """测试WebSocket连接"""
        import websockets
        import asyncio
        
        async def test_ws():
            try:
                async with websockets.connect(ws_url) as websocket:
                    print("WebSocket连接成功")
                    
                    # 发送测试消息
                    test_message = {"type": "ping", "data": "test"}
                    await websocket.send(json.dumps(test_message))
                    
                    # 等待响应
                    response = await asyncio.wait_for(websocket.recv(), timeout=5)
                    print(f"收到响应: {response}")
                    
            except Exception as e:
                print(f"WebSocket连接失败: {str(e)}")
        
        asyncio.run(test_ws())
```

### 问题2: 高并发下连接失败

**症状**: 并发用户增加时连接失败率上升

**解决方案**:

```python
class ConcurrencyDiagnostic:
    """并发诊断工具"""
    
    async def stress_test(self, base_url: str, concurrent_users: int = 100):
        """压力测试"""
        import aiohttp
        import asyncio
        from collections import defaultdict
        
        results = defaultdict(int)
        
        async def make_request(session, user_id):
            """发送单个请求"""
            try:
                async with session.post(
                    f"{base_url}/api/v1/chat",
                    json={"message": f"测试消息来自用户{user_id}"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    results[response.status] += 1
                    return response.status
            except asyncio.TimeoutError:
                results['timeout'] += 1
                return 'timeout'
            except Exception as e:
                results['error'] += 1
                return 'error'
        
        # 创建连接池
        connector = aiohttp.TCPConnector(
            limit=concurrent_users * 2,
            limit_per_host=concurrent_users,
            ttl_dns_cache=300,
            use_dns_cache=True
        )
        
        async with aiohttp.ClientSession(connector=connector) as session:
            # 创建并发任务
            tasks = []
            for i in range(concurrent_users):
                task = asyncio.create_task(make_request(session, i))
                tasks.append(task)
            
            print(f"开始压力测试，并发用户数: {concurrent_users}")
            start_time = time.time()
            
            # 等待所有任务完成
            await asyncio.gather(*tasks)
            
            end_time = time.time()
            total_time = end_time - start_time
            
            # 统计结果
            print(f"\n压力测试结果:")
            print(f"总耗时: {total_time:.2f}秒")
            print(f"平均QPS: {concurrent_users/total_time:.2f}")
            
            for status, count in results.items():
                percentage = (count / concurrent_users) * 100
                print(f"{status}: {count} ({percentage:.1f}%)")
            
            # 成功率
            success_count = results.get(200, 0)
            success_rate = (success_count / concurrent_users) * 100
            print(f"成功率: {success_rate:.1f}%")
            
            if success_rate < 95:
                print("\n建议:")
                print("- 增加服务器资源")
                print("- 优化数据库连接池")
                print("- 启用负载均衡")
                print("- 增加缓存")
```

## 🗄️ 数据库问题

### 问题1: 数据库连接超时

**症状**: 数据库操作频繁超时

**诊断和解决**:

```python
class DatabaseDiagnostic:
    """数据库诊断工具"""
    
    async def diagnose_connection_pool(self, db_pool):
        """诊断连接池状态"""
        print("数据库连接池诊断:")
        print(f"最大连接数: {db_pool.get_max_size()}")
        print(f"当前连接数: {db_pool.get_size()}")
        print(f"空闲连接数: {db_pool.get_idle_size()}")
        
        # 检查连接池是否耗尽
        if db_pool.get_idle_size() == 0:
            print("警告: 连接池可能耗尽")
            print("建议: 增加连接池大小或优化查询")
    
    async def test_query_performance(self, db_pool):
        """测试查询性能"""
        test_queries = [
            "SELECT 1",
            "SELECT COUNT(*) FROM sessions",
            "SELECT * FROM messages ORDER BY created_at DESC LIMIT 10"
        ]
        
        for query in test_queries:
            start_time = time.time()
            try:
                async with db_pool.acquire() as conn:
                    result = await conn.fetch(query)
                    end_time = time.time()
                    query_time = (end_time - start_time) * 1000
                    
                    print(f"查询: {query[:50]}...")
                    print(f"耗时: {query_time:.2f}ms")
                    print(f"结果数: {len(result)}")
                    print()
                    
            except Exception as e:
                print(f"查询失败: {query}")
                print(f"错误: {str(e)}")
                print()
    
    async def analyze_slow_queries(self, db_pool):
        """分析慢查询"""
        # PostgreSQL慢查询分析
        slow_query_sql = """
        SELECT query, mean_time, calls, total_time
        FROM pg_stat_statements
        WHERE mean_time > 100
        ORDER BY mean_time DESC
        LIMIT 10;
        """
        
        try:
            async with db_pool.acquire() as conn:
                slow_queries = await conn.fetch(slow_query_sql)
                
                if slow_queries:
                    print("慢查询分析:")
                    for query in slow_queries:
                        print(f"查询: {query['query'][:100]}...")
                        print(f"平均耗时: {query['mean_time']:.2f}ms")
                        print(f"调用次数: {query['calls']}")
                        print(f"总耗时: {query['total_time']:.2f}ms")
                        print("-" * 50)
                else:
                    print("未发现慢查询")
                    
        except Exception as e:
            print(f"慢查询分析失败: {str(e)}")
```

### 问题2: 数据库锁等待

**症状**: 数据库操作出现锁等待

**解决方案**:

```sql
-- 查看当前锁状态
SELECT 
    blocked_locks.pid AS blocked_pid,
    blocked_activity.usename AS blocked_user,
    blocking_locks.pid AS blocking_pid,
    blocking_activity.usename AS blocking_user,
    blocked_activity.query AS blocked_statement,
    blocking_activity.query AS current_statement_in_blocking_process
FROM pg_catalog.pg_locks blocked_locks
JOIN pg_catalog.pg_stat_activity blocked_activity ON blocked_activity.pid = blocked_locks.pid
JOIN pg_catalog.pg_locks blocking_locks ON blocking_locks.locktype = blocked_locks.locktype
AND blocking_locks.DATABASE IS NOT DISTINCT FROM blocked_locks.DATABASE
AND blocking_locks.relation IS NOT DISTINCT FROM blocked_locks.relation
AND blocking_locks.page IS NOT DISTINCT FROM blocked_locks.page
AND blocking_locks.tuple IS NOT DISTINCT FROM blocked_locks.tuple
AND blocking_locks.virtualxid IS NOT DISTINCT FROM blocked_locks.virtualxid
AND blocking_locks.transactionid IS NOT DISTINCT FROM blocked_locks.transactionid
AND blocking_locks.classid IS NOT DISTINCT FROM blocked_locks.classid
AND blocking_locks.objid IS NOT DISTINCT FROM blocked_locks.objid
AND blocking_locks.objsubid IS NOT DISTINCT FROM blocked_locks.objsubid
AND blocking_locks.pid != blocked_locks.pid
JOIN pg_catalog.pg_stat_activity blocking_activity ON blocking_activity.pid = blocking_locks.pid
WHERE NOT blocked_locks.GRANTED;

-- 查看长时间运行的事务
SELECT 
    pid,
    now() - pg_stat_activity.query_start AS duration,
    query 
FROM pg_stat_activity 
WHERE (now() - pg_stat_activity.query_start) > interval '5 minutes';
```

## 💾 内存和资源问题

### 问题1: 内存泄漏

**症状**: 系统内存使用持续增长

**诊断工具**:

```python
import tracemalloc
import gc
import psutil
import os

class MemoryDiagnostic:
    """内存诊断工具"""
    
    def __init__(self):
        self.snapshots = []
        tracemalloc.start()
    
    def take_snapshot(self, label: str = None):
        """拍摄内存快照"""
        snapshot = tracemalloc.take_snapshot()
        self.snapshots.append((label or f"snapshot_{len(self.snapshots)}", snapshot))
        print(f"内存快照已保存: {label}")
    
    def compare_snapshots(self, snapshot1_idx: int = 0, snapshot2_idx: int = -1):
        """比较内存快照"""
        if len(self.snapshots) < 2:
            print("需要至少两个快照进行比较")
            return
        
        label1, snapshot1 = self.snapshots[snapshot1_idx]
        label2, snapshot2 = self.snapshots[snapshot2_idx]
        
        top_stats = snapshot2.compare_to(snapshot1, 'lineno')
        
        print(f"\n内存变化对比 ({label1} -> {label2}):")
        print("Top 10 differences:")
        
        for index, stat in enumerate(top_stats[:10], 1):
            print(f"{index}. {stat}")
    
    def analyze_current_memory(self):
        """分析当前内存使用"""
        # 系统内存
        process = psutil.Process(os.getpid())
        memory_info = process.memory_info()
        
        print(f"当前进程内存使用:")
        print(f"RSS: {memory_info.rss / 1024 / 1024:.2f} MB")
        print(f"VMS: {memory_info.vms / 1024 / 1024:.2f} MB")
        
        # Python对象统计
        print(f"\nPython对象统计:")
        for obj_type, count in sorted(gc.get_stats(), key=lambda x: x['collections'], reverse=True):
            print(f"Generation {obj_type}: {count} collections")
        
        # 垃圾回收统计
        collected = gc.collect()
        print(f"\n垃圾回收清理对象数: {collected}")
        
        # 内存使用Top统计
        snapshot = tracemalloc.take_snapshot()
        top_stats = snapshot.statistics('lineno')
        
        print(f"\n内存使用Top 10:")
        for index, stat in enumerate(top_stats[:10], 1):
            print(f"{index}. {stat}")
    
    def monitor_memory_growth(self, duration: int = 300):
        """监控内存增长"""
        import time
        
        print(f"开始监控内存增长，持续{duration}秒...")
        
        start_memory = psutil.Process(os.getpid()).memory_info().rss
        start_time = time.time()
        
        while time.time() - start_time < duration:
            current_memory = psutil.Process(os.getpid()).memory_info().rss
            growth = (current_memory - start_memory) / 1024 / 1024
            
            print(f"内存增长: {growth:.2f} MB")
            
            if growth > 100:  # 增长超过100MB
                print("警告: 检测到异常内存增长")
                self.take_snapshot(f"high_growth_{time.time()}")
            
            time.sleep(10)
```

### 问题2: GPU/NPU资源不足

**症状**: 推理任务因资源不足失败

**解决方案**:

```python
class ResourceMonitor:
    """资源监控器"""
    
    def monitor_npu_usage(self):
        """监控NPU使用情况"""
        import subprocess
        import json
        
        try:
            # 获取NPU状态
            result = subprocess.run(
                ['npu-smi', 'info', '-t', 'board', '-f', 'json'],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                npu_info = json.loads(result.stdout)
                
                for device in npu_info.get('devices', []):
                    device_id = device.get('device_id')
                    memory_used = device.get('memory_used', 0)
                    memory_total = device.get('memory_total', 1)
                    utilization = device.get('utilization', 0)
                    
                    memory_usage = (memory_used / memory_total) * 100
                    
                    print(f"NPU {device_id}:")
                    print(f"  内存使用: {memory_usage:.1f}% ({memory_used}MB/{memory_total}MB)")
                    print(f"  利用率: {utilization}%")
                    
                    if memory_usage > 90:
                        print(f"  警告: NPU {device_id} 内存使用率过高")
                    
                    if utilization > 95:
                        print(f"  警告: NPU {device_id} 利用率过高")
            
        except Exception as e:
            print(f"获取NPU状态失败: {str(e)}")
    
    def optimize_resource_allocation(self):
        """优化资源分配"""
        recommendations = []
        
        # 检查系统资源
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        
        if cpu_percent > 80:
            recommendations.append("CPU使用率过高，建议减少并发任务")
        
        if memory.percent > 85:
            recommendations.append("内存使用率过高，建议增加内存或优化内存使用")
        
        # 检查磁盘空间
        disk = psutil.disk_usage('/')
        if disk.percent > 90:
            recommendations.append("磁盘空间不足，建议清理日志和临时文件")
        
        if recommendations:
            print("资源优化建议:")
            for rec in recommendations:
                print(f"- {rec}")
        else:
            print("系统资源使用正常")
```

## 📊 日志分析

### 日志分析工具

```python
import re
from collections import defaultdict, Counter
from datetime import datetime, timedelta

class LogAnalyzer:
    """日志分析器"""
    
    def __init__(self, log_file: str):
        self.log_file = log_file
        self.error_patterns = {
            'connection_error': r'Connection.*error|Failed to connect',
            'timeout_error': r'timeout|timed out',
            'memory_error': r'OutOfMemory|MemoryError',
            'inference_error': r'inference.*failed|model.*error',
            'database_error': r'database.*error|SQL.*error'
        }
    
    def analyze_errors(self, hours: int = 24):
        """分析错误日志"""
        error_counts = defaultdict(int)
        error_details = defaultdict(list)
        
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        with open(self.log_file, 'r', encoding='utf-8') as f:
            for line in f:
                # 解析时间戳
                timestamp_match = re.search(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})', line)
                if timestamp_match:
                    try:
                        log_time = datetime.fromisoformat(timestamp_match.group(1))
                        if log_time < cutoff_time:
                            continue
                    except:
                        continue
                
                # 检查错误模式
                for error_type, pattern in self.error_patterns.items():
                    if re.search(pattern, line, re.IGNORECASE):
                        error_counts[error_type] += 1
                        error_details[error_type].append(line.strip())
        
        print(f"过去{hours}小时错误统计:")
        for error_type, count in error_counts.items():
            print(f"{error_type}: {count}次")
            
            # 显示最近的几个错误示例
            if error_details[error_type]:
                print("  最近错误示例:")
                for detail in error_details[error_type][-3:]:
                    print(f"    {detail}")
                print()
    
    def analyze_performance(self):
        """分析性能日志"""
        response_times = []
        request_counts = Counter()
        
        # 匹配响应时间日志
        time_pattern = r'processing_time_ms["\s]*[:=]["\s]*(\d+)'
        endpoint_pattern = r'endpoint["\s]*[:=]["\s]*([^"\s,]+)'
        
        with open(self.log_file, 'r', encoding='utf-8') as f:
            for line in f:
                # 提取响应时间
                time_match = re.search(time_pattern, line)
                if time_match:
                    response_time = int(time_match.group(1))
                    response_times.append(response_time)
                
                # 提取端点信息
                endpoint_match = re.search(endpoint_pattern, line)
                if endpoint_match:
                    endpoint = endpoint_match.group(1)
                    request_counts[endpoint] += 1
        
        if response_times:
            avg_time = sum(response_times) / len(response_times)
            max_time = max(response_times)
            min_time = min(response_times)
            
            # 计算百分位数
            sorted_times = sorted(response_times)
            p95_time = sorted_times[int(len(sorted_times) * 0.95)]
            p99_time = sorted_times[int(len(sorted_times) * 0.99)]
            
            print("性能统计:")
            print(f"平均响应时间: {avg_time:.2f}ms")
            print(f"最大响应时间: {max_time}ms")
            print(f"最小响应时间: {min_time}ms")
            print(f"P95响应时间: {p95_time}ms")
            print(f"P99响应时间: {p99_time}ms")
            print(f"总请求数: {len(response_times)}")
            
            # 慢请求分析
            slow_requests = [t for t in response_times if t > 1000]
            if slow_requests:
                print(f"慢请求(>1s): {len(slow_requests)}个 ({len(slow_requests)/len(response_times)*100:.1f}%)")
        
        if request_counts:
            print("\n热门端点:")
            for endpoint, count in request_counts.most_common(10):
                print(f"{endpoint}: {count}次")
    
    def generate_report(self):
        """生成分析报告"""
        print("=" * 50)
        print("日志分析报告")
        print("=" * 50)
        
        self.analyze_errors()
        print()
        self.analyze_performance()
        
        # 生成建议
        print("\n优化建议:")
        print("- 定期清理日志文件")
        print("- 监控错误率趋势")
        print("- 优化慢请求端点")
        print("- 设置自动告警")
```

## ⚡ 性能调优

### 系统级优化

```bash
# 1. 系统参数优化
# 编辑 /etc/sysctl.conf
net.core.somaxconn = 65535
net.core.netdev_max_backlog = 5000
net.ipv4.tcp_max_syn_backlog = 65535
net.ipv4.tcp_fin_timeout = 30
net.ipv4.tcp_keepalive_time = 1200
net.ipv4.tcp_max_tw_buckets = 5000

# 应用配置
sudo sysctl -p

# 2. 文件描述符限制
# 编辑 /etc/security/limits.conf
* soft nofile 65535
* hard nofile 65535

# 3. 进程优先级调整
sudo renice -10 $(pgrep -f "chatbot")
```

### 应用级优化

```python
class PerformanceOptimizer:
    """性能优化器"""
    
    def optimize_async_settings(self):
        """优化异步设置"""
        import asyncio
        import uvloop
        
        # 使用uvloop提高性能
        asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())
        
        # 调整事件循环参数
        loop = asyncio.get_event_loop()
        loop.set_debug(False)  # 生产环境关闭调试
        
        print("异步设置已优化")
    
    def optimize_database_pool(self, db_config: dict):
        """优化数据库连接池"""
        optimized_config = db_config.copy()
        
        # 根据系统资源调整连接池大小
        cpu_count = psutil.cpu_count()
        memory_gb = psutil.virtual_memory().total / (1024**3)
        
        # 连接池大小建议
        min_size = max(5, cpu_count)
        max_size = min(50, cpu_count * 4, int(memory_gb * 2))
        
        optimized_config.update({
            'min_size': min_size,
            'max_size': max_size,
            'command_timeout': 60,
            'server_settings': {
                'jit': 'off',  # 关闭JIT以减少延迟
                'application_name': 'chatbot'
            }
        })
        
        print(f"数据库连接池优化: min_size={min_size}, max_size={max_size}")
        return optimized_config
    
    def optimize_cache_settings(self, redis_config: dict):
        """优化缓存设置"""
        optimized_config = redis_config.copy()
        
        optimized_config.update({
            'socket_keepalive': True,
            'socket_keepalive_options': {
                'TCP_KEEPIDLE': 1,
                'TCP_KEEPINTVL': 3,
                'TCP_KEEPCNT': 5
            },
            'retry_on_timeout': True,
            'health_check_interval': 30
        })
        
        print("Redis缓存设置已优化")
        return optimized_config
```

## 🔧 常用诊断命令

### 系统监控命令

```bash
# 1. 系统资源监控
top -p $(pgrep -f chatbot)
htop
iotop
iftop

# 2. 内存分析
free -h
cat /proc/meminfo
pmap $(pgrep -f chatbot)

# 3. 网络连接
netstat -tulpn | grep :8000
ss -tulpn | grep :8000
lsof -i :8000

# 4. 磁盘使用
df -h
du -sh /var/log/chatbot/
iostat -x 1

# 5. 进程信息
ps aux | grep chatbot
pstree -p $(pgrep -f chatbot)
strace -p $(pgrep -f chatbot)
```

### NPU专用命令

```bash
# 1. NPU设备信息
npu-smi info
npu-smi info -t board
npu-smi info -t chip

# 2. NPU监控
npu-smi info -l
watch -n 1 'npu-smi info'

# 3. NPU进程
npu-smi info -t process
npu-smi info -t memory

# 4. NPU日志
journalctl -u ascend-hccl
tail -f /var/log/ascend/slog/host-0/ascend_runtime.log
```

### 应用诊断命令

```bash
# 1. 服务状态
systemctl status chatbot-service
journalctl -u chatbot-service -f

# 2. 日志分析
tail -f logs/app.log
grep -i error logs/app.log | tail -20
grep -i "response_time" logs/app.log | awk '{print $NF}' | sort -n

# 3. API测试
curl -X GET http://localhost:8000/health
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "测试消息"}'

# 4. 数据库连接
psql -h localhost -U chatbot_user -d chatbot_db -c "SELECT COUNT(*) FROM sessions;"
psql -h localhost -U chatbot_user -d chatbot_db -c "SELECT * FROM pg_stat_activity;"
```

## 📞 获取技术支持

如果以上解决方案无法解决您的问题，请联系技术支持：

### 支持渠道

- **邮箱**: support@chatbot.com
- **技术论坛**: https://forum.chatbot.com
- **GitHub Issues**: https://github.com/chatbot/ascend310b-chatbot/issues
- **在线文档**: https://docs.chatbot.com

### 提交问题时请包含

1. **系统信息**:
   - 操作系统版本
   - Python版本
   - 昇腾驱动版本
   - 硬件配置

2. **错误信息**:
   - 完整的错误日志
   - 错误发生的时间
   - 复现步骤

3. **环境配置**:
   - 配置文件内容
   - 环境变量设置
   - 依赖包版本

4. **诊断信息**:
   - 系统资源使用情况
   - 网络连接状态
   - 数据库连接状态

---

*本文档持续更新，最后更新时间: 2023-12-01*