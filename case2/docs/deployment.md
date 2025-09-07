# 部署指南

本指南介绍如何在生产环境中部署昇腾310B实时目标跟踪系统。

## 部署架构

### 单机部署

```
┌─────────────────────────────────────┐
│           应用服务器                  │
├─────────────────────────────────────┤
│  Web界面    │  API服务  │  管理界面   │
├─────────────────────────────────────┤
│         跟踪系统核心                  │
├─────────────────────────────────────┤
│  检测模块   │  跟踪模块  │  可视化     │
├─────────────────────────────────────┤
│         昇腾310B推理引擎              │
├─────────────────────────────────────┤
│  视频输入   │  结果输出  │  存储       │
└─────────────────────────────────────┘
```

### 分布式部署

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   负载均衡器   │    │   Web服务器   │    │   管理服务器   │
└──────┬───────┘    └──────┬───────┘    └──────┬───────┘
       │                   │                   │
┌──────┴───────────────────┴───────────────────┴───────┐
│                  API网关                            │
└──────┬───────────────────┬───────────────────┬───────┘
       │                   │                   │
┌──────┴───────┐    ┌──────┴───────┐    ┌──────┴───────┐
│  推理节点1    │    │  推理节点2    │    │  推理节点N    │
│ (昇腾310B)   │    │ (昇腾310B)   │    │ (昇腾310B)   │
└──────────────┘    └──────────────┘    └──────────────┘
       │                   │                   │
┌──────┴───────────────────┴───────────────────┴───────┐
│              共享存储 (NFS/GlusterFS)                │
└───────────────────────────────────────────────────────┘
```

## 环境准备

### 系统要求

**硬件配置**:
- CPU: 8核以上
- 内存: 16GB以上
- 存储: 100GB以上SSD
- 网络: 千兆以太网
- 昇腾310B AI处理器

**操作系统**:
- Ubuntu 18.04/20.04 LTS
- CentOS 7.6/8.x
- 内核版本: 4.15+

### 依赖软件

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础工具
sudo apt install -y \
    build-essential \
    cmake \
    git \
    wget \
    curl \
    vim \
    htop \
    tmux

# 安装Python环境
sudo apt install -y \
    python3.8 \
    python3.8-dev \
    python3-pip \
    python3-venv

# 安装系统库
sudo apt install -y \
    libopencv-dev \
    libgstreamer1.0-dev \
    libgstreamer-plugins-base1.0-dev
```

## 自动化部署

### 使用部署脚本

```bash
# 克隆项目
git clone https://github.com/your-org/ascend310-tracking.git
cd ascend310-tracking/case2

# 运行自动部署
python tools/deploy.py \
    --target-dir /opt/ascend_tracking \
    --environment production \
    --enable-service \
    --config-template production
```

### 部署脚本参数

```bash
python tools/deploy.py --help

# 主要参数:
# --target-dir: 部署目标目录
# --environment: 部署环境 (dev/test/prod)
# --enable-service: 启用系统服务
# --config-template: 配置模板
# --skip-dependencies: 跳过依赖安装
# --backup-existing: 备份现有部署
```

## 手动部署

### 1. 创建部署目录

```bash
# 创建应用目录
sudo mkdir -p /opt/ascend_tracking
sudo chown $USER:$USER /opt/ascend_tracking

# 创建数据目录
sudo mkdir -p /var/lib/ascend_tracking/{models,logs,data,config}
sudo chown -R $USER:$USER /var/lib/ascend_tracking

# 创建日志目录
sudo mkdir -p /var/log/ascend_tracking
sudo chown $USER:$USER /var/log/ascend_tracking
```

### 2. 复制应用文件

```bash
# 复制源代码
cp -r src/ /opt/ascend_tracking/
cp -r tools/ /opt/ascend_tracking/
cp -r config/ /opt/ascend_tracking/
cp requirements.txt /opt/ascend_tracking/
cp main.py demo.py /opt/ascend_tracking/

# 设置权限
chmod +x /opt/ascend_tracking/main.py
chmod +x /opt/ascend_tracking/demo.py
chmod +x /opt/ascend_tracking/tools/*.py
```

### 3. 安装Python依赖

```bash
cd /opt/ascend_tracking

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install --upgrade pip
pip install -r requirements.txt

# 安装生产环境额外依赖
pip install gunicorn supervisor redis celery
```

### 4. 配置模型文件

```bash
# 下载模型到共享位置
mkdir -p /var/lib/ascend_tracking/models

# 复制转换好的OM模型
cp models/*.om /var/lib/ascend_tracking/models/

# 设置模型文件权限
chmod 644 /var/lib/ascend_tracking/models/*.om
```

### 5. 配置生产环境

创建生产配置文件 `/opt/ascend_tracking/config/production_config.yaml`：

```yaml
# 生产环境配置
system:
  name: "ascend_tracking_prod"
  debug: false
  log_level: "INFO"
  max_workers: 4

ascend:
  device_id: 0
  model_path: "/var/lib/ascend_tracking/models/ssd_mobilenet_v2.om"
  batch_size: 1
  precision: "FP16"

detection:
  model_path: "/var/lib/ascend_tracking/models/ssd_mobilenet_v2.om"
  confidence_threshold: 0.6
  nms_threshold: 0.5
  max_detections: 100

tracking:
  algorithm: "deepsort"
  feature_model_path: "/var/lib/ascend_tracking/models/deep_sort_feature.om"
  deepsort:
    max_age: 30
    n_init: 3
    max_iou_distance: 0.7
    max_cosine_distance: 0.2

video:
  input_size: [640, 480]
  fps: 25
  buffer_size: 50
  codec: "h264"

performance:
  enable_profiling: false
  max_memory_usage: "8GB"
  gc_interval: 100
  num_threads: 4

logging:
  level: "INFO"
  file: "/var/log/ascend_tracking/app.log"
  max_size: "100MB"
  backup_count: 5
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

storage:
  data_dir: "/var/lib/ascend_tracking/data"
  results_retention_days: 30
  enable_compression: true

api:
  host: "0.0.0.0"
  port: 8000
  workers: 4
  timeout: 30
  max_requests: 1000

web:
  host: "0.0.0.0"
  port: 5000
  debug: false
  secret_key: "your-secret-key-here"

security:
  enable_auth: true
  jwt_secret: "your-jwt-secret-here"
  session_timeout: 3600
  rate_limit: "100/hour"
```

## 服务配置

### 1. 创建系统服务

创建服务文件 `/etc/systemd/system/ascend-tracking.service`：

```ini
[Unit]
Description=Ascend 310B Real-time Object Tracking System
After=network.target
Wants=network.target

[Service]
Type=forking
User=ascend
Group=ascend
WorkingDirectory=/opt/ascend_tracking
Environment=PATH=/opt/ascend_tracking/venv/bin
Environment=PYTHONPATH=/opt/ascend_tracking
ExecStart=/opt/ascend_tracking/venv/bin/python main.py --config config/production_config.yaml --daemon
ExecReload=/bin/kill -HUP $MAINPID
ExecStop=/bin/kill -TERM $MAINPID
Restart=always
RestartSec=5
PIDFile=/var/run/ascend_tracking.pid

# 资源限制
LimitNOFILE=65536
LimitNPROC=4096

# 安全设置
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/ascend_tracking /var/log/ascend_tracking

[Install]
WantedBy=multi-user.target
```

### 2. 创建Web服务

创建Web服务文件 `/etc/systemd/system/ascend-tracking-web.service`：

```ini
[Unit]
Description=Ascend Tracking Web Interface
After=network.target ascend-tracking.service
Wants=network.target
Requires=ascend-tracking.service

[Service]
Type=exec
User=ascend
Group=ascend
WorkingDirectory=/opt/ascend_tracking
Environment=PATH=/opt/ascend_tracking/venv/bin
Environment=PYTHONPATH=/opt/ascend_tracking
ExecStart=/opt/ascend_tracking/venv/bin/gunicorn \
    --bind 0.0.0.0:5000 \
    --workers 4 \
    --timeout 30 \
    --max-requests 1000 \
    --access-logfile /var/log/ascend_tracking/access.log \
    --error-logfile /var/log/ascend_tracking/error.log \
    src.visualization.web_interface:app
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 3. 启用服务

```bash
# 重新加载systemd配置
sudo systemctl daemon-reload

# 启用服务
sudo systemctl enable ascend-tracking
sudo systemctl enable ascend-tracking-web

# 启动服务
sudo systemctl start ascend-tracking
sudo systemctl start ascend-tracking-web

# 检查服务状态
sudo systemctl status ascend-tracking
sudo systemctl status ascend-tracking-web
```

## 负载均衡配置

### Nginx配置

创建Nginx配置文件 `/etc/nginx/sites-available/ascend-tracking`：

```nginx
upstream ascend_tracking_backend {
    server 127.0.0.1:8000;
    # 如果有多个实例
    # server 127.0.0.1:8001;
    # server 127.0.0.1:8002;
}

upstream ascend_tracking_web {
    server 127.0.0.1:5000;
    # server 127.0.0.1:5001;
    # server 127.0.0.1:5002;
}

server {
    listen 80;
    server_name your-domain.com;
    
    # 重定向到HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    # SSL配置
    ssl_certificate /path/to/ssl/cert.pem;
    ssl_certificate_key /path/to/ssl/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;
    
    # 安全头
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    
    # 日志
    access_log /var/log/nginx/ascend_tracking_access.log;
    error_log /var/log/nginx/ascend_tracking_error.log;
    
    # 静态文件
    location /static/ {
        alias /opt/ascend_tracking/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # API接口
    location /api/ {
        proxy_pass http://ascend_tracking_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 超时设置
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
        
        # 缓冲设置
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
    }
    
    # WebSocket支持
    location /socket.io/ {
        proxy_pass http://ascend_tracking_web;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # Web界面
    location / {
        proxy_pass http://ascend_tracking_web;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # 健康检查
    location /health {
        access_log off;
        return 200 "healthy\n";
        add_header Content-Type text/plain;
    }
}
```

启用Nginx配置：

```bash
# 启用站点
sudo ln -s /etc/nginx/sites-available/ascend-tracking /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重新加载Nginx
sudo systemctl reload nginx
```

## 监控配置

### 1. 系统监控

安装监控工具：

```bash
# 安装Prometheus
wget https://github.com/prometheus/prometheus/releases/download/v2.40.0/prometheus-2.40.0.linux-amd64.tar.gz
tar xvfz prometheus-*.tar.gz
sudo mv prometheus-*/prometheus /usr/local/bin/
sudo mv prometheus-*/promtool /usr/local/bin/

# 安装Node Exporter
wget https://github.com/prometheus/node_exporter/releases/download/v1.4.0/node_exporter-1.4.0.linux-amd64.tar.gz
tar xvfz node_exporter-*.tar.gz
sudo mv node_exporter-*/node_exporter /usr/local/bin/
```

### 2. 应用监控

在应用中添加监控端点：

```python
# src/monitoring/metrics.py
from prometheus_client import Counter, Histogram, Gauge, start_http_server

# 定义指标
detection_counter = Counter('detections_total', 'Total number of detections')
tracking_counter = Counter('tracks_total', 'Total number of tracks')
processing_time = Histogram('processing_time_seconds', 'Time spent processing frames')
active_tracks = Gauge('active_tracks', 'Number of active tracks')
fps_gauge = Gauge('fps', 'Current FPS')

def start_metrics_server(port=9090):
    """启动监控指标服务器"""
    start_http_server(port)
```

### 3. 日志监控

配置日志收集：

```bash
# 安装Filebeat
wget https://artifacts.elastic.co/downloads/beats/filebeat/filebeat-8.5.0-linux-x86_64.tar.gz
tar xvfz filebeat-*.tar.gz
sudo mv filebeat-*/filebeat /usr/local/bin/
```

创建Filebeat配置 `/etc/filebeat/filebeat.yml`：

```yaml
filebeat.inputs:
- type: log
  enabled: true
  paths:
    - /var/log/ascend_tracking/*.log
  fields:
    service: ascend_tracking
  fields_under_root: true

output.elasticsearch:
  hosts: ["localhost:9200"]
  index: "ascend-tracking-%{+yyyy.MM.dd}"

logging.level: info
logging.to_files: true
logging.files:
  path: /var/log/filebeat
  name: filebeat
  keepfiles: 7
  permissions: 0644
```

## 备份策略

### 1. 数据备份

创建备份脚本 `/opt/ascend_tracking/scripts/backup.sh`：

```bash
#!/bin/bash

# 配置
BACKUP_DIR="/backup/ascend_tracking"
DATE=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=30

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份配置文件
tar -czf $BACKUP_DIR/config_$DATE.tar.gz /opt/ascend_tracking/config/

# 备份模型文件
tar -czf $BACKUP_DIR/models_$DATE.tar.gz /var/lib/ascend_tracking/models/

# 备份数据
tar -czf $BACKUP_DIR/data_$DATE.tar.gz /var/lib/ascend_tracking/data/

# 备份日志（最近7天）
find /var/log/ascend_tracking -name "*.log" -mtime -7 | \
    tar -czf $BACKUP_DIR/logs_$DATE.tar.gz -T -

# 清理旧备份
find $BACKUP_DIR -name "*.tar.gz" -mtime +$RETENTION_DAYS -delete

echo "备份完成: $DATE"
```

### 2. 定时备份

添加到crontab：

```bash
# 编辑crontab
crontab -e

# 添加备份任务（每天凌晨2点）
0 2 * * * /opt/ascend_tracking/scripts/backup.sh >> /var/log/ascend_tracking/backup.log 2>&1
```

## 安全配置

### 1. 防火墙设置

```bash
# 安装ufw
sudo apt install ufw

# 默认策略
sudo ufw default deny incoming
sudo ufw default allow outgoing

# 允许SSH
sudo ufw allow ssh

# 允许HTTP/HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 允许应用端口（仅内网）
sudo ufw allow from 192.168.0.0/16 to any port 8000
sudo ufw allow from 192.168.0.0/16 to any port 5000

# 启用防火墙
sudo ufw enable
```

### 2. 用户权限

```bash
# 创建专用用户
sudo useradd -r -s /bin/false -d /opt/ascend_tracking ascend

# 设置目录权限
sudo chown -R ascend:ascend /opt/ascend_tracking
sudo chown -R ascend:ascend /var/lib/ascend_tracking
sudo chown -R ascend:ascend /var/log/ascend_tracking

# 设置文件权限
sudo chmod 750 /opt/ascend_tracking
sudo chmod 640 /opt/ascend_tracking/config/*.yaml
sudo chmod 644 /var/lib/ascend_tracking/models/*.om
```

### 3. SSL/TLS配置

```bash
# 生成自签名证书（测试用）
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout /etc/ssl/private/ascend-tracking.key \
    -out /etc/ssl/certs/ascend-tracking.crt

# 或使用Let's Encrypt
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

## 性能调优

### 1. 系统级优化

```bash
# 调整内核参数
echo 'net.core.rmem_max = 134217728' >> /etc/sysctl.conf
echo 'net.core.wmem_max = 134217728' >> /etc/sysctl.conf
echo 'net.ipv4.tcp_rmem = 4096 65536 134217728' >> /etc/sysctl.conf
echo 'net.ipv4.tcp_wmem = 4096 65536 134217728' >> /etc/sysctl.conf
echo 'vm.swappiness = 10' >> /etc/sysctl.conf

# 应用配置
sudo sysctl -p
```

### 2. 昇腾优化

```bash
# 设置昇腾环境变量
echo 'export ASCEND_OPP_PATH=/usr/local/Ascend/ascend-toolkit/latest/opp' >> ~/.bashrc
echo 'export ASCEND_AICPU_PATH=/usr/local/Ascend/ascend-toolkit/latest' >> ~/.bashrc
echo 'export PYTHONPATH=/usr/local/Ascend/ascend-toolkit/latest/python/site-packages:$PYTHONPATH' >> ~/.bashrc

# 优化设备配置
echo 'options ascend_drv device_memory_size=8192' >> /etc/modprobe.d/ascend.conf
```

## 故障排除

### 常见问题

1. **服务启动失败**
   ```bash
   # 检查日志
   sudo journalctl -u ascend-tracking -f
   
   # 检查配置
   python -m py_compile /opt/ascend_tracking/main.py
   ```

2. **性能问题**
   ```bash
   # 检查资源使用
   htop
   nvidia-smi  # 如果使用GPU
   npu-smi info  # 昇腾设备
   
   # 检查网络
   netstat -tulpn | grep :8000
   ```

3. **内存泄漏**
   ```bash
   # 监控内存使用
   watch -n 1 'ps aux | grep python | grep ascend'
   
   # 启用内存分析
   export PYTHONMALLOC=debug
   ```

### 日志分析

```bash
# 查看错误日志
sudo tail -f /var/log/ascend_tracking/error.log

# 分析访问日志
sudo tail -f /var/log/nginx/ascend_tracking_access.log

# 查看系统日志
sudo journalctl -u ascend-tracking --since "1 hour ago"
```

## 升级部署

### 滚动升级

```bash
#!/bin/bash
# 滚动升级脚本

# 1. 备份当前版本
/opt/ascend_tracking/scripts/backup.sh

# 2. 下载新版本
wget https://releases.example.com/ascend-tracking-v2.0.tar.gz
tar -xzf ascend-tracking-v2.0.tar.gz

# 3. 停止服务
sudo systemctl stop ascend-tracking-web
sudo systemctl stop ascend-tracking

# 4. 更新代码
cp -r ascend-tracking-v2.0/* /opt/ascend_tracking/

# 5. 更新依赖
source /opt/ascend_tracking/venv/bin/activate
pip install -r /opt/ascend_tracking/requirements.txt

# 6. 迁移配置
python /opt/ascend_tracking/tools/migrate_config.py

# 7. 启动服务
sudo systemctl start ascend-tracking
sudo systemctl start ascend-tracking-web

# 8. 验证部署
curl -f http://localhost:8000/health || exit 1

echo "升级完成"
```

### 回滚策略

```bash
#!/bin/bash
# 回滚脚本

BACKUP_DATE=$1
if [ -z "$BACKUP_DATE" ]; then
    echo "请指定备份日期，格式: YYYYMMDD_HHMMSS"
    exit 1
fi

# 停止服务
sudo systemctl stop ascend-tracking-web
sudo systemctl stop ascend-tracking

# 恢复备份
tar -xzf /backup/ascend_tracking/config_$BACKUP_DATE.tar.gz -C /
tar -xzf /backup/ascend_tracking/models_$BACKUP_DATE.tar.gz -C /

# 启动服务
sudo systemctl start ascend-tracking
sudo systemctl start ascend-tracking-web

echo "回滚完成"
```

---

部署完成后，建议进行全面的功能测试和性能测试，确保系统在生产环境中稳定运行。