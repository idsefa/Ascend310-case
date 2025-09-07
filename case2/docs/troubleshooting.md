# 故障排除指南

本指南帮助您诊断和解决昇腾310B实时目标跟踪系统的常见问题。

## 快速诊断

### 系统健康检查

运行系统诊断脚本：

```bash
# 快速健康检查
python tools/health_check.py

# 详细诊断
python tools/health_check.py --verbose --output-report

# 检查特定组件
python tools/health_check.py --component ascend
python tools/health_check.py --component detection
python tools/health_check.py --component tracking
```

### 日志分析

```bash
# 查看最新错误日志
tail -f logs/error.log

# 搜索特定错误
grep -i "error\|exception\|failed" logs/app.log

# 分析性能日志
python tools/log_analyzer.py logs/performance.log
```

## 常见问题分类

### 1. 安装和环境问题

#### 问题：昇腾驱动安装失败

**症状**：
```
Error: Cannot find Ascend driver
ModuleNotFoundError: No module named 'acl'
```

**解决方案**：

1. **检查驱动版本兼容性**：
   ```bash
   # 检查当前驱动版本
   npu-smi info
   
   # 检查支持的版本
   cat /usr/local/Ascend/driver/version.info
   ```

2. **重新安装驱动**：
   ```bash
   # 卸载旧驱动
   sudo /usr/local/Ascend/driver/tools/uninstall.sh
   
   # 安装新驱动
   sudo chmod +x Ascend-hdk-310b-npu-driver_*.run
   sudo ./Ascend-hdk-310b-npu-driver_*.run --full
   ```

3. **设置环境变量**：
   ```bash
   export LD_LIBRARY_PATH=/usr/local/Ascend/driver/lib64:$LD_LIBRARY_PATH
   export PYTHONPATH=/usr/local/Ascend/ascend-toolkit/latest/python/site-packages:$PYTHONPATH
   ```

#### 问题：Python依赖冲突

**症状**：
```
ERROR: pip's dependency resolver does not currently consider all the packages
Conflicting dependencies: opencv-python vs opencv-contrib-python
```

**解决方案**：

1. **创建干净的虚拟环境**：
   ```bash
   python -m venv venv_clean
   source venv_clean/bin/activate
   pip install --upgrade pip
   ```

2. **按顺序安装依赖**：
   ```bash
   # 先安装基础依赖
   pip install numpy==1.21.0
   pip install opencv-python==4.5.3.56
   
   # 再安装其他依赖
   pip install -r requirements.txt
   ```

3. **解决版本冲突**：
   ```bash
   # 查看冲突详情
   pip check
   
   # 强制重新安装
   pip install --force-reinstall opencv-python==4.5.3.56
   ```

#### 问题：模型文件缺失或损坏

**症状**：
```
FileNotFoundError: Model file not found: models/ssd_mobilenet_v2.om
Error: Invalid model format
```

**解决方案**：

1. **验证模型文件**：
   ```bash
   # 检查文件是否存在
   ls -la models/
   
   # 验证文件完整性
   md5sum models/ssd_mobilenet_v2.om
   ```

2. **重新下载模型**：
   ```bash
   # 使用下载脚本
   python tools/download_models.py
   
   # 手动下载
   wget https://example.com/models/ssd_mobilenet_v2.om -O models/ssd_mobilenet_v2.om
   ```

3. **重新转换模型**：
   ```bash
   # 从原始模型转换
   python tools/convert_model.py \
       --input models/ssd_mobilenet_v2.pb \
       --output models/ssd_mobilenet_v2.om \
       --framework tensorflow
   ```

### 2. 运行时错误

#### 问题：内存不足

**症状**：
```
RuntimeError: CUDA out of memory
OSError: [Errno 12] Cannot allocate memory
MemoryError: Unable to allocate array
```

**解决方案**：

1. **检查内存使用**：
   ```bash
   # 系统内存
   free -h
   
   # 进程内存
   ps aux | grep python | head -10
   
   # 昇腾设备内存
   npu-smi info
   ```

2. **优化内存配置**：
   ```yaml
   # config/memory_config.yaml
   system:
     max_memory_usage: "6GB"  # 降低内存限制
     enable_memory_pool: true
     gc_threshold: 0.7  # 更早触发GC
   
   video:
     buffer_size: 10  # 减少缓冲区大小
     batch_size: 1    # 减少批处理大小
   ```

3. **启用内存监控**：
   ```python
   # 在代码中添加内存监控
   import psutil
   import gc
   
   def monitor_memory():
       process = psutil.Process()
       memory_info = process.memory_info()
       print(f"内存使用: {memory_info.rss / 1024 / 1024:.2f} MB")
       
       if memory_info.rss > 6 * 1024 * 1024 * 1024:  # 6GB
           gc.collect()  # 强制垃圾回收
   ```

#### 问题：推理速度慢

**症状**：
```
FPS: 5.2 (期望: >20)
Inference time: 200ms (期望: <50ms)
```

**解决方案**：

1. **检查模型优化**：
   ```bash
   # 检查模型是否使用了优化
   python tools/model_info.py models/ssd_mobilenet_v2.om
   ```

2. **启用性能模式**：
   ```yaml
   # config/performance_config.yaml
   ascend:
     precision_mode: "allow_fp32_to_fp16"
     op_select_implmode: "high_performance"
     auto_tune_mode: "RL,GA"
   
   detection:
     batch_size: 4  # 增加批处理大小
     enable_cache: true
   ```

3. **分析性能瓶颈**：
   ```python
   # 启用性能分析
   python main.py --enable-profiling --config config/performance_config.yaml
   
   # 查看分析结果
   python tools/analyze_profile.py profile_results/
   ```

#### 问题：检测精度下降

**症状**：
```
mAP@0.5: 0.45 (期望: >0.7)
漏检率高，误检率高
```

**解决方案**：

1. **检查输入预处理**：
   ```python
   # 验证预处理流程
   import cv2
   import numpy as np
   
   def verify_preprocessing(image_path):
       # 原始图像
       image = cv2.imread(image_path)
       print(f"原始图像: {image.shape}, dtype: {image.dtype}")
       
       # 预处理后
       processed = preprocess_image(image)
       print(f"处理后: {processed.shape}, dtype: {processed.dtype}")
       print(f"数值范围: [{processed.min():.3f}, {processed.max():.3f}]")
   ```

2. **调整检测阈值**：
   ```yaml
   # config/detection_config.yaml
   detection:
     confidence_threshold: 0.3  # 降低置信度阈值
     nms_threshold: 0.5         # 调整NMS阈值
     max_detections: 200        # 增加最大检测数
   ```

3. **验证模型输出**：
   ```python
   # 检查模型输出格式
   def verify_model_output(model_output):
       print(f"输出形状: {[out.shape for out in model_output]}")
       print(f"输出范围: {[f'[{out.min():.3f}, {out.max():.3f}]' for out in model_output]}")
   ```

### 3. 跟踪问题

#### 问题：目标跟踪丢失

**症状**：
```
跟踪ID频繁变化
目标消失后无法重新关联
轨迹断裂严重
```

**解决方案**：

1. **调整跟踪参数**：
   ```yaml
   # config/tracking_config.yaml
   tracking:
     deepsort:
       max_age: 50          # 增加最大年龄
       n_init: 2            # 减少初始化帧数
       max_iou_distance: 0.8    # 增加IOU阈值
       max_cosine_distance: 0.3 # 增加余弦距离阈值
   ```

2. **优化特征提取**：
   ```python
   # 检查特征质量
   def analyze_features(features):
       print(f"特征维度: {features.shape}")
       print(f"特征范数: {np.linalg.norm(features, axis=1).mean():.3f}")
       
       # 计算特征相似度分布
       similarities = np.dot(features, features.T)
       print(f"相似度分布: [{similarities.min():.3f}, {similarities.max():.3f}]")
   ```

3. **启用轨迹平滑**：
   ```python
   # 添加卡尔曼滤波平滑
   from filterpy.kalman import KalmanFilter
   
   def create_kalman_filter():
       kf = KalmanFilter(dim_x=8, dim_z=4)
       # 配置状态转移矩阵、观测矩阵等
       return kf
   ```

#### 问题：多目标关联错误

**症状**：
```
目标ID交换
一个目标被分配多个ID
多个目标共享一个ID
```

**解决方案**：

1. **优化匈牙利算法参数**：
   ```python
   # 调整代价矩阵计算
   def compute_cost_matrix(detections, tracks):
       # 结合IOU和特征距离
       iou_cost = compute_iou_distance(detections, tracks)
       feature_cost = compute_feature_distance(detections, tracks)
       
       # 加权组合
       cost_matrix = 0.7 * iou_cost + 0.3 * feature_cost
       return cost_matrix
   ```

2. **增加关联约束**：
   ```python
   # 添加时间和空间约束
   def validate_association(detection, track):
       # 时间约束
       if track.time_since_update > 5:
           return False
       
       # 空间约束
       distance = np.linalg.norm(detection.center - track.predicted_center)
       if distance > 100:  # 像素
           return False
       
       return True
   ```

### 4. 性能问题

#### 问题：CPU使用率过高

**症状**：
```
CPU使用率: 95%+
系统响应缓慢
温度过高
```

**解决方案**：

1. **分析CPU热点**：
   ```bash
   # 使用top查看进程
   top -p $(pgrep -f python)
   
   # 使用htop查看线程
   htop -H
   
   # 使用perf分析
   perf top -p $(pgrep -f python)
   ```

2. **优化多线程配置**：
   ```yaml
   # config/threading_config.yaml
   performance:
     detection_threads: 2    # 减少检测线程
     tracking_threads: 1     # 减少跟踪线程
     max_workers: 4          # 限制总线程数
   ```

3. **启用CPU亲和性**：
   ```python
   import os
   import psutil
   
   # 绑定到特定CPU核心
   def set_cpu_affinity(core_list):
       p = psutil.Process()
       p.cpu_affinity(core_list)
   
   # 绑定到CPU 0-3
   set_cpu_affinity([0, 1, 2, 3])
   ```

#### 问题：内存泄漏

**症状**：
```
内存使用持续增长
长时间运行后系统崩溃
OOM Killer触发
```

**解决方案**：

1. **内存泄漏检测**：
   ```python
   # 使用memory_profiler
   from memory_profiler import profile
   
   @profile
   def process_frame(frame):
       # 处理逻辑
       pass
   
   # 运行并查看内存使用
   python -m memory_profiler main.py
   ```

2. **定期清理资源**：
   ```python
   import gc
   import weakref
   
   class ResourceManager:
       def __init__(self):
           self.resources = []
           self.cleanup_interval = 100
           self.frame_count = 0
       
       def add_resource(self, resource):
           self.resources.append(weakref.ref(resource))
       
       def cleanup(self):
           # 清理无效引用
           self.resources = [ref for ref in self.resources if ref() is not None]
           
           # 强制垃圾回收
           if self.frame_count % self.cleanup_interval == 0:
               gc.collect()
           
           self.frame_count += 1
   ```

3. **监控内存使用**：
   ```python
   import tracemalloc
   
   # 启用内存跟踪
   tracemalloc.start()
   
   def check_memory_growth():
       current, peak = tracemalloc.get_traced_memory()
       print(f"当前内存: {current / 1024 / 1024:.2f} MB")
       print(f"峰值内存: {peak / 1024 / 1024:.2f} MB")
       
       # 获取内存分配统计
       snapshot = tracemalloc.take_snapshot()
       top_stats = snapshot.statistics('lineno')
       
       for stat in top_stats[:5]:
           print(stat)
   ```

### 5. 网络和I/O问题

#### 问题：视频流中断

**症状**：
```
ConnectionError: Failed to connect to camera
Timeout: Video stream timeout
帧率不稳定
```

**解决方案**：

1. **检查网络连接**：
   ```bash
   # 测试网络连通性
   ping camera_ip
   
   # 检查端口
   telnet camera_ip camera_port
   
   # 测试带宽
   iperf3 -c camera_ip
   ```

2. **优化视频流配置**：
   ```python
   # 增加重连机制
   import cv2
   import time
   
   class RobustVideoCapture:
       def __init__(self, source, max_retries=5):
           self.source = source
           self.max_retries = max_retries
           self.cap = None
           self.connect()
       
       def connect(self):
           for attempt in range(self.max_retries):
               try:
                   self.cap = cv2.VideoCapture(self.source)
                   if self.cap.isOpened():
                       return True
               except Exception as e:
                   print(f"连接失败 (尝试 {attempt + 1}): {e}")
                   time.sleep(2 ** attempt)  # 指数退避
           
           raise ConnectionError("无法连接到视频源")
       
       def read_with_retry(self):
           for attempt in range(3):
               ret, frame = self.cap.read()
               if ret:
                   return ret, frame
               
               # 重新连接
               self.cap.release()
               self.connect()
           
           return False, None
   ```

3. **缓冲区优化**：
   ```python
   # 设置缓冲区大小
   cap = cv2.VideoCapture(source)
   cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 减少缓冲延迟
   cap.set(cv2.CAP_PROP_FPS, 25)       # 设置帧率
   ```

#### 问题：文件I/O错误

**症状**：
```
PermissionError: [Errno 13] Permission denied
OSError: [Errno 28] No space left on device
FileNotFoundError: [Errno 2] No such file or directory
```

**解决方案**：

1. **检查文件权限**：
   ```bash
   # 检查文件权限
   ls -la logs/
   
   # 修改权限
   chmod 755 logs/
   chown user:group logs/
   ```

2. **检查磁盘空间**：
   ```bash
   # 检查磁盘使用
   df -h
   
   # 查找大文件
   find . -type f -size +100M
   
   # 清理日志文件
   find logs/ -name "*.log" -mtime +7 -delete
   ```

3. **实现文件操作重试**：
   ```python
   import os
   import time
   from functools import wraps
   
   def retry_file_operation(max_retries=3, delay=1):
       def decorator(func):
           @wraps(func)
           def wrapper(*args, **kwargs):
               for attempt in range(max_retries):
                   try:
                       return func(*args, **kwargs)
                   except (OSError, IOError) as e:
                       if attempt == max_retries - 1:
                           raise
                       print(f"文件操作失败 (尝试 {attempt + 1}): {e}")
                       time.sleep(delay)
               return None
           return wrapper
       return decorator
   
   @retry_file_operation()
   def safe_write_file(filename, data):
       with open(filename, 'w') as f:
           f.write(data)
   ```

## 调试工具

### 1. 日志分析工具

```python
# tools/log_analyzer.py
import re
import json
from collections import defaultdict, Counter
from datetime import datetime

class LogAnalyzer:
    """日志分析工具"""
    
    def __init__(self, log_file):
        self.log_file = log_file
        self.patterns = {
            'error': re.compile(r'ERROR.*?(?=\n|$)', re.IGNORECASE),
            'warning': re.compile(r'WARNING.*?(?=\n|$)', re.IGNORECASE),
            'performance': re.compile(r'FPS: ([\d.]+).*?Inference: ([\d.]+)ms'),
            'memory': re.compile(r'Memory: ([\d.]+)MB'),
            'timestamp': re.compile(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})')
        }
    
    def analyze(self):
        """分析日志文件"""
        with open(self.log_file, 'r') as f:
            content = f.read()
        
        results = {
            'errors': self._extract_errors(content),
            'warnings': self._extract_warnings(content),
            'performance': self._analyze_performance(content),
            'memory_usage': self._analyze_memory(content),
            'summary': self._generate_summary(content)
        }
        
        return results
    
    def _extract_errors(self, content):
        """提取错误信息"""
        errors = self.patterns['error'].findall(content)
        error_counts = Counter(errors)
        return {
            'total_errors': len(errors),
            'unique_errors': len(error_counts),
            'top_errors': error_counts.most_common(5)
        }
    
    def _analyze_performance(self, content):
        """分析性能数据"""
        matches = self.patterns['performance'].findall(content)
        if not matches:
            return {'fps': [], 'inference_time': []}
        
        fps_values = [float(match[0]) for match in matches]
        inference_times = [float(match[1]) for match in matches]
        
        return {
            'fps': {
                'avg': sum(fps_values) / len(fps_values),
                'min': min(fps_values),
                'max': max(fps_values),
                'values': fps_values[-100:]  # 最近100个值
            },
            'inference_time': {
                'avg': sum(inference_times) / len(inference_times),
                'min': min(inference_times),
                'max': max(inference_times),
                'values': inference_times[-100:]
            }
        }
```

### 2. 系统诊断工具

```python
# tools/system_diagnostic.py
import psutil
import subprocess
import json
from typing import Dict, Any

class SystemDiagnostic:
    """系统诊断工具"""
    
    def __init__(self):
        self.checks = [
            self._check_system_resources,
            self._check_ascend_device,
            self._check_python_environment,
            self._check_model_files,
            self._check_network_connectivity
        ]
    
    def run_full_diagnostic(self) -> Dict[str, Any]:
        """运行完整诊断"""
        results = {
            'timestamp': datetime.now().isoformat(),
            'checks': {},
            'overall_status': 'unknown'
        }
        
        all_passed = True
        
        for check in self.checks:
            try:
                check_name = check.__name__.replace('_check_', '')
                check_result = check()
                results['checks'][check_name] = check_result
                
                if not check_result.get('passed', False):
                    all_passed = False
                    
            except Exception as e:
                results['checks'][check_name] = {
                    'passed': False,
                    'error': str(e)
                }
                all_passed = False
        
        results['overall_status'] = 'passed' if all_passed else 'failed'
        return results
    
    def _check_system_resources(self) -> Dict[str, Any]:
        """检查系统资源"""
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        issues = []
        if cpu_percent > 90:
            issues.append(f"CPU使用率过高: {cpu_percent}%")
        if memory.percent > 90:
            issues.append(f"内存使用率过高: {memory.percent}%")
        if disk.percent > 90:
            issues.append(f"磁盘使用率过高: {disk.percent}%")
        
        return {
            'passed': len(issues) == 0,
            'cpu_percent': cpu_percent,
            'memory_percent': memory.percent,
            'disk_percent': disk.percent,
            'issues': issues
        }
    
    def _check_ascend_device(self) -> Dict[str, Any]:
        """检查昇腾设备"""
        try:
            # 检查驱动
            result = subprocess.run(['npu-smi', 'info'], 
                                  capture_output=True, text=True)
            
            if result.returncode != 0:
                return {
                    'passed': False,
                    'error': '昇腾驱动未正确安装或设备不可用'
                }
            
            # 解析设备信息
            device_info = self._parse_npu_info(result.stdout)
            
            return {
                'passed': True,
                'device_info': device_info
            }
            
        except FileNotFoundError:
            return {
                'passed': False,
                'error': 'npu-smi命令未找到，请检查昇腾驱动安装'
            }
    
    def _parse_npu_info(self, npu_output: str) -> Dict[str, Any]:
        """解析NPU信息"""
        # 简化的解析逻辑
        lines = npu_output.split('\n')
        info = {}
        
        for line in lines:
            if 'NPU' in line and 'Temperature' in line:
                # 提取温度信息
                temp_match = re.search(r'(\d+)°C', line)
                if temp_match:
                    info['temperature'] = int(temp_match.group(1))
            
            if 'Memory' in line:
                # 提取内存信息
                mem_match = re.search(r'(\d+)MB / (\d+)MB', line)
                if mem_match:
                    info['memory_used'] = int(mem_match.group(1))
                    info['memory_total'] = int(mem_match.group(2))
        
        return info
```

### 3. 性能分析工具

```python
# tools/performance_profiler.py
import cProfile
import pstats
import io
import time
from functools import wraps
from typing import Dict, List, Any

class PerformanceProfiler:
    """性能分析工具"""
    
    def __init__(self):
        self.profiler = None
        self.timing_data = {}
        
    def profile_function(self, func_name: str = None):
        """函数性能分析装饰器"""
        def decorator(func):
            name = func_name or f"{func.__module__}.{func.__name__}"
            
            @wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.time()
                    execution_time = end_time - start_time
                    
                    if name not in self.timing_data:
                        self.timing_data[name] = []
                    self.timing_data[name].append(execution_time)
            
            return wrapper
        return decorator
    
    def start_profiling(self):
        """开始性能分析"""
        self.profiler = cProfile.Profile()
        self.profiler.enable()
    
    def stop_profiling(self) -> str:
        """停止性能分析并生成报告"""
        if not self.profiler:
            return "未启动性能分析"
        
        self.profiler.disable()
        
        # 生成报告
        s = io.StringIO()
        ps = pstats.Stats(self.profiler, stream=s)
        ps.sort_stats('cumulative')
        ps.print_stats(30)
        
        return s.getvalue()
    
    def get_timing_report(self) -> Dict[str, Any]:
        """获取函数计时报告"""
        report = {}
        
        for func_name, times in self.timing_data.items():
            if times:
                report[func_name] = {
                    'calls': len(times),
                    'total_time': sum(times),
                    'avg_time': sum(times) / len(times),
                    'min_time': min(times),
                    'max_time': max(times)
                }
        
        return report
    
    def clear_timing_data(self):
        """清空计时数据"""
        self.timing_data.clear()
```

## 预防措施

### 1. 监控告警

```python
# src/monitoring/alerting.py
import smtplib
from email.mime.text import MIMEText
from typing import Dict, List

class AlertManager:
    """告警管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.alert_rules = [
            {'metric': 'fps', 'threshold': 15, 'operator': '<'},
            {'metric': 'cpu_usage', 'threshold': 90, 'operator': '>'},
            {'metric': 'memory_usage', 'threshold': 85, 'operator': '>'},
            {'metric': 'error_rate', 'threshold': 0.1, 'operator': '>'}
        ]
        
    def check_alerts(self, metrics: Dict[str, float]) -> List[str]:
        """检查告警条件"""
        alerts = []
        
        for rule in self.alert_rules:
            metric_name = rule['metric']
            threshold = rule['threshold']
            operator = rule['operator']
            
            if metric_name in metrics:
                value = metrics[metric_name]
                
                if self._evaluate_condition(value, threshold, operator):
                    alert_msg = f"{metric_name} {operator} {threshold}: 当前值 {value}"
                    alerts.append(alert_msg)
        
        return alerts
    
    def _evaluate_condition(self, value: float, threshold: float, operator: str) -> bool:
        """评估告警条件"""
        if operator == '>':
            return value > threshold
        elif operator == '<':
            return value < threshold
        elif operator == '>=':
            return value >= threshold
        elif operator == '<=':
            return value <= threshold
        elif operator == '==':
            return value == threshold
        return False
    
    def send_alert(self, alerts: List[str]):
        """发送告警"""
        if not alerts:
            return
        
        message = "\n".join(alerts)
        
        # 发送邮件告警
        if self.config.get('email_enabled', False):
            self._send_email_alert(message)
        
        # 记录到日志
        print(f"ALERT: {message}")
    
    def _send_email_alert(self, message: str):
        """发送邮件告警"""
        try:
            msg = MIMEText(message)
            msg['Subject'] = '昇腾跟踪系统告警'
            msg['From'] = self.config['smtp_from']
            msg['To'] = self.config['alert_email']
            
            server = smtplib.SMTP(self.config['smtp_server'], self.config['smtp_port'])
            server.starttls()
            server.login(self.config['smtp_user'], self.config['smtp_password'])
            server.send_message(msg)
            server.quit()
            
        except Exception as e:
            print(f"发送邮件告警失败: {e}")
```

### 2. 自动恢复机制

```python
# src/utils/auto_recovery.py
import time
import threading
from typing import Callable, Any

class AutoRecovery:
    """自动恢复机制"""
    
    def __init__(self):
        self.recovery_strategies = {
            'memory_pressure': self._recover_memory_pressure,
            'device_error': self._recover_device_error,
            'network_error': self._recover_network_error
        }
        
    def register_recovery_strategy(self, error_type: str, strategy: Callable):
        """注册恢复策略"""
        self.recovery_strategies[error_type] = strategy
    
    def attempt_recovery(self, error_type: str, context: Dict[str, Any]) -> bool:
        """尝试自动恢复"""
        if error_type not in self.recovery_strategies:
            return False
        
        try:
            strategy = self.recovery_strategies[error_type]
            return strategy(context)
        except Exception as e:
            print(f"自动恢复失败: {e}")
            return False
    
    def _recover_memory_pressure(self, context: Dict[str, Any]) -> bool:
        """内存压力恢复"""
        import gc
        
        # 强制垃圾回收
        gc.collect()
        
        # 清理缓存
        if 'cache_manager' in context:
            context['cache_manager'].clear_cache()
        
        # 减少批处理大小
        if 'batch_size' in context:
            context['batch_size'] = max(1, context['batch_size'] // 2)
        
        return True
    
    def _recover_device_error(self, context: Dict[str, Any]) -> bool:
        """设备错误恢复"""
        # 重新初始化设备
        if 'device_manager' in context:
            try:
                context['device_manager'].reinitialize()
                return True
            except Exception:
                return False
        
        return False
    
    def _recover_network_error(self, context: Dict[str, Any]) -> bool:
        """网络错误恢复"""
        # 重新连接
        if 'video_capture' in context:
            try:
                context['video_capture'].reconnect()
                return True
            except Exception:
                return False
        
        return False
```

---

通过本故障排除指南，您应该能够快速诊断和解决昇腾310B实时目标跟踪系统的大部分常见问题。如果问题仍然存在，建议联系技术支持并提供详细的错误日志和系统信息。