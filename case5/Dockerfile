# 昇腾310B智能监控系统 Docker镜像
FROM ubuntu:20.04

# 设置环境变量
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV TZ=Asia/Shanghai

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    python3.8 \
    python3.8-dev \
    python3-pip \
    python3-venv \
    build-essential \
    cmake \
    git \
    curl \
    wget \
    vim \
    htop \
    net-tools \
    iputils-ping \
    tzdata \
    locales \
    && rm -rf /var/lib/apt/lists/*

# 设置时区和语言
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone
RUN locale-gen en_US.UTF-8 zh_CN.UTF-8
ENV LANG=zh_CN.UTF-8
ENV LANGUAGE=zh_CN:zh
ENV LC_ALL=zh_CN.UTF-8

# 创建应用用户
RUN useradd -m -s /bin/bash ascend && \
    usermod -aG sudo ascend

# 升级pip
RUN python3.8 -m pip install --upgrade pip setuptools wheel

# 复制requirements文件并安装Python依赖
COPY requirements.txt /app/
RUN python3.8 -m pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . /app/

# 设置文件权限
RUN chown -R ascend:ascend /app

# 创建必要的目录
RUN mkdir -p /app/data /app/logs /app/models /app/backups /app/temp /app/uploads && \
    chown -R ascend:ascend /app/data /app/logs /app/models /app/backups /app/temp /app/uploads

# 切换到应用用户
USER ascend

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/api/system/health || exit 1

# 启动命令
CMD ["python3.8", "run_web.py", "prod", "--host", "0.0.0.0", "--port", "8000"]