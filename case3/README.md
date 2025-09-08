# 隔空弹琴系统

基于昇腾310B AI算力的实时手势识别音乐系统

## 项目简介

隔空弹琴系统是一个创新的音乐交互系统，利用昇腾310B的强大AI算力，实时识别用户的手势或特定图像标记，并将其转换为相应的音符和音效，从而实现"隔空弹琴"的神奇效果。

### 主要特性

- 🎵 **实时手势识别**: 基于昇腾310B AI推理引擎的高精度手势识别
- 🎹 **音符映射**: 将手势动作映射为钢琴音符和音效
- 🎨 **可视化界面**: 直观的图形用户界面，实时显示识别结果
- ⚡ **低延迟处理**: 优化的处理流程，确保实时响应
- 🔧 **灵活配置**: 支持多种参数调节和自定义设置
- 📊 **性能监控**: 实时性能统计和系统状态监控

## 系统架构

```
隔空弹琴系统
├── 视频捕获模块      # 实时摄像头数据采集
├── 昇腾AI推理引擎    # 基于昇腾310B的AI推理
├── 手势识别模块      # 手势检测和分类算法
├── 音频引擎         # 音符生成和音效播放
├── 用户界面         # 图形化操作界面
└── 配置管理         # 系统参数和设置管理
```

## 环境要求

### 硬件要求
- 昇腾310B AI处理器
- USB摄像头或内置摄像头
- 音频输出设备（扬声器/耳机）
- 内存: 4GB以上
- 存储: 2GB可用空间

### 软件要求
- Python 3.8+
- 昇腾CANN开发套件
- OpenCV 4.5+
- PyQt5/PySide2 (GUI模式)
- PyAudio (音频播放)

## 安装指南

### 1. 克隆项目
```bash
git clone <repository-url>
cd case3
```

### 2. 安装Python依赖
```bash
pip install -r requirements.txt
```

### 3. 安装昇腾CANN
请参考华为昇腾官方文档安装CANN开发套件：
- [昇腾CANN安装指南](https://www.hiascend.com/document)

### 4. 配置系统
编辑 `config.yaml` 文件，根据您的硬件环境调整配置参数。

## 使用说明

### 启动系统

#### GUI模式（推荐）
```bash
python main.py
```

#### 无头模式
```bash
python main.py --headless
```

#### 指定配置文件
```bash
python main.py --config custom_config.yaml
```

#### 调试模式
```bash
python main.py --log-level DEBUG
```

### 手势说明

系统支持以下手势识别：

| 手势 | 音符 | 说明 |
|------|------|------|
| 握拳 | C4 | 中央C音 |
| 张开手掌 | D4 | D音 |
| 竖起食指 | E4 | E音 |
| 比划"OK" | F4 | F音 |
| 竖起拇指 | G4 | G音 |
| 比划"V" | A4 | A音 |
| 摇摆手势 | B4 | B音 |
| 无手势 | 静音 | 停止播放 |

### 界面操作

#### 控制面板
- **启动/停止**: 控制系统运行状态
- **音量调节**: 调整音频输出音量
- **摄像头选择**: 切换不同的摄像头设备
- **置信度阈值**: 调整手势识别的敏感度
- **显示选项**: 控制界面显示元素

#### 性能监控
- **实时FPS**: 视频处理帧率
- **识别延迟**: 手势识别响应时间
- **系统资源**: CPU和内存使用情况
- **统计信息**: 累计处理数据

## 配置文件说明

`config.yaml` 包含以下主要配置项：

```yaml
# 系统基础配置
system:
  name: "隔空弹琴系统"
  version: "1.0.0"
  debug: false

# 昇腾AI推理配置
ascend_ai:
  device_id: 0
  model_path: "models/gesture_model.om"
  batch_size: 1

# 视频捕获配置
video_capture:
  camera_index: 0
  resolution: [1280, 720]
  fps: 30

# 手势识别配置
gesture_recognition:
  confidence_threshold: 0.7
  smoothing_frames: 5
  note_mapping:
    fist: "C4"
    open_palm: "D4"
    # ... 更多映射

# 音频配置
audio:
  sample_rate: 44100
  channels: 2
  volume: 0.8
  effects:
    reverb: 0.3
    attack: 0.1
    decay: 0.2
```

## 开发指南

### 项目结构
```
case3/
├── main.py                 # 主程序入口
├── config.yaml            # 配置文件
├── requirements.txt       # Python依赖
├── src/                   # 源代码目录
│   ├── core/             # 核心功能模块
│   │   ├── ascend_inference.py    # 昇腾推理引擎
│   │   ├── gesture_recognizer.py  # 手势识别器
│   │   ├── video_capture.py       # 视频捕获
│   │   └── audio_engine.py        # 音频引擎
│   ├── ui/               # 用户界面
│   │   └── main_window.py         # 主窗口
│   └── utils/            # 工具模块
│       ├── config_manager.py      # 配置管理
│       └── logger_setup.py        # 日志设置
├── models/               # AI模型文件
├── logs/                 # 日志文件
├── data/                 # 数据文件
└── recordings/           # 录制文件
```

### 添加新手势

1. 在 `config.yaml` 中添加手势映射：
```yaml
gesture_recognition:
  note_mapping:
    new_gesture: "C5"  # 新手势映射到C5音符
```

2. 训练或更新AI模型以识别新手势

3. 重启系统使配置生效

### 自定义音效

1. 修改音频引擎的音符生成算法
2. 添加新的音效文件
3. 更新音符映射配置

## 故障排除

### 常见问题

#### 1. 摄像头无法打开
- 检查摄像头是否被其他程序占用
- 确认摄像头驱动正常安装
- 尝试更改 `camera_index` 配置

#### 2. 昇腾推理失败
- 确认昇腾CANN正确安装
- 检查模型文件路径是否正确
- 验证设备ID配置

#### 3. 音频无输出
- 检查音频设备连接
- 确认PyAudio正确安装
- 调整音量设置

#### 4. 手势识别不准确
- 调整置信度阈值
- 改善光照条件
- 确保手势清晰可见

### 日志分析

系统日志保存在 `logs/` 目录下，包含详细的运行信息和错误记录。

## 性能优化

### 提升识别精度
- 使用高质量摄像头
- 确保充足的光照
- 调整摄像头角度和距离
- 优化手势动作的标准化

### 降低系统延迟
- 降低视频分辨率
- 调整处理帧率
- 优化AI模型
- 使用更快的硬件

## 贡献指南

欢迎提交Issue和Pull Request来改进项目：

1. Fork项目
2. 创建特性分支
3. 提交更改
4. 推送到分支
5. 创建Pull Request

## 许可证

本项目采用MIT许可证，详见LICENSE文件。

## 联系方式

如有问题或建议，请通过以下方式联系：

- 项目Issues: [GitHub Issues]()
- 邮箱: [your-email@example.com]()

## 致谢

感谢华为昇腾团队提供的AI计算平台支持。

---

**隔空弹琴系统 v1.0.0**  
*让音乐触手可及，让创意自由飞翔*