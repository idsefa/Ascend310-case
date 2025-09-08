# 部署指南

## 概述

本文档详细介绍如何在不同环境中部署昇腾310B掌纹识别系统，包括开发环境、测试环境和生产环境的部署步骤。

## 系统要求

### 硬件要求

#### 最低配置
- **CPU**: Intel Core i5 或 AMD Ryzen 5 (4核心)
- **内存**: 8GB RAM
- **存储**: 50GB 可用空间
- **摄像头**: USB 2.0 或更高版本
- **昇腾设备**: 昇腾310B AI处理器

#### 推荐配置
- **CPU**: Intel Core i7 或 AMD Ryzen 7 (8核心)
- **内存**: 16GB RAM
- **存储**: 100GB SSD
- **摄像头**: USB 3.0 高清摄像头
- **昇腾设备**: 昇腾310B AI处理器
- **网络**: 千兆以太网

### 软件要求

#### 操作系统
- **Linux**: Ubuntu 18.04/20.04 LTS, CentOS 7/8
- **Windows**: Windows 10/11 (64位)

#### 依赖软件
- **Python**: 3.8 - 3.10
- **昇腾CANN**: 5.1.RC2 或更高版本
- **OpenCV**: 4.5.0 或更高版本
- **PyTorch**: 1.8.0 或更高版本

## 环境准备

### 1. 昇腾环境安装

#### Linux环境

```bash
# 下载昇腾CANN工具包
wget https://ascend-repo.obs.cn-east-2.myhuaweicloud.com/CANN/CANN%205.1.RC2/Ascend-cann-toolkit_5.1.RC2_linux-x86_64.run

# 安装CANN工具包
chmod +x Ascend-cann-toolkit_5.1.RC2_linux-x86_64.run
./Ascend-cann-toolkit_5.1.RC2_linux-x86_64.run --install

# 设置环境变量
source /usr/local/Ascend/ascend-toolkit/set_env.sh
echo 'source /usr/local/Ascend/ascend-toolkit/set_env.sh' >> ~/.bashrc
```

#### Windows环境

1. 下载昇腾CANN Windows版本
2. 运行安装程序
3. 配置环境变量

```cmd
set ASCEND_TOOLKIT_HOME=C:\Program Files\Huawei\Ascend\ascend-toolkit\latest
set PATH=%ASCEND_TOOLKIT_HOME%\bin;%PATH%
set LD_LIBRARY_PATH=%ASCEND_TOOLKIT_HOME%\lib64;%LD_LIBRARY_PATH%
```

### 2. Python环境配置

```bash
# 创建虚拟环境
python -m venv palm_recognition_env

# 激活虚拟环境
# Linux/Mac
source palm_recognition_env/bin/activate
# Windows
palm_recognition_env\Scripts\activate

# 升级pip
pip install --upgrade pip
```

### 3. 依赖安装

```bash
# 安装基础依赖
pip install -r requirements.txt

# 安装昇腾相关依赖
pip install acl
pip install te
pip install topi
```

## 部署步骤

### 开发环境部署

#### 1. 克隆项目

```bash
git clone <repository_url>
cd case4
```

#### 2. 配置文件设置

```bash
# 复制配置模板
cp config/config.yaml.template config/config.yaml

# 编辑配置文件
vim config/config.yaml
```

配置示例：
```yaml
system:
  name: "昇腾310B掌纹识别系统"
  version: "1.0.0"
  device: "ascend"
  data_dir: "./data"
  log_level: "DEBUG"

capture:
  camera_id: 0
  resolution: [640, 480]
  fps: 30
  quality_threshold: 0.6  # 开发环境可以降低阈值

ascend:
  device_id: 0
  model_path: "./models/palm_model.om"
```

#### 3. 创建必要目录

```bash
mkdir -p data/images
mkdir -p data/features
mkdir -p data/database
mkdir -p logs
mkdir -p models
```

#### 4. 模型准备

```bash
# 下载预训练模型（如果有）
wget <model_download_url> -O models/palm_feature_extractor.pth

# 转换为昇腾OM模型
atc --model=models/palm_feature_extractor.onnx \
    --framework=5 \
    --output=models/palm_model \
    --input_format=NCHW \
    --input_shape="input:1,3,224,224" \
    --out_nodes="output:0"
```

#### 5. 运行测试

```bash
# 运行系统测试
python main.py --mode test

# 启动交互模式
python main.py --mode demo
```

### 测试环境部署

#### 1. 环境隔离

```bash
# 使用Docker部署
docker build -t palm-recognition:test .
docker run -d --name palm-test \
  --device=/dev/davinci0 \
  -v /usr/local/Ascend/driver:/usr/local/Ascend/driver \
  -v $(pwd)/config:/app/config \
  -v $(pwd)/data:/app/data \
  palm-recognition:test
```

#### 2. 配置调整

测试环境配置：
```yaml
system:
  log_level: "INFO"
  
capture:
  quality_threshold: 0.7
  
recognition:
  similarity_threshold: 0.75
```

#### 3. 自动化测试

```bash
# 运行完整测试套件
python -m pytest tests/ -v

# 性能测试
python tests/performance_test.py

# 压力测试
python tests/stress_test.py
```

### 生产环境部署

#### 1. 系统优化

```bash
# 系统参数优化
echo 'vm.swappiness=10' >> /etc/sysctl.conf
echo 'net.core.rmem_max=134217728' >> /etc/sysctl.conf
sysctl -p

# 设置CPU性能模式
echo performance > /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
```

#### 2. 服务配置

创建systemd服务文件：
```ini
# /etc/systemd/system/palm-recognition.service
[Unit]
Description=Palm Recognition System
After=network.target

[Service]
Type=simple
User=palm
WorkingDirectory=/opt/palm-recognition
Environment=PYTHONPATH=/opt/palm-recognition
ExecStart=/opt/palm-recognition/venv/bin/python main.py --mode service
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启动服务：
```bash
sudo systemctl daemon-reload
sudo systemctl enable palm-recognition
sudo systemctl start palm-recognition
```

#### 3. 监控配置

```bash
# 安装监控工具
pip install prometheus-client
pip install grafana-api

# 配置日志轮转
sudo tee /etc/logrotate.d/palm-recognition << EOF
/opt/palm-recognition/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
EOF
```

#### 4. 安全配置

```bash
# 创建专用用户
sudo useradd -r -s /bin/false palm
sudo chown -R palm:palm /opt/palm-recognition

# 设置文件权限
chmod 750 /opt/palm-recognition
chmod 640 /opt/palm-recognition/config/config.yaml

# 配置防火墙
sudo ufw allow 8080/tcp  # API端口
sudo ufw enable
```

## 容器化部署

### Docker部署

#### 1. Dockerfile

```dockerfile
FROM ubuntu:20.04

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    libopencv-dev \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制项目文件
COPY requirements.txt .
RUN pip3 install -r requirements.txt

COPY . .

# 创建数据目录
RUN mkdir -p data logs models

# 设置环境变量
ENV PYTHONPATH=/app
ENV ASCEND_TOOLKIT_HOME=/usr/local/Ascend/ascend-toolkit/latest

# 暴露端口
EXPOSE 8080

# 启动命令
CMD ["python3", "main.py", "--mode", "service"]
```

#### 2. Docker Compose

```yaml
# docker-compose.yml
version: '3.8'

services:
  palm-recognition:
    build: .
    container_name: palm-recognition
    restart: unless-stopped
    devices:
      - /dev/davinci0:/dev/davinci0
    volumes:
      - ./config:/app/config
      - ./data:/app/data
      - ./logs:/app/logs
      - /usr/local/Ascend/driver:/usr/local/Ascend/driver
    ports:
      - "8080:8080"
    environment:
      - ASCEND_DEVICE_ID=0
    healthcheck:
      test: ["CMD", "python3", "-c", "import requests; requests.get('http://localhost:8080/health')"]
      interval: 30s
      timeout: 10s
      retries: 3

  nginx:
    image: nginx:alpine
    container_name: palm-nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
    depends_on:
      - palm-recognition
```

### Kubernetes部署

#### 1. 部署清单

```yaml
# k8s-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: palm-recognition
  labels:
    app: palm-recognition
spec:
  replicas: 2
  selector:
    matchLabels:
      app: palm-recognition
  template:
    metadata:
      labels:
        app: palm-recognition
    spec:
      containers:
      - name: palm-recognition
        image: palm-recognition:latest
        ports:
        - containerPort: 8080
        env:
        - name: ASCEND_DEVICE_ID
          value: "0"
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        volumeMounts:
        - name: config-volume
          mountPath: /app/config
        - name: data-volume
          mountPath: /app/data
      volumes:
      - name: config-volume
        configMap:
          name: palm-config
      - name: data-volume
        persistentVolumeClaim:
          claimName: palm-data-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: palm-recognition-service
spec:
  selector:
    app: palm-recognition
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
  type: LoadBalancer
```

## 性能调优

### 1. 昇腾设备优化

```bash
# 设置昇腾设备性能模式
npu-smi set -t performance -i 0

# 调整内存分配
export ASCEND_GLOBAL_LOG_LEVEL=1
export ASCEND_SLOG_PRINT_TO_STDOUT=1
```

### 2. 应用层优化

```python
# 配置文件优化
optimization:
  batch_size: 32          # 批处理大小
  num_workers: 4          # 工作进程数
  cache_size: 1000        # 缓存大小
  prefetch_factor: 2      # 预取因子
  pin_memory: true        # 内存锁定
```

### 3. 系统级优化

```bash
# CPU亲和性设置
taskset -c 0-3 python main.py

# 内存大页配置
echo 1024 > /proc/sys/vm/nr_hugepages

# 网络优化
echo 'net.core.netdev_max_backlog=5000' >> /etc/sysctl.conf
```

## 监控和维护

### 1. 健康检查

```python
# health_check.py
import requests
import sys

def check_system_health():
    try:
        response = requests.get('http://localhost:8080/health', timeout=5)
        if response.status_code == 200:
            print("System is healthy")
            return 0
        else:
            print(f"Health check failed: {response.status_code}")
            return 1
    except Exception as e:
        print(f"Health check error: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(check_system_health())
```

### 2. 性能监控

```bash
# 监控脚本
#!/bin/bash
# monitor.sh

while true; do
    # CPU使用率
    cpu_usage=$(top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1)
    
    # 内存使用率
    mem_usage=$(free | grep Mem | awk '{printf "%.2f", $3/$2 * 100.0}')
    
    # 昇腾设备状态
    npu_usage=$(npu-smi info | grep "NPU" | awk '{print $3}')
    
    echo "$(date): CPU=${cpu_usage}%, MEM=${mem_usage}%, NPU=${npu_usage}"
    
    sleep 60
done
```

### 3. 日志管理

```python
# 日志配置
logging:
  version: 1
  formatters:
    default:
      format: '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
  handlers:
    file:
      class: logging.handlers.RotatingFileHandler
      filename: logs/system.log
      maxBytes: 10485760  # 10MB
      backupCount: 5
      formatter: default
    console:
      class: logging.StreamHandler
      formatter: default
  root:
    level: INFO
    handlers: [file, console]
```

## 故障排除

### 常见问题

#### 1. 昇腾设备初始化失败

**症状**: 系统启动时报告昇腾设备不可用

**解决方案**:
```bash
# 检查设备状态
npu-smi info

# 重启昇腾驱动
sudo systemctl restart ascend-hccl

# 检查环境变量
echo $ASCEND_TOOLKIT_HOME
source /usr/local/Ascend/ascend-toolkit/set_env.sh
```

#### 2. 摄像头访问权限问题

**症状**: 无法打开摄像头设备

**解决方案**:
```bash
# 检查摄像头设备
ls -l /dev/video*

# 添加用户到video组
sudo usermod -a -G video $USER

# 重新登录或重启
```

#### 3. 内存不足

**症状**: 系统运行缓慢或崩溃

**解决方案**:
```bash
# 增加交换空间
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# 优化内存使用
echo 'vm.swappiness=10' >> /etc/sysctl.conf
```

### 日志分析

```bash
# 查看系统日志
tail -f logs/system.log

# 查看错误日志
grep ERROR logs/system.log

# 性能分析
grep "processing_time" logs/system.log | awk '{print $NF}' | sort -n
```

## 安全考虑

### 1. 网络安全

```bash
# SSL/TLS配置
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ssl/private.key -out ssl/certificate.crt

# 防火墙配置
sudo ufw deny 22/tcp  # 禁用SSH（如果不需要）
sudo ufw allow 443/tcp  # HTTPS
sudo ufw allow 80/tcp   # HTTP重定向
```

### 2. 数据安全

```bash
# 数据库加密
sqlite3 data/palm_database.db "PRAGMA key='your-encryption-key';"

# 文件权限
chmod 600 config/config.yaml
chmod 700 data/
```

### 3. 访问控制

```python
# API认证配置
security:
  api_key_required: true
  jwt_secret: "your-jwt-secret"
  token_expiry: 3600  # 1小时
```

## 备份和恢复

### 1. 数据备份

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backup/palm-recognition/$(date +%Y%m%d_%H%M%S)"
mkdir -p $BACKUP_DIR

# 备份数据库
cp data/palm_database.db $BACKUP_DIR/

# 备份配置
cp -r config/ $BACKUP_DIR/

# 备份模型
cp -r models/ $BACKUP_DIR/

# 压缩备份
tar -czf $BACKUP_DIR.tar.gz -C /backup/palm-recognition $(basename $BACKUP_DIR)
rm -rf $BACKUP_DIR

echo "Backup completed: $BACKUP_DIR.tar.gz"
```

### 2. 系统恢复

```bash
#!/bin/bash
# restore.sh

BACKUP_FILE=$1
if [ -z "$BACKUP_FILE" ]; then
    echo "Usage: $0 <backup_file.tar.gz>"
    exit 1
fi

# 停止服务
sudo systemctl stop palm-recognition

# 恢复数据
tar -xzf $BACKUP_FILE -C /tmp/
cp /tmp/*/palm_database.db data/
cp -r /tmp/*/config/* config/
cp -r /tmp/*/models/* models/

# 重启服务
sudo systemctl start palm-recognition

echo "Restore completed"
```

## 升级指南

### 1. 版本升级

```bash
# 备份当前版本
./backup.sh

# 下载新版本
git fetch origin
git checkout v1.1.0

# 更新依赖
pip install -r requirements.txt

# 运行迁移脚本
python scripts/migrate.py

# 重启服务
sudo systemctl restart palm-recognition
```

### 2. 配置迁移

```python
# migrate.py
import yaml

def migrate_config(old_config_path, new_config_path):
    with open(old_config_path, 'r') as f:
        old_config = yaml.safe_load(f)
    
    # 迁移逻辑
    new_config = {
        'system': old_config.get('system', {}),
        'capture': old_config.get('capture', {}),
        # 添加新配置项
        'monitoring': {
            'enabled': True,
            'interval': 60
        }
    }
    
    with open(new_config_path, 'w') as f:
        yaml.dump(new_config, f)
```

## 总结

本部署指南涵盖了昇腾310B掌纹识别系统在各种环境中的部署方法，包括：

1. **环境准备**: 硬件要求、软件依赖、昇腾环境配置
2. **部署步骤**: 开发、测试、生产环境的详细部署流程
3. **容器化**: Docker和Kubernetes部署方案
4. **性能调优**: 系统级和应用级优化建议
5. **监控维护**: 健康检查、性能监控、日志管理
6. **故障排除**: 常见问题的诊断和解决方案
7. **安全考虑**: 网络安全、数据安全、访问控制
8. **备份恢复**: 数据备份和系统恢复策略
9. **升级指南**: 版本升级和配置迁移

遵循本指南可以确保系统的稳定运行和高效性能。如有问题，请参考故障排除章节或联系技术支持。