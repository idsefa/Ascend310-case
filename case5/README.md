# 昇腾310B智能监控系统

基于华为昇腾310B AI处理器的智能数据采集与分析系统，集成传感器数据采集、实时AI推理、异常检测、趋势预测和Web监控界面。

## 🚀 项目特性

- **多传感器支持**: 支持温度、湿度、压力、振动等多种传感器接口
- **AI智能分析**: 基于昇腾310B的实时AI推理和数据分析
- **异常检测**: 智能异常检测算法，及时发现系统异常
- **趋势预测**: 基于历史数据的趋势预测和预警
- **实时监控**: Web界面实时监控系统状态和数据
- **数据存储**: 支持SQLite、Redis等多种存储方案
- **模块化设计**: 高度模块化，易于扩展和维护

## 📋 系统要求

### 硬件要求
- 华为昇腾310B AI处理器
- 内存: 4GB以上
- 存储: 10GB以上可用空间
- 网络: 以太网接口

### 软件要求
- Python 3.7+
- 昇腾AI推理框架 (ACL)
- Linux操作系统 (推荐Ubuntu 18.04+)

## 🛠️ 安装指南

### 1. 克隆项目
```bash
git clone <repository-url>
cd ascend310-exp/case5
```

### 2. 创建虚拟环境
```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows
```

### 3. 安装依赖
```bash
pip install -r requirements.txt
```

### 4. 安装昇腾AI推理框架
请参考华为官方文档安装昇腾AI推理框架 (ACL)。

### 5. 初始化项目
```bash
python run_web.py init
```

## 🚀 快速开始

### 1. 检查环境
```bash
python run_web.py check
```

### 2. 启动系统
```bash
# 开发模式
python run_web.py dev

# 生产模式
python run_web.py prod

# 默认模式
python run_web.py start
```

### 3. 访问Web界面
打开浏览器访问: http://localhost:5000

## 📁 项目结构

```
ascend310-exp/case5/
├── src/                    # 源代码目录
│   ├── core/              # 核心模块
│   │   ├── config.py      # 配置管理
│   │   ├── logger.py      # 日志系统
│   │   └── exceptions.py  # 异常处理
│   ├── sensors/           # 传感器模块
│   │   ├── base.py        # 传感器基类
│   │   ├── temperature.py # 温度传感器
│   │   ├── humidity.py    # 湿度传感器
│   │   └── manager.py     # 传感器管理器
│   ├── ai/                # AI处理模块
│   │   ├── engine.py      # AI推理引擎
│   │   ├── anomaly.py     # 异常检测
│   │   ├── prediction.py  # 趋势预测
│   │   └── preprocessing.py # 数据预处理
│   ├── storage/           # 存储模块
│   │   ├── database.py    # 数据库管理
│   │   ├── cache_manager.py # 缓存管理
│   │   └── backup_manager.py # 备份管理
│   └── web/               # Web界面模块
│       ├── app.py         # Flask应用
│       ├── dashboard.py   # 监控面板
│       ├── views.py       # 视图处理
│       ├── templates/     # HTML模板
│       └── static/        # 静态资源
├── config/                # 配置文件
├── logs/                  # 日志文件
├── data/                  # 数据文件
├── tests/                 # 测试文件
├── requirements.txt       # Python依赖
├── run_web.py            # Web服务启动脚本
└── README.md             # 项目说明
```

## 🔧 配置说明

### 主配置文件 (config/config.yaml)
```yaml
# 系统配置
system:
  name: "昇腾310B智能监控系统"
  version: "1.0.0"
  debug: false

# Web服务配置
web:
  host: "0.0.0.0"
  port: 5000
  secret_key: "your-secret-key-here"
  
# 数据库配置
database:
  type: "sqlite"
  path: "data/monitoring.db"
  
# Redis配置
redis:
  host: "localhost"
  port: 6379
  db: 0
```

### 传感器配置
在 `config/sensors.yaml` 中配置传感器参数:
```yaml
sensors:
  temperature:
    enabled: true
    interface: "i2c"
    address: 0x48
    sampling_rate: 1.0
  
  humidity:
    enabled: true
    interface: "i2c"
    address: 0x40
    sampling_rate: 1.0
```

## 📊 功能模块

### 1. 传感器数据采集
- 支持I2C、SPI、UART等多种接口
- 自动传感器发现和配置
- 实时数据采集和缓存
- 数据质量检查和过滤

### 2. AI智能分析
- 基于昇腾310B的高性能AI推理
- 实时数据预处理和特征提取
- 多种机器学习算法支持
- 模型热更新和版本管理

### 3. 异常检测
- 统计学方法异常检测
- 机器学习异常检测
- 实时告警和通知
- 异常事件记录和分析

### 4. 趋势预测
- 时间序列分析
- 趋势预测和预警
- 多步预测支持
- 预测结果可视化

### 5. Web监控界面
- 实时系统状态监控
- 数据可视化图表
- 告警信息管理
- 系统配置界面

## 🔌 API接口

### 系统状态API
```bash
# 获取系统状态
GET /api/system/status

# 获取系统指标
GET /api/system/metrics

# 获取AI引擎状态
GET /api/ai/status
```

### 传感器数据API
```bash
# 获取传感器列表
GET /api/sensors

# 获取传感器数据
GET /api/sensors/{sensor_id}/data

# 获取历史数据
GET /api/sensors/{sensor_id}/history
```

### 告警API
```bash
# 获取告警列表
GET /api/alerts

# 创建告警
POST /api/alerts

# 确认告警
PUT /api/alerts/{alert_id}/acknowledge
```

## 🧪 测试

### 运行单元测试
```bash
pytest tests/
```

### 运行集成测试
```bash
pytest tests/integration/
```

### 运行性能测试
```bash
pytest tests/performance/
```

## 📈 性能优化

### 1. AI推理优化
- 模型量化和压缩
- 批处理推理
- 异步处理
- 内存池管理

### 2. 数据处理优化
- 数据缓存策略
- 批量数据处理
- 并行计算
- 内存优化

### 3. Web界面优化
- 静态资源压缩
- CDN加速
- 缓存策略
- 异步加载

## 🔒 安全考虑

- API访问控制和认证
- 数据传输加密
- 敏感信息保护
- 安全日志记录
- 定期安全更新

## 🐛 故障排除

### 常见问题

1. **昇腾AI推理框架安装失败**
   - 检查硬件兼容性
   - 参考官方安装文档
   - 检查驱动程序版本

2. **传感器连接失败**
   - 检查硬件连接
   - 验证接口配置
   - 检查权限设置

3. **Web界面无法访问**
   - 检查防火墙设置
   - 验证端口占用
   - 查看错误日志

### 日志查看
```bash
# 查看应用日志
tail -f logs/app.log

# 查看错误日志
tail -f logs/error.log

# 查看访问日志
tail -f logs/access.log
```

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📞 支持与联系

- 项目主页: [GitHub Repository]
- 问题反馈: [GitHub Issues]
- 技术文档: [Documentation]
- 邮箱支持: [support@example.com]

## 🙏 致谢

- 华为昇腾AI计算平台
- Flask Web框架
- Chart.js数据可视化库
- 所有贡献者和用户

---

**注意**: 本项目仅供学习和研究使用，请遵守相关法律法规和使用条款。