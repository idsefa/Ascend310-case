# 部署指南

智能照片管理系统部署指南，支持开发环境、测试环境和生产环境部署。

## 目录

- [环境要求](#环境要求)
- [开发环境部署](#开发环境部署)
- [生产环境部署](#生产环境部署)
- [Docker部署](#docker部署)
- [云平台部署](#云平台部署)
- [负载均衡配置](#负载均衡配置)
- [监控和日志](#监控和日志)
- [备份和恢复](#备份和恢复)
- [安全配置](#安全配置)
- [性能调优](#性能调优)
- [故障排除](#故障排除)

## 环境要求

### 硬件要求

#### 最低配置
- **CPU**: 4核心
- **内存**: 8GB RAM
- **存储**: 100GB SSD
- **网络**: 100Mbps
- **AI芯片**: 昇腾310B (可选，用于AI加速)

#### 推荐配置
- **CPU**: 8核心或更多
- **内存**: 16GB RAM或更多
- **存储**: 500GB SSD或更多
- **网络**: 1Gbps
- **AI芯片**: 昇腾310B (推荐)

#### 生产环境配置
- **CPU**: 16核心或更多
- **内存**: 32GB RAM或更多
- **存储**: 1TB SSD + 网络存储
- **网络**: 10Gbps
- **AI芯片**: 多块昇腾310B

### 软件要求

- **操作系统**: Ubuntu 18.04/20.04 LTS, CentOS 7/8, RHEL 7/8
- **Python**: 3.8+
- **Node.js**: 16.x+
- **数据库**: MySQL 8.0+ 或 PostgreSQL 12+
- **Web服务器**: Nginx 1.18+
- **昇腾驱动**: CANN 5.0+

## 开发环境部署

### 1. 克隆项目

```bash
git clone <repository-url>
cd ascend310-exp/case7
```

### 2. 设置Python环境

```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows

# 升级pip
pip install --upgrade pip

# 安装依赖
pip install -r requirements.txt
```

### 3. 设置Node.js环境

```bash
# 安装Node.js依赖
cd frontend
npm install
cd ..
```

### 4. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑环境变量
vim .env
```

**.env 文件示例**:
```bash
# Flask配置
FLASK_ENV=development
FLASK_DEBUG=True
SECRET_KEY=your-secret-key-here

# 数据库配置
DATABASE_URL=sqlite:///database/photos.db

# 昇腾配置
ASCEND_DEVICE_ID=0
ASCEND_GLOBAL_LOG_LEVEL=3

# 存储配置
UPLOAD_FOLDER=data/photos
MAX_CONTENT_LENGTH=52428800

# AI模型配置
AI_MODEL_PATH=ai_models/
ENABLE_AI_ACCELERATION=true
```

### 5. 初始化数据库

```bash
# 创建数据库目录
mkdir -p database

# 运行数据库初始化
python init_database.py
```

### 6. 启动开发服务

```bash
# 启动后端服务
python app.py

# 在新终端启动前端服务
cd frontend
npm start
```

### 7. 验证部署

- 后端API: http://localhost:5000
- 前端界面: http://localhost:3000
- API文档: http://localhost:5000/api/docs

## 生产环境部署

### 1. 系统准备

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础软件
sudo apt install -y python3 python3-pip python3-venv nodejs npm nginx mysql-server redis-server

# 安装昇腾驱动
# 请参考华为昇腾官方文档安装CANN
```

### 2. 创建系统用户

```bash
# 创建应用用户
sudo useradd -m -s /bin/bash photoapp
sudo usermod -aG sudo photoapp

# 切换到应用用户
sudo su - photoapp
```

### 3. 部署应用代码

```bash
# 克隆代码到生产目录
git clone <repository-url> /opt/photo-management
cd /opt/photo-management

# 设置权限
sudo chown -R photoapp:photoapp /opt/photo-management
```

### 4. 配置Python环境

```bash
# 创建生产环境虚拟环境
python3 -m venv /opt/photo-management/venv
source /opt/photo-management/venv/bin/activate

# 安装生产依赖
pip install -r requirements.txt
pip install gunicorn supervisor
```

### 5. 配置数据库

#### MySQL配置

```bash
# 登录MySQL
sudo mysql -u root -p
```

```sql
-- 创建数据库和用户
CREATE DATABASE photo_management CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'photoapp'@'localhost' IDENTIFIED BY 'secure_password';
GRANT ALL PRIVILEGES ON photo_management.* TO 'photoapp'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

#### 更新配置文件

```yaml
# config/config.yaml
database:
  type: mysql
  host: localhost
  port: 3306
  username: photoapp
  password: secure_password
  database: photo_management
  pool_size: 20
  max_overflow: 30
```

### 6. 构建前端

```bash
cd frontend
npm install --production
npm run build
```

### 7. 配置Gunicorn

创建 `/opt/photo-management/gunicorn.conf.py`:

```python
# Gunicorn配置文件
bind = "127.0.0.1:5000"
workers = 4
worker_class = "sync"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 100
timeout = 30
keepalive = 2
user = "photoapp"
group = "photoapp"
tmp_upload_dir = None
logfile = "/opt/photo-management/logs/gunicorn.log"
loglevel = "info"
access_logfile = "/opt/photo-management/logs/access.log"
error_logfile = "/opt/photo-management/logs/error.log"
```

### 8. 配置Supervisor

创建 `/etc/supervisor/conf.d/photo-management.conf`:

```ini
[program:photo-management]
command=/opt/photo-management/venv/bin/gunicorn -c /opt/photo-management/gunicorn.conf.py app:app
directory=/opt/photo-management
user=photoapp
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/opt/photo-management/logs/supervisor.log
stdout_logfile_maxbytes=50MB
stdout_logfile_backups=10
environment=PATH="/opt/photo-management/venv/bin"
```

```bash
# 重新加载Supervisor配置
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start photo-management
```

### 9. 配置Nginx

创建 `/etc/nginx/sites-available/photo-management`:

```nginx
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
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    
    # 安全头
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";
    
    # 客户端最大上传大小
    client_max_body_size 100M;
    
    # 前端静态文件
    location / {
        root /opt/photo-management/frontend/build;
        try_files $uri $uri/ /index.html;
        
        # 缓存静态资源
        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg)$ {
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
    
    # API代理
    location /api/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
    
    # 照片文件服务
    location /data/photos/ {
        alias /opt/photo-management/data/photos/;
        expires 1y;
        add_header Cache-Control "public";
    }
    
    # 缩略图服务
    location /data/thumbnails/ {
        alias /opt/photo-management/data/thumbnails/;
        expires 1y;
        add_header Cache-Control "public";
    }
}
```

```bash
# 启用站点
sudo ln -s /etc/nginx/sites-available/photo-management /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 10. 配置SSL证书

使用Let's Encrypt免费SSL证书:

```bash
# 安装Certbot
sudo apt install certbot python3-certbot-nginx

# 获取SSL证书
sudo certbot --nginx -d your-domain.com

# 设置自动续期
sudo crontab -e
# 添加以下行:
0 12 * * * /usr/bin/certbot renew --quiet
```

## Docker部署

### 1. 创建Dockerfile

**后端Dockerfile** (`Dockerfile.backend`):

```dockerfile
FROM python:3.9-slim

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libffi-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建必要目录
RUN mkdir -p data/photos data/thumbnails data/features logs

# 设置环境变量
ENV FLASK_APP=app.py
ENV FLASK_ENV=production

# 暴露端口
EXPOSE 5000

# 启动命令
CMD ["gunicorn", "-c", "gunicorn.conf.py", "app:app"]
```

**前端Dockerfile** (`frontend/Dockerfile`):

```dockerfile
# 构建阶段
FROM node:16-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production

COPY . .
RUN npm run build

# 生产阶段
FROM nginx:alpine

# 复制构建结果
COPY --from=builder /app/build /usr/share/nginx/html

# 复制Nginx配置
COPY nginx.conf /etc/nginx/nginx.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
```

### 2. 创建docker-compose.yml

```yaml
version: '3.8'

services:
  # 数据库
  mysql:
    image: mysql:8.0
    environment:
      MYSQL_ROOT_PASSWORD: rootpassword
      MYSQL_DATABASE: photo_management
      MYSQL_USER: photoapp
      MYSQL_PASSWORD: password
    volumes:
      - mysql_data:/var/lib/mysql
      - ./scripts/init.sql:/docker-entrypoint-initdb.d/init.sql
    ports:
      - "3306:3306"
    restart: unless-stopped

  # Redis缓存
  redis:
    image: redis:6-alpine
    ports:
      - "6379:6379"
    restart: unless-stopped

  # 后端服务
  backend:
    build:
      context: .
      dockerfile: Dockerfile.backend
    environment:
      - DATABASE_URL=mysql://photoapp:password@mysql:3306/photo_management
      - REDIS_URL=redis://redis:6379/0
      - FLASK_ENV=production
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
      - ./config:/app/config
    ports:
      - "5000:5000"
    depends_on:
      - mysql
      - redis
    restart: unless-stopped

  # 前端服务
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "80:80"
    depends_on:
      - backend
    restart: unless-stopped

  # Nginx负载均衡器
  nginx:
    image: nginx:alpine
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/ssl:/etc/nginx/ssl
    ports:
      - "443:443"
    depends_on:
      - frontend
      - backend
    restart: unless-stopped

volumes:
  mysql_data:
```

### 3. 启动Docker服务

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f backend

# 停止服务
docker-compose down
```

## 云平台部署

### AWS部署

#### 1. 使用EC2实例

```bash
# 创建EC2实例
aws ec2 run-instances \
  --image-id ami-0c55b159cbfafe1d0 \
  --count 1 \
  --instance-type t3.large \
  --key-name your-key-pair \
  --security-group-ids sg-xxxxxxxxx \
  --subnet-id subnet-xxxxxxxxx
```

#### 2. 使用RDS数据库

```bash
# 创建RDS实例
aws rds create-db-instance \
  --db-instance-identifier photo-management-db \
  --db-instance-class db.t3.micro \
  --engine mysql \
  --master-username admin \
  --master-user-password securepassword \
  --allocated-storage 20
```

#### 3. 使用S3存储

```bash
# 创建S3存储桶
aws s3 mb s3://your-photo-storage-bucket

# 配置存储桶策略
aws s3api put-bucket-policy \
  --bucket your-photo-storage-bucket \
  --policy file://s3-policy.json
```

### 阿里云部署

#### 1. 使用ECS实例

```bash
# 使用阿里云CLI创建ECS实例
aliyun ecs CreateInstance \
  --ImageId ubuntu_18_04_64_20G_alibase_20190624.vhd \
  --InstanceType ecs.t5-lc1m2.small \
  --SecurityGroupId sg-xxxxxxxxx
```

#### 2. 使用RDS数据库

```bash
# 创建RDS实例
aliyun rds CreateDBInstance \
  --Engine MySQL \
  --EngineVersion 8.0 \
  --DBInstanceClass rds.mysql.t1.small
```

## 负载均衡配置

### Nginx负载均衡

```nginx
upstream backend_servers {
    least_conn;
    server 127.0.0.1:5001 weight=3 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:5002 weight=3 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:5003 weight=2 max_fails=3 fail_timeout=30s;
}

server {
    listen 80;
    server_name your-domain.com;
    
    location /api/ {
        proxy_pass http://backend_servers;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 健康检查
        proxy_next_upstream error timeout invalid_header http_500 http_502 http_503 http_504;
        proxy_connect_timeout 5s;
        proxy_send_timeout 10s;
        proxy_read_timeout 10s;
    }
}
```

### HAProxy负载均衡

```
global
    daemon
    maxconn 4096

defaults
    mode http
    timeout connect 5000ms
    timeout client 50000ms
    timeout server 50000ms
    option httpchk GET /api/health

frontend photo_management_frontend
    bind *:80
    default_backend photo_management_backend

backend photo_management_backend
    balance roundrobin
    server backend1 127.0.0.1:5001 check
    server backend2 127.0.0.1:5002 check
    server backend3 127.0.0.1:5003 check
```

## 监控和日志

### 1. 系统监控

#### Prometheus配置

```yaml
# prometheus.yml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'photo-management'
    static_configs:
      - targets: ['localhost:5000']
    metrics_path: '/api/metrics'
    scrape_interval: 30s
```

#### Grafana仪表板

```json
{
  "dashboard": {
    "title": "Photo Management System",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(http_requests_total[5m])"
          }
        ]
      },
      {
        "title": "Response Time",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))"
          }
        ]
      }
    ]
  }
}
```

### 2. 日志管理

#### ELK Stack配置

**Logstash配置** (`logstash.conf`):

```
input {
  file {
    path => "/opt/photo-management/logs/*.log"
    start_position => "beginning"
  }
}

filter {
  if [path] =~ "access" {
    mutate { replace => { "type" => "nginx_access" } }
    grok {
      match => { "message" => "%{NGINXACCESS}" }
    }
  } else if [path] =~ "error" {
    mutate { replace => { "type" => "nginx_error" } }
  } else {
    mutate { replace => { "type" => "app" } }
  }
}

output {
  elasticsearch {
    hosts => ["localhost:9200"]
    index => "photo-management-%{+YYYY.MM.dd}"
  }
}
```

## 备份和恢复

### 1. 数据库备份

```bash
#!/bin/bash
# backup_database.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/opt/backups/database"
DB_NAME="photo_management"
DB_USER="photoapp"
DB_PASS="password"

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份数据库
mysqldump -u$DB_USER -p$DB_PASS $DB_NAME > $BACKUP_DIR/backup_$DATE.sql

# 压缩备份文件
gzip $BACKUP_DIR/backup_$DATE.sql

# 删除7天前的备份
find $BACKUP_DIR -name "backup_*.sql.gz" -mtime +7 -delete

echo "Database backup completed: backup_$DATE.sql.gz"
```

### 2. 文件备份

```bash
#!/bin/bash
# backup_files.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/opt/backups/files"
SOURCE_DIR="/opt/photo-management/data"

# 创建备份目录
mkdir -p $BACKUP_DIR

# 使用rsync备份文件
rsync -av --delete $SOURCE_DIR/ $BACKUP_DIR/latest/

# 创建增量备份
cp -al $BACKUP_DIR/latest $BACKUP_DIR/backup_$DATE

echo "File backup completed: backup_$DATE"
```

### 3. 自动备份脚本

```bash
# 添加到crontab
crontab -e

# 每天凌晨2点备份数据库
0 2 * * * /opt/photo-management/scripts/backup_database.sh

# 每天凌晨3点备份文件
0 3 * * * /opt/photo-management/scripts/backup_files.sh
```

## 安全配置

### 1. 防火墙配置

```bash
# UFW防火墙配置
sudo ufw enable
sudo ufw default deny incoming
sudo ufw default allow outgoing

# 允许SSH
sudo ufw allow ssh

# 允许HTTP和HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 允许MySQL（仅本地）
sudo ufw allow from 127.0.0.1 to any port 3306

# 查看状态
sudo ufw status verbose
```

### 2. SSL/TLS配置

```nginx
# 强化SSL配置
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-SHA384;
ssl_prefer_server_ciphers off;
ssl_session_cache shared:SSL:10m;
ssl_session_timeout 10m;
ssl_stapling on;
ssl_stapling_verify on;

# HSTS
add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload" always;
```

### 3. 应用安全

```python
# 安全配置示例
from flask_talisman import Talisman

# CSP配置
csp = {
    'default-src': "'self'",
    'script-src': "'self' 'unsafe-inline'",
    'style-src': "'self' 'unsafe-inline'",
    'img-src': "'self' data: https:",
    'font-src': "'self' https:",
    'connect-src': "'self'"
}

# 应用安全头
Talisman(app, content_security_policy=csp)
```

## 性能调优

### 1. 数据库优化

```sql
-- MySQL配置优化
[mysqld]
innodb_buffer_pool_size = 2G
innodb_log_file_size = 256M
innodb_flush_log_at_trx_commit = 2
query_cache_size = 128M
max_connections = 200

-- 创建索引
CREATE INDEX idx_photos_taken_at ON photos(taken_at);
CREATE INDEX idx_photos_created_at ON photos(created_at);
CREATE INDEX idx_tags_name ON tags(name);
CREATE INDEX idx_faces_person_id ON faces(person_id);
```

### 2. 应用优化

```python
# Redis缓存配置
from flask_caching import Cache

cache = Cache(app, config={
    'CACHE_TYPE': 'redis',
    'CACHE_REDIS_URL': 'redis://localhost:6379/0',
    'CACHE_DEFAULT_TIMEOUT': 300
})

# 缓存装饰器
@cache.memoize(timeout=3600)
def get_photo_features(photo_id):
    # 获取照片特征的耗时操作
    pass
```

### 3. 系统优化

```bash
# 系统参数优化
echo 'vm.swappiness=10' >> /etc/sysctl.conf
echo 'net.core.somaxconn=65535' >> /etc/sysctl.conf
echo 'net.ipv4.tcp_max_syn_backlog=65535' >> /etc/sysctl.conf

# 应用生效
sudo sysctl -p
```

## 故障排除

### 常见问题和解决方案

#### 1. 服务无法启动

```bash
# 检查端口占用
sudo netstat -tlnp | grep :5000

# 检查进程状态
sudo supervisorctl status

# 查看错误日志
tail -f /opt/photo-management/logs/error.log
```

#### 2. 数据库连接失败

```bash
# 测试数据库连接
mysql -u photoapp -p -h localhost photo_management

# 检查数据库服务
sudo systemctl status mysql

# 查看数据库日志
sudo tail -f /var/log/mysql/error.log
```

#### 3. AI模型加载失败

```bash
# 检查昇腾设备
npu-smi info

# 检查模型文件
ls -la ai_models/

# 查看AI服务日志
tail -f logs/ai_inference.log
```

#### 4. 性能问题

```bash
# 监控系统资源
top
htop
iotop

# 监控网络连接
ss -tuln

# 分析慢查询
mysql -u root -p -e "SHOW PROCESSLIST;"
```

### 日志分析

```bash
# 分析访问日志
awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -nr | head -10

# 分析错误日志
grep "ERROR" /opt/photo-management/logs/app.log | tail -20

# 分析响应时间
awk '{print $NF}' /var/log/nginx/access.log | sort -n | tail -10
```

---

*最后更新: 2024年1月*