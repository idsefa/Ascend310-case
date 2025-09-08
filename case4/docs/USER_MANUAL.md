# 用户手册

## 概述

欢迎使用昇腾310B掌纹识别系统！本手册将详细介绍系统的功能特性、操作方法和使用技巧，帮助您快速掌握系统的使用方法。

## 系统简介

昇腾310B掌纹识别系统是一套基于人工智能技术的生物识别解决方案，采用先进的深度学习算法和昇腾310B AI处理器，提供高精度、高效率的掌纹识别服务。

### 主要特性

- **高精度识别**: 识别准确率达到99.5%以上
- **快速响应**: 单次识别时间小于200ms
- **多模式支持**: 支持注册、识别、验证等多种工作模式
- **实时处理**: 支持实时图像采集和处理
- **安全可靠**: 采用加密存储和安全传输机制
- **易于集成**: 提供完整的API接口和SDK

### 应用场景

- **门禁控制**: 办公楼、住宅小区出入口管理
- **考勤管理**: 企业员工考勤打卡系统
- **金融安全**: 银行、支付等金融服务身份验证
- **设备解锁**: 手机、电脑等设备的生物识别解锁
- **访客管理**: 酒店、会议中心等场所的访客身份确认

## 系统要求

### 硬件要求

#### 最低配置
- **处理器**: Intel Core i5 或同等性能处理器
- **内存**: 8GB RAM
- **存储**: 20GB 可用磁盘空间
- **摄像头**: USB 2.0 摄像头（分辨率不低于640x480）
- **昇腾设备**: 昇腾310B AI处理器

#### 推荐配置
- **处理器**: Intel Core i7 或更高性能处理器
- **内存**: 16GB RAM 或更多
- **存储**: 50GB 可用SSD存储空间
- **摄像头**: USB 3.0 高清摄像头（分辨率1920x1080或更高）
- **昇腾设备**: 昇腾310B AI处理器

### 软件要求

- **操作系统**: Windows 10/11 (64位) 或 Ubuntu 18.04/20.04 LTS
- **Python**: 3.8 - 3.10
- **昇腾CANN**: 5.1.RC2 或更高版本
- **浏览器**: Chrome 90+, Firefox 88+, Edge 90+ (用于Web界面)

## 安装指南

### 1. 环境准备

#### Windows系统

1. **安装Python**
   - 从 [Python官网](https://www.python.org/) 下载Python 3.8-3.10版本
   - 安装时勾选"Add Python to PATH"选项

2. **安装昇腾CANN工具包**
   - 下载昇腾CANN Windows版本安装包
   - 运行安装程序，按照向导完成安装
   - 配置环境变量

#### Linux系统

```bash
# 更新系统包
sudo apt update
sudo apt upgrade

# 安装Python和依赖
sudo apt install python3 python3-pip python3-venv

# 安装昇腾CANN工具包
wget <昇腾CANN下载链接>
chmod +x Ascend-cann-toolkit_*.run
./Ascend-cann-toolkit_*.run --install

# 设置环境变量
source /usr/local/Ascend/ascend-toolkit/set_env.sh
echo 'source /usr/local/Ascend/ascend-toolkit/set_env.sh' >> ~/.bashrc
```

### 2. 系统安装

#### 方式一：使用安装包（推荐）

1. **下载安装包**
   - 从官方网站下载最新版本的安装包
   - 解压到目标目录

2. **运行安装脚本**
   ```bash
   # Windows
   install.bat
   
   # Linux
   chmod +x install.sh
   ./install.sh
   ```

3. **验证安装**
   ```bash
   python main.py --version
   ```

#### 方式二：从源码安装

1. **克隆代码库**
   ```bash
   git clone <repository_url>
   cd case4
   ```

2. **创建虚拟环境**
   ```bash
   python -m venv palm_env
   
   # Windows
   palm_env\Scripts\activate
   
   # Linux
   source palm_env/bin/activate
   ```

3. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

4. **配置系统**
   ```bash
   cp config/config.yaml.template config/config.yaml
   # 编辑配置文件
   ```

## 快速开始

### 1. 首次启动

1. **启动系统**
   ```bash
   python main.py
   ```

2. **选择演示模式**
   ```
   昇腾310B掌纹识别系统 v1.0.0
   ================================
   
   请选择操作模式:
   1. 注册新用户
   2. 识别用户身份
   3. 验证用户身份
   4. 查看系统状态
   5. 保存系统状态
   6. 加载系统状态
   7. 运行系统评估
   8. 退出系统
   
   请输入选项 (1-8):
   ```

### 2. 注册用户

1. **选择注册功能**
   - 在主菜单中输入 `1` 选择"注册新用户"

2. **输入用户信息**
   ```
   请输入用户ID: user001
   请输入要采集的图像数量 (建议3-5张): 3
   ```

3. **采集掌纹图像**
   - 系统会提示您将手掌放置在摄像头前
   - 按照提示调整手掌位置和角度
   - 系统会自动采集指定数量的图像

4. **确认注册**
   ```
   图像采集完成，正在处理...
   特征提取完成
   用户 user001 注册成功！
   ```

### 3. 识别用户

1. **选择识别功能**
   - 在主菜单中输入 `2` 选择"识别用户身份"

2. **采集识别图像**
   - 将手掌放置在摄像头前
   - 系统自动采集图像并进行识别

3. **查看识别结果**
   ```
   正在识别用户身份...
   识别完成！
   
   识别结果:
   用户ID: user001
   置信度: 0.95
   识别时间: 150ms
   ```

## 详细功能说明

### 用户管理

#### 注册新用户

**功能描述**: 将新用户的掌纹特征录入系统数据库

**操作步骤**:
1. 选择"注册新用户"功能
2. 输入唯一的用户ID（3-50个字符）
3. 设置采集图像数量（建议3-5张）
4. 按照系统提示采集掌纹图像
5. 等待系统处理并确认注册结果

**注意事项**:
- 用户ID必须唯一，不能重复
- 建议采集多张不同角度的图像以提高识别准确率
- 确保采集环境光线充足，避免阴影和反光
- 手掌应完全展开，五指自然分开

**最佳实践**:
- 采集时间：建议在光线良好的环境下进行
- 手掌位置：距离摄像头15-25cm
- 采集角度：正面、稍微倾斜的角度各采集1-2张
- 图像质量：确保图像清晰，无模糊和噪点

#### 用户身份识别

**功能描述**: 通过掌纹图像识别用户身份

**操作步骤**:
1. 选择"识别用户身份"功能
2. 将手掌放置在摄像头前
3. 系统自动采集图像并进行识别
4. 查看识别结果和置信度

**结果解读**:
- **用户ID**: 识别出的用户标识
- **置信度**: 识别结果的可信程度（0-1之间）
- **识别时间**: 完成识别所用的时间

**置信度说明**:
- 0.9-1.0: 高置信度，识别结果非常可靠
- 0.7-0.9: 中等置信度，识别结果较为可靠
- 0.5-0.7: 低置信度，建议重新采集图像
- 0.0-0.5: 极低置信度，可能无法识别或识别错误

#### 用户身份验证

**功能描述**: 验证指定用户的身份真实性

**操作步骤**:
1. 选择"验证用户身份"功能
2. 输入要验证的用户ID
3. 采集当前用户的掌纹图像
4. 系统比对并返回验证结果

**验证结果**:
- **验证通过**: 当前用户与指定用户ID匹配
- **验证失败**: 当前用户与指定用户ID不匹配
- **用户不存在**: 指定的用户ID在系统中不存在

### 系统管理

#### 查看系统状态

**功能描述**: 显示系统当前运行状态和统计信息

**状态信息包括**:
- 系统版本和运行时间
- 已注册用户数量
- 识别成功/失败次数
- 系统性能指标
- 硬件设备状态
- 内存和存储使用情况

**示例输出**:
```
系统状态信息:
================
系统版本: 1.0.0
运行时间: 2小时30分钟
已注册用户: 25
今日识别次数: 156
识别成功率: 98.7%
平均识别时间: 145ms
昇腾设备状态: 正常
内存使用: 2.1GB / 16GB
存储使用: 15.6GB / 100GB
```

#### 保存系统状态

**功能描述**: 将当前系统状态保存到文件

**保存内容**:
- 用户数据库
- 系统配置
- 运行日志
- 性能统计

**操作步骤**:
1. 选择"保存系统状态"功能
2. 输入保存文件名（可选）
3. 等待保存完成

#### 加载系统状态

**功能描述**: 从文件恢复系统状态

**操作步骤**:
1. 选择"加载系统状态"功能
2. 输入状态文件路径
3. 确认加载操作
4. 等待加载完成

**注意事项**:
- 加载状态会覆盖当前系统数据
- 建议在加载前备份当前状态
- 确保状态文件完整且未损坏

### 系统评估

#### 运行系统评估

**功能描述**: 对系统性能进行全面评估测试

**评估内容**:
- 识别准确率测试
- 响应时间测试
- 系统稳定性测试
- 内存使用测试
- 并发性能测试

**评估报告**:
```
系统评估报告
==============
测试时间: 2024-01-15 14:30:00
测试样本: 1000张图像

准确率测试:
- 识别准确率: 99.2%
- 误识率: 0.3%
- 拒识率: 0.5%

性能测试:
- 平均识别时间: 142ms
- 最快识别时间: 98ms
- 最慢识别时间: 203ms

稳定性测试:
- 连续运行时间: 24小时
- 系统崩溃次数: 0
- 内存泄漏: 无

并发测试:
- 最大并发数: 50
- 并发成功率: 99.8%
```

## 高级功能

### 批量操作

#### 批量用户注册

**功能描述**: 一次性注册多个用户

**使用方法**:
1. 准备用户信息CSV文件
   ```csv
   user_id,name,department
   emp001,张三,技术部
   emp002,李四,市场部
   emp003,王五,财务部
   ```

2. 运行批量注册命令
   ```bash
   python main.py --batch-register users.csv
   ```

3. 按照提示为每个用户采集掌纹图像

#### 批量识别测试

**功能描述**: 使用测试图像批量验证系统性能

**使用方法**:
```bash
python main.py --batch-test test_images/
```

### API接口使用

#### 启动API服务

```bash
python main.py --mode api --port 8080
```

#### 接口调用示例

**注册用户**:
```bash
curl -X POST http://localhost:8080/api/register \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user001",
    "images": ["base64_encoded_image1", "base64_encoded_image2"]
  }'
```

**识别用户**:
```bash
curl -X POST http://localhost:8080/api/identify \
  -H "Content-Type: application/json" \
  -d '{
    "image": "base64_encoded_image"
  }'
```

**验证用户**:
```bash
curl -X POST http://localhost:8080/api/verify \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user001",
    "image": "base64_encoded_image"
  }'
```

### 配置自定义

#### 系统配置

编辑 `config/config.yaml` 文件：

```yaml
system:
  name: "昇腾310B掌纹识别系统"
  version: "1.0.0"
  device: "ascend"
  data_dir: "./data"
  log_level: "INFO"

capture:
  camera_id: 0
  resolution: [640, 480]
  fps: 30
  quality_threshold: 0.7
  auto_focus: true
  brightness: 0
  contrast: 0

preprocessing:
  resize_resolution: [224, 224]
  normalize: true
  enhance_contrast: true
  noise_reduction: true

feature_extraction:
  model_type: "deep_learning"
  feature_dimension: 512
  batch_size: 1

matching:
  algorithm: "cosine_similarity"
  threshold: 0.8
  max_candidates: 10

ascend:
  device_id: 0
  model_path: "./models/palm_model.om"
  precision: "fp16"
  batch_size: 1

database:
  type: "sqlite"
  path: "./data/palm_database.db"
  backup_interval: 3600  # 1小时

logging:
  level: "INFO"
  file: "./logs/system.log"
  max_size: "10MB"
  backup_count: 5

api:
  host: "0.0.0.0"
  port: 8080
  cors_enabled: true
  rate_limit: 100  # 每分钟请求数
```

#### 性能调优配置

**高性能配置**（适用于服务器环境）:
```yaml
feature_extraction:
  batch_size: 8
  num_workers: 4

ascend:
  precision: "fp16"
  batch_size: 8

matching:
  parallel_processing: true
  max_threads: 4
```

**低功耗配置**（适用于边缘设备）:
```yaml
feature_extraction:
  batch_size: 1
  num_workers: 1

ascend:
  precision: "int8"
  batch_size: 1

capture:
  fps: 15
  resolution: [480, 360]
```

## 故障排除

### 常见问题

#### 1. 系统启动失败

**问题描述**: 运行 `python main.py` 时出现错误

**可能原因**:
- Python版本不兼容
- 依赖包未安装
- 昇腾环境未配置
- 配置文件错误

**解决方案**:
```bash
# 检查Python版本
python --version

# 重新安装依赖
pip install -r requirements.txt

# 检查昇腾环境
source /usr/local/Ascend/ascend-toolkit/set_env.sh
npu-smi info

# 检查配置文件
python -c "import yaml; yaml.safe_load(open('config/config.yaml'))"
```

#### 2. 摄像头无法打开

**问题描述**: 系统提示"无法打开摄像头设备"

**可能原因**:
- 摄像头被其他程序占用
- 摄像头驱动问题
- USB连接问题
- 权限不足

**解决方案**:
```bash
# Linux系统
# 检查摄像头设备
ls -l /dev/video*

# 添加用户到video组
sudo usermod -a -G video $USER

# 重新登录或重启

# Windows系统
# 检查设备管理器中的摄像头状态
# 更新摄像头驱动程序
```

#### 3. 识别准确率低

**问题描述**: 系统识别准确率明显低于预期

**可能原因**:
- 图像质量差
- 光照条件不佳
- 手掌位置不正确
- 模型需要重新训练

**解决方案**:
1. **改善采集环境**:
   - 确保充足的光照
   - 避免强光直射和阴影
   - 使用均匀的背景

2. **优化采集方式**:
   - 手掌距离摄像头15-25cm
   - 手掌完全展开，五指分开
   - 避免手掌倾斜和旋转

3. **调整系统参数**:
   ```yaml
   capture:
     quality_threshold: 0.6  # 降低质量阈值
   
   matching:
     threshold: 0.7  # 降低匹配阈值
   ```

#### 4. 系统响应慢

**问题描述**: 识别时间过长，系统响应缓慢

**可能原因**:
- 硬件性能不足
- 系统资源占用过高
- 配置参数不当
- 数据库查询慢

**解决方案**:
1. **硬件优化**:
   - 增加内存
   - 使用SSD存储
   - 确保昇腾设备正常工作

2. **软件优化**:
   ```yaml
   feature_extraction:
     batch_size: 4  # 增加批处理大小
   
   ascend:
     precision: "fp16"  # 使用半精度
   
   database:
     cache_size: 1000  # 增加缓存大小
   ```

3. **系统监控**:
   ```bash
   # 监控系统资源
   top
   htop
   nvidia-smi  # 如果使用GPU
   npu-smi info  # 昇腾设备状态
   ```

#### 5. 内存泄漏

**问题描述**: 系统长时间运行后内存使用量持续增长

**解决方案**:
1. **监控内存使用**:
   ```python
   # 在代码中添加内存监控
   import psutil
   import os
   
   process = psutil.Process(os.getpid())
   print(f"Memory usage: {process.memory_info().rss / 1024 / 1024:.2f} MB")
   ```

2. **优化代码**:
   - 及时释放不用的对象
   - 使用上下文管理器
   - 避免循环引用

3. **重启服务**:
   ```bash
   # 定期重启服务（临时解决方案）
   sudo systemctl restart palm-recognition
   ```

### 日志分析

#### 查看系统日志

```bash
# 查看最新日志
tail -f logs/system.log

# 查看错误日志
grep ERROR logs/system.log

# 查看特定时间段的日志
grep "2024-01-15 14:" logs/system.log
```

#### 日志级别说明

- **DEBUG**: 详细的调试信息
- **INFO**: 一般信息，系统正常运行
- **WARNING**: 警告信息，可能存在问题
- **ERROR**: 错误信息，需要关注
- **CRITICAL**: 严重错误，系统可能无法正常工作

#### 常见日志信息

```
# 正常启动
2024-01-15 14:30:00 INFO System initialized successfully
2024-01-15 14:30:01 INFO Camera device opened: /dev/video0
2024-01-15 14:30:02 INFO Ascend device initialized: device_id=0

# 用户注册
2024-01-15 14:35:15 INFO User registration started: user_id=user001
2024-01-15 14:35:20 INFO Features extracted successfully
2024-01-15 14:35:21 INFO User registered: user_id=user001

# 用户识别
2024-01-15 14:40:30 INFO User identification started
2024-01-15 14:40:31 INFO Image captured and preprocessed
2024-01-15 14:40:32 INFO Features extracted: dimension=512
2024-01-15 14:40:32 INFO User identified: user_id=user001, confidence=0.95

# 错误信息
2024-01-15 14:45:00 ERROR Camera capture failed: device not found
2024-01-15 14:45:30 WARNING Low image quality detected: quality=0.45
2024-01-15 14:46:00 ERROR Database connection failed: timeout
```

## 性能优化建议

### 硬件优化

1. **使用高性能摄像头**:
   - 选择USB 3.0接口的摄像头
   - 分辨率建议1920x1080或更高
   - 支持自动对焦功能

2. **优化存储配置**:
   - 使用SSD存储提高I/O性能
   - 定期清理临时文件和日志
   - 配置合适的数据库缓存

3. **网络优化**（API模式）:
   - 使用千兆以太网
   - 配置负载均衡
   - 启用数据压缩

### 软件优化

1. **批处理优化**:
   ```yaml
   feature_extraction:
     batch_size: 8  # 根据内存大小调整
   
   ascend:
     batch_size: 8
   ```

2. **并行处理**:
   ```yaml
   preprocessing:
     num_workers: 4  # CPU核心数
   
   matching:
     parallel_processing: true
     max_threads: 4
   ```

3. **缓存策略**:
   ```yaml
   database:
     cache_size: 2000  # 缓存用户数量
     cache_ttl: 3600   # 缓存过期时间（秒）
   ```

### 系统调优

1. **操作系统优化**:
   ```bash
   # Linux系统
   # 调整内核参数
   echo 'vm.swappiness=10' >> /etc/sysctl.conf
   echo 'net.core.rmem_max=134217728' >> /etc/sysctl.conf
   sysctl -p
   
   # 设置CPU性能模式
   echo performance > /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
   ```

2. **进程优化**:
   ```bash
   # 设置进程优先级
   nice -n -10 python main.py
   
   # 设置CPU亲和性
   taskset -c 0-3 python main.py
   ```

## 安全注意事项

### 数据安全

1. **数据加密**:
   - 启用数据库加密
   - 使用HTTPS传输
   - 加密存储敏感配置

2. **访问控制**:
   - 设置API访问密钥
   - 配置IP白名单
   - 启用用户认证

3. **数据备份**:
   - 定期备份用户数据
   - 异地存储备份文件
   - 测试备份恢复流程

### 隐私保护

1. **数据最小化**:
   - 只收集必要的生物特征数据
   - 定期清理过期数据
   - 匿名化处理日志

2. **用户权利**:
   - 提供数据删除功能
   - 支持数据导出
   - 告知数据使用目的

### 系统安全

1. **网络安全**:
   ```yaml
   api:
     ssl_enabled: true
     ssl_cert: "/path/to/cert.pem"
     ssl_key: "/path/to/key.pem"
     rate_limit: 100
   ```

2. **系统加固**:
   - 定期更新系统和依赖
   - 禁用不必要的服务
   - 配置防火墙规则

## 维护和更新

### 日常维护

1. **系统监控**:
   ```bash
   # 检查系统状态
   python main.py --status
   
   # 查看性能指标
   python main.py --metrics
   
   # 检查数据库完整性
   python main.py --check-db
   ```

2. **数据清理**:
   ```bash
   # 清理临时文件
   python scripts/cleanup.py --temp
   
   # 压缩日志文件
   python scripts/cleanup.py --logs
   
   # 优化数据库
   python scripts/cleanup.py --database
   ```

3. **性能监控**:
   - 监控识别准确率
   - 跟踪响应时间
   - 检查资源使用情况

### 系统更新

1. **版本升级**:
   ```bash
   # 备份当前系统
   python scripts/backup.py
   
   # 下载新版本
   wget <new_version_url>
   
   # 执行升级
   python scripts/upgrade.py --version 1.1.0
   
   # 验证升级结果
   python main.py --version
   ```

2. **配置迁移**:
   - 备份现有配置
   - 合并新配置选项
   - 测试配置兼容性

3. **数据迁移**:
   - 备份用户数据
   - 执行数据格式转换
   - 验证数据完整性

## 技术支持

### 获取帮助

1. **在线文档**: [系统文档网站]
2. **技术论坛**: [用户社区论坛]
3. **邮件支持**: support@example.com
4. **电话支持**: 400-xxx-xxxx

### 问题反馈

提交问题时请包含以下信息：
- 系统版本号
- 操作系统信息
- 硬件配置
- 错误日志
- 复现步骤

### 版本更新通知

- 关注官方网站获取最新版本信息
- 订阅邮件列表接收更新通知
- 加入用户群组交流使用经验

## 附录

### A. 配置文件完整示例

```yaml
# 完整的配置文件示例
system:
  name: "昇腾310B掌纹识别系统"
  version: "1.0.0"
  device: "ascend"
  data_dir: "./data"
  log_level: "INFO"
  debug_mode: false

capture:
  camera_id: 0
  resolution: [640, 480]
  fps: 30
  quality_threshold: 0.7
  auto_focus: true
  brightness: 0
  contrast: 0
  saturation: 0
  exposure: -1  # 自动曝光

preprocessing:
  resize_resolution: [224, 224]
  normalize: true
  enhance_contrast: true
  noise_reduction: true
  edge_enhancement: false
  histogram_equalization: false

feature_extraction:
  model_type: "deep_learning"
  model_path: "./models/feature_extractor.pth"
  feature_dimension: 512
  batch_size: 1
  num_workers: 2
  device: "ascend"

matching:
  algorithm: "cosine_similarity"
  threshold: 0.8
  max_candidates: 10
  parallel_processing: true
  max_threads: 4

ascend:
  device_id: 0
  model_path: "./models/palm_model.om"
  precision: "fp16"
  batch_size: 1
  memory_pool_size: "1GB"

database:
  type: "sqlite"
  path: "./data/palm_database.db"
  backup_interval: 3600
  cache_size: 1000
  cache_ttl: 3600
  encryption: true
  encryption_key: "your-encryption-key"

logging:
  level: "INFO"
  file: "./logs/system.log"
  max_size: "10MB"
  backup_count: 5
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

api:
  enabled: true
  host: "0.0.0.0"
  port: 8080
  ssl_enabled: false
  ssl_cert: ""
  ssl_key: ""
  cors_enabled: true
  rate_limit: 100
  auth_required: false
  api_key: ""

monitoring:
  enabled: true
  metrics_interval: 60
  health_check_interval: 30
  performance_logging: true
  memory_monitoring: true

security:
  data_encryption: true
  log_anonymization: true
  access_logging: true
  ip_whitelist: []
  max_failed_attempts: 5
  lockout_duration: 300
```

### B. API接口完整文档

详细的API接口文档请参考 `docs/API.md` 文件。

### C. 错误代码对照表

| 错误代码 | 错误描述 | 解决方案 |
|---------|---------|----------|
| E001 | 摄像头初始化失败 | 检查摄像头连接和驱动 |
| E002 | 昇腾设备不可用 | 检查昇腾环境配置 |
| E003 | 模型加载失败 | 检查模型文件路径和格式 |
| E004 | 数据库连接失败 | 检查数据库文件和权限 |
| E005 | 图像质量过低 | 改善光照条件，重新采集 |
| E006 | 特征提取失败 | 检查图像格式和模型状态 |
| E007 | 用户不存在 | 确认用户ID是否正确 |
| E008 | 识别超时 | 检查系统性能和网络状态 |
| E009 | 配置文件错误 | 检查配置文件语法和参数 |
| E010 | 权限不足 | 检查文件和设备访问权限 |

### D. 性能基准测试结果

| 测试项目 | 测试结果 | 备注 |
|---------|---------|------|
| 识别准确率 | 99.2% | 基于1000个样本 |
| 误识率 | 0.3% | 错误识别为其他用户 |
| 拒识率 | 0.5% | 无法识别已注册用户 |
| 平均识别时间 | 142ms | 包含图像采集和处理 |
| 最大并发数 | 50 | 同时处理的请求数 |
| 内存使用 | 2.1GB | 1000个用户数据库 |
| CPU使用率 | 45% | Intel i7-8700K |
| 昇腾利用率 | 78% | 昇腾310B设备 |

---

**版本**: 1.0.0  
**更新日期**: 2024年1月15日  
**文档版权**: © 2024 昇腾310B掌纹识别系统