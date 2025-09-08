# 开发者指南

## 目录

- [项目架构](#项目架构)
- [模块详解](#模块详解)
- [开发环境搭建](#开发环境搭建)
- [代码规范](#代码规范)
- [测试指南](#测试指南)
- [性能优化](#性能优化)
- [调试技巧](#调试技巧)
- [常见问题](#常见问题)

## 项目架构

### 整体设计原则

本项目采用模块化设计，遵循以下原则：

1. **单一职责原则**：每个模块只负责一个特定功能
2. **开闭原则**：对扩展开放，对修改封闭
3. **依赖倒置原则**：高层模块不依赖低层模块
4. **接口隔离原则**：使用接口隔离不同模块

### 模块依赖关系

```
SmartCarSystem (主系统)
├── HardwareInterface (硬件接口层)
│   ├── MotorController
│   └── SensorManager
├── VisionModule (视觉模块)
│   ├── CameraManager
│   ├── ObjectDetector
│   └── PathDetector
├── AIModule (AI模块)
│   └── AscendInference
├── NavigationModule (导航模块)
│   ├── PathPlanner
│   ├── NavigationService
│   └── LineFollowingService
├── ControlModule (控制模块)
│   ├── PIDController
│   ├── TrajectoryTracker
│   └── ObstacleAvoidance
└── UtilsModule (工具模块)
    ├── ConfigManager
    ├── Logger
    ├── PerformanceMonitor
    └── MathUtils
```

## 模块详解

### 硬件接口层 (Hardware)

#### MotorController

负责电机控制，支持差速驱动。

**主要方法：**
- `set_speed(left_speed, right_speed)`: 设置左右轮速度
- `stop()`: 停止电机
- `get_encoder_data()`: 获取编码器数据

**扩展指南：**
```python
class CustomMotorController(MotorController):
    def __init__(self, config):
        super().__init__(config)
        # 添加自定义初始化
    
    def custom_control_method(self):
        # 实现自定义控制逻辑
        pass
```

#### SensorManager

管理所有传感器数据采集。

**支持的传感器：**
- 超声波传感器
- 摄像头
- IMU（可扩展）
- GPS（可扩展）

### 计算机视觉模块 (Vision)

#### ObjectDetector

基于YOLO的目标检测器。

**模型支持：**
- YOLOv5
- YOLOv8
- 自定义模型

**添加新模型：**
```python
class CustomDetector(ObjectDetector):
    def load_model(self, model_path):
        # 加载自定义模型
        pass
    
    def preprocess(self, image):
        # 自定义预处理
        return processed_image
    
    def postprocess(self, outputs):
        # 自定义后处理
        return detections
```

#### PathDetector

路径检测和车道线识别。

**算法支持：**
- 传统计算机视觉（Canny + Hough变换）
- 深度学习方法

### AI模块 (AI)

#### AscendInference

昇腾310B推理引擎封装。

**优化建议：**
1. 使用ATC工具转换模型
2. 启用混合精度推理
3. 优化内存分配
4. 使用批处理推理

### 导航模块 (Navigation)

#### PathPlanner

支持多种路径规划算法。

**算法实现：**
- A*算法：适用于静态环境
- RRT算法：适用于复杂环境
- RRT*算法：优化路径质量

**添加新算法：**
```python
class CustomPlanner(PathPlanner):
    def plan(self, start, goal, obstacles):
        # 实现自定义规划算法
        return path
```

#### NavigationService

高级导航服务，集成路径规划和执行。

#### LineFollowingService

基于视觉的线路跟踪服务。

### 控制模块 (Control)

#### PIDController

PID控制器实现。

**参数调优指南：**
1. 先调Kp，使系统有基本响应
2. 再调Ki，消除稳态误差
3. 最后调Kd，减少超调

#### TrajectoryTracker

轨迹跟踪控制器。

**支持算法：**
- Pure Pursuit
- Stanley Controller
- LQR Controller

#### ObstacleAvoidance

障碍物避让算法。

**支持方法：**
- 动态窗口法（DWA）
- 人工势场法（APF）
- 模型预测控制（MPC）

## 开发环境搭建

### 开发工具推荐

- **IDE**: PyCharm Professional / VS Code
- **版本控制**: Git
- **代码格式化**: Black
- **代码检查**: Pylint, Flake8
- **类型检查**: MyPy

### 环境配置

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# 安装开发依赖
pip install -r requirements-dev.txt

# 安装pre-commit钩子
pre-commit install
```

### 开发依赖 (requirements-dev.txt)

```
# 测试工具
pytest>=7.0.0
pytest-cov>=4.0.0
pytest-mock>=3.10.0

# 代码质量
black>=22.0.0
flake8>=5.0.0
pylint>=2.15.0
mypy>=0.991

# 文档生成
sphinx>=5.0.0
sphinx-rtd-theme>=1.0.0

# 开发工具
ipython>=8.0.0
jupyter>=1.0.0
```

## 代码规范

### Python代码风格

遵循PEP 8标准，使用Black进行自动格式化。

### 命名规范

- **类名**: PascalCase (如 `MotorController`)
- **函数名**: snake_case (如 `get_sensor_data`)
- **常量**: UPPER_CASE (如 `MAX_SPEED`)
- **私有成员**: 前缀下划线 (如 `_internal_method`)

### 文档字符串

使用Google风格的文档字符串：

```python
def calculate_distance(point1: Tuple[float, float], 
                      point2: Tuple[float, float]) -> float:
    """计算两点之间的欧几里得距离。
    
    Args:
        point1: 第一个点的坐标 (x, y)
        point2: 第二个点的坐标 (x, y)
    
    Returns:
        两点之间的距离
    
    Raises:
        ValueError: 当输入点坐标无效时
    """
    pass
```

### 类型注解

所有公共接口都应该有类型注解：

```python
from typing import List, Dict, Optional, Tuple

def process_detections(detections: List[Dict[str, float]], 
                      threshold: float = 0.5) -> Optional[List[Dict]]:
    pass
```

## 测试指南

### 测试结构

```
tests/
├── unit/           # 单元测试
├── integration/    # 集成测试
├── performance/    # 性能测试
└── fixtures/       # 测试数据
```

### 单元测试示例

```python
import pytest
from unittest.mock import Mock, patch
from src.control.pid_controller import PIDController

class TestPIDController:
    def setup_method(self):
        self.config = {
            'kp': 1.0,
            'ki': 0.1,
            'kd': 0.05
        }
        self.controller = PIDController(self.config)
    
    def test_initialization(self):
        assert self.controller.kp == 1.0
        assert self.controller.ki == 0.1
        assert self.controller.kd == 0.05
    
    def test_compute_output(self):
        setpoint = 10.0
        current_value = 8.0
        output = self.controller.compute(setpoint, current_value)
        assert output > 0  # 应该有正向输出
    
    @patch('time.time')
    def test_integral_windup_protection(self, mock_time):
        # 测试积分饱和保护
        mock_time.return_value = 0.0
        # 测试逻辑...
```

### 集成测试示例

```python
class TestNavigationIntegration:
    def test_path_planning_to_execution(self):
        # 测试从路径规划到执行的完整流程
        planner = PathPlanner(config)
        controller = TrajectoryTracker(config)
        
        path = planner.plan(start=(0, 0), goal=(10, 10))
        assert path is not None
        
        commands = controller.track_path(path)
        assert len(commands) > 0
```

### 测试覆盖率

目标覆盖率：
- 核心模块：>90%
- 工具模块：>80%
- 整体项目：>85%

```bash
# 运行覆盖率测试
pytest --cov=src --cov-report=html tests/
```

## 性能优化

### 代码优化

#### 1. 算法优化

```python
# 避免重复计算
class OptimizedDetector:
    def __init__(self):
        self._cache = {}
    
    def detect(self, image):
        image_hash = hash(image.tobytes())
        if image_hash in self._cache:
            return self._cache[image_hash]
        
        result = self._perform_detection(image)
        self._cache[image_hash] = result
        return result
```

#### 2. 内存优化

```python
# 使用生成器减少内存占用
def process_large_dataset(data_path):
    for batch in load_data_in_batches(data_path):
        yield process_batch(batch)

# 及时释放资源
with open('large_file.txt') as f:
    data = f.read()
    # 处理数据
# 文件自动关闭
```

#### 3. 并发优化

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

class AsyncVisionProcessor:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def process_frame(self, frame):
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            self.executor, self._cpu_intensive_task, frame
        )
        return result
```

### 昇腾310B优化

#### 1. 模型优化

```bash
# 使用ATC工具转换模型
atc --model=model.onnx \
    --framework=5 \
    --output=model \
    --input_format=NCHW \
    --input_shape="input:1,3,416,416" \
    --log=error \
    --soc_version=Ascend310B1
```

#### 2. 推理优化

```python
class OptimizedInference:
    def __init__(self, model_path, batch_size=4):
        self.batch_size = batch_size
        self.model = self.load_model(model_path)
        self.input_buffer = []
    
    def infer_batch(self, images):
        # 批量推理提高吞吐量
        if len(images) < self.batch_size:
            # 填充到批大小
            images.extend([images[-1]] * (self.batch_size - len(images)))
        
        return self.model.infer(images)
```

## 调试技巧

### 日志调试

```python
from src.utils.logger import get_logger

logger = get_logger(__name__)

def debug_function():
    logger.debug("开始执行函数")
    try:
        result = complex_operation()
        logger.info(f"操作成功，结果: {result}")
        return result
    except Exception as e:
        logger.error(f"操作失败: {e}", exc_info=True)
        raise
```

### 性能分析

```python
import cProfile
import pstats
from functools import wraps

def profile_function(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        pr = cProfile.Profile()
        pr.enable()
        result = func(*args, **kwargs)
        pr.disable()
        
        stats = pstats.Stats(pr)
        stats.sort_stats('cumulative')
        stats.print_stats(10)  # 显示前10个最耗时的函数
        
        return result
    return wrapper

@profile_function
def expensive_operation():
    # 耗时操作
    pass
```

### 可视化调试

```python
import matplotlib.pyplot as plt
import cv2

def visualize_detection_results(image, detections):
    """可视化检测结果"""
    vis_image = image.copy()
    
    for detection in detections:
        x1, y1, x2, y2 = detection['bbox']
        confidence = detection['confidence']
        class_name = detection['class']
        
        cv2.rectangle(vis_image, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(vis_image, f"{class_name}: {confidence:.2f}", 
                   (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
    
    plt.figure(figsize=(12, 8))
    plt.imshow(cv2.cvtColor(vis_image, cv2.COLOR_BGR2RGB))
    plt.title("Detection Results")
    plt.axis('off')
    plt.show()
```

## 常见问题

### Q1: 如何添加新的传感器？

**A**: 在`SensorManager`中添加新的传感器类：

```python
class NewSensor:
    def __init__(self, config):
        self.config = config
        self.initialize()
    
    def initialize(self):
        # 初始化传感器
        pass
    
    def read_data(self):
        # 读取传感器数据
        return data

# 在SensorManager中注册
class SensorManager:
    def __init__(self, config):
        self.sensors = {
            'ultrasonic': UltrasonicSensor(config),
            'camera': CameraManager(config),
            'new_sensor': NewSensor(config)  # 添加新传感器
        }
```

### Q2: 如何优化路径规划性能？

**A**: 
1. 使用分层路径规划
2. 实现路径缓存
3. 采用增量式规划
4. 优化地图表示

### Q3: 如何处理实时性要求？

**A**:
1. 使用多线程/异步处理
2. 优化算法复杂度
3. 减少数据拷贝
4. 使用硬件加速

### Q4: 如何扩展控制算法？

**A**: 继承基础控制器类：

```python
class CustomController(BaseController):
    def __init__(self, config):
        super().__init__(config)
        # 自定义初始化
    
    def compute_control(self, state, reference):
        # 实现自定义控制算法
        return control_command
```

### Q5: 如何进行系统集成测试？

**A**: 
1. 使用模拟器进行初步测试
2. 分模块逐步集成
3. 使用真实硬件进行最终测试
4. 建立自动化测试流程

---

## 贡献指南

1. Fork项目到个人仓库
2. 创建功能分支：`git checkout -b feature/new-feature`
3. 提交更改：`git commit -am 'Add new feature'`
4. 推送分支：`git push origin feature/new-feature`
5. 创建Pull Request

### 代码审查清单

- [ ] 代码符合项目规范
- [ ] 添加了适当的测试
- [ ] 更新了相关文档
- [ ] 通过了所有测试
- [ ] 没有引入新的安全问题

---

**注意**: 本指南会随着项目发展持续更新，请定期查看最新版本。