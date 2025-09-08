# 智能小车项目

基于昇腾310B平台的自主导航智能小车系统

## 项目概述

本项目构建了一个具备自主导航、障碍物避让、自动循迹等功能的智能小车。该小车集成了计算机视觉、路径规划、运动控制等多项AI技术，能够在复杂环境中自主行驶，为无人驾驶、服务机器人、智能巡检等应用领域提供技术验证平台。

相比传统的遥控小车，智能小车具备环境感知、决策规划和自主执行的能力，代表了移动机器人技术的发展方向。

## 主要特性

### 🚗 自主导航
- 基于传感器融合的环境感知
- 实时路径规划和动态避障
- 多种导航模式支持

### 🎯 目标检测
- 基于YOLO的实时目标检测
- 昇腾310B硬件加速推理
- 多类别目标识别和跟踪

### 🛣️ 路径识别
- 传统计算机视觉算法
- 深度学习路径检测
- 车道线识别和中心线计算

### 🎮 运动控制
- PID控制算法
- 轨迹跟踪控制
- 差速驱动控制

### 🚧 障碍物避让
- 动态窗口法（DWA）
- 人工势场法（APF）
- 实时避障决策

### 📊 系统监控
- 实时性能监控
- 系统健康检查
- 数据可视化

## 系统架构

```
智能小车系统
├── 硬件接口层
│   ├── 电机控制器
│   └── 传感器管理器
├── 计算机视觉模块
│   ├── 摄像头管理器
│   ├── 目标检测器
│   └── 路径检测器
├── AI推理引擎
│   └── 昇腾310B推理引擎
├── 导航模块
│   └── 路径规划器
├── 运动控制模块
│   ├── PID控制器
│   ├── 轨迹跟踪器
│   └── 障碍物避让
└── 工具模块
    ├── 配置管理器
    ├── 日志管理器
    ├── 性能监控器
    └── 数学工具
```

## 技术栈

- **硬件平台**: 昇腾310B AI处理器
- **编程语言**: Python 3.8+
- **深度学习框架**: PyTorch, ONNX
- **计算机视觉**: OpenCV
- **数值计算**: NumPy, SciPy
- **路径规划**: A*, RRT, RRT*
- **控制算法**: PID, Pure Pursuit, Stanley
- **避障算法**: DWA, APF

## 项目结构

```
ascend310-exp/case6/
├── src/                    # 源代码目录
│   ├── hardware/          # 硬件接口模块
│   │   ├── __init__.py
│   │   ├── motor_controller.py
│   │   └── sensor_manager.py
│   ├── vision/            # 计算机视觉模块
│   │   ├── __init__.py
│   │   ├── camera_manager.py
│   │   ├── object_detector.py
│   │   └── path_detector.py
│   ├── ai/                # AI推理模块
│   │   ├── __init__.py
│   │   └── ascend_inference.py
│   ├── navigation/        # 导航模块
│   │   ├── __init__.py
│   │   └── path_planner.py
│   ├── control/           # 运动控制模块
│   │   ├── __init__.py
│   │   ├── pid_controller.py
│   │   ├── trajectory_tracker.py
│   │   └── obstacle_avoidance.py
│   ├── utils/             # 工具模块
│   │   ├── __init__.py
│   │   ├── config_manager.py
│   │   ├── logger.py
│   │   ├── performance_monitor.py
│   │   └── math_utils.py
│   └── main.py            # 主程序入口
├── config/                # 配置文件目录
│   └── default_config.yaml
├── models/                # 模型文件目录
├── data/                  # 数据目录
├── tests/                 # 测试目录
├── docs/                  # 文档目录
├── requirements.txt       # Python依赖包
└── README.md             # 项目说明文档
```

## 快速开始

### 环境要求

- Python 3.8 或更高版本
- 昇腾310B开发板
- 摄像头设备
- 电机和传感器硬件

### 安装依赖

```bash
# 克隆项目
git clone <repository-url>
cd ascend310-exp/case6

# 安装Python依赖
pip install -r requirements.txt

# 安装昇腾开发环境（根据官方文档）
# 安装CANN工具包
# 配置环境变量
```

### 配置系统

1. 复制默认配置文件：
```bash
cp config/default_config.yaml config/config.yaml
```

2. 根据实际硬件配置修改 `config/config.yaml`

3. 准备模型文件：
   - 将YOLO模型文件放入 `models/` 目录
   - 将路径检测模型文件放入 `models/` 目录

### 运行系统

```bash
# 运行主程序
python src/main.py

# 或指定配置文件
python src/main.py config/config.yaml
```

### 运行模式

系统支持三种运行模式：

1. **手动模式** (`manual`): 手动控制，用于调试
2. **自动模式** (`auto`): 自主导航，包含避障功能
3. **路径跟踪模式** (`path_following`): 基于视觉的路径跟踪

## 使用说明

### 系统启动

1. 确保硬件连接正确
2. 启动系统：`python src/main.py`
3. 系统会自动初始化各个模块
4. 默认启动路径跟踪模式

### 模式切换

在系统运行过程中，可以通过API或配置文件切换运行模式。

### 紧急停车

按 `Ctrl+C` 或发送 `SIGTERM` 信号可以安全停止系统。

## API文档

### 主系统类 (SmartCarSystem)

```python
from src.main import SmartCarSystem

# 创建系统实例
car_system = SmartCarSystem(config_path="config/config.yaml")

# 初始化系统
success = car_system.initialize()

# 启动系统
car_system.start()

# 停止系统
car_system.stop()

# 获取系统状态
status = car_system.get_status()
```

### 导航服务 (NavigationService)

```python
from src.navigation import NavigationService, NavigationGoal

# 创建导航服务
nav_service = NavigationService(config)

# 设置导航目标
goal = NavigationGoal(x=5.0, y=3.0, theta=0.0)
success = nav_service.navigate_to(goal)

# 停止导航
nav_service.stop_navigation()

# 获取导航状态
status = nav_service.get_status()
```

### 自动循迹服务 (LineFollowingService)

```python
from src.navigation import LineFollowingService

# 创建循迹服务
line_service = LineFollowingService(config)

# 开始循迹
success = line_service.start_following()

# 处理图像帧
command = line_service.process_frame(image)

# 停止循迹
line_service.stop_following()
```

### 硬件控制接口

```python
from src.hardware import MotorController, SensorManager

# 电机控制
motor = MotorController(config)
motor.set_speed(left_speed=0.5, right_speed=0.5)
motor.stop()

# 传感器管理
sensors = SensorManager(config)
distance = sensors.get_ultrasonic_distance()
image = sensors.get_camera_image()
```

### 计算机视觉接口

```python
from src.vision import ObjectDetector, PathDetector

# 目标检测
detector = ObjectDetector(model_path="models/yolo.om")
detections = detector.detect(image)

# 路径检测
path_detector = PathDetector(config)
path_info = path_detector.detect_path(image)
```

## 开发指南

### 添加新功能

1. 在相应模块目录下创建新文件
2. 实现功能类，继承相应的基类
3. 在配置文件中添加相关配置
4. 在主程序中集成新功能

### 自定义算法

- **路径规划**: 在 `navigation/path_planner.py` 中添加新算法
- **控制算法**: 在 `control/` 目录下添加新控制器
- **检测算法**: 在 `vision/` 目录下添加新检测器

### 硬件适配

- 修改 `hardware/` 模块中的硬件接口
- 根据实际硬件更新GPIO引脚配置
- 调整传感器参数和校准数据

## 性能优化

### 昇腾310B优化

- 使用昇腾推理引擎进行模型加速
- 优化模型量化和压缩
- 合理配置内存和计算资源

### 系统优化

- 调整线程优先级和调度策略
- 优化数据流和缓存机制
- 监控系统资源使用情况

## 测试

```bash
# 运行单元测试
pytest tests/

# 运行覆盖率测试
pytest --cov=src tests/

# 运行性能测试
python tests/performance_test.py
```

## 故障排除

### 常见问题

1. **摄像头无法打开**
   - 检查摄像头连接
   - 确认设备权限
   - 检查摄像头驱动

2. **模型加载失败**
   - 检查模型文件路径
   - 确认模型格式兼容性
   - 检查昇腾环境配置

3. **硬件控制异常**
   - 检查GPIO权限
   - 确认硬件连接
   - 检查电源供应

4. **性能问题**
   - 检查CPU和内存使用率
   - 优化算法参数
   - 调整线程配置

### 日志分析

系统日志保存在 `logs/` 目录下，包含：
- 系统运行日志
- 性能监控数据
- 错误和异常信息

## 贡献指南

1. Fork 项目
2. 创建功能分支
3. 提交更改
4. 推送到分支
5. 创建 Pull Request

### 代码规范

- 遵循 PEP 8 代码风格
- 添加适当的注释和文档字符串
- 编写单元测试
- 更新相关文档

## 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

## 联系方式

- 项目维护者：[维护者姓名]
- 邮箱：[邮箱地址]
- 项目主页：[项目URL]

## 致谢

感谢以下开源项目和技术社区的支持：

- OpenCV 计算机视觉库
- PyTorch 深度学习框架
- 昇腾AI计算平台
- Python 科学计算生态

## 更新日志

### v1.0.0 (2024-01-XX)
- 初始版本发布
- 实现基础的自主导航功能
- 支持目标检测和路径跟踪
- 集成昇腾310B推理加速

---

**注意**: 本项目仅用于学习和研究目的，实际部署时请确保符合相关安全规范和法律法规。