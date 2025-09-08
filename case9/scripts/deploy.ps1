# 昇腾310B智能聊天机器人部署脚本 (PowerShell版本)
# 提供完整的部署、启动、停止和维护功能

param(
    [Parameter(Position=0)]
    [string]$Command = "help",
    
    [Parameter(Position=1)]
    [string]$Args = "",
    
    [string]$Env = "prod",
    [switch]$Force,
    [switch]$Verbose,
    [switch]$Daemon,
    [int]$Port = 8000,
    [switch]$NoCache,
    [switch]$Pull,
    [switch]$Follow
)

# 脚本配置
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
$LogFile = Join-Path $ProjectDir "logs\deploy.log"
$PidFile = Join-Path $ProjectDir "logs\chatbot.pid"

# 颜色定义
$Colors = @{
    Red = "Red"
    Green = "Green"
    Yellow = "Yellow"
    Blue = "Blue"
    Purple = "Magenta"
    Cyan = "Cyan"
    White = "White"
}

# 日志函数
function Write-Log {
    param(
        [string]$Level,
        [string]$Message
    )
    
    $Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $LogMessage = "[$Level] $Timestamp - $Message"
    
    # 确保日志目录存在
    $LogDir = Split-Path -Parent $LogFile
    if (!(Test-Path $LogDir)) {
        New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
    }
    
    switch ($Level) {
        "INFO" {
            Write-Host "[INFO] $Timestamp - $Message" -ForegroundColor $Colors.Green
        }
        "WARN" {
            Write-Host "[WARN] $Timestamp - $Message" -ForegroundColor $Colors.Yellow
        }
        "ERROR" {
            Write-Host "[ERROR] $Timestamp - $Message" -ForegroundColor $Colors.Red
        }
        "DEBUG" {
            if ($Verbose) {
                Write-Host "[DEBUG] $Timestamp - $Message" -ForegroundColor $Colors.Blue
            }
        }
        "SUCCESS" {
            Write-Host "[SUCCESS] $Timestamp - $Message" -ForegroundColor $Colors.Green
        }
    }
    
    # 写入日志文件
    Add-Content -Path $LogFile -Value $LogMessage -ErrorAction SilentlyContinue
}

# 错误处理
function Exit-WithError {
    param([string]$Message)
    Write-Log "ERROR" $Message
    exit 1
}

# 显示帮助信息
function Show-Help {
    Write-Host "昇腾310B智能聊天机器人部署脚本" -ForegroundColor $Colors.Cyan
    Write-Host ""
    Write-Host "用法:" -ForegroundColor $Colors.Yellow
    Write-Host "    .\deploy.ps1 [命令] [选项]"
    Write-Host ""
    Write-Host "命令:" -ForegroundColor $Colors.Yellow
    Write-Host "    install     安装依赖和初始化环境" -ForegroundColor $Colors.Green
    Write-Host "    build       构建Docker镜像" -ForegroundColor $Colors.Green
    Write-Host "    start       启动服务" -ForegroundColor $Colors.Green
    Write-Host "    stop        停止服务" -ForegroundColor $Colors.Green
    Write-Host "    restart     重启服务" -ForegroundColor $Colors.Green
    Write-Host "    status      查看服务状态" -ForegroundColor $Colors.Green
    Write-Host "    logs        查看日志" -ForegroundColor $Colors.Green
    Write-Host "    update      更新应用" -ForegroundColor $Colors.Green
    Write-Host "    backup      备份数据" -ForegroundColor $Colors.Green
    Write-Host "    restore     恢复数据" -ForegroundColor $Colors.Green
    Write-Host "    clean       清理资源" -ForegroundColor $Colors.Green
    Write-Host "    health      健康检查" -ForegroundColor $Colors.Green
    Write-Host "    monitor     监控服务" -ForegroundColor $Colors.Green
    Write-Host "    shell       进入容器shell" -ForegroundColor $Colors.Green
    Write-Host "    help        显示此帮助信息" -ForegroundColor $Colors.Green
    Write-Host ""
    Write-Host "选项:" -ForegroundColor $Colors.Yellow
    Write-Host "    -Env         指定环境 (dev, prod, test)"
    Write-Host "    -Force       强制执行操作"
    Write-Host "    -Verbose     详细输出"
    Write-Host "    -Daemon      后台运行"
    Write-Host "    -Port        指定端口"
    Write-Host "    -NoCache     构建时不使用缓存"
    Write-Host "    -Pull        拉取最新镜像"
    Write-Host ""
    Write-Host "示例:" -ForegroundColor $Colors.Yellow
    Write-Host "    .\deploy.ps1 install                    # 安装依赖"
    Write-Host "    .\deploy.ps1 build -NoCache             # 重新构建镜像"
    Write-Host "    .\deploy.ps1 start -Env prod -Daemon    # 生产环境后台启动"
    Write-Host "    .\deploy.ps1 logs -Follow               # 实时查看日志"
    Write-Host "    .\deploy.ps1 backup                     # 备份数据"
    Write-Host "    .\deploy.ps1 health                     # 健康检查"
}

# 检查依赖
function Test-Dependencies {
    Write-Log "INFO" "检查系统依赖..."
    
    $Dependencies = @("docker", "docker-compose", "curl")
    $MissingDeps = @()
    
    foreach ($Dep in $Dependencies) {
        try {
            $null = Get-Command $Dep -ErrorAction Stop
            Write-Log "DEBUG" "依赖 $Dep 已安装"
        }
        catch {
            $MissingDeps += $Dep
        }
    }
    
    if ($MissingDeps.Count -gt 0) {
        Exit-WithError "缺少依赖: $($MissingDeps -join ', ')"
    }
    
    Write-Log "SUCCESS" "所有依赖检查通过"
}

# 检查昇腾环境
function Test-AscendEnvironment {
    Write-Log "INFO" "检查昇腾环境..."
    
    # 检查昇腾运行时
    if (!(Test-Path "C:\Program Files\Huawei\Ascend")) {
        Write-Log "WARN" "未检测到昇腾运行时环境"
        Write-Log "INFO" "请确保已正确安装昇腾驱动和运行时"
    } else {
        Write-Log "SUCCESS" "昇腾环境检查通过"
    }
}

# 创建必要目录
function New-RequiredDirectories {
    Write-Log "INFO" "创建必要目录..."
    
    $Directories = @(
        (Join-Path $ProjectDir "logs"),
        (Join-Path $ProjectDir "data"),
        (Join-Path $ProjectDir "data\redis"),
        (Join-Path $ProjectDir "models"),
        (Join-Path $ProjectDir "backup"),
        (Join-Path $ProjectDir "temp")
    )
    
    foreach ($Dir in $Directories) {
        if (!(Test-Path $Dir)) {
            New-Item -ItemType Directory -Path $Dir -Force | Out-Null
            Write-Log "DEBUG" "创建目录: $Dir"
        }
    }
    
    Write-Log "SUCCESS" "目录创建完成"
}

# 安装依赖
function Install-Dependencies {
    Write-Log "INFO" "开始安装依赖..."
    
    Test-Dependencies
    Test-AscendEnvironment
    New-RequiredDirectories
    
    # 复制环境变量文件
    $EnvFile = Join-Path $ProjectDir ".env"
    $EnvExampleFile = Join-Path $ProjectDir ".env.example"
    
    if (!(Test-Path $EnvFile)) {
        if (Test-Path $EnvExampleFile) {
            Copy-Item $EnvExampleFile $EnvFile
            Write-Log "INFO" "已创建 .env 文件，请根据需要修改配置"
        } else {
            Write-Log "WARN" "未找到 .env.example 文件"
        }
    }
    
    Write-Log "SUCCESS" "依赖安装完成"
}

# 构建镜像
function Build-Image {
    Write-Log "INFO" "开始构建Docker镜像..."
    
    Set-Location $ProjectDir
    
    $BuildArgs = @()
    
    if ($NoCache) {
        $BuildArgs += "--no-cache"
    }
    
    if ($Pull) {
        $BuildArgs += "--pull"
    }
    
    # 构建镜像
    $BuildCommand = "docker-compose build $($BuildArgs -join ' ')"
    Write-Log "DEBUG" "执行命令: $BuildCommand"
    
    try {
        Invoke-Expression $BuildCommand
        if ($LASTEXITCODE -ne 0) {
            throw "构建失败"
        }
    }
    catch {
        Exit-WithError "镜像构建失败: $_"
    }
    
    Write-Log "SUCCESS" "镜像构建完成"
}

# 启动服务
function Start-Service {
    Write-Log "INFO" "启动服务..."
    
    Set-Location $ProjectDir
    
    # 检查是否已经运行
    try {
        $Status = docker-compose ps --format json | ConvertFrom-Json
        $RunningServices = $Status | Where-Object { $_.State -eq "running" }
        
        if ($RunningServices.Count -gt 0) {
            Write-Log "WARN" "服务已在运行中"
            return
        }
    }
    catch {
        Write-Log "DEBUG" "无法获取服务状态，继续启动"
    }
    
    # 启动服务
    try {
        if ($Daemon) {
            docker-compose up -d
        } else {
            docker-compose up
        }
        
        if ($LASTEXITCODE -ne 0) {
            throw "启动失败"
        }
    }
    catch {
        Exit-WithError "服务启动失败: $_"
    }
    
    # 等待服务就绪
    Write-Log "INFO" "等待服务就绪..."
    Start-Sleep -Seconds 10
    
    # 健康检查
    if (Test-Health) {
        Write-Log "SUCCESS" "服务启动成功"
    } else {
        Write-Log "ERROR" "服务启动后健康检查失败"
    }
}

# 停止服务
function Stop-Service {
    Write-Log "INFO" "停止服务..."
    
    Set-Location $ProjectDir
    
    try {
        docker-compose down
        if ($LASTEXITCODE -ne 0) {
            throw "停止失败"
        }
    }
    catch {
        Exit-WithError "服务停止失败: $_"
    }
    
    Write-Log "SUCCESS" "服务已停止"
}

# 重启服务
function Restart-Service {
    Write-Log "INFO" "重启服务..."
    
    Stop-Service
    Start-Sleep -Seconds 5
    Start-Service
}

# 查看服务状态
function Show-Status {
    Write-Log "INFO" "查看服务状态..."
    
    Set-Location $ProjectDir
    
    Write-Host "`n=== Docker Compose 服务状态 ===" -ForegroundColor $Colors.Cyan
    docker-compose ps
    
    Write-Host "`n=== 容器资源使用情况 ===" -ForegroundColor $Colors.Cyan
    docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"
    
    Write-Host "`n=== 服务健康状态 ===" -ForegroundColor $Colors.Cyan
    Test-Health | Out-Null
}

# 查看日志
function Show-Logs {
    Write-Log "INFO" "查看服务日志..."
    
    Set-Location $ProjectDir
    
    if ($Follow) {
        docker-compose logs -f
    } else {
        docker-compose logs --tail=100
    }
}

# 更新应用
function Update-Application {
    Write-Log "INFO" "更新应用..."
    
    # 拉取最新代码
    if (Test-Path (Join-Path $ProjectDir ".git")) {
        Set-Location $ProjectDir
        try {
            git pull
        }
        catch {
            Write-Log "WARN" "代码拉取失败: $_"
        }
    }
    
    # 重新构建和启动
    Build-Image
    Restart-Service
    
    Write-Log "SUCCESS" "应用更新完成"
}

# 备份数据
function Backup-Data {
    Write-Log "INFO" "开始备份数据..."
    
    $BackupDir = Join-Path $ProjectDir "backup\$(Get-Date -Format 'yyyyMMdd_HHmmss')"
    New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    
    # 备份数据目录
    $DataDir = Join-Path $ProjectDir "data"
    if (Test-Path $DataDir) {
        Copy-Item -Path $DataDir -Destination $BackupDir -Recurse
        Write-Log "DEBUG" "数据目录备份完成"
    }
    
    # 备份配置文件
    $EnvFile = Join-Path $ProjectDir ".env"
    $ConfigFile = Join-Path $ProjectDir "config.yaml"
    
    if (Test-Path $EnvFile) {
        Copy-Item $EnvFile $BackupDir
    }
    if (Test-Path $ConfigFile) {
        Copy-Item $ConfigFile $BackupDir
    }
    
    # 备份数据库（如果使用PostgreSQL）
    try {
        $PostgresStatus = docker-compose ps postgres --format json | ConvertFrom-Json
        if ($PostgresStatus.State -eq "running") {
            $SqlFile = Join-Path $BackupDir "database.sql"
            docker-compose exec -T postgres pg_dump -U chatbot chatbot > $SqlFile
            Write-Log "DEBUG" "数据库备份完成"
        }
    }
    catch {
        Write-Log "DEBUG" "PostgreSQL未运行，跳过数据库备份"
    }
    
    # 创建备份信息文件
    $BackupInfo = @"
备份时间: $(Get-Date)
备份版本: $(try { git rev-parse HEAD } catch { 'unknown' })
备份大小: $((Get-ChildItem $BackupDir -Recurse | Measure-Object -Property Length -Sum).Sum / 1MB) MB
"@
    
    Set-Content -Path (Join-Path $BackupDir "backup_info.txt") -Value $BackupInfo
    
    Write-Log "SUCCESS" "数据备份完成: $BackupDir"
}

# 恢复数据
function Restore-Data {
    param([string]$BackupPath)
    
    if ([string]::IsNullOrEmpty($BackupPath)) {
        Exit-WithError "请指定备份路径"
    }
    
    if (!(Test-Path $BackupPath)) {
        Exit-WithError "备份路径不存在: $BackupPath"
    }
    
    Write-Log "INFO" "开始恢复数据..."
    
    # 停止服务
    Stop-Service
    
    # 恢复数据目录
    $BackupDataDir = Join-Path $BackupPath "data"
    if (Test-Path $BackupDataDir) {
        $ProjectDataDir = Join-Path $ProjectDir "data"
        if (Test-Path $ProjectDataDir) {
            Remove-Item $ProjectDataDir -Recurse -Force
        }
        Copy-Item $BackupDataDir $ProjectDir -Recurse
        Write-Log "DEBUG" "数据目录恢复完成"
    }
    
    # 恢复配置文件
    $BackupEnvFile = Join-Path $BackupPath ".env"
    if (Test-Path $BackupEnvFile) {
        Copy-Item $BackupEnvFile $ProjectDir
        Write-Log "DEBUG" "环境配置恢复完成"
    }
    
    # 启动服务
    Start-Service
    
    Write-Log "SUCCESS" "数据恢复完成"
}

# 清理资源
function Clear-Resources {
    Write-Log "INFO" "清理资源..."
    
    Set-Location $ProjectDir
    
    # 停止并删除容器
    docker-compose down --volumes --remove-orphans
    
    # 清理镜像（可选）
    if ($Force) {
        docker system prune -f
        Write-Log "DEBUG" "Docker系统清理完成"
    }
    
    # 清理临时文件
    $TempDir = Join-Path $ProjectDir "temp"
    if (Test-Path $TempDir) {
        Get-ChildItem $TempDir | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    }
    
    Write-Log "SUCCESS" "资源清理完成"
}

# 健康检查
function Test-Health {
    $HealthUrl = "http://localhost:8000/health"
    $MaxAttempts = 5
    $Attempt = 1
    
    while ($Attempt -le $MaxAttempts) {
        try {
            $Response = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 10
            if ($Response.StatusCode -eq 200) {
                Write-Log "SUCCESS" "健康检查通过"
                return $true
            }
        }
        catch {
            Write-Log "DEBUG" "健康检查失败，重试 $Attempt/$MaxAttempts"
        }
        
        Start-Sleep -Seconds 5
        $Attempt++
    }
    
    Write-Log "ERROR" "健康检查失败"
    return $false
}

# 监控服务
function Watch-Service {
    Write-Log "INFO" "开始监控服务..."
    
    try {
        while ($true) {
            Clear-Host
            Write-Host "=== 昇腾310B智能聊天机器人监控面板 ===" -ForegroundColor $Colors.Cyan
            Write-Host "更新时间: $(Get-Date)" -ForegroundColor $Colors.Yellow
            Write-Host ""
            
            # 服务状态
            Write-Host "=== 服务状态 ===" -ForegroundColor $Colors.Cyan
            docker-compose ps
            Write-Host ""
            
            # 资源使用
            Write-Host "=== 资源使用 ===" -ForegroundColor $Colors.Cyan
            docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}"
            Write-Host ""
            
            # 健康检查
            Write-Host "=== 健康状态 ===" -ForegroundColor $Colors.Cyan
            if (Test-Health) {
                Write-Host "✓ 服务健康" -ForegroundColor $Colors.Green
            } else {
                Write-Host "✗ 服务异常" -ForegroundColor $Colors.Red
            }
            Write-Host ""
            
            Write-Host "按 Ctrl+C 退出监控" -ForegroundColor $Colors.Yellow
            Start-Sleep -Seconds 10
        }
    }
    catch {
        Write-Log "INFO" "监控已停止"
    }
}

# 进入容器shell
function Enter-Shell {
    Write-Log "INFO" "进入容器shell..."
    
    Set-Location $ProjectDir
    
    docker-compose exec chatbot /bin/bash
}

# 主函数
function Main {
    Write-Log "INFO" "开始执行命令: $Command"
    
    switch ($Command.ToLower()) {
        "install" {
            Install-Dependencies
        }
        "build" {
            Build-Image
        }
        "start" {
            Start-Service
        }
        "stop" {
            Stop-Service
        }
        "restart" {
            Restart-Service
        }
        "status" {
            Show-Status
        }
        "logs" {
            Show-Logs
        }
        "update" {
            Update-Application
        }
        "backup" {
            Backup-Data
        }
        "restore" {
            Restore-Data $Args
        }
        "clean" {
            Clear-Resources
        }
        "health" {
            Test-Health | Out-Null
        }
        "monitor" {
            Watch-Service
        }
        "shell" {
            Enter-Shell
        }
        "help" {
            Show-Help
        }
        default {
            Write-Log "ERROR" "未知命令: $Command"
            Show-Help
            exit 1
        }
    }
    
    Write-Log "SUCCESS" "命令执行完成: $Command"
}

# 执行主函数
Main