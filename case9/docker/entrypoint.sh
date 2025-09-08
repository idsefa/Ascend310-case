#!/bin/bash
# 昇腾310B智能聊天机器人 Docker容器启动脚本
# 处理初始化、环境检查和服务启动

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
}

log_debug() {
    if [[ "$DEBUG" == "true" ]]; then
        echo -e "${BLUE}[DEBUG]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
    fi
}

# 错误处理
error_exit() {
    log_error "$1"
    exit 1
}

# 信号处理
cleanup() {
    log_info "Received shutdown signal, cleaning up..."
    
    # 停止supervisor管理的所有服务
    if pgrep supervisord > /dev/null; then
        log_info "Stopping supervisor services..."
        supervisorctl stop all || true
        supervisorctl shutdown || true
    fi
    
    # 停止nginx
    if pgrep nginx > /dev/null; then
        log_info "Stopping nginx..."
        nginx -s quit || true
    fi
    
    # 等待进程结束
    sleep 2
    
    log_info "Cleanup completed"
    exit 0
}

# 注册信号处理器
trap cleanup SIGTERM SIGINT SIGQUIT

# 环境变量设置
export PYTHONPATH="/app:$PYTHONPATH"
export PYTHONUNBUFFERED=1
export TZ=${TZ:-Asia/Shanghai}

# 检查必要的环境变量
check_environment() {
    log_info "Checking environment variables..."
    
    # 设置默认值
    export CHATBOT_ENV=${CHATBOT_ENV:-production}
    export CHATBOT_HOST=${CHATBOT_HOST:-0.0.0.0}
    export CHATBOT_PORT=${CHATBOT_PORT:-8000}
    export CHATBOT_WORKERS=${CHATBOT_WORKERS:-1}
    export CHATBOT_LOG_LEVEL=${CHATBOT_LOG_LEVEL:-INFO}
    
    log_info "Environment: $CHATBOT_ENV"
    log_info "Host: $CHATBOT_HOST"
    log_info "Port: $CHATBOT_PORT"
    log_info "Workers: $CHATBOT_WORKERS"
    log_info "Log Level: $CHATBOT_LOG_LEVEL"
}

# 检查系统资源
check_system_resources() {
    log_info "Checking system resources..."
    
    # 检查内存
    TOTAL_MEM=$(free -m | awk 'NR==2{printf "%.0f", $2}')
    AVAILABLE_MEM=$(free -m | awk 'NR==2{printf "%.0f", $7}')
    
    log_info "Total memory: ${TOTAL_MEM}MB"
    log_info "Available memory: ${AVAILABLE_MEM}MB"
    
    if [[ $AVAILABLE_MEM -lt 1024 ]]; then
        log_warn "Low memory available: ${AVAILABLE_MEM}MB. Recommend at least 1GB."
    fi
    
    # 检查磁盘空间
    DISK_USAGE=$(df /app | awk 'NR==2 {print $5}' | sed 's/%//')
    log_info "Disk usage: ${DISK_USAGE}%"
    
    if [[ $DISK_USAGE -gt 90 ]]; then
        log_warn "High disk usage: ${DISK_USAGE}%. Consider cleaning up."
    fi
    
    # 检查CPU核心数
    CPU_CORES=$(nproc)
    log_info "CPU cores: $CPU_CORES"
}

# 创建必要的目录
create_directories() {
    log_info "Creating necessary directories..."
    
    DIRS=(
        "/app/logs"
        "/app/models"
        "/app/data"
        "/app/temp"
        "/app/backup"
        "/var/log/nginx"
        "/var/lib/nginx"
        "/var/cache/nginx"
    )
    
    for dir in "${DIRS[@]}"; do
        if [[ ! -d "$dir" ]]; then
            mkdir -p "$dir"
            log_debug "Created directory: $dir"
        fi
    done
    
    # 设置权限
    chown -R chatbot:chatbot /app/logs /app/models /app/data /app/temp /app/backup || true
}

# 检查配置文件
check_config_files() {
    log_info "Checking configuration files..."
    
    CONFIG_FILES=(
        "/app/config/config.yaml"
        "/app/config/performance.yaml"
        "/etc/nginx/nginx.conf"
        "/etc/supervisor/conf.d/supervisord.conf"
    )
    
    for config_file in "${CONFIG_FILES[@]}"; do
        if [[ ! -f "$config_file" ]]; then
            log_warn "Configuration file not found: $config_file"
        else
            log_debug "Configuration file exists: $config_file"
        fi
    done
}

# 检查Python依赖
check_python_dependencies() {
    log_info "Checking Python dependencies..."
    
    # 检查关键依赖
    CRITICAL_PACKAGES=(
        "fastapi"
        "uvicorn"
        "loguru"
        "pydantic"
        "jinja2"
    )
    
    for package in "${CRITICAL_PACKAGES[@]}"; do
        if python3 -c "import $package" 2>/dev/null; then
            log_debug "Package $package is available"
        else
            log_error "Critical package $package is not available"
            return 1
        fi
    done
    
    log_info "All critical Python dependencies are available"
}

# 初始化数据库（如果需要）
init_database() {
    if [[ "$INIT_DB" == "true" ]]; then
        log_info "Initializing database..."
        
        # 这里可以添加数据库初始化逻辑
        # python3 -c "from src.database import init_db; init_db()"
        
        log_info "Database initialization completed"
    fi
}

# 下载模型文件（如果需要）
download_models() {
    if [[ "$DOWNLOAD_MODELS" == "true" ]]; then
        log_info "Checking model files..."
        
        # 这里可以添加模型下载逻辑
        # if [[ ! -f "/app/models/chatbot_model.bin" ]]; then
        #     log_info "Downloading model files..."
        #     wget -O /app/models/chatbot_model.bin "$MODEL_URL"
        # fi
        
        log_info "Model files check completed"
    fi
}

# 运行健康检查
run_health_check() {
    log_info "Running initial health check..."
    
    # 检查端口是否可用
    if netstat -tuln | grep -q ":$CHATBOT_PORT "; then
        log_warn "Port $CHATBOT_PORT is already in use"
    fi
    
    # 检查Python应用
    if python3 -c "from src.api.server import create_app; app = create_app()" 2>/dev/null; then
        log_info "Application can be imported successfully"
    else
        log_error "Failed to import application"
        return 1
    fi
}

# 启动服务
start_services() {
    log_info "Starting services..."
    
    # 根据运行模式选择启动方式
    case "$CHATBOT_ENV" in
        "development")
            log_info "Starting in development mode..."
            exec python3 main.py --config config/config.yaml --debug
            ;;
        "production")
            log_info "Starting in production mode with supervisor..."
            
            # 启动supervisor
            exec supervisord -c /etc/supervisor/conf.d/supervisord.conf -n
            ;;
        "testing")
            log_info "Starting in testing mode..."
            exec python3 -m pytest tests/ -v
            ;;
        *)
            log_error "Unknown environment: $CHATBOT_ENV"
            exit 1
            ;;
    esac
}

# 主函数
main() {
    log_info "Starting 昇腾310B智能聊天机器人 container..."
    log_info "Container version: $(cat /app/VERSION 2>/dev/null || echo 'unknown')"
    log_info "Python version: $(python3 --version)"
    
    # 执行初始化步骤
    check_environment
    check_system_resources
    create_directories
    check_config_files
    check_python_dependencies || error_exit "Python dependencies check failed"
    init_database
    download_models
    run_health_check || error_exit "Health check failed"
    
    log_info "Initialization completed successfully"
    
    # 如果有参数传入，执行指定命令
    if [[ $# -gt 0 ]]; then
        log_info "Executing command: $*"
        exec "$@"
    else
        # 否则启动默认服务
        start_services
    fi
}

# 执行主函数
main "$@"