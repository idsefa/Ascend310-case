# 昇腾310B智能聊天机器人 - 部署指南

本文档详细介绍了昇腾310B智能聊天机器人在不同环境中的部署方法，包括开发环境、测试环境和生产环境的部署配置。

## 📋 目录

- [系统要求](#系统要求)
- [环境准备](#环境准备)
- [部署方式](#部署方式)
  - [Docker部署](#docker部署)
  - [Kubernetes部署](#kubernetes部署)
  - [裸机部署](#裸机部署)
- [配置管理](#配置管理)
- [数据库设置](#数据库设置)
- [负载均衡](#负载均衡)
- [监控告警](#监控告警)
- [安全配置](#安全配置)
- [性能优化](#性能优化)
- [故障排除](#故障排除)

## 💻 系统要求

### 硬件要求

#### 最低配置
- **CPU**: 8核心 Intel/AMD x86_64
- **内存**: 16GB RAM
- **存储**: 100GB SSD
- **网络**: 1Gbps网络接口
- **昇腾设备**: 昇腾310B AI处理器 (可选)

#### 推荐配置
- **CPU**: 16核心 Intel/AMD x86_64
- **内存**: 32GB RAM
- **存储**: 500GB NVMe SSD
- **网络**: 10Gbps网络接口
- **昇腾设备**: 昇腾310B AI处理器 x2

#### 生产环境配置
- **CPU**: 32核心 Intel/AMD x86_64
- **内存**: 64GB RAM
- **存储**: 1TB NVMe SSD + 数据存储
- **网络**: 10Gbps网络接口 + 冗余
- **昇腾设备**: 昇腾310B AI处理器 x4

### 软件要求

#### 操作系统
- **Linux**: Ubuntu 20.04/22.04 LTS, CentOS 7/8, RHEL 8/9
- **Windows**: Windows Server 2019/2022 (开发环境)
- **容器**: Docker 20.10+, Kubernetes 1.20+

#### 运行时环境
- **Python**: 3.8+ (推荐 3.10)
- **Node.js**: 16+ (前端构建)
- **Docker**: 20.10+
- **Docker Compose**: 2.0+

#### 昇腾软件栈
- **CANN**: 6.0+
- **昇腾驱动**: 对应版本
- **MindSpore**: 2.0+ (可选)

## 🔧 环境准备

### 1. 系统初始化

#### Ubuntu/Debian系统
```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础依赖
sudo apt install -y \
    curl wget git vim \
    build-essential \
    python3 python3-pip python3-venv \
    nodejs npm \
    htop iotop nethogs

# 安装Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# 安装Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

#### CentOS/RHEL系统
```bash
# 更新系统
sudo yum update -y

# 安装基础依赖
sudo yum install -y \
    curl wget git vim \
    gcc gcc-c++ make \
    python3 python3-pip \
    nodejs npm \
    htop iotop

# 安装Docker
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install -y docker-ce docker-ce-cli containerd.io
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -aG docker $USER
```

### 2. 昇腾环境配置

#### 安装昇腾驱动
```bash
# 下载昇腾驱动包
wget https://ascend-repo.obs.cn-east-2.myhuaweicloud.com/CANN/CANN%206.0.1/Ascend-hdk-310b-npu-driver_6.0.1_linux-x86_64.run

# 安装驱动
chmod +x Ascend-hdk-310b-npu-driver_6.0.1_linux-x86_64.run
sudo ./Ascend-hdk-310b-npu-driver_6.0.1_linux-x86_64.run --full

# 验证安装
npu-smi info
```

#### 安装CANN工具包
```bash
# 下载CANN工具包
wget https://ascend-repo.obs.cn-east-2.myhuaweicloud.com/CANN/CANN%206.0.1/Ascend-cann-toolkit_6.0.1_linux-x86_64.run

# 安装CANN
chmod +x Ascend-cann-toolkit_6.0.1_linux-x86_64.run
./Ascend-cann-toolkit_6.0.1_linux-x86_64.run --install

# 设置环境变量
echo 'source /usr/local/Ascend/ascend-toolkit/set_env.sh' >> ~/.bashrc
source ~/.bashrc
```

### 3. 网络配置

#### 防火墙设置
```bash
# Ubuntu/Debian
sudo ufw allow 8000/tcp
sudo ufw allow 8080/tcp
sudo ufw allow 443/tcp
sudo ufw allow 80/tcp
sudo ufw enable

# CentOS/RHEL
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --permanent --add-port=8080/tcp
sudo firewall-cmd --permanent --add-port=443/tcp
sudo firewall-cmd --permanent --add-port=80/tcp
sudo firewall-cmd --reload
```

#### 系统优化
```bash
# 增加文件描述符限制
echo '* soft nofile 65536' | sudo tee -a /etc/security/limits.conf
echo '* hard nofile 65536' | sudo tee -a /etc/security/limits.conf

# 优化网络参数
echo 'net.core.somaxconn = 65535' | sudo tee -a /etc/sysctl.conf
echo 'net.ipv4.tcp_max_syn_backlog = 65535' | sudo tee -a /etc/sysctl.conf
echo 'net.core.netdev_max_backlog = 5000' | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
```

## 🐳 Docker部署

### 1. 快速部署

#### 克隆项目
```bash
git clone https://github.com/your-org/ascend310-chatbot.git
cd ascend310-chatbot
```

#### 配置环境变量
```bash
# 复制环境变量模板
cp .env.example .env

# 编辑配置文件
vim .env
```

#### 启动服务
```bash
# 构建并启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f chatbot
```

### 2. 生产环境部署

#### 生产环境配置文件
创建 `docker-compose.prod.yml`：
```yaml
version: '3.8'

services:
  chatbot:
    image: ascend310-chatbot:latest
    restart: unless-stopped
    environment:
      - ENV=production
      - DEBUG=false
      - LOG_LEVEL=info
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
      - ./models:/app/models
    ports:
      - "8000:8000"
    depends_on:
      - redis
      - postgres
    deploy:
      resources:
        limits:
          memory: 8G
          cpus: '4.0'
        reservations:
          memory: 4G
          cpus: '2.0'
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v1/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s

  nginx:
    image: nginx:alpine
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/ssl:/etc/nginx/ssl:ro
      - ./static:/var/www/static:ro
    depends_on:
      - chatbot

  redis:
    image: redis:7-alpine
    restart: unless-stopped
    command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_data:/data
    environment:
      - REDIS_PASSWORD=${REDIS_PASSWORD}

  postgres:
    image: postgres:15-alpine
    restart: unless-stopped
    environment:
      - POSTGRES_DB=${DB_NAME}
      - POSTGRES_USER=${DB_USER}
      - POSTGRES_PASSWORD=${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init.sql:/docker-entrypoint-initdb.d/init.sql

  prometheus:
    image: prom/prometheus:latest
    restart: unless-stopped
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'

  grafana:
    image: grafana/grafana:latest
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources

volumes:
  redis_data:
  postgres_data:
  prometheus_data:
  grafana_data:

networks:
  default:
    driver: bridge
    ipam:
      config:
        - subnet: 172.20.0.0/16
```

#### 启动生产环境
```bash
# 使用生产配置启动
docker-compose -f docker-compose.prod.yml up -d

# 验证服务状态
docker-compose -f docker-compose.prod.yml ps
curl http://localhost:8000/api/v1/health
```

### 3. 镜像构建

#### 多阶段构建Dockerfile
```dockerfile
# 构建阶段
FROM python:3.10-slim as builder

WORKDIR /app

# 安装构建依赖
RUN apt-get update && apt-get install -y \
    gcc g++ make \
    libffi-dev libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir --user -r requirements.txt

# 运行阶段
FROM python:3.10-slim

WORKDIR /app

# 安装运行时依赖
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制Python包
COPY --from=builder /root/.local /root/.local

# 复制应用代码
COPY src/ ./src/
COPY config/ ./config/
COPY static/ ./static/
COPY docker/entrypoint.sh ./

# 设置权限
RUN chmod +x entrypoint.sh

# 创建非root用户
RUN useradd -m -u 1000 chatbot && \
    chown -R chatbot:chatbot /app

USER chatbot

# 设置环境变量
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONPATH=/app/src

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
CMD ["python", "src/main.py"]
```

#### 构建和推送镜像
```bash
# 构建镜像
docker build -t ascend310-chatbot:latest .

# 标记版本
docker tag ascend310-chatbot:latest your-registry.com/ascend310-chatbot:v1.0.0

# 推送到镜像仓库
docker push your-registry.com/ascend310-chatbot:v1.0.0
```

## ☸️ Kubernetes部署

### 1. 命名空间和配置

#### 创建命名空间
```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: chatbot
  labels:
    name: chatbot
```

#### ConfigMap配置
```yaml
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: chatbot-config
  namespace: chatbot
data:
  config.yaml: |
    app:
      name: "ascend310-chatbot"
      version: "1.0.0"
      debug: false
      log_level: "info"
    
    server:
      host: "0.0.0.0"
      port: 8000
      workers: 4
    
    database:
      host: "postgres-service"
      port: 5432
      name: "chatbot"
    
    redis:
      host: "redis-service"
      port: 6379
    
    ascend:
      device_count: 1
      model_path: "/app/models"
```

#### Secret配置
```yaml
# secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: chatbot-secrets
  namespace: chatbot
type: Opaque
data:
  db-password: <base64-encoded-password>
  redis-password: <base64-encoded-password>
  api-key: <base64-encoded-api-key>
```

### 2. 数据库部署

#### PostgreSQL部署
```yaml
# postgres.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
  namespace: chatbot
spec:
  replicas: 1
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: postgres:15-alpine
        env:
        - name: POSTGRES_DB
          value: "chatbot"
        - name: POSTGRES_USER
          value: "chatbot"
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: chatbot-secrets
              key: db-password
        ports:
        - containerPort: 5432
        volumeMounts:
        - name: postgres-storage
          mountPath: /var/lib/postgresql/data
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
      volumes:
      - name: postgres-storage
        persistentVolumeClaim:
          claimName: postgres-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: postgres-service
  namespace: chatbot
spec:
  selector:
    app: postgres
  ports:
  - port: 5432
    targetPort: 5432
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
  namespace: chatbot
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
```

#### Redis部署
```yaml
# redis.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: redis
  namespace: chatbot
spec:
  replicas: 1
  selector:
    matchLabels:
      app: redis
  template:
    metadata:
      labels:
        app: redis
    spec:
      containers:
      - name: redis
        image: redis:7-alpine
        command: ["redis-server"]
        args: ["--requirepass", "$(REDIS_PASSWORD)", "--appendonly", "yes"]
        env:
        - name: REDIS_PASSWORD
          valueFrom:
            secretKeyRef:
              name: chatbot-secrets
              key: redis-password
        ports:
        - containerPort: 6379
        volumeMounts:
        - name: redis-storage
          mountPath: /data
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "200m"
      volumes:
      - name: redis-storage
        persistentVolumeClaim:
          claimName: redis-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: redis-service
  namespace: chatbot
spec:
  selector:
    app: redis
  ports:
  - port: 6379
    targetPort: 6379
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: redis-pvc
  namespace: chatbot
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
```

### 3. 应用部署

#### 主应用部署
```yaml
# chatbot.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: chatbot
  namespace: chatbot
spec:
  replicas: 3
  selector:
    matchLabels:
      app: chatbot
  template:
    metadata:
      labels:
        app: chatbot
    spec:
      containers:
      - name: chatbot
        image: your-registry.com/ascend310-chatbot:v1.0.0
        ports:
        - containerPort: 8000
        env:
        - name: ENV
          value: "production"
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: chatbot-secrets
              key: db-password
        - name: REDIS_PASSWORD
          valueFrom:
            secretKeyRef:
              name: chatbot-secrets
              key: redis-password
        volumeMounts:
        - name: config-volume
          mountPath: /app/config
        - name: models-volume
          mountPath: /app/models
        - name: logs-volume
          mountPath: /app/logs
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /api/v1/health
            port: 8000
          initialDelaySeconds: 60
          periodSeconds: 30
          timeoutSeconds: 10
        readinessProbe:
          httpGet:
            path: /api/v1/health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
      volumes:
      - name: config-volume
        configMap:
          name: chatbot-config
      - name: models-volume
        persistentVolumeClaim:
          claimName: models-pvc
      - name: logs-volume
        persistentVolumeClaim:
          claimName: logs-pvc
      nodeSelector:
        hardware: ascend310b
---
apiVersion: v1
kind: Service
metadata:
  name: chatbot-service
  namespace: chatbot
spec:
  selector:
    app: chatbot
  ports:
  - port: 8000
    targetPort: 8000
  type: ClusterIP
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: models-pvc
  namespace: chatbot
spec:
  accessModes:
    - ReadWriteMany
  resources:
    requests:
      storage: 50Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: logs-pvc
  namespace: chatbot
spec:
  accessModes:
    - ReadWriteMany
  resources:
    requests:
      storage: 10Gi
```

#### Ingress配置
```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: chatbot-ingress
  namespace: chatbot
  annotations:
    kubernetes.io/ingress.class: "nginx"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
    nginx.ingress.kubernetes.io/rate-limit: "100"
    nginx.ingress.kubernetes.io/rate-limit-window: "1m"
spec:
  tls:
  - hosts:
    - chatbot.your-domain.com
    secretName: chatbot-tls
  rules:
  - host: chatbot.your-domain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: chatbot-service
            port:
              number: 8000
```

### 4. 部署执行

```bash
# 应用所有配置
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f secret.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f chatbot.yaml
kubectl apply -f ingress.yaml

# 检查部署状态
kubectl get pods -n chatbot
kubectl get services -n chatbot
kubectl get ingress -n chatbot

# 查看日志
kubectl logs -f deployment/chatbot -n chatbot
```

## 🖥️ 裸机部署

### 1. 系统服务配置

#### 创建系统用户
```bash
# 创建专用用户
sudo useradd -m -s /bin/bash chatbot
sudo usermod -aG docker chatbot

# 切换到chatbot用户
sudo su - chatbot
```

#### 部署应用
```bash
# 克隆代码
git clone https://github.com/your-org/ascend310-chatbot.git
cd ascend310-chatbot

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
vim .env

# 创建必要目录
mkdir -p logs data models
```

#### 创建systemd服务
```bash
# 创建服务文件
sudo vim /etc/systemd/system/chatbot.service
```

```ini
[Unit]
Description=Ascend310B Chatbot Service
After=network.target postgresql.service redis.service
Wants=postgresql.service redis.service

[Service]
Type=simple
User=chatbot
Group=chatbot
WorkingDirectory=/home/chatbot/ascend310-chatbot
Environment=PATH=/home/chatbot/ascend310-chatbot/venv/bin
EnvironmentFile=/home/chatbot/ascend310-chatbot/.env
ExecStart=/home/chatbot/ascend310-chatbot/venv/bin/python src/main.py
ExecReload=/bin/kill -HUP $MAINPID
Restart=always
RestartSec=10
KillMode=mixed
TimeoutStopSec=30

# 资源限制
LimitNOFILE=65536
LimitNPROC=32768

# 安全设置
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/home/chatbot/ascend310-chatbot/logs
ReadWritePaths=/home/chatbot/ascend310-chatbot/data

[Install]
WantedBy=multi-user.target
```

#### 启动服务
```bash
# 重载systemd配置
sudo systemctl daemon-reload

# 启用并启动服务
sudo systemctl enable chatbot
sudo systemctl start chatbot

# 检查服务状态
sudo systemctl status chatbot
sudo journalctl -u chatbot -f
```

### 2. Nginx反向代理

#### 安装Nginx
```bash
sudo apt install nginx
```

#### 配置Nginx
```bash
sudo vim /etc/nginx/sites-available/chatbot
```

```nginx
upstream chatbot_backend {
    server 127.0.0.1:8000;
    # 如果有多个实例
    # server 127.0.0.1:8001;
    # server 127.0.0.1:8002;
}

server {
    listen 80;
    server_name chatbot.your-domain.com;
    
    # 重定向到HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name chatbot.your-domain.com;
    
    # SSL配置
    ssl_certificate /etc/ssl/certs/chatbot.crt;
    ssl_certificate_key /etc/ssl/private/chatbot.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # 安全头
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    # 日志配置
    access_log /var/log/nginx/chatbot_access.log;
    error_log /var/log/nginx/chatbot_error.log;
    
    # 限流配置
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req zone=api burst=20 nodelay;
    
    # 静态文件
    location /static/ {
        alias /home/chatbot/ascend310-chatbot/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # WebSocket支持
    location /ws/ {
        proxy_pass http://chatbot_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 86400;
    }
    
    # API代理
    location / {
        proxy_pass http://chatbot_backend;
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
        
        # 文件上传大小限制
        client_max_body_size 50M;
    }
}
```

#### 启用站点
```bash
# 创建软链接
sudo ln -s /etc/nginx/sites-available/chatbot /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重启Nginx
sudo systemctl restart nginx
```

## ⚙️ 配置管理

### 1. 环境变量配置

#### 开发环境 (.env.dev)
```bash
# 应用配置
ENV=development
DEBUG=true
LOG_LEVEL=debug
API_KEY=dev_api_key_123

# 服务器配置
HOST=0.0.0.0
PORT=8000
WORKERS=1

# 数据库配置
DB_HOST=localhost
DB_PORT=5432
DB_NAME=chatbot_dev
DB_USER=chatbot
DB_PASSWORD=dev_password

# Redis配置
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=dev_redis_password
REDIS_DB=0

# 昇腾配置
ASCEND_DEVICE_COUNT=1
ASCEND_MODEL_PATH=./models
ASCEND_ENABLE_PROFILING=true
```

#### 生产环境 (.env.prod)
```bash
# 应用配置
ENV=production
DEBUG=false
LOG_LEVEL=info
API_KEY=prod_api_key_secure_random_string

# 服务器配置
HOST=0.0.0.0
PORT=8000
WORKERS=4

# 数据库配置
DB_HOST=postgres.internal
DB_PORT=5432
DB_NAME=chatbot
DB_USER=chatbot
DB_PASSWORD=secure_db_password
DB_POOL_SIZE=20
DB_MAX_OVERFLOW=30

# Redis配置
REDIS_HOST=redis.internal
REDIS_PORT=6379
REDIS_PASSWORD=secure_redis_password
REDIS_DB=0
REDIS_POOL_SIZE=10

# 昇腾配置
ASCEND_DEVICE_COUNT=2
ASCEND_MODEL_PATH=/app/models
ASCEND_ENABLE_PROFILING=false
ASCEND_MEMORY_FRACTION=0.8

# 安全配置
SECRET_KEY=very_secure_secret_key_for_production
JWT_SECRET=jwt_secret_key_for_tokens
ENCRYPTION_KEY=encryption_key_for_sensitive_data

# 监控配置
PROMETHEUS_ENABLED=true
PROMETHEUS_PORT=9090
GRAFANA_ENABLED=true

# 外部服务
EMAIL_SMTP_HOST=smtp.your-domain.com
EMAIL_SMTP_PORT=587
EMAIL_USERNAME=noreply@your-domain.com
EMAIL_PASSWORD=email_password
```

### 2. 配置文件管理

#### 配置文件结构
```
config/
├── base.yaml          # 基础配置
├── development.yaml   # 开发环境配置
├── testing.yaml       # 测试环境配置
├── production.yaml    # 生产环境配置
└── local.yaml         # 本地覆盖配置（不提交到版本控制）
```

#### 基础配置 (config/base.yaml)
```yaml
app:
  name: "ascend310-chatbot"
  version: "1.0.0"
  description: "昇腾310B智能聊天机器人"

server:
  host: "0.0.0.0"
  port: 8000
  workers: 4
  timeout: 30
  keepalive: 2

logging:
  version: 1
  disable_existing_loggers: false
  formatters:
    standard:
      format: "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    detailed:
      format: "%(asctime)s [%(levelname)s] %(name)s:%(lineno)d: %(message)s"
  handlers:
    console:
      class: logging.StreamHandler
      level: INFO
      formatter: standard
      stream: ext://sys.stdout
    file:
      class: logging.handlers.RotatingFileHandler
      level: INFO
      formatter: detailed
      filename: logs/app.log
      maxBytes: 10485760  # 10MB
      backupCount: 5
  loggers:
    "": # root logger
      level: INFO
      handlers: [console, file]
      propagate: false

ascend:
  device_count: 1
  model_path: "./models"
  memory_fraction: 0.8
  enable_profiling: false
  optimization_level: "O2"

models:
  chat:
    name: "ascend-chat-v1"
    path: "models/chat/ascend-chat-v1.om"
    max_tokens: 4096
    temperature: 0.7
  asr:
    name: "ascend-asr-v1"
    path: "models/asr/ascend-asr-v1.om"
    sample_rate: 16000
  tts:
    name: "ascend-tts-v1"
    path: "models/tts/ascend-tts-v1.om"
    sample_rate: 22050

security:
  cors:
    allow_origins: ["*"]
    allow_methods: ["GET", "POST", "PUT", "DELETE"]
    allow_headers: ["*"]
  rate_limit:
    requests_per_minute: 60
    burst_size: 10
```

## 🗄️ 数据库设置

### 1. PostgreSQL配置

#### 安装PostgreSQL
```bash
# Ubuntu/Debian
sudo apt install postgresql postgresql-contrib

# CentOS/RHEL
sudo yum install postgresql-server postgresql-contrib
sudo postgresql-setup initdb
```

#### 数据库初始化
```sql
-- 创建数据库和用户
CREATE DATABASE chatbot;
CREATE USER chatbot WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE chatbot TO chatbot;

-- 连接到chatbot数据库
\c chatbot;

-- 创建表结构
CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB
);

CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
);

CREATE TABLE models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) UNIQUE NOT NULL,
    version VARCHAR(100) NOT NULL,
    type VARCHAR(50) NOT NULL,
    path TEXT NOT NULL,
    status VARCHAR(50) DEFAULT 'unloaded',
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE performance_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metric_name VARCHAR(255) NOT NULL,
    metric_value DOUBLE PRECISION NOT NULL,
    tags JSONB,
    session_id VARCHAR(255)
);

-- 创建索引
CREATE INDEX idx_sessions_user_id ON sessions(user_id);
CREATE INDEX idx_sessions_session_id ON sessions(session_id);
CREATE INDEX idx_messages_session_id ON messages(session_id);
CREATE INDEX idx_messages_created_at ON messages(created_at);
CREATE INDEX idx_models_name ON models(name);
CREATE INDEX idx_models_status ON models(status);
CREATE INDEX idx_performance_metrics_timestamp ON performance_metrics(timestamp);
CREATE INDEX idx_performance_metrics_name ON performance_metrics(metric_name);

-- 插入初始数据
INSERT INTO models (name, version, type, path, status, metadata) VALUES
('ascend-chat-v1', '1.0.0', 'chat', 'models/chat/ascend-chat-v1.om', 'available', '{"max_tokens": 4096, "languages": ["zh-CN", "en-US"]}'),
('ascend-asr-v1', '1.0.0', 'asr', 'models/asr/ascend-asr-v1.om', 'available', '{"sample_rate": 16000, "languages": ["zh-CN", "en-US"]}'),
('ascend-tts-v1', '1.0.0', 'tts', 'models/tts/ascend-tts-v1.om', 'available', '{"sample_rate": 22050, "voices": ["zh-CN-female-1", "zh-CN-male-1"]}')
;
```

#### PostgreSQL优化配置
```bash
# 编辑PostgreSQL配置
sudo vim /etc/postgresql/15/main/postgresql.conf
```

```ini
# 内存配置
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 4MB
maintenance_work_mem = 64MB

# 连接配置
max_connections = 200

# 检查点配置
checkpoint_completion_target = 0.9
wal_buffers = 16MB

# 日志配置
log_destination = 'stderr'
logging_collector = on
log_directory = 'log'
log_filename = 'postgresql-%Y-%m-%d_%H%M%S.log'
log_rotation_age = 1d
log_rotation_size = 100MB
log_min_duration_statement = 1000
log_line_prefix = '%t [%p]: [%l-1] user=%u,db=%d,app=%a,client=%h '

# 性能监控
track_activities = on
track_counts = on
track_io_timing = on
track_functions = pl
```

### 2. Redis配置

#### Redis配置文件
```bash
# 编辑Redis配置
sudo vim /etc/redis/redis.conf
```

```ini
# 网络配置
bind 127.0.0.1
port 6379
protected-mode yes

# 认证
requirepass secure_redis_password

# 内存配置
maxmemory 512mb
maxmemory-policy allkeys-lru

# 持久化配置
save 900 1
save 300 10
save 60 10000
appendonly yes
appendfsync everysec

# 日志配置
loglevel notice
logfile /var/log/redis/redis-server.log

# 性能配置
tcp-keepalive 300
timeout 0
tcp-backlog 511

# 安全配置
rename-command FLUSHDB ""
rename-command FLUSHALL ""
rename-command KEYS ""
rename-command CONFIG "CONFIG_9a8b7c6d5e4f3g2h1i"
```

## ⚖️ 负载均衡

### 1. Nginx负载均衡

#### 多实例配置
```nginx
upstream chatbot_backend {
    least_conn;
    server 127.0.0.1:8000 weight=3 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:8001 weight=3 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:8002 weight=2 max_fails=3 fail_timeout=30s backup;
    
    # 健康检查
    keepalive 32;
}

server {
    listen 80;
    server_name chatbot.your-domain.com;
    
    location / {
        proxy_pass http://chatbot_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 连接池配置
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        
        # 超时配置
        proxy_connect_timeout 5s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
        
        # 重试配置
        proxy_next_upstream error timeout invalid_header http_500 http_502 http_503 http_504;
        proxy_next_upstream_tries 3;
        proxy_next_upstream_timeout 10s;
    }
}
```

### 2. HAProxy负载均衡

#### HAProxy配置
```bash
# 安装HAProxy
sudo apt install haproxy

# 编辑配置文件
sudo vim /etc/haproxy/haproxy.cfg
```

```ini
global
    daemon
    user haproxy
    group haproxy
    pidfile /var/run/haproxy.pid
    maxconn 4096
    log stdout local0
    
defaults
    mode http
    timeout connect 5000ms
    timeout client 50000ms
    timeout server 50000ms
    option httplog
    option dontlognull
    option redispatch
    retries 3
    
frontend chatbot_frontend
    bind *:80
    bind *:443 ssl crt /etc/ssl/certs/chatbot.pem
    redirect scheme https if !{ ssl_fc }
    default_backend chatbot_backend
    
    # 限流配置
    stick-table type ip size 100k expire 30s store http_req_rate(10s)
    http-request track-sc0 src
    http-request deny if { sc_http_req_rate(0) gt 20 }
    
backend chatbot_backend
    balance roundrobin
    option httpchk GET /api/v1/health
    http-check expect status 200
    
    server chatbot1 127.0.0.1:8000 check inter 5s rise 2 fall 3
    server chatbot2 127.0.0.1:8001 check inter 5s rise 2 fall 3
    server chatbot3 127.0.0.1:8002 check inter 5s rise 2 fall 3 backup
    
listen stats
    bind *:8404
    stats enable
    stats uri /stats
    stats refresh 30s
    stats admin if TRUE
```

## 📊 监控告警

### 1. Prometheus监控

#### Prometheus配置
```yaml
# prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "rules/*.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          - alertmanager:9093

scrape_configs:
  - job_name: 'chatbot'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/metrics'
    scrape_interval: 10s
    
  - job_name: 'node-exporter'
    static_configs:
      - targets: ['localhost:9100']
      
  - job_name: 'postgres-exporter'
    static_configs:
      - targets: ['localhost:9187']
      
  - job_name: 'redis-exporter'
    static_configs:
      - targets: ['localhost:9121']
```

#### 告警规则
```yaml
# rules/chatbot.yml
groups:
  - name: chatbot
    rules:
      - alert: ChatbotDown
        expr: up{job="chatbot"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Chatbot service is down"
          description: "Chatbot service has been down for more than 1 minute."
          
      - alert: HighResponseTime
        expr: histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High response time detected"
          description: "95th percentile response time is {{ $value }}s"
          
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m]) > 0.05
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value | humanizePercentage }}"
          
      - alert: HighMemoryUsage
        expr: (process_resident_memory_bytes / 1024 / 1024 / 1024) > 4
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High memory usage"
          description: "Memory usage is {{ $value }}GB"
```

### 2. Grafana仪表板

#### 仪表板配置
```json
{
  "dashboard": {
    "title": "Ascend310B Chatbot Monitoring",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(http_requests_total[5m])",
            "legendFormat": "{{method}} {{status}}"
          }
        ]
      },
      {
        "title": "Response Time",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.50, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "50th percentile"
          },
          {
            "expr": "histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "95th percentile"
          }
        ]
      },
      {
        "title": "System Resources",
        "type": "graph",
        "targets": [
          {
            "expr": "process_resident_memory_bytes / 1024 / 1024",
            "legendFormat": "Memory (MB)"
          },
          {
            "expr": "rate(process_cpu_seconds_total[5m]) * 100",
            "legendFormat": "CPU (%)"
          }
        ]
      }
    ]
  }
}
```

## 🔒 安全配置

### 1. SSL/TLS配置

#### 生成SSL证书
```bash
# 使用Let's Encrypt
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d chatbot.your-domain.com

# 或生成自签名证书（仅用于测试）
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout /etc/ssl/private/chatbot.key \
    -out /etc/ssl/certs/chatbot.crt
```

### 2. 防火墙配置

#### UFW配置
```bash
# 重置防火墙规则
sudo ufw --force reset

# 默认策略
sudo ufw default deny incoming
sudo ufw default allow outgoing

# 允许SSH
sudo ufw allow ssh

# 允许HTTP/HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 允许应用端口（仅内网）
sudo ufw allow from 10.0.0.0/8 to any port 8000
sudo ufw allow from 172.16.0.0/12 to any port 8000
sudo ufw allow from 192.168.0.0/16 to any port 8000

# 启用防火墙
sudo ufw enable
```

### 3. 应用安全

#### 环境变量加密
```bash
# 安装sops
wget https://github.com/mozilla/sops/releases/download/v3.7.3/sops-v3.7.3.linux
sudo mv sops-v3.7.3.linux /usr/local/bin/sops
sudo chmod +x /usr/local/bin/sops

# 生成GPG密钥
gpg --gen-key

# 加密环境变量文件
sops -e -i .env.prod

# 解密使用
sops -d .env.prod > .env
```

## 🚀 性能优化

### 1. 应用层优化

#### 连接池配置
```python
# database.py
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=30,
    pool_pre_ping=True,
    pool_recycle=3600
)
```

#### 缓存配置
```python
# cache.py
import redis
from redis.connection import ConnectionPool

pool = ConnectionPool(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD,
    max_connections=20,
    retry_on_timeout=True
)

redis_client = redis.Redis(connection_pool=pool)
```

### 2. 系统层优化

#### 内核参数优化
```bash
# 编辑系统参数
sudo vim /etc/sysctl.conf
```

```ini
# 网络优化
net.core.somaxconn = 65535
net.core.netdev_max_backlog = 5000
net.ipv4.tcp_max_syn_backlog = 65535
net.ipv4.tcp_fin_timeout = 30
net.ipv4.tcp_keepalive_time = 1200
net.ipv4.tcp_max_tw_buckets = 5000

# 内存优化
vm.swappiness = 10
vm.dirty_ratio = 15
vm.dirty_background_ratio = 5

# 文件系统优化
fs.file-max = 2097152
fs.nr_open = 1048576
```

```bash
# 应用配置
sudo sysctl -p
```

## 🔧 故障排除

### 1. 常见问题诊断

#### 服务启动失败
```bash
# 检查服务状态
sudo systemctl status chatbot

# 查看详细日志
sudo journalctl -u chatbot -f

# 检查端口占用
sudo netstat -tlnp | grep 8000

# 检查进程
ps aux | grep chatbot
```

#### 数据库连接问题
```bash
# 测试数据库连接
psql -h localhost -U chatbot -d chatbot

# 检查数据库状态
sudo systemctl status postgresql

# 查看数据库日志
sudo tail -f /var/log/postgresql/postgresql-15-main.log
```

#### 昇腾设备问题
```bash
# 检查设备状态
npu-smi info

# 查看设备日志
sudo dmesg | grep ascend

# 重启昇腾驱动
sudo systemctl restart ascend-driver
```

### 2. 性能问题诊断

#### 系统资源监控
```bash
# CPU和内存使用
top
htop

# 磁盘IO
iotop

# 网络IO
nethogs

# 系统负载
uptime
w
```

#### 应用性能分析
```bash
# 查看应用日志
tail -f logs/app.log

# 分析慢查询
grep "slow" logs/app.log

# 内存使用分析
python -m memory_profiler src/main.py
```

### 3. 日志分析

#### 日志聚合
```bash
# 安装ELK Stack
docker run -d --name elasticsearch \
  -p 9200:9200 -p 9300:9300 \
  -e "discovery.type=single-node" \
  elasticsearch:7.17.0

docker run -d --name kibana \
  -p 5601:5601 \
  --link elasticsearch:elasticsearch \
  kibana:7.17.0

docker run -d --name logstash \
  -p 5044:5044 \
  logstash:7.17.0
```

#### 日志配置
```bash
# Filebeat配置
sudo vim /etc/filebeat/filebeat.yml
```

```yaml
filebeat.inputs:
- type: log
  enabled: true
  paths:
    - /home/chatbot/ascend310-chatbot/logs/*.log
  fields:
    service: chatbot
    environment: production

output.elasticsearch:
  hosts: ["localhost:9200"]
  index: "chatbot-logs-%{+yyyy.MM.dd}"

logging.level: info
logging.to_files: true
logging.files:
  path: /var/log/filebeat
  name: filebeat
  keepfiles: 7
  permissions: 0644
```

### 4. 备份恢复

#### 数据库备份
```bash
#!/bin/bash
# backup_db.sh

BACKUP_DIR="/backup/database"
DATE=$(date +%Y%m%d_%H%M%S)
DB_NAME="chatbot"
DB_USER="chatbot"

# 创建备份目录
mkdir -p $BACKUP_DIR

# 数据库备份
pg_dump -h localhost -U $DB_USER -d $DB_NAME | gzip > $BACKUP_DIR/chatbot_$DATE.sql.gz

# 保留最近30天的备份
find $BACKUP_DIR -name "chatbot_*.sql.gz" -mtime +30 -delete

echo "Database backup completed: chatbot_$DATE.sql.gz"
```

#### 模型文件备份
```bash
#!/bin/bash
# backup_models.sh

BACKUP_DIR="/backup/models"
MODELS_DIR="/home/chatbot/ascend310-chatbot/models"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份目录
mkdir -p $BACKUP_DIR

# 模型文件备份
tar -czf $BACKUP_DIR/models_$DATE.tar.gz -C $MODELS_DIR .

# 保留最近7天的备份
find $BACKUP_DIR -name "models_*.tar.gz" -mtime +7 -delete

echo "Models backup completed: models_$DATE.tar.gz"
```

#### 自动备份配置
```bash
# 添加到crontab
crontab -e

# 每天凌晨2点备份数据库
0 2 * * * /home/chatbot/scripts/backup_db.sh

# 每周日凌晨3点备份模型
0 3 * * 0 /home/chatbot/scripts/backup_models.sh
```

#### 恢复操作
```bash
# 数据库恢复
gunzip -c /backup/database/chatbot_20240101_020000.sql.gz | psql -h localhost -U chatbot -d chatbot

# 模型文件恢复
tar -xzf /backup/models/models_20240101_030000.tar.gz -C /home/chatbot/ascend310-chatbot/models/
```

## 🤖 自动化部署

### 1. CI/CD流水线

#### GitHub Actions配置
```yaml
# .github/workflows/deploy.yml
name: Deploy Chatbot

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: chatbot_test
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      
      redis:
        image: redis:7
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.10'
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install -r requirements-dev.txt
    
    - name: Run tests
      env:
        DATABASE_URL: postgresql://postgres:postgres@localhost/chatbot_test
        REDIS_URL: redis://localhost:6379/0
      run: |
        pytest tests/ -v --cov=src --cov-report=xml
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
      with:
        file: ./coverage.xml
  
  build:
    needs: test
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Docker Buildx
      uses: docker/setup-buildx-action@v2
    
    - name: Login to Container Registry
      uses: docker/login-action@v2
      with:
        registry: ${{ secrets.REGISTRY_URL }}
        username: ${{ secrets.REGISTRY_USERNAME }}
        password: ${{ secrets.REGISTRY_PASSWORD }}
    
    - name: Build and push
      uses: docker/build-push-action@v4
      with:
        context: .
        push: true
        tags: |
          ${{ secrets.REGISTRY_URL }}/ascend310-chatbot:latest
          ${{ secrets.REGISTRY_URL }}/ascend310-chatbot:${{ github.sha }}
        cache-from: type=gha
        cache-to: type=gha,mode=max
  
  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Deploy to production
      uses: appleboy/ssh-action@v0.1.5
      with:
        host: ${{ secrets.PROD_HOST }}
        username: ${{ secrets.PROD_USER }}
        key: ${{ secrets.PROD_SSH_KEY }}
        script: |
          cd /home/chatbot/ascend310-chatbot
          docker-compose pull
          docker-compose up -d
          docker system prune -f
```

### 2. Ansible自动化

#### Ansible Playbook
```yaml
# deploy.yml
---
- name: Deploy Ascend310B Chatbot
  hosts: chatbot_servers
  become: yes
  vars:
    app_user: chatbot
    app_dir: /home/chatbot/ascend310-chatbot
    docker_image: your-registry.com/ascend310-chatbot:latest
  
  tasks:
    - name: Update system packages
      apt:
        update_cache: yes
        upgrade: dist
    
    - name: Install required packages
      apt:
        name:
          - docker.io
          - docker-compose
          - python3-pip
        state: present
    
    - name: Create application user
      user:
        name: "{{ app_user }}"
        shell: /bin/bash
        home: /home/{{ app_user }}
        create_home: yes
    
    - name: Clone application repository
      git:
        repo: https://github.com/your-org/ascend310-chatbot.git
        dest: "{{ app_dir }}"
        version: main
      become_user: "{{ app_user }}"
    
    - name: Copy environment configuration
      template:
        src: .env.j2
        dest: "{{ app_dir }}/.env"
        owner: "{{ app_user }}"
        group: "{{ app_user }}"
        mode: '0600'
    
    - name: Pull Docker images
      docker_image:
        name: "{{ docker_image }}"
        source: pull
    
    - name: Start services
      docker_compose:
        project_src: "{{ app_dir }}"
        state: present
        pull: yes
      become_user: "{{ app_user }}"
    
    - name: Wait for service to be ready
      uri:
        url: http://localhost:8000/api/v1/health
        method: GET
        status_code: 200
      retries: 30
      delay: 10
```

#### Inventory配置
```ini
# inventory/production
[chatbot_servers]
chatbot-prod-1 ansible_host=10.0.1.10 ansible_user=ubuntu
chatbot-prod-2 ansible_host=10.0.1.11 ansible_user=ubuntu
chatbot-prod-3 ansible_host=10.0.1.12 ansible_user=ubuntu

[chatbot_servers:vars]
ansible_ssh_private_key_file=~/.ssh/production.pem
ansible_python_interpreter=/usr/bin/python3
```

### 3. 蓝绿部署

#### 蓝绿部署脚本
```bash
#!/bin/bash
# blue_green_deploy.sh

set -e

CURRENT_ENV=$(curl -s http://localhost/api/v1/health | jq -r '.environment // "blue"')
NEW_ENV=$([ "$CURRENT_ENV" = "blue" ] && echo "green" || echo "blue")
NEW_PORT=$([ "$NEW_ENV" = "blue" ] && echo "8000" || echo "8001")
IMAGE_TAG=${1:-latest}

echo "Current environment: $CURRENT_ENV"
echo "Deploying to: $NEW_ENV (port $NEW_PORT)"

# 停止新环境的旧容器
docker-compose -f docker-compose.$NEW_ENV.yml down

# 拉取新镜像
docker pull your-registry.com/ascend310-chatbot:$IMAGE_TAG

# 更新镜像标签
sed -i "s|image: your-registry.com/ascend310-chatbot:.*|image: your-registry.com/ascend310-chatbot:$IMAGE_TAG|" docker-compose.$NEW_ENV.yml

# 启动新环境
docker-compose -f docker-compose.$NEW_ENV.yml up -d

# 等待服务就绪
echo "Waiting for $NEW_ENV environment to be ready..."
for i in {1..30}; do
    if curl -f http://localhost:$NEW_PORT/api/v1/health > /dev/null 2>&1; then
        echo "$NEW_ENV environment is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "$NEW_ENV environment failed to start"
        exit 1
    fi
    sleep 10
done

# 运行健康检查
echo "Running health checks..."
if ! curl -f http://localhost:$NEW_PORT/api/v1/health; then
    echo "Health check failed"
    exit 1
fi

# 切换流量
echo "Switching traffic to $NEW_ENV environment..."
sed -i "s|proxy_pass http://.*:.*;|proxy_pass http://localhost:$NEW_PORT;|" /etc/nginx/sites-available/chatbot
nginx -t && systemctl reload nginx

# 等待一段时间确保切换成功
sleep 30

# 停止旧环境
echo "Stopping $CURRENT_ENV environment..."
OLD_PORT=$([ "$CURRENT_ENV" = "blue" ] && echo "8000" || echo "8001")
docker-compose -f docker-compose.$CURRENT_ENV.yml down

echo "Deployment completed successfully!"
echo "Active environment: $NEW_ENV"
```

## 📚 相关文档

- [API文档](api.md) - 详细的API接口说明
- [开发指南](development.md) - 开发环境搭建和开发流程
- [性能调优](performance.md) - 性能优化最佳实践
- [故障排除](troubleshooting.md) - 常见问题解决方案
- [安全指南](security.md) - 安全配置和最佳实践

## 📞 技术支持

如果在部署过程中遇到问题，请通过以下方式获取支持：

- **文档**: 查看项目文档和FAQ
- **Issue**: 在GitHub仓库提交Issue
- **邮件**: support@your-domain.com
- **企业微信**: 技术支持群

---

**注意**: 本文档会持续更新，请定期查看最新版本。部署前请仔细阅读相关章节，确保理解每个步骤的作用和风险。