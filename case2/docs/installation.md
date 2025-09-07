# 昇腾310B实时目标跟踪系统 - 安装指南

## 系统要求

### 硬件要求
- 昇腾310B AI处理器
- 内存: 8GB以上
- 存储: 20GB可用空间
- USB摄像头或网络摄像头（可选）

### 软件要求
- Ubuntu 18.04/20.04 或 CentOS 7.6+
- Python 3.7-3.9
- 昇腾CANN开发套件 5.0+
- CUDA 11.0+（可选，用于GPU推理）

## 昇腾环境安装

### 1. 安装昇腾CANN开发套件

```bash
# 下载CANN开发套件
wget https://ascend-repo.obs.cn-east-2.myhuaweicloud.com/CANN/CANN%205.1.RC2/Ascend-cann-toolkit_5.1.RC2_linux-x86_64.run

# 安装CANN工具包
chmod +x Ascend-cann-toolkit_5.1.RC2_linux-x86_64.run
./Ascend-cann-toolkit_5.1.RC2_linux-x86_64.run --install

# 设置环境变量
source /usr/local/Ascend/ascend-toolkit/set_env.sh
```

### 2. 验证昇腾环境

```bash
# 检查设备状态
npu-smi info

# 验证ACL库
python3 -c "import acl; print('ACL库安装成功')"
```

## Python环境安装

### 1. 创建虚拟环境

```bash
# 使用conda创建环境
conda create -n ascend_tracking python=3.8
conda activate ascend_tracking

# 或使用venv创建环境
python3 -m venv ascend_tracking
source ascend_tracking/bin/activate
```

### 2. 安装依赖包

```bash
# 进入项目目录
cd ascend310-exp/case2

# 安装基础依赖
pip install -r requirements.txt

# 安装昇腾相关包
pip install ais-bench
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

### 3. 安装可选依赖

```bash
# 安装GUI界面依赖
pip install tkinter

# 安装Web界面依赖
pip install flask flask-socketio

# 安装高级优化依赖
pip install scikit-learn scipy

# 安装可视化依赖
pip install matplotlib seaborn plotly
```

## 模型准备

### 1. 下载预训练模型

```bash
# 创建模型目录
mkdir -p models

# 下载SSD MobileNet模型
wget -O models/ssd_mobilenet_v2.onnx \
  https://github.com/onnx/models/raw/main/vision/object_detection_segmentation/ssd-mobilenetv1/model/ssd_mobilenet_v1_10.onnx

# 下载DeepSORT特征提取模型
wget -O models/deep_sort_feature.onnx \
  https://github.com/mikel-brostrom/Yolov5_DeepSort_Pytorch/releases/download/v1.0/osnet_x0_25_msmt17.onnx
```

### 2. 转换模型格式

```bash
# 转换SSD模型为OM格式
python tools/model_converter.py \
  --input_model models/ssd_mobilenet_v2.onnx \
  --output_model models/ssd_mobilenet_v2.om \
  --framework onnx \
  --input_shape "1,3,300,300"

# 转换特征提取模型
python tools/model_converter.py \
  --input_model models/deep_sort_feature.onnx \
  --output_model models/deep_sort_feature.om \
  --framework onnx \
  --input_shape "1,3,256,128"
```

## 配置文件设置

### 1. 复制默认配置

```bash
# 复制默认配置文件
cp config/default_config.yaml config/my_config.yaml
```

### 2. 修改配置参数

编辑 `config/my_config.yaml`：

```yaml
# 昇腾设备配置
ascend:
  device_id: 0  # 修改为你的设备ID
  model_path: "models/ssd_mobilenet_v2.om"  # 确保路径正确

# 检测配置
detection:
  model_path: "models/ssd_mobilenet_v2.om"
  confidence_threshold: 0.5
  nms_threshold: 0.5

# 跟踪配置
tracking:
  feature_model_path: "models/deep_sort_feature.om"
  algorithm: "deepsort"
```

## 验证安装

### 1. 运行基础测试

```bash
# 测试昇腾推理
python -c "from src.detection.ascend_inference import AscendInference; print('昇腾推理模块正常')"

# 测试检测器
python -c "from src.detection.ssd_detector import SSDDetector; print('检测器模块正常')"

# 测试跟踪器
python -c "from src.tracking.deepsort_tracker import DeepSORTTracker; print('跟踪器模块正常')"
```

### 2. 运行演示程序

```bash
# 运行合成数据测试
python demo.py --mode synthetic --config config/my_config.yaml

# 运行摄像头测试（如果有摄像头）
python demo.py --mode camera --config config/my_config.yaml

# 运行视频文件测试
python demo.py --mode video --input test_video.mp4 --config config/my_config.yaml
```

## 常见问题解决

### 1. 昇腾设备问题

**问题**: `npu-smi info` 显示无设备

**解决方案**:
```bash
# 检查驱动安装
lsmod | grep drv_pcie_vfio

# 重新安装驱动
sudo /usr/local/Ascend/driver/tools/upgrade-tool --package-path=/path/to/driver.run
```

**问题**: ACL初始化失败

**解决方案**:
```bash
# 检查环境变量
echo $ASCEND_OPP_PATH
echo $LD_LIBRARY_PATH

# 重新设置环境
source /usr/local/Ascend/ascend-toolkit/set_env.sh
```

### 2. 模型转换问题

**问题**: ONNX模型转换失败

**解决方案**:
```bash
# 检查ATC工具
which atc

# 使用详细日志
atc --model=model.onnx --framework=5 --output=model --soc_version=Ascend310B1 --log=debug
```

### 3. 依赖包问题

**问题**: OpenCV安装失败

**解决方案**:
```bash
# 使用conda安装
conda install opencv

# 或使用系统包管理器
sudo apt-get install python3-opencv
```

**问题**: PyTorch版本冲突

**解决方案**:
```bash
# 卸载现有版本
pip uninstall torch torchvision

# 安装CPU版本
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

### 4. 性能问题

**问题**: 推理速度慢

**解决方案**:
1. 检查模型是否正确转换为OM格式
2. 调整batch size和输入尺寸
3. 启用多线程处理
4. 使用性能分析工具：

```bash
# 运行性能测试
python tools/benchmark.py --config config/my_config.yaml
```

## 下一步

安装完成后，请参考以下文档：

- [快速开始指南](quickstart.md) - 学习基本使用方法
- [API文档](api.md) - 了解详细的API接口
- [配置指南](configuration.md) - 深入了解配置选项
- [部署指南](deployment.md) - 生产环境部署

## 技术支持

如果遇到问题，请：

1. 查看 [FAQ文档](faq.md)
2. 检查 [已知问题列表](known_issues.md)
3. 提交Issue到项目仓库
4. 联系技术支持团队

---

**注意**: 本安装指南基于昇腾CANN 5.1版本编写，其他版本可能需要调整部分步骤。