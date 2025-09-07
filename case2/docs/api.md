# API文档

本文档详细介绍昇腾310B实时目标跟踪系统的API接口。

## 核心类

### AscendTrackingSystem

主系统类，整合所有功能模块。

```python
from src.main import AscendTrackingSystem

# 初始化系统
system = AscendTrackingSystem(config_path='config/default_config.yaml')
```

#### 构造函数

```python
def __init__(self, config_path: str, device_id: int = 0)
```

**参数**:
- `config_path` (str): 配置文件路径
- `device_id` (int): 昇腾设备ID，默认为0

**示例**:
```python
system = AscendTrackingSystem(
    config_path='config/my_config.yaml',
    device_id=0
)
```

#### 主要方法

##### process_video()

处理视频文件。

```python
def process_video(self, 
                 input_path: str, 
                 output_path: Optional[str] = None,
                 save_results: bool = True,
                 show_progress: bool = True) -> Dict[str, Any]
```

**参数**:
- `input_path` (str): 输入视频路径
- `output_path` (str, optional): 输出视频路径
- `save_results` (bool): 是否保存结果，默认True
- `show_progress` (bool): 是否显示进度，默认True

**返回值**:
- `Dict[str, Any]`: 处理结果统计

**示例**:
```python
results = system.process_video(
    input_path='input.mp4',
    output_path='output.mp4',
    save_results=True
)
print(f"处理了 {results['total_frames']} 帧")
print(f"检测到 {results['total_detections']} 个目标")
```

##### process_camera()

处理摄像头实时流。

```python
def process_camera(self,
                  camera_id: int = 0,
                  duration: Optional[int] = None,
                  save_video: bool = False,
                  output_path: Optional[str] = None) -> Dict[str, Any]
```

**参数**:
- `camera_id` (int): 摄像头ID，默认0
- `duration` (int, optional): 处理时长（秒），None表示无限制
- `save_video` (bool): 是否保存视频，默认False
- `output_path` (str, optional): 输出视频路径

**示例**:
```python
# 处理摄像头30秒
results = system.process_camera(
    camera_id=0,
    duration=30,
    save_video=True,
    output_path='camera_output.mp4'
)
```

##### process_frame()

处理单帧图像。

```python
def process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, List[Dict[str, Any]]]
```

**参数**:
- `frame` (np.ndarray): 输入图像帧

**返回值**:
- `Tuple[np.ndarray, List[Dict]]`: (处理后的帧, 检测结果列表)

**示例**:
```python
import cv2

# 读取图像
frame = cv2.imread('test.jpg')

# 处理帧
processed_frame, detections = system.process_frame(frame)

# 显示结果
cv2.imshow('Result', processed_frame)
cv2.waitKey(0)
```

##### set_roi()

设置感兴趣区域。

```python
def set_roi(self, roi_points: List[Tuple[int, int]])
```

**参数**:
- `roi_points` (List[Tuple[int, int]]): ROI区域顶点坐标

**示例**:
```python
# 设置矩形ROI
system.set_roi([(100, 100), (500, 400)])

# 设置多边形ROI
system.set_roi([(100, 100), (300, 50), (500, 200), (400, 400)])
```

##### get_statistics()

获取系统统计信息。

```python
def get_statistics(self) -> Dict[str, Any]
```

**返回值**:
- `Dict[str, Any]`: 统计信息字典

**示例**:
```python
stats = system.get_statistics()
print(f"平均FPS: {stats['avg_fps']:.2f}")
print(f"总检测数: {stats['total_detections']}")
print(f"活跃轨迹数: {stats['active_tracks']}")
```

## 检测模块

### SSDDetector

SSD目标检测器。

```python
from src.detection.ssd_detector import SSDDetector

detector = SSDDetector(config)
```

#### 主要方法

##### detect()

检测图像中的目标。

```python
def detect(self, image: np.ndarray) -> List[Dict[str, Any]]
```

**参数**:
- `image` (np.ndarray): 输入图像

**返回值**:
- `List[Dict[str, Any]]`: 检测结果列表

**检测结果格式**:
```python
{
    'bbox': [x1, y1, x2, y2],  # 边界框坐标
    'confidence': 0.95,        # 置信度
    'class_id': 0,            # 类别ID
    'class_name': 'person'     # 类别名称
}
```

**示例**:
```python
import cv2

# 加载图像
image = cv2.imread('test.jpg')

# 检测目标
detections = detector.detect(image)

# 处理结果
for det in detections:
    bbox = det['bbox']
    conf = det['confidence']
    class_name = det['class_name']
    print(f"检测到 {class_name}，置信度: {conf:.2f}")
```

##### set_threshold()

设置检测阈值。

```python
def set_threshold(self, confidence_threshold: float, nms_threshold: float)
```

**参数**:
- `confidence_threshold` (float): 置信度阈值
- `nms_threshold` (float): NMS阈值

**示例**:
```python
# 调整检测阈值
detector.set_threshold(
    confidence_threshold=0.6,
    nms_threshold=0.4
)
```

## 跟踪模块

### DeepSORTTracker

DeepSORT多目标跟踪器。

```python
from src.tracking.deepsort_tracker import DeepSORTTracker

tracker = DeepSORTTracker(config)
```

#### 主要方法

##### update()

更新跟踪器状态。

```python
def update(self, detections: List[Dict[str, Any]], frame: np.ndarray) -> List[Dict[str, Any]]
```

**参数**:
- `detections` (List[Dict]): 检测结果列表
- `frame` (np.ndarray): 当前帧图像

**返回值**:
- `List[Dict[str, Any]]`: 跟踪结果列表

**跟踪结果格式**:
```python
{
    'track_id': 1,             # 跟踪ID
    'bbox': [x1, y1, x2, y2],  # 边界框坐标
    'confidence': 0.95,        # 置信度
    'class_id': 0,            # 类别ID
    'class_name': 'person',    # 类别名称
    'age': 15,                # 跟踪年龄（帧数）
    'state': 'confirmed'       # 跟踪状态
}
```

**示例**:
```python
# 检测目标
detections = detector.detect(frame)

# 更新跟踪
tracks = tracker.update(detections, frame)

# 处理跟踪结果
for track in tracks:
    track_id = track['track_id']
    bbox = track['bbox']
    print(f"跟踪ID {track_id}: {bbox}")
```

##### get_tracks()

获取当前所有跟踪轨迹。

```python
def get_tracks(self) -> List[Dict[str, Any]]
```

**返回值**:
- `List[Dict[str, Any]]`: 当前跟踪轨迹列表

**示例**:
```python
active_tracks = tracker.get_tracks()
print(f"当前活跃轨迹数: {len(active_tracks)}")
```

##### reset()

重置跟踪器。

```python
def reset(self)
```

**示例**:
```python
# 重置跟踪器（清除所有轨迹）
tracker.reset()
```

## 可视化模块

### Visualizer

可视化工具类。

```python
from src.visualization.visualizer import Visualizer

visualizer = Visualizer(config)
```

#### 主要方法

##### draw_detections()

绘制检测结果。

```python
def draw_detections(self, 
                   image: np.ndarray, 
                   detections: List[Dict[str, Any]],
                   show_confidence: bool = True) -> np.ndarray
```

**参数**:
- `image` (np.ndarray): 输入图像
- `detections` (List[Dict]): 检测结果
- `show_confidence` (bool): 是否显示置信度

**返回值**:
- `np.ndarray`: 绘制后的图像

**示例**:
```python
# 绘制检测框
result_image = visualizer.draw_detections(
    image=frame,
    detections=detections,
    show_confidence=True
)
```

##### draw_tracks()

绘制跟踪结果。

```python
def draw_tracks(self, 
               image: np.ndarray, 
               tracks: List[Dict[str, Any]],
               show_trajectory: bool = True,
               trajectory_length: int = 30) -> np.ndarray
```

**参数**:
- `image` (np.ndarray): 输入图像
- `tracks` (List[Dict]): 跟踪结果
- `show_trajectory` (bool): 是否显示轨迹
- `trajectory_length` (int): 轨迹长度

**示例**:
```python
# 绘制跟踪结果和轨迹
result_image = visualizer.draw_tracks(
    image=frame,
    tracks=tracks,
    show_trajectory=True,
    trajectory_length=50
)
```

##### draw_statistics()

绘制统计信息。

```python
def draw_statistics(self, 
                   image: np.ndarray, 
                   stats: Dict[str, Any],
                   position: Tuple[int, int] = (10, 30)) -> np.ndarray
```

**参数**:
- `image` (np.ndarray): 输入图像
- `stats` (Dict): 统计信息
- `position` (Tuple[int, int]): 文本位置

**示例**:
```python
# 绘制FPS和目标数量
stats = {
    'fps': 25.5,
    'detections': 8,
    'tracks': 5
}

result_image = visualizer.draw_statistics(
    image=frame,
    stats=stats,
    position=(10, 30)
)
```

## 配置管理

### ConfigManager

配置管理器。

```python
from src.utils.config_manager import ConfigManager

config_manager = ConfigManager('config')
```

#### 主要方法

##### load_config()

加载配置文件。

```python
def load_config(self, 
               config_name: str = 'default_config.yaml',
               environment: Optional[str] = None) -> Dict[str, Any]
```

**参数**:
- `config_name` (str): 配置文件名
- `environment` (str, optional): 环境名称

**示例**:
```python
# 加载默认配置
config = config_manager.load_config()

# 加载生产环境配置
config = config_manager.load_config(
    config_name='default_config.yaml',
    environment='prod'
)
```

##### get_config_value()

获取配置值。

```python
def get_config_value(self, key_path: str, default: Any = None) -> Any
```

**参数**:
- `key_path` (str): 配置键路径
- `default` (Any): 默认值

**示例**:
```python
# 获取检测阈值
threshold = config_manager.get_config_value(
    'detection.confidence_threshold', 
    default=0.5
)

# 获取设备ID
device_id = config_manager.get_config_value(
    'ascend.device_id',
    default=0
)
```

##### set_config_value()

设置配置值。

```python
def set_config_value(self, key_path: str, value: Any)
```

**示例**:
```python
# 动态调整参数
config_manager.set_config_value(
    'detection.confidence_threshold', 
    0.7
)
```

## 性能监控

### PerformanceMonitor

性能监控器。

```python
from src.utils.performance_monitor import PerformanceMonitor

monitor = PerformanceMonitor()
```

#### 主要方法

##### start_timer()

开始计时。

```python
def start_timer(self, name: str)
```

##### end_timer()

结束计时。

```python
def end_timer(self, name: str) -> float
```

**示例**:
```python
# 测量检测时间
monitor.start_timer('detection')
detections = detector.detect(frame)
elapsed = monitor.end_timer('detection')
print(f"检测耗时: {elapsed:.3f}秒")
```

##### get_statistics()

获取性能统计。

```python
def get_statistics(self) -> Dict[str, Any]
```

**示例**:
```python
stats = monitor.get_statistics()
print(f"平均检测时间: {stats['detection']['avg']:.3f}秒")
print(f"平均FPS: {stats['fps']['current']:.1f}")
```

## 参数调优

### ParameterTuner

参数自动调优器。

```python
from src.utils.parameter_tuner import ParameterTuner

tuner = ParameterTuner({
    'algorithm': 'random_search',
    'max_iterations': 50
})
```

#### 主要方法

##### add_parameter_range()

添加参数范围。

```python
def add_parameter_range(self, 
                       name: str,
                       min_value: float,
                       max_value: float,
                       step: float = 0.1,
                       param_type: str = 'float')
```

**示例**:
```python
# 添加检测阈值调优范围
tuner.add_parameter_range(
    name='detection.confidence_threshold',
    min_value=0.3,
    max_value=0.8,
    step=0.05
)

# 添加整数参数
tuner.add_parameter_range(
    name='tracking.max_age',
    min_value=10,
    max_value=50,
    step=5,
    param_type='int'
)
```

##### optimize()

开始优化。

```python
def optimize(self) -> OptimizationResult
```

**示例**:
```python
# 定义评估函数
def evaluate_config(config):
    # 运行测试并返回性能分数
    system = AscendTrackingSystem(config)
    results = system.process_video('test.mp4')
    return results['avg_fps']  # 以FPS作为优化目标

tuner.set_evaluation_function(evaluate_config)
result = tuner.optimize()

print(f"最佳参数: {result.parameters}")
print(f"最佳性能: {result.score}")
```

## 工具函数

### 模型转换

```python
from tools.model_converter import ModelConverter

converter = ModelConverter()

# 转换ONNX模型
converter.convert_model(
    input_path='model.onnx',
    output_path='model.om',
    framework='onnx',
    input_shape=[1, 3, 300, 300]
)
```

### 性能基准测试

```python
from tools.benchmark import BenchmarkRunner

benchmark = BenchmarkRunner(config)

# 运行完整基准测试
results = benchmark.run_full_benchmark()
print(f"检测性能: {results['detection']['fps']:.1f} FPS")
print(f"跟踪性能: {results['tracking']['fps']:.1f} FPS")
```

### 部署工具

```python
from tools.deploy import AscendDeployer

deployer = AscendDeployer()

# 部署到目标环境
deployer.deploy(
    source_dir='.',
    target_dir='/opt/ascend_tracking',
    environment='production'
)
```

## 错误处理

### 异常类型

系统定义了以下异常类型：

```python
class AscendTrackingError(Exception):
    """基础异常类"""
    pass

class ModelLoadError(AscendTrackingError):
    """模型加载错误"""
    pass

class DeviceError(AscendTrackingError):
    """设备错误"""
    pass

class ConfigError(AscendTrackingError):
    """配置错误"""
    pass
```

### 错误处理示例

```python
try:
    system = AscendTrackingSystem('config/invalid.yaml')
except ConfigError as e:
    print(f"配置错误: {e}")
except ModelLoadError as e:
    print(f"模型加载失败: {e}")
except DeviceError as e:
    print(f"设备错误: {e}")
except Exception as e:
    print(f"未知错误: {e}")
```

## 回调函数

系统支持多种回调函数，用于自定义处理逻辑：

### 检测回调

```python
def detection_callback(detections, frame, timestamp):
    """检测结果回调"""
    print(f"检测到 {len(detections)} 个目标")
    return detections  # 可以修改检测结果

system.set_detection_callback(detection_callback)
```

### 跟踪回调

```python
def tracking_callback(tracks, frame, timestamp):
    """跟踪结果回调"""
    for track in tracks:
        if track['age'] > 100:  # 长期跟踪的目标
            print(f"长期目标: ID {track['track_id']}")
    return tracks

system.set_tracking_callback(tracking_callback)
```

### 告警回调

```python
def alert_callback(alert_type, data, timestamp):
    """告警回调"""
    if alert_type == 'intrusion':
        print(f"入侵告警: {data}")
    elif alert_type == 'loitering':
        print(f"徘徊告警: {data}")

system.set_alert_callback(alert_callback)
```

## 扩展开发

### 自定义检测器

```python
from src.detection.base_detector import BaseDetector

class CustomDetector(BaseDetector):
    def __init__(self, config):
        super().__init__(config)
        # 初始化自定义检测器
        
    def detect(self, image):
        # 实现自定义检测逻辑
        detections = []
        # ... 检测代码 ...
        return detections
```

### 自定义跟踪器

```python
from src.tracking.base_tracker import BaseTracker

class CustomTracker(BaseTracker):
    def __init__(self, config):
        super().__init__(config)
        # 初始化自定义跟踪器
        
    def update(self, detections, frame):
        # 实现自定义跟踪逻辑
        tracks = []
        # ... 跟踪代码 ...
        return tracks
```

---

更多详细信息请参考源代码注释和示例代码。