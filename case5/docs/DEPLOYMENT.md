# 部署指南

昇腾310B智能监控系统部署和配置指南

## 目录

- [系统要求](#系统要求)
- [环境准备](#环境准备)
- [安装部署](#安装部署)
- [配置说明](#配置说明)
- [服务管理](#服务管理)
- [监控运维](#监控运维)
- [故障排除](#故障排除)
- [性能优化](#性能优化)

## 系统要求

### 硬件要求

#### 最低配置
- **处理器**: 华为昇腾310B AI处理器
- **内存**: 4GB RAM
- **存储**: 20GB 可用磁盘空间
- **网络**: 100Mbps 以太网接口

#### 推荐配置
- **处理器**: 华为昇腾310B AI处理器 + 多核CPU
- **内存**: 8GB RAM 或更多
- **存储**: 100GB SSD 存储
- **网络**: 1Gbps 以太网接口

### 软件要求

#### 操作系统
- Ubuntu 18.04 LTS 或更高版本
- CentOS 7.6 或更高版本
- openEuler 20.03 LTS 或更高版本

#### 依赖软件
- Python 3.7 - 3.9
- pip 20.0 或更高版本
- Git 2.0 或更高版本
- 昇腾AI推理框架 (ACL)

## 环境准备

### 1. 安装昇腾AI推理框架

#### 下载安装包
```bash
# 从华为官网下载对应版本的安装包
wget https://ascend-repo.obs.cn-east-2.myhuaweicloud.com/...
```

#### 安装驱动
```bash
# 安装昇腾驱动
sudo chmod +x Ascend-hdk-*.run
sudo ./Ascend-hdk-*.run --full

# 验证安装
npu-smi info
```

#### 安装CANN工具包
```bash
# 安装CANN
sudo chmod +x Ascend-cann-toolkit_*.run
sudo ./Ascend-cann-toolkit_*.run --install

# 设置环境变量
source /usr/local/Ascend/ascend-toolkit/set_env.sh
```

### 2. 配置系统环境

#### 创建用户
```bash
# 创建专用用户
sudo useradd -m -s /bin/bash ascend
sudo usermod -aG sudo ascend

# 切换到用户
su - ascend
```

#### 配置环境变量
```bash
# 编辑 ~/.bashrc
echo 'export ASCEND_HOME=/usr/local/Ascend' >> ~/.bashrc
echo 'export PATH=$ASCEND_HOME/ascend-toolkit/latest/bin:$PATH' >> ~/.bashrc
echo 'export LD_LIBRARY_PATH=$ASCEND_HOME/ascend-toolkit/latest/lib64:$LD_LIBRARY_PATH' >> ~/.bashrc
echo 'export PYTHONPATH=$ASCEND_HOME/ascend-toolkit/latest/python/site-packages:$PYTHONPATH' >> ~/.bashrc

# 重新加载环境变量
source ~/.bashrc
```

### 3. 安装Python环境

#### 安装Python
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3.8 python3.8-dev python3-pip

# CentOS/RHEL
sudo yum install python38 python38-devel python3-pip
```

#### 创建虚拟环境
```bash
# 安装virtualenv
pip3 install virtualenv

# 创建虚拟环境
virtualenv -p python3.8 ~/venv/ascend-monitoring

# 激活虚拟环境
source ~/venv/ascend-monitoring/bin/activate
```

## 安装部署

### 1. 获取源码

```bash
# 克隆项目
git clone <repository-url>
cd ascend310-exp/case5

# 或者下载压缩包
wget <download-url>
unzip ascend-monitoring-system.zip
cd ascend-monitoring-system
```

### 2. 安装依赖

```bash
# 激活虚拟环境
source ~/venv/ascend-monitoring/bin/activate

# 升级pip
pip install --upgrade pip

# 安装项目依赖
pip install -r requirements.txt

# 安装额外的生产环境依赖
pip install gunicorn eventlet supervisor
```

### 3. 初始化项目

```bash
# 初始化项目环境
python run_web.py init

# 检查环境
python run_web.py check
```

### 4. 配置系统

#### 创建配置文件
```bash
# 复制配置模板
cp config/config.yaml.example config/config.yaml

# 编辑配置文件
vim config/config.yaml
```

#### 配置示例
```yaml
# 生产环境配置
system:
  name: "昇腾310B智能监控系统"
  version: "1.0.0"
  debug: false
  environment: "production"

web:
  host: "0.0.0.0"
  port: 8000
  secret_key: "your-production-secret-key"
  workers: 4
  
database:
  type: "sqlite"
  path: "/opt/ascend-monitoring/data/monitoring.db"
  backup_enabled: true
  backup_interval: 3600
  
redis:
  host: "localhost"
  port: 6379
  db: 0
  password: "your-redis-password"
  
logging:
  level: "INFO"
  file: "/var/log/ascend-monitoring/app.log"
  max_size: "50MB"
  backup_count: 10
  
security:
  enable_https: true
  ssl_cert: "/etc/ssl/certs/ascend-monitoring.crt"
  ssl_key: "/etc/ssl/private/ascend-monitoring.key"
```

### 5. 创建系统目录

```bash
# 创建应用目录
sudo mkdir -p /opt/ascend-monitoring
sudo chown ascend:ascend /opt/ascend-monitoring

# 创建日志目录
sudo mkdir -p /var/log/ascend-monitoring
sudo chown ascend:ascend /var/log/ascend-monitoring

# 创建数据目录
sudo mkdir -p /var/lib/ascend-monitoring
sudo chown ascend:ascend /var/lib/ascend-monitoring

# 复制项目文件
cp -r * /opt/ascend-monitoring/
```

## 配置说明

### 1. Web服务配置

#### Nginx配置
```nginx
# /etc/nginx/sites-available/ascend-monitoring
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    ssl_certificate /etc/ssl/certs/ascend-monitoring.crt;
    ssl_certificate_key /etc/ssl/private/ascend-monitoring.key;
    
    # SSL配置
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;
    ssl_prefer_server_ciphers off;
    
    # 安全头
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    location /socket.io/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    location /static/ {
        alias /opt/ascend-monitoring/src/web/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

#### 启用Nginx配置
```bash
# 创建软链接
sudo ln -s /etc/nginx/sites-available/ascend-monitoring /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重启Nginx
sudo systemctl restart nginx
```

### 2. 数据库配置

#### SQLite配置
```bash
# 创建数据库目录
mkdir -p /var/lib/ascend-monitoring/db

# 设置权限
chmod 755 /var/lib/ascend-monitoring/db
```

#### Redis配置
```bash
# 安装Redis
sudo apt install redis-server  # Ubuntu
sudo yum install redis          # CentOS

# 配置Redis
sudo vim /etc/redis/redis.conf

# 关键配置项
bind 127.0.0.1
port 6379
requirepass your-redis-password
maxmemory 256mb
maxmemory-policy allkeys-lru

# 启动Redis
sudo systemctl enable redis
sudo systemctl start redis
```

### 3. 系统服务配置

#### 创建Systemd服务
```bash
# 创建服务文件
sudo vim /etc/systemd/system/ascend-monitoring.service
```

```ini
[Unit]
Description=Ascend 310B Monitoring System
After=network.target redis.service
Requires=redis.service

[Service]
Type=exec
User=ascend
Group=ascend
WorkingDirectory=/opt/ascend-monitoring
Environment=PATH=/home/ascend/venv/ascend-monitoring/bin
ExecStart=/home/ascend/venv/ascend-monitoring/bin/python run_web.py prod --host 127.0.0.1 --port 8000 --workers 4
ExecReload=/bin/kill -s HUP $MAINPID
Restart=always
RestartSec=10

# 安全设置
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/opt/ascend-monitoring /var/log/ascend-monitoring /var/lib/ascend-monitoring

[Install]
WantedBy=multi-user.target
```

#### 启用服务
```bash
# 重新加载systemd
sudo systemctl daemon-reload

# 启用服务
sudo systemctl enable ascend-monitoring

# 启动服务
sudo systemctl start ascend-monitoring

# 检查状态
sudo systemctl status ascend-monitoring
```

### 4. 日志配置

#### Logrotate配置
```bash
# 创建logrotate配置
sudo vim /etc/logrotate.d/ascend-monitoring
```

```
/var/log/ascend-monitoring/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 ascend ascend
    postrotate
        systemctl reload ascend-monitoring
    endscript
}
```

## 服务管理

### 启动服务
```bash
# 启动所有服务
sudo systemctl start redis
sudo systemctl start nginx
sudo systemctl start ascend-monitoring

# 检查服务状态
sudo systemctl status ascend-monitoring
```

### 停止服务
```bash
# 停止服务
sudo systemctl stop ascend-monitoring

# 重启服务
sudo systemctl restart ascend-monitoring

# 重新加载配置
sudo systemctl reload ascend-monitoring
```

### 查看日志
```bash
# 查看应用日志
sudo journalctl -u ascend-monitoring -f

# 查看应用文件日志
tail -f /var/log/ascend-monitoring/app.log

# 查看错误日志
tail -f /var/log/ascend-monitoring/error.log
```

## 监控运维

### 1. 健康检查

#### 创建健康检查脚本
```bash
# 创建脚本
vim /opt/ascend-monitoring/scripts/health_check.sh
```

```bash
#!/bin/bash

# 健康检查脚本
HOST="localhost"
PORT="8000"
TIMEOUT=10

# 检查Web服务
if curl -f -s --max-time $TIMEOUT http://$HOST:$PORT/api/system/status > /dev/null; then
    echo "Web service: OK"
else
    echo "Web service: FAILED"
    exit 1
fi

# 检查Redis
if redis-cli ping > /dev/null 2>&1; then
    echo "Redis: OK"
else
    echo "Redis: FAILED"
    exit 1
fi

# 检查昇腾设备
if npu-smi info > /dev/null 2>&1; then
    echo "Ascend NPU: OK"
else
    echo "Ascend NPU: FAILED"
    exit 1
fi

echo "All services: OK"
```

#### 设置定时检查
```bash
# 添加到crontab
crontab -e

# 每5分钟检查一次
*/5 * * * * /opt/ascend-monitoring/scripts/health_check.sh >> /var/log/ascend-monitoring/health.log 2>&1
```

### 2. 性能监控

#### 系统资源监控
```bash
# 创建监控脚本
vim /opt/ascend-monitoring/scripts/monitor.sh
```

```bash
#!/bin/bash

# 系统监控脚本
LOG_FILE="/var/log/ascend-monitoring/monitor.log"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

# CPU使用率
CPU_USAGE=$(top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1)

# 内存使用率
MEM_USAGE=$(free | grep Mem | awk '{printf "%.2f", $3/$2 * 100.0}')

# 磁盘使用率
DISK_USAGE=$(df -h / | awk 'NR==2 {print $5}' | cut -d'%' -f1)

# NPU状态
NPU_STATUS=$(npu-smi info | grep "Health Status" | awk '{print $3}')

# 记录日志
echo "$TIMESTAMP CPU:${CPU_USAGE}% MEM:${MEM_USAGE}% DISK:${DISK_USAGE}% NPU:${NPU_STATUS}" >> $LOG_FILE
```

### 3. 备份策略

#### 数据备份脚本
```bash
# 创建备份脚本
vim /opt/ascend-monitoring/scripts/backup.sh
```

```bash
#!/bin/bash

# 备份脚本
BACKUP_DIR="/var/backups/ascend-monitoring"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="backup_$DATE.tar.gz"

# 创建备份目录
mkdir -p $BACKUP_DIR

# 停止服务
sudo systemctl stop ascend-monitoring

# 备份数据
tar -czf $BACKUP_DIR/$BACKUP_FILE \
    /opt/ascend-monitoring/config \
    /var/lib/ascend-monitoring \
    /var/log/ascend-monitoring

# 启动服务
sudo systemctl start ascend-monitoring

# 清理旧备份（保留7天）
find $BACKUP_DIR -name "backup_*.tar.gz" -mtime +7 -delete

echo "Backup completed: $BACKUP_DIR/$BACKUP_FILE"
```

#### 设置定时备份
```bash
# 添加到crontab
crontab -e

# 每天凌晨2点备份
0 2 * * * /opt/ascend-monitoring/scripts/backup.sh >> /var/log/ascend-monitoring/backup.log 2>&1
```

## 故障排除

### 常见问题

#### 1. 服务启动失败
```bash
# 检查服务状态
sudo systemctl status ascend-monitoring

# 查看详细日志
sudo journalctl -u ascend-monitoring -n 50

# 检查配置文件
python run_web.py check
```

#### 2. 昇腾设备不可用
```bash
# 检查设备状态
npu-smi info

# 检查驱动
lsmod | grep drv_davinci

# 重启驱动
sudo systemctl restart ascend-driver
```

#### 3. 内存不足
```bash
# 检查内存使用
free -h

# 检查进程内存使用
ps aux --sort=-%mem | head

# 清理缓存
sudo sync && sudo echo 3 > /proc/sys/vm/drop_caches
```

#### 4. 磁盘空间不足
```bash
# 检查磁盘使用
df -h

# 查找大文件
find /var/log -type f -size +100M

# 清理日志
sudo logrotate -f /etc/logrotate.d/ascend-monitoring
```

### 日志分析

#### 错误日志关键字
- `ERROR`: 应用错误
- `CRITICAL`: 严重错误
- `Connection refused`: 连接被拒绝
- `Permission denied`: 权限不足
- `No space left`: 磁盘空间不足

#### 性能问题关键字
- `Timeout`: 超时
- `Memory`: 内存问题
- `CPU`: CPU问题
- `Slow query`: 慢查询

## 性能优化

### 1. 系统优化

#### 内核参数优化
```bash
# 编辑系统参数
sudo vim /etc/sysctl.conf

# 添加优化参数
net.core.somaxconn = 65535
net.core.netdev_max_backlog = 5000
net.ipv4.tcp_max_syn_backlog = 65535
net.ipv4.tcp_fin_timeout = 10
net.ipv4.tcp_tw_reuse = 1
vm.swappiness = 10
vm.dirty_ratio = 15
vm.dirty_background_ratio = 5

# 应用参数
sudo sysctl -p
```

#### 文件描述符限制
```bash
# 编辑limits配置
sudo vim /etc/security/limits.conf

# 添加限制
ascend soft nofile 65535
ascend hard nofile 65535
ascend soft nproc 32768
ascend hard nproc 32768
```

### 2. 应用优化

#### Gunicorn配置优化
```python
# gunicorn.conf.py
bind = "127.0.0.1:8000"
workers = 4
worker_class = "eventlet"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 100
preload_app = True
timeout = 30
keepalive = 2
```

#### Redis优化
```bash
# Redis配置优化
maxmemory 512mb
maxmemory-policy allkeys-lru
tcp-keepalive 60
timeout 300
```

### 3. 监控优化

#### 数据采集优化
- 调整采样频率
- 使用数据压缩
- 实施数据聚合
- 优化存储策略

#### AI推理优化
- 模型量化
- 批处理推理
- 异步处理
- 缓存策略

---

部署完成后，请访问系统Web界面验证功能是否正常。如遇问题，请参考故障排除章节或联系技术支持。