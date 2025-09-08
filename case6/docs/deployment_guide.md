# 部署指南

## 目录

- [系统要求](#系统要求)
- [硬件配置](#硬件配置)
- [软件安装](#软件安装)
- [环境配置](#环境配置)
- [系统部署](#系统部署)
- [性能调优](#性能调优)
- [监控与维护](#监控与维护)
- [故障排除](#故障排除)

## 系统要求

### 最低配置要求

| 组件 | 最低要求 | 推荐配置 |
|------|----------|----------|
| CPU | ARM Cortex-A55 四核 | ARM Cortex-A78 八核 |
| 内存 | 4GB RAM | 8GB RAM |
| 存储 | 32GB eMMC | 64GB NVMe SSD |
| AI处理器 | 昇腾310B | 昇腾310B |
| 操作系统 | Ubuntu 20.04 | Ubuntu 22.04 LTS |

### 支持的平台

- **开发板**: Atlas 200 DK, Atlas 200I DK A2
- **边缘设备**: Atlas 500 Pro
- **服务器**: Atlas 800 (用于开发和测试)

## 硬件配置

### 核心硬件清单

#### 必需硬件

1. **主控板**
   - 昇腾310B开发板
   - 电源适配器 (12V/3A)
   - MicroSD卡 (64GB Class 10)

2. **传感器模块**
   - USB摄像头 (1080p, 30fps)
   - 超声波传感器 HC-SR04
   - IMU传感器 MPU6050 (可选)

3. **执行器**
   - 直流减速电机 x2
   - 电机驱动板 L298N
   - 车轮和底盘

4. **电源系统**
   - 锂电池组 (11.1V, 2200mAh)
   - 电源管理模块
   - 充电器

#### 可选硬件

1. **扩展传感器**
   - 激光雷达 (RPLIDAR A1)
   - GPS模块
   - 温湿度传感器

2. **通信模块**
   - WiFi模块
   - 蓝牙模块
   - 4G/5G模块

### 硬件连接图

```
昇腾310B开发板
├── USB接口
│   ├── 摄像头 (USB 2.0)
│   └── 键盘/鼠标 (调试用)
├── GPIO接口
│   ├── 超声波传感器
│   │   ├── Trig Pin → GPIO 18
│   │   └── Echo Pin → GPIO 24
│   ├── 电机驱动器
│   │   ├── Motor1 → GPIO 19, 26
│   │   └── Motor2 → GPIO 20, 21
│   └── IMU传感器 (I2C)
│       ├── SDA → GPIO 2
│       └── SCL → GPIO 3
├── 电源接口
│   └── 12V DC输入
└── 网络接口
    ├── 以太网 (调试用)
    └── WiFi (运行时)
```

### 硬件装配步骤

1. **底盘组装**
   ```bash
   # 1. 安装电机到底盘
   # 2. 连接车轮到电机
   # 3. 固定开发板到底盘
   # 4. 安装传感器支架
   ```

2. **电路连接**
   ```bash
   # 1. 连接电机驱动器
   # 2. 连接传感器
   # 3. 连接电源系统
   # 4. 检查所有连接
   ```

3. **系统测试**
   ```bash
   # 测试电机控制
   python tests/test_motor.py
   
   # 测试传感器
   python tests/test_sensors.py
   
   # 测试摄像头
   python tests/test_camera.py
   ```

## 软件安装

### 操作系统安装

#### 1. 下载系统镜像

```bash
# 下载Ubuntu 20.04 for ARM64
wget https://releases.ubuntu.com/20.04/ubuntu-20.04.6-desktop-arm64.iso

# 或使用华为提供的定制镜像
wget https://ascend.huawei.com/downloads/ubuntu-20.04-ascend.img
```

#### 2. 制作启动盘

```bash
# 使用dd命令制作启动盘
sudo dd if=ubuntu-20.04-ascend.img of=/dev/sdX bs=4M status=progress
sync
```

#### 3. 系统初始化

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础工具
sudo apt install -y git vim curl wget build-essential

# 配置时区
sudo timedatectl set-timezone Asia/Shanghai

# 配置网络
sudo netplan apply
```

### 昇腾开发环境安装

#### 1. 安装CANN工具包

```bash
# 下载CANN工具包
wget https://ascend.huawei.com/downloads/cann-toolkit-6.0.1.tar.gz

# 解压安装包
tar -xzf cann-toolkit-6.0.1.tar.gz
cd cann-toolkit-6.0.1

# 安装CANN
sudo ./install.sh --install-path=/usr/local/Ascend

# 配置环境变量
echo 'source /usr/local/Ascend/ascend-toolkit/set_env.sh' >> ~/.bashrc
source ~/.bashrc
```

#### 2. 验证安装

```bash
# 检查设备状态
npu-smi info

# 运行样例程序
cd /usr/local/Ascend/ascend-toolkit/samples/python/level1_single_api/1_acl/acl_execute_model
python3 acl_execute_model.py
```

### Python环境配置

#### 1. 安装Python依赖管理工具

```bash
# 安装pip和virtualenv
sudo apt install -y python3-pip python3-venv

# 升级pip
pip3 install --upgrade pip

# 安装pipenv (推荐)
pip3 install pipenv
```

#### 2. 创建项目环境

```bash
# 克隆项目
git clone <repository-url>
cd ascend310-exp/case6

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装项目依赖
pip install -r requirements.txt
```

## 环境配置

### 系统配置

#### 1. GPIO权限配置

```bash
# 添加用户到gpio组
sudo usermod -a -G gpio $USER

# 配置GPIO权限
sudo chmod 666 /dev/gpiomem

# 创建udev规则
sudo tee /etc/udev/rules.d/99-gpio.rules << EOF
SUBSYSTEM=="gpio", KERNEL=="gpiochip*", ACTION=="add", PROGRAM="/bin/sh -c 'chown root:gpio /sys/class/gpio/export /sys/class/gpio/unexport ; chmod 220 /sys/class/gpio/export /sys/class/gpio/unexport'"
SUBSYSTEM=="gpio", KERNEL=="gpio*", ACTION=="add", PROGRAM="/bin/sh -c 'chown root:gpio /sys%p/active_low /sys%p/direction /sys%p/edge /sys%p/value ; chmod 660 /sys%p/active_low /sys%p/direction /sys%p/edge /sys%p/value'"
EOF

# 重新加载udev规则
sudo udevadm control --reload-rules
sudo udevadm trigger
```

#### 2. 摄像头权限配置

```bash
# 添加用户到video组
sudo usermod -a -G video $USER

# 配置摄像头权限
sudo chmod 666 /dev/video*

# 创建摄像头udev规则
sudo tee /etc/udev/rules.d/99-camera.rules << EOF
SUBSYSTEM=="video4linux", GROUP="video", MODE="0664"
EOF
```

#### 3. 系统服务配置

```bash
# 创建系统服务文件
sudo tee /etc/systemd/system/smart-car.service << EOF
[Unit]
Description=Smart Car Navigation System
After=network.target

[Service]
Type=simple
User=ascend
WorkingDirectory=/home/ascend/ascend310-exp/case6
Environment=PATH=/home/ascend/ascend310-exp/case6/venv/bin
ExecStart=/home/ascend/ascend310-exp/case6/venv/bin/python src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# 启用服务
sudo systemctl enable smart-car.service
```

### 项目配置

#### 1. 配置文件设置

```bash
# 复制默认配置
cp config/default_config.yaml config/config.yaml

# 编辑配置文件
vim config/config.yaml
```

#### 2. 配置文件示例

```yaml
# 硬件配置
hardware:
  camera:
    device_id: 0
    resolution: [640, 480]
    fps: 30
    auto_exposure: true
  
  sensors:
    ultrasonic:
      trigger_pin: 18
      echo_pin: 24
      max_distance: 400
      timeout: 30000
  
  motors:
    left_motor:
      pins: [19, 26]
      pwm_frequency: 1000
      max_speed: 100
    right_motor:
      pins: [20, 21]
      pwm_frequency: 1000
      max_speed: 100

# AI配置
ai:
  model_path: "models/yolo_detection.om"
  device_id: 0
  batch_size: 1
  input_shape: [3, 416, 416]
  confidence_threshold: 0.5
  nms_threshold: 0.4

# 导航配置
navigation:
  path_planning:
    algorithm: "astar"
    map_resolution: 0.1
    safety_margin: 0.5
    max_iterations: 1000
  
  obstacle_avoidance:
    algorithm: "dwa"
    look_ahead_distance: 1.0
    safety_distance: 0.3

# 控制配置
control:
  pid:
    linear:
      kp: 1.0
      ki: 0.1
      kd: 0.05
      max_output: 1.0
    angular:
      kp: 2.0
      ki: 0.2
      kd: 0.1
      max_output: 1.0
  
  trajectory_tracking:
    algorithm: "pure_pursuit"
    lookahead_distance: 0.5
    max_angular_velocity: 1.0

# 系统配置
system:
  log_level: "INFO"
  log_file: "logs/system.log"
  performance_monitoring: true
  safety_checks: true
```

## 系统部署

### 自动化部署脚本

#### 1. 创建部署脚本

```bash
#!/bin/bash
# deploy.sh - 自动化部署脚本

set -e

echo "开始部署智能小车系统..."

# 检查系统要求
echo "检查系统要求..."
if ! command -v python3 &> /dev/null; then
    echo "错误: Python3 未安装"
    exit 1
fi

if ! command -v npu-smi &> /dev/null; then
    echo "错误: 昇腾工具包未安装"
    exit 1
fi

# 创建目录结构
echo "创建目录结构..."
mkdir -p logs models data config

# 安装Python依赖
echo "安装Python依赖..."
pip install -r requirements.txt

# 配置权限
echo "配置系统权限..."
sudo usermod -a -G gpio,video $USER

# 复制配置文件
echo "配置系统..."
if [ ! -f config/config.yaml ]; then
    cp config/default_config.yaml config/config.yaml
    echo "请编辑 config/config.yaml 以匹配您的硬件配置"
fi

# 运行系统测试
echo "运行系统测试..."
python -m pytest tests/test_hardware.py -v

# 安装系统服务
echo "安装系统服务..."
sudo cp scripts/smart-car.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable smart-car.service

echo "部署完成！"
echo "使用以下命令启动系统:"
echo "  sudo systemctl start smart-car.service"
echo "查看系统状态:"
echo "  sudo systemctl status smart-car.service"
```

#### 2. 运行部署

```bash
# 给脚本执行权限
chmod +x deploy.sh

# 运行部署
./deploy.sh
```

### Docker部署 (可选)

#### 1. 创建Dockerfile

```dockerfile
# Dockerfile
FROM ubuntu:20.04

# 设置环境变量
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    git \
    wget \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 创建工作目录
WORKDIR /app

# 复制项目文件
COPY . .

# 安装Python依赖
RUN pip3 install -r requirements.txt

# 设置权限
RUN chmod +x scripts/*.sh

# 暴露端口
EXPOSE 8080

# 启动命令
CMD ["python3", "src/main.py"]
```

#### 2. 构建和运行

```bash
# 构建镜像
docker build -t smart-car:latest .

# 运行容器
docker run -d \
  --name smart-car \
  --privileged \
  --device=/dev/video0 \
  -v /dev/gpiomem:/dev/gpiomem \
  -v $(pwd)/config:/app/config \
  -v $(pwd)/logs:/app/logs \
  smart-car:latest
```

## 性能调优

### 系统级优化

#### 1. CPU调度优化

```bash
# 设置CPU调度策略
echo 'performance' | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor

# 禁用CPU节能模式
echo 1 | sudo tee /sys/devices/system/cpu/intel_pstate/no_turbo

# 设置进程优先级
sudo renice -10 $(pgrep -f "python.*main.py")
```

#### 2. 内存优化

```bash
# 调整内存参数
echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf
echo 'vm.vfs_cache_pressure=50' | sudo tee -a /etc/sysctl.conf

# 应用设置
sudo sysctl -p
```

#### 3. 网络优化

```bash
# 优化网络缓冲区
echo 'net.core.rmem_max = 16777216' | sudo tee -a /etc/sysctl.conf
echo 'net.core.wmem_max = 16777216' | sudo tee -a /etc/sysctl.conf
```

### 应用级优化

#### 1. 模型优化

```bash
# 使用ATC工具优化模型
atc --model=models/yolo.onnx \
    --framework=5 \
    --output=models/yolo_optimized \
    --input_format=NCHW \
    --input_shape="input:1,3,416,416" \
    --log=error \
    --soc_version=Ascend310B1 \
    --precision_mode=allow_fp32_to_fp16
```

#### 2. 代码优化

```python
# 配置文件优化
optimization_config = {
    'vision': {
        'frame_skip': 2,  # 跳帧处理
        'resize_factor': 0.5,  # 图像缩放
        'roi_processing': True  # ROI处理
    },
    'control': {
        'update_frequency': 50,  # 控制频率
        'prediction_horizon': 10  # 预测步长
    },
    'navigation': {
        'path_cache_size': 100,  # 路径缓存
        'replanning_threshold': 0.5  # 重规划阈值
    }
}
```

## 监控与维护

### 系统监控

#### 1. 性能监控脚本

```bash
#!/bin/bash
# monitor.sh - 系统监控脚本

while true; do
    echo "=== $(date) ==="
    
    # CPU使用率
    echo "CPU使用率:"
    top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1
    
    # 内存使用率
    echo "内存使用率:"
    free -m | awk 'NR==2{printf "%.2f%%\n", $3*100/$2}'
    
    # GPU使用率
    echo "NPU使用率:"
    npu-smi info | grep "NPU" | awk '{print $3}'
    
    # 磁盘使用率
    echo "磁盘使用率:"
    df -h | grep "/dev/root" | awk '{print $5}'
    
    # 温度监控
    echo "系统温度:"
    cat /sys/class/thermal/thermal_zone0/temp | awk '{print $1/1000"°C"}'
    
    echo "---"
    sleep 60
done
```

#### 2. 日志监控

```bash
# 实时查看系统日志
tail -f logs/system.log

# 查看错误日志
grep "ERROR" logs/system.log | tail -20

# 分析性能日志
grep "Performance" logs/system.log | awk '{print $3}' | sort -n
```

### 自动维护

#### 1. 日志轮转配置

```bash
# 创建logrotate配置
sudo tee /etc/logrotate.d/smart-car << EOF
/home/ascend/ascend310-exp/case6/logs/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    copytruncate
}
EOF
```

#### 2. 自动备份脚本

```bash
#!/bin/bash
# backup.sh - 自动备份脚本

BACKUP_DIR="/backup/smart-car"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份配置文件
tar -czf $BACKUP_DIR/config_$DATE.tar.gz config/

# 备份日志文件
tar -czf $BACKUP_DIR/logs_$DATE.tar.gz logs/

# 备份模型文件
tar -czf $BACKUP_DIR/models_$DATE.tar.gz models/

# 清理旧备份（保留7天）
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "备份完成: $DATE"
```

#### 3. 健康检查脚本

```bash
#!/bin/bash
# health_check.sh - 健康检查脚本

HEALTH_STATUS="OK"

# 检查服务状态
if ! systemctl is-active --quiet smart-car.service; then
    echo "ERROR: Smart car service is not running"
    HEALTH_STATUS="ERROR"
fi

# 检查NPU状态
if ! npu-smi info > /dev/null 2>&1; then
    echo "ERROR: NPU is not accessible"
    HEALTH_STATUS="ERROR"
fi

# 检查摄像头
if [ ! -e /dev/video0 ]; then
    echo "WARNING: Camera not detected"
    HEALTH_STATUS="WARNING"
fi

# 检查磁盘空间
DISK_USAGE=$(df / | tail -1 | awk '{print $5}' | sed 's/%//')
if [ $DISK_USAGE -gt 90 ]; then
    echo "WARNING: Disk usage is $DISK_USAGE%"
    HEALTH_STATUS="WARNING"
fi

# 检查内存使用
MEM_USAGE=$(free | grep Mem | awk '{printf("%.0f", $3/$2 * 100.0)}')
if [ $MEM_USAGE -gt 90 ]; then
    echo "WARNING: Memory usage is $MEM_USAGE%"
    HEALTH_STATUS="WARNING"
fi

echo "Health Status: $HEALTH_STATUS"
```

## 故障排除

### 常见问题诊断

#### 1. 系统启动失败

```bash
# 检查服务状态
sudo systemctl status smart-car.service

# 查看详细日志
sudo journalctl -u smart-car.service -f

# 检查配置文件
python -c "import yaml; yaml.safe_load(open('config/config.yaml'))"
```

#### 2. 硬件连接问题

```bash
# 检查GPIO权限
ls -l /dev/gpiomem

# 测试GPIO
echo 18 > /sys/class/gpio/export
echo out > /sys/class/gpio/gpio18/direction
echo 1 > /sys/class/gpio/gpio18/value

# 检查摄像头
ls -l /dev/video*
v4l2-ctl --list-devices
```

#### 3. AI推理问题

```bash
# 检查NPU状态
npu-smi info

# 测试模型加载
python -c "from src.ai.ascend_inference import AscendInference; ai = AscendInference('models/yolo.om')"

# 检查模型文件
ls -la models/
file models/*.om
```

#### 4. 性能问题

```bash
# 监控系统资源
top -p $(pgrep -f "python.*main.py")

# 分析性能瓶颈
python -m cProfile -o profile.stats src/main.py
python -c "import pstats; p=pstats.Stats('profile.stats'); p.sort_stats('cumulative').print_stats(10)"
```

### 紧急恢复程序

#### 1. 系统重置

```bash
#!/bin/bash
# emergency_reset.sh - 紧急重置脚本

echo "执行紧急重置..."

# 停止服务
sudo systemctl stop smart-car.service

# 重置GPIO
echo 18 > /sys/class/gpio/unexport 2>/dev/null || true
echo 24 > /sys/class/gpio/unexport 2>/dev/null || true
echo 19 > /sys/class/gpio/unexport 2>/dev/null || true
echo 26 > /sys/class/gpio/unexport 2>/dev/null || true
echo 20 > /sys/class/gpio/unexport 2>/dev/null || true
echo 21 > /sys/class/gpio/unexport 2>/dev/null || true

# 重启NPU
sudo npu-smi reset -d 0

# 恢复默认配置
cp config/default_config.yaml config/config.yaml

echo "重置完成，请检查硬件连接后重新启动系统"
```

#### 2. 安全模式启动

```python
# safe_mode.py - 安全模式启动
import sys
import logging
from src.utils.logger import setup_logger

def safe_mode_start():
    """安全模式启动，仅启用基础功能"""
    logger = setup_logger("safe_mode", level=logging.DEBUG)
    
    try:
        # 仅初始化基础硬件
        from src.hardware import MotorController
        motor = MotorController({
            'left_motor': {'pins': [19, 26]},
            'right_motor': {'pins': [20, 21]}
        })
        
        logger.info("安全模式启动成功")
        
        # 基础运动测试
        motor.set_speed(0.2, 0.2)
        time.sleep(2)
        motor.stop()
        
        logger.info("基础功能测试完成")
        
    except Exception as e:
        logger.error(f"安全模式启动失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    safe_mode_start()
```

---

## 联系支持

如果遇到无法解决的问题，请联系技术支持：

- **技术支持邮箱**: support@smartcar.com
- **问题反馈**: https://github.com/smartcar/issues
- **文档更新**: https://docs.smartcar.com

---

**注意**: 本部署指南适用于生产环境部署，请在部署前仔细阅读所有步骤并进行充分测试。