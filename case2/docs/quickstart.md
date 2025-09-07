# 快速开始指南

本指南将帮助您快速上手昇腾310B实时目标跟踪系统。

## 前提条件

确保您已经完成了[安装指南](installation.md)中的所有步骤：
- ✅ 昇腾环境已安装
- ✅ Python依赖已安装
- ✅ 模型已下载并转换
- ✅ 配置文件已设置

## 第一次运行

### 1. 验证环境

```bash
# 激活虚拟环境
conda activate ascend_tracking

# 进入项目目录
cd ascend310-exp/case2

# 验证昇腾设备
npu-smi info
```

### 2. 运行合成数据测试

这是最简单的测试方式，不需要摄像头或视频文件：

```bash
# 运行合成数据演示
python demo.py --mode synthetic
```

您应该看到：
- 系统初始化信息
- 模型加载成功提示
- 检测和跟踪结果统计
- 性能指标输出

### 3. 运行摄像头实时跟踪

如果您有USB摄像头：

```bash
# 使用默认摄像头
python demo.py --mode camera

# 指定摄像头设备
python demo.py --mode camera --camera_id 1
```

### 4. 运行视频文件处理

如果您有测试视频：

```bash
# 处理视频文件
python demo.py --mode video --input path/to/your/video.mp4

# 保存处理结果
python demo.py --mode video --input video.mp4 --output result.mp4
```

## 使用GUI界面

### 启动图形界面

```bash
# 启动Tkinter GUI
python src/visualization/demo_visualization.py --interface gui
```

GUI界面功能：
- 📹 选择视频源（摄像头/文件）
- ⚙️ 调整检测和跟踪参数
- 📊 实时查看性能统计
- 💾 保存处理结果

### 使用Web界面

```bash
# 启动Web服务器
python src/visualization/demo_visualization.py --interface web
```

然后在浏览器中访问 `http://localhost:5000`

Web界面特点：
- 🌐 远程访问支持
- 📱 移动设备友好
- 🔄 实时视频流
- 📈 交互式图表

## 基本配置调整

### 1. 检测参数调优

编辑 `config/default_config.yaml`：

```yaml
detection:
  confidence_threshold: 0.5    # 降低以检测更多目标
  nms_threshold: 0.5          # 调整重叠框过滤
  max_detections: 100         # 最大检测数量
```

### 2. 跟踪参数调优

```yaml
tracking:
  deepsort:
    max_age: 30              # 目标消失前的最大帧数
    n_init: 3               # 确认跟踪前的检测次数
    max_iou_distance: 0.7   # IOU距离阈值
    max_cosine_distance: 0.2 # 特征距离阈值
```

### 3. 性能优化

```yaml
performance:
  batch_size: 1            # 批处理大小
  num_threads: 4           # 处理线程数
  enable_profiling: true   # 启用性能分析
```

## 常用命令

### 性能测试

```bash
# 运行完整性能测试
python tools/benchmark.py

# 测试特定组件
python tools/benchmark.py --test detection
python tools/benchmark.py --test tracking
python tools/benchmark.py --test end_to_end
```

### 参数自动调优

```bash
# 自动优化检测参数
python -c "
from src.utils.parameter_tuner import create_detection_tuner
from src.utils.config_manager import ConfigManager

config_manager = ConfigManager()
config = config_manager.load_config()
tuner = create_detection_tuner(config)

# 定义评估函数
def evaluate_config(cfg):
    # 这里应该运行实际的检测测试
    # 返回性能分数（越高越好）
    return 0.85

tuner.set_evaluation_function(evaluate_config)
result = tuner.optimize()
print(f'最佳参数: {result.parameters}')
"
```

### 模型转换

```bash
# 转换新的ONNX模型
python tools/model_converter.py \
  --input_model new_model.onnx \
  --output_model new_model.om \
  --framework onnx

# 验证转换结果
python tools/model_converter.py \
  --input_model new_model.om \
  --verify
```

## 实际应用场景

### 1. 视频监控

```python
# 监控摄像头示例
from src.main import AscendTrackingSystem

# 初始化系统
system = AscendTrackingSystem('config/default_config.yaml')

# 设置监控区域
system.set_roi([(100, 100), (500, 400)])  # 感兴趣区域

# 启动监控
system.start_monitoring(
    source=0,  # 摄像头ID
    save_alerts=True,  # 保存告警
    alert_callback=lambda alert: print(f"检测到目标: {alert}")
)
```

### 2. 批量视频处理

```python
# 批量处理视频文件
import glob
from src.main import AscendTrackingSystem

system = AscendTrackingSystem('config/default_config.yaml')

# 处理目录中的所有视频
video_files = glob.glob('videos/*.mp4')
for video_file in video_files:
    output_file = f"results/{video_file.split('/')[-1]}"
    system.process_video(video_file, output_file)
    print(f"处理完成: {video_file} -> {output_file}")
```

### 3. 实时流处理

```python
# RTMP流处理示例
from src.main import AscendTrackingSystem

system = AscendTrackingSystem('config/default_config.yaml')

# 处理网络视频流
rtmp_url = "rtmp://example.com/live/stream"
system.process_stream(
    source=rtmp_url,
    output_stream="rtmp://output.com/live/processed",
    real_time=True
)
```

## 性能优化技巧

### 1. 输入分辨率优化

```yaml
video:
  input_size: [640, 480]     # 降低分辨率提高速度
  resize_method: "bilinear"   # 快速缩放方法
```

### 2. 检测频率控制

```yaml
detection:
  detection_interval: 3      # 每3帧检测一次
  tracking_only_frames: 2    # 中间帧仅跟踪
```

### 3. 内存优化

```yaml
performance:
  max_buffer_size: 10        # 限制缓冲区大小
  enable_memory_pool: true   # 启用内存池
  gc_interval: 100          # 垃圾回收间隔
```

## 故障排除

### 常见错误及解决方案

**错误**: `ModuleNotFoundError: No module named 'acl'`
```bash
# 解决方案：重新设置昇腾环境
source /usr/local/Ascend/ascend-toolkit/set_env.sh
```

**错误**: `Device not found`
```bash
# 解决方案：检查设备状态
npu-smi info
# 如果无设备，重启昇腾服务
sudo systemctl restart ascend-dmi
```

**错误**: `Model load failed`
```bash
# 解决方案：检查模型路径和格式
ls -la models/
# 重新转换模型
python tools/model_converter.py --input_model model.onnx --output_model model.om
```

### 性能问题诊断

```bash
# 启用详细日志
export ASCEND_TRACKING_DEBUG_ENABLE=true
python demo.py --mode synthetic

# 查看性能分析
python tools/benchmark.py --profile

# 检查系统资源
top -p $(pgrep python)
```

## 下一步学习

完成快速开始后，建议继续学习：

1. **[API文档](api.md)** - 深入了解编程接口
2. **[配置指南](configuration.md)** - 掌握高级配置
3. **[算法原理](algorithms.md)** - 理解检测和跟踪算法
4. **[部署指南](deployment.md)** - 生产环境部署
5. **[开发指南](development.md)** - 自定义开发

## 获取帮助

- 📖 查看完整文档：`docs/`目录
- 🐛 报告问题：GitHub Issues
- 💬 技术讨论：项目论坛
- 📧 技术支持：support@example.com

---

**提示**: 建议先在测试环境中熟悉系统功能，再部署到生产环境。