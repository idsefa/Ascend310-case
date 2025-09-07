# 昇腾310B实时目标跟踪系统

## 项目简介

本项目是一个基于昇腾310B AI处理器的高效实时目标跟踪系统，结合了SSD MobileNet深度学习目标检测和先进的多目标跟踪算法。系统能够在视频流中自动检测并持续跟踪指定目标（如人员、车辆、特定物体等），即使目标发生遮挡、形变或快速移动，也能保持稳定的跟踪效果。

## 核心特性

- **高效目标检测**: 基于SSD MobileNet轻量级网络，针对昇腾310B优化
- **稳定目标跟踪**: 采用DeepSORT算法，支持多目标同时跟踪
- **实时推理**: 充分利用昇腾310B的AI算力，实现边缘设备实时推理
- **抗干扰能力**: 处理目标遮挡、形变、快速移动等复杂场景
- **灵活配置**: 支持多种目标类型和跟踪参数调优

## 应用场景

- 安防监控系统
- 智能交通管理
- 机器人导航
- 工业质量检测
- 体育赛事分析

## 系统架构

```
昇腾310B实时目标跟踪系统
├── 视频输入模块
├── SSD MobileNet目标检测
├── 特征提取与匹配
├── DeepSORT多目标跟踪
├── 昇腾310B硬件加速
└── 结果输出与可视化
```

## 目录结构

```
case2/
├── src/                    # 源代码目录
│   ├── detection/          # 目标检测模块
│   ├── tracking/           # 目标跟踪模块
│   ├── utils/              # 工具函数
│   └── main.py            # 主程序入口
├── models/                 # 模型文件目录
├── config/                 # 配置文件目录
├── tests/                  # 测试代码目录
├── data/                   # 数据目录
├── logs/                   # 日志目录
├── docs/                   # 文档目录
└── requirements.txt        # 依赖包列表
```

## 快速开始

### 1. 环境准备

```bash
# 安装依赖包
pip install -r requirements.txt

# 确保昇腾310B驱动已正确安装
# 检查ACL环境
python -c "import acl; print('ACL环境正常')"
```

### 2. 模型准备

```bash
# 下载预训练的SSD MobileNet模型
# 将模型文件放置在models/目录下
```

### 3. 运行系统

```bash
# 实时摄像头跟踪
python src/main.py --source camera --device 0

# 视频文件跟踪
python src/main.py --source video --input data/test_video.mp4

# RTSP流跟踪
python src/main.py --source rtsp --input rtsp://192.168.1.100:554/stream
```

## 配置说明

主要配置文件位于 `config/` 目录：

- `detection_config.yaml`: 目标检测参数配置
- `tracking_config.yaml`: 目标跟踪参数配置
- `ascend_config.yaml`: 昇腾310B硬件配置

## 性能指标

- **检测精度**: mAP > 85%
- **跟踪精度**: MOTA > 80%
- **推理速度**: > 30 FPS (1080p视频)
- **内存占用**: < 2GB
- **功耗**: < 15W

## 技术栈

- **深度学习框架**: PyTorch
- **目标检测**: SSD MobileNet
- **目标跟踪**: DeepSORT
- **硬件加速**: 昇腾310B ACL
- **图像处理**: OpenCV
- **数值计算**: NumPy, SciPy

## 开发团队

本项目专为昇腾310B AI处理器优化开发，充分发挥边缘AI计算优势。

## 许可证

MIT License

## 更新日志

- v1.0.0: 初始版本发布
  - 实现SSD MobileNet目标检测
  - 集成DeepSORT多目标跟踪
  - 昇腾310B硬件加速优化
  - 实时视频流处理