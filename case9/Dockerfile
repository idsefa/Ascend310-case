# 昇腾310B智能聊天机器人 Docker镜像
# 基于Ubuntu 20.04和昇腾运行时环境

# 使用昇腾基础镜像（如果可用）或Ubuntu基础镜像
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
    python3 \
    python3-pip \
    python3-dev \
    build-essential \
    cmake \
    git \
    curl \
    wget \
    vim \
    htop \
    tmux \
    supervisor \
    nginx \
    # 音频处理依赖
    portaudio19-dev \
    libasound2-dev \
    libpulse-dev \
    alsa-utils \
    pulseaudio \
    # 系统工具
    procps \
    net-tools \
    iputils-ping \
    # 清理缓存
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# 设置时区
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 升级pip
RUN python3 -m pip install --upgrade pip setuptools wheel

# 复制requirements文件
COPY requirements.txt .

# 安装Python依赖
RUN pip3 install --no-cache-dir -r requirements.txt

# 安装额外的生产环境依赖
RUN pip3 install --no-cache-dir \
    gunicorn \
    uvloop \
    httptools \
    psutil \
    prometheus-client

# 创建非root用户
RUN useradd -m -u 1000 chatbot && \
    chown -R chatbot:chatbot /app

# 复制项目文件
COPY --chown=chatbot:chatbot . .

# 创建必要的目录
RUN mkdir -p logs models data temp backup && \
    chown -R chatbot:chatbot logs models data temp backup

# 设置权限
RUN chmod +x deploy.py main.py

# 复制配置文件
COPY docker/nginx.conf /etc/nginx/nginx.conf
COPY docker/supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# 创建健康检查脚本
RUN echo '#!/bin/bash\n\
curl -f http://localhost:8000/health || exit 1' > /healthcheck.sh && \
    chmod +x /healthcheck.sh

# 暴露端口
EXPOSE 8000 80

# 设置健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD /healthcheck.sh

# 切换到非root用户
USER chatbot

# 设置入口点
ENTRYPOINT ["/entrypoint.sh"]

# 默认命令
CMD ["python3", "main.py", "--config", "config/config.yaml"]

# 元数据标签
LABEL maintainer="AI Assistant" \
      version="1.0.0" \
      description="昇腾310B智能聊天机器人" \
      platform="Ascend310B" \
      python.version="3.8+"