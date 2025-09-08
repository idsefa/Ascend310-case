#!/bin/bash
# 昇腾310B智能聊天机器人部署脚本
# 提供完整的部署、启动、停止和维护功能

set -e

# 脚本配置
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_DIR/logs/deploy.log"
PID_FILE="$PROJECT_DIR/logs/chatbot.pid"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 日志函数
log() {
    local level=$1
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    case $level in
        "INFO")
            echo -e "${GREEN}[INFO]${NC} $timestamp - $message" | tee -a "$LOG_FILE"
            ;;
        "WARN")
            echo -e "${YELLOW}[WARN]${NC} $timestamp - $message" | tee -a "$LOG_FILE"
            ;;
        "ERROR")
            echo -e "${RED}[ERROR]${NC} $timestamp - $message" | tee -a "$LOG_FILE"
            ;;
        "DEBUG")
            if [[ "$DEBUG" == "true" ]]; then
                echo -e "${BLUE}[DEBUG]${NC} $timestamp - $message" | tee -a "$LOG_FILE"
            fi
            ;;
        "SUCCESS")
            echo -e "${GREEN}[SUCCESS]${NC} $timestamp - $message" | tee -a "$LOG_FILE"
            ;;
    esac
}

# 错误处理
error_exit() {
    log "ERROR" "$1"
    exit 1
}

# 显示帮助信息
show_help() {
    cat << EOF
${CYAN}昇腾310B智能聊天机器人部署脚本${NC}

${YELLOW}用法:${NC}
    $0 [命令] [选项]

${YELLOW}命令:${NC}
    ${GREEN}install${NC}     安装依赖和初始化环境
    ${GREEN}build${NC}       构建Docker镜像
    ${GREEN}start${NC}       启动服务
    ${GREEN}stop${NC}        停止服务
    ${GREEN}restart${NC}     重启服务
    ${GREEN}status${NC}      查看服务状态
    ${GREEN}logs${NC}        查看日志
    ${GREEN}update${NC}      更新应用
    ${GREEN}backup${NC}      备份数据
    ${GREEN}restore${NC}     恢复数据
    ${GREEN}clean${NC}       清理资源
    ${GREEN}health${NC}      健康检查
    ${GREEN}monitor${NC}     监控服务
    ${GREEN}shell${NC}       进入容器shell
    ${GREEN}help${NC}        显示此帮助信息

${YELLOW}选项:${NC}
    ${GREEN}-e, --env${NC}       指定环境 (dev, prod, test)
    ${GREEN}-f, --force${NC}     强制执行操作
    ${GREEN}-v, --verbose${NC}   详细输出
    ${GREEN}-d, --daemon${NC}    后台运行
    ${GREEN}-p, --port${NC}      指定端口
    ${GREEN}--no-cache${NC}      构建时不使用缓存
    ${GREEN}--pull${NC}          拉取最新镜像

${YELLOW}示例:${NC}
    $0 install                    # 安装依赖
    $0 build --no-cache          # 重新构建镜像
    $0 start -e prod -d          # 生产环境后台启动
    $0 logs -f                   # 实时查看日志
    $0 backup                    # 备份数据
    $0 health                    # 健康检查

EOF
}

# 检查依赖
check_dependencies() {
    log "INFO" "检查系统依赖..."
    
    local deps=("docker" "docker-compose" "curl" "jq")
    local missing_deps=()
    
    for dep in "${deps[@]}"; do
        if ! command -v "$dep" &> /dev/null; then
            missing_deps+=("$dep")
        fi
    done
    
    if [[ ${#missing_deps[@]} -gt 0 ]]; then
        log "ERROR" "缺少依赖: ${missing_deps[*]}"
        log "INFO" "请安装缺少的依赖后重试"
        exit 1
    fi
    
    log "SUCCESS" "所有依赖检查通过"
}

# 检查昇腾环境
check_ascend_environment() {
    log "INFO" "检查昇腾环境..."
    
    # 检查昇腾驱动
    if [[ ! -d "/usr/local/Ascend" ]]; then
        log "WARN" "未检测到昇腾运行时环境"
        log "INFO" "请确保已正确安装昇腾驱动和运行时"
    else
        log "SUCCESS" "昇腾环境检查通过"
    fi
    
    # 检查设备
    if [[ -c "/dev/davinci0" ]]; then
        log "SUCCESS" "检测到昇腾设备"
    else
        log "WARN" "未检测到昇腾设备，将使用CPU模式"
    fi
}

# 创建必要目录
create_directories() {
    log "INFO" "创建必要目录..."
    
    local dirs=(
        "$PROJECT_DIR/logs"
        "$PROJECT_DIR/data"
        "$PROJECT_DIR/data/redis"
        "$PROJECT_DIR/models"
        "$PROJECT_DIR/backup"
        "$PROJECT_DIR/temp"
    )
    
    for dir in "${dirs[@]}"; do
        if [[ ! -d "$dir" ]]; then
            mkdir -p "$dir"
            log "DEBUG" "创建目录: $dir"
        fi
    done
    
    log "SUCCESS" "目录创建完成"
}

# 安装依赖
install_dependencies() {
    log "INFO" "开始安装依赖..."
    
    check_dependencies
    check_ascend_environment
    create_directories
    
    # 复制环境变量文件
    if [[ ! -f "$PROJECT_DIR/.env" ]]; then
        if [[ -f "$PROJECT_DIR/.env.example" ]]; then
            cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
            log "INFO" "已创建 .env 文件，请根据需要修改配置"
        else
            log "WARN" "未找到 .env.example 文件"
        fi
    fi
    
    log "SUCCESS" "依赖安装完成"
}

# 构建镜像
build_image() {
    log "INFO" "开始构建Docker镜像..."
    
    cd "$PROJECT_DIR"
    
    local build_args=()
    
    if [[ "$NO_CACHE" == "true" ]]; then
        build_args+=("--no-cache")
    fi
    
    if [[ "$PULL" == "true" ]]; then
        build_args+=("--pull")
    fi
    
    # 构建镜像
    docker-compose build "${build_args[@]}" || error_exit "镜像构建失败"
    
    log "SUCCESS" "镜像构建完成"
}

# 启动服务
start_service() {
    log "INFO" "启动服务..."
    
    cd "$PROJECT_DIR"
    
    # 检查是否已经运行
    if docker-compose ps | grep -q "Up"; then
        log "WARN" "服务已在运行中"
        return 0
    fi
    
    # 启动服务
    if [[ "$DAEMON" == "true" ]]; then
        docker-compose up -d || error_exit "服务启动失败"
    else
        docker-compose up || error_exit "服务启动失败"
    fi
    
    # 等待服务就绪
    log "INFO" "等待服务就绪..."
    sleep 10
    
    # 健康检查
    if check_health_internal; then
        log "SUCCESS" "服务启动成功"
    else
        log "ERROR" "服务启动后健康检查失败"
    fi
}

# 停止服务
stop_service() {
    log "INFO" "停止服务..."
    
    cd "$PROJECT_DIR"
    
    docker-compose down || error_exit "服务停止失败"
    
    log "SUCCESS" "服务已停止"
}

# 重启服务
restart_service() {
    log "INFO" "重启服务..."
    
    stop_service
    sleep 5
    start_service
}

# 查看服务状态
show_status() {
    log "INFO" "查看服务状态..."
    
    cd "$PROJECT_DIR"
    
    echo -e "\n${CYAN}=== Docker Compose 服务状态 ===${NC}"
    docker-compose ps
    
    echo -e "\n${CYAN}=== 容器资源使用情况 ===${NC}"
    docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"
    
    echo -e "\n${CYAN}=== 服务健康状态 ===${NC}"
    check_health_internal
}

# 查看日志
show_logs() {
    log "INFO" "查看服务日志..."
    
    cd "$PROJECT_DIR"
    
    if [[ "$FOLLOW" == "true" ]]; then
        docker-compose logs -f
    else
        docker-compose logs --tail=100
    fi
}

# 更新应用
update_application() {
    log "INFO" "更新应用..."
    
    # 拉取最新代码
    if [[ -d "$PROJECT_DIR/.git" ]]; then
        cd "$PROJECT_DIR"
        git pull || log "WARN" "代码拉取失败"
    fi
    
    # 重新构建和启动
    build_image
    restart_service
    
    log "SUCCESS" "应用更新完成"
}

# 备份数据
backup_data() {
    log "INFO" "开始备份数据..."
    
    local backup_dir="$PROJECT_DIR/backup/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$backup_dir"
    
    # 备份数据目录
    if [[ -d "$PROJECT_DIR/data" ]]; then
        cp -r "$PROJECT_DIR/data" "$backup_dir/"
        log "DEBUG" "数据目录备份完成"
    fi
    
    # 备份配置文件
    cp "$PROJECT_DIR/.env" "$backup_dir/" 2>/dev/null || true
    cp "$PROJECT_DIR/config.yaml" "$backup_dir/" 2>/dev/null || true
    
    # 备份数据库（如果使用PostgreSQL）
    if docker-compose ps postgres | grep -q "Up"; then
        docker-compose exec -T postgres pg_dump -U chatbot chatbot > "$backup_dir/database.sql"
        log "DEBUG" "数据库备份完成"
    fi
    
    # 创建备份信息文件
    cat > "$backup_dir/backup_info.txt" << EOF
备份时间: $(date)
备份版本: $(git rev-parse HEAD 2>/dev/null || echo 'unknown')
备份大小: $(du -sh "$backup_dir" | cut -f1)
EOF
    
    log "SUCCESS" "数据备份完成: $backup_dir"
}

# 恢复数据
restore_data() {
    local backup_path="$1"
    
    if [[ -z "$backup_path" ]]; then
        log "ERROR" "请指定备份路径"
        return 1
    fi
    
    if [[ ! -d "$backup_path" ]]; then
        log "ERROR" "备份路径不存在: $backup_path"
        return 1
    fi
    
    log "INFO" "开始恢复数据..."
    
    # 停止服务
    stop_service
    
    # 恢复数据目录
    if [[ -d "$backup_path/data" ]]; then
        rm -rf "$PROJECT_DIR/data"
        cp -r "$backup_path/data" "$PROJECT_DIR/"
        log "DEBUG" "数据目录恢复完成"
    fi
    
    # 恢复配置文件
    if [[ -f "$backup_path/.env" ]]; then
        cp "$backup_path/.env" "$PROJECT_DIR/"
        log "DEBUG" "环境配置恢复完成"
    fi
    
    # 启动服务
    start_service
    
    log "SUCCESS" "数据恢复完成"
}

# 清理资源
clean_resources() {
    log "INFO" "清理资源..."
    
    cd "$PROJECT_DIR"
    
    # 停止并删除容器
    docker-compose down --volumes --remove-orphans
    
    # 清理镜像（可选）
    if [[ "$FORCE" == "true" ]]; then
        docker system prune -f
        log "DEBUG" "Docker系统清理完成"
    fi
    
    # 清理临时文件
    rm -rf "$PROJECT_DIR/temp/*" 2>/dev/null || true
    
    log "SUCCESS" "资源清理完成"
}

# 健康检查（内部函数）
check_health_internal() {
    local health_url="http://localhost:8000/health"
    local max_attempts=5
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if curl -f -s "$health_url" > /dev/null 2>&1; then
            log "SUCCESS" "健康检查通过"
            return 0
        fi
        
        log "DEBUG" "健康检查失败，重试 $attempt/$max_attempts"
        sleep 5
        ((attempt++))
    done
    
    log "ERROR" "健康检查失败"
    return 1
}

# 健康检查
check_health() {
    log "INFO" "执行健康检查..."
    
    check_health_internal
}

# 监控服务
monitor_service() {
    log "INFO" "开始监控服务..."
    
    while true; do
        clear
        echo -e "${CYAN}=== 昇腾310B智能聊天机器人监控面板 ===${NC}"
        echo -e "${YELLOW}更新时间: $(date)${NC}\n"
        
        # 服务状态
        echo -e "${CYAN}=== 服务状态 ===${NC}"
        docker-compose ps
        echo
        
        # 资源使用
        echo -e "${CYAN}=== 资源使用 ===${NC}"
        docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}"
        echo
        
        # 健康检查
        echo -e "${CYAN}=== 健康状态 ===${NC}"
        if check_health_internal; then
            echo -e "${GREEN}✓ 服务健康${NC}"
        else
            echo -e "${RED}✗ 服务异常${NC}"
        fi
        echo
        
        echo -e "${YELLOW}按 Ctrl+C 退出监控${NC}"
        sleep 10
    done
}

# 进入容器shell
enter_shell() {
    log "INFO" "进入容器shell..."
    
    cd "$PROJECT_DIR"
    
    docker-compose exec chatbot /bin/bash
}

# 解析命令行参数
parse_arguments() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            -e|--env)
                ENV="$2"
                shift 2
                ;;
            -f|--force)
                FORCE="true"
                shift
                ;;
            -v|--verbose)
                VERBOSE="true"
                DEBUG="true"
                shift
                ;;
            -d|--daemon)
                DAEMON="true"
                shift
                ;;
            -p|--port)
                PORT="$2"
                shift 2
                ;;
            --no-cache)
                NO_CACHE="true"
                shift
                ;;
            --pull)
                PULL="true"
                shift
                ;;
            --follow)
                FOLLOW="true"
                shift
                ;;
            *)
                break
                ;;
        esac
    done
    
    COMMAND="$1"
    shift || true
    ARGS="$*"
}

# 主函数
main() {
    # 创建日志目录
    mkdir -p "$(dirname "$LOG_FILE")"
    
    # 解析参数
    parse_arguments "$@"
    
    # 设置环境变量
    export ENV=${ENV:-prod}
    export FORCE=${FORCE:-false}
    export VERBOSE=${VERBOSE:-false}
    export DEBUG=${DEBUG:-false}
    export DAEMON=${DAEMON:-false}
    export NO_CACHE=${NO_CACHE:-false}
    export PULL=${PULL:-false}
    export FOLLOW=${FOLLOW:-false}
    
    log "INFO" "开始执行命令: $COMMAND"
    
    # 执行命令
    case "$COMMAND" in
        "install")
            install_dependencies
            ;;
        "build")
            build_image
            ;;
        "start")
            start_service
            ;;
        "stop")
            stop_service
            ;;
        "restart")
            restart_service
            ;;
        "status")
            show_status
            ;;
        "logs")
            show_logs
            ;;
        "update")
            update_application
            ;;
        "backup")
            backup_data
            ;;
        "restore")
            restore_data "$ARGS"
            ;;
        "clean")
            clean_resources
            ;;
        "health")
            check_health
            ;;
        "monitor")
            monitor_service
            ;;
        "shell")
            enter_shell
            ;;
        "help"|"")
            show_help
            ;;
        *)
            log "ERROR" "未知命令: $COMMAND"
            show_help
            exit 1
            ;;
    esac
    
    log "SUCCESS" "命令执行完成: $COMMAND"
}

# 执行主函数
main "$@"