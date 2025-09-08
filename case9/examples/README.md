# 昇腾310B智能聊天机器人 - 使用示例

本目录包含了昇腾310B智能聊天机器人的各种使用示例和演示代码，帮助开发者快速了解和使用系统的各项功能。

## 📁 示例文件说明

### 1. basic_usage.py
**基础使用示例**
- 演示聊天机器人的基本功能
- 文本聊天和多轮对话
- 语音聊天（可选）
- 对话历史管理
- 性能统计

```bash
# 运行基础使用示例
python examples/basic_usage.py
```

### 2. advanced_features.py
**高级功能示例**
- 自定义模型加载和切换
- 实时语音流处理
- 多模态交互
- 插件系统使用
- 性能监控和优化
- 分布式部署

```bash
# 运行高级功能示例
python examples/advanced_features.py
```

### 3. api_client_example.py
**API客户端使用示例**
- HTTP REST API调用
- WebSocket实时通信
- 文件上传和下载
- 流式语音处理
- 批量请求处理
- 错误处理和重试机制

```bash
# 运行API客户端示例
python examples/api_client_example.py
```

### 4. performance_benchmark.py
**性能基准测试**
- 推理性能测试（延迟、吞吐量）
- 并发性能测试
- 内存使用测试
- 语音处理性能测试
- 压力测试
- 长时间稳定性测试
- 性能报告生成

```bash
# 运行性能基准测试
python examples/performance_benchmark.py
```

## 🚀 快速开始

### 环境准备

1. **安装依赖**
```bash
# 安装基础依赖
pip install -r requirements.txt

# 安装示例专用依赖
pip install requests websockets aiohttp aiofiles
pip install matplotlib pandas numpy psutil memory-profiler
```

2. **启动聊天机器人服务**
```bash
# 使用Docker启动
docker-compose up -d

# 或直接运行
python src/main.py
```

3. **验证服务状态**
```bash
# 检查健康状态
curl http://localhost:8000/api/v1/health
```

### 运行示例

1. **基础功能演示**
```bash
# 进入项目根目录
cd /path/to/ascend310-exp/case9

# 运行基础使用示例
python examples/basic_usage.py
```

2. **API客户端演示**
```bash
# 运行API客户端示例
python examples/api_client_example.py
```

3. **性能测试**
```bash
# 运行性能基准测试
python examples/performance_benchmark.py

# 查看测试报告
ls benchmark_results/
```

## 📊 示例功能详解

### 基础使用示例功能

- **文本聊天**: 基本的问答交互
- **多轮对话**: 上下文相关的连续对话
- **语音聊天**: 语音输入和语音输出
- **历史查看**: 查看对话历史记录
- **上下文管理**: 获取和管理对话上下文
- **性能统计**: 实时性能指标监控

### 高级功能示例

- **模型管理**: 动态加载和切换不同的AI模型
- **语音流处理**: 实时语音识别和合成
- **多模态交互**: 文本、语音、图像的综合处理
- **插件系统**: 扩展功能模块的使用
- **性能优化**: 推理加速和资源优化
- **分布式部署**: 多节点部署和负载均衡

### API客户端功能

- **HTTP API**: RESTful API接口调用
- **WebSocket**: 实时双向通信
- **文件处理**: 音频文件上传和下载
- **批量处理**: 并发请求和批量操作
- **错误处理**: 重试机制和异常处理
- **统计监控**: 客户端性能统计

### 性能测试功能

- **延迟测试**: 单请求响应时间测试
- **并发测试**: 多用户并发访问测试
- **吞吐量测试**: 系统处理能力测试
- **压力测试**: 极限负载测试
- **内存测试**: 内存使用情况监控
- **稳定性测试**: 长时间运行稳定性

## 🔧 配置说明

### 环境变量配置

```bash
# API服务地址
export CHATBOT_API_URL="http://localhost:8000"
export CHATBOT_WS_URL="ws://localhost:8000"

# 测试配置
export BENCHMARK_ITERATIONS=100
export BENCHMARK_CONCURRENT_USERS=10
export BENCHMARK_DURATION=60

# 输出配置
export OUTPUT_DIR="./results"
export ENABLE_CHARTS=true
```

### 示例配置文件

创建 `examples/config.json`：
```json
{
  "api": {
    "base_url": "http://localhost:8000",
    "ws_url": "ws://localhost:8000",
    "timeout": 30,
    "retry_attempts": 3
  },
  "benchmark": {
    "single_request_iterations": 100,
    "concurrent_users": [5, 10, 20],
    "throughput_duration": 60,
    "stress_max_concurrent": 50,
    "memory_test_iterations": 200
  },
  "output": {
    "results_dir": "benchmark_results",
    "generate_charts": true,
    "save_raw_data": true
  }
}
```

## 📈 性能测试报告

性能测试会生成以下报告文件：

- **JSON报告**: `benchmark_report_YYYYMMDD_HHMMSS.json`
- **CSV报告**: `benchmark_summary_YYYYMMDD_HHMMSS.csv`
- **文本报告**: `benchmark_report_YYYYMMDD_HHMMSS.txt`
- **图表文件**: 
  - `response_time_chart_YYYYMMDD_HHMMSS.png`
  - `throughput_chart_YYYYMMDD_HHMMSS.png`
  - `success_rate_chart_YYYYMMDD_HHMMSS.png`

### 报告内容说明

- **响应时间**: 平均、最小、最大、P50、P95、P99
- **吞吐量**: 每秒处理请求数
- **成功率**: 请求成功百分比
- **资源使用**: CPU和内存使用情况
- **错误统计**: 错误类型和频率

## 🛠️ 自定义示例

### 创建自定义示例

1. **复制基础模板**
```bash
cp examples/basic_usage.py examples/my_custom_example.py
```

2. **修改配置**
```python
# 自定义配置
CUSTOM_CONFIG = {
    "model_name": "custom_model",
    "max_tokens": 2048,
    "temperature": 0.7,
    "custom_features": True
}
```

3. **添加自定义功能**
```python
async def custom_feature_demo():
    """自定义功能演示"""
    # 实现自定义逻辑
    pass
```

### 扩展API客户端

```python
class CustomAPIClient(ChatBotAPIClient):
    """自定义API客户端"""
    
    async def custom_endpoint(self, data: Dict) -> Dict:
        """调用自定义端点"""
        url = f"{self.base_url}/api/v1/custom"
        return await self._make_request("POST", url, json=data)
```

## 🔍 故障排除

### 常见问题

1. **连接失败**
```bash
# 检查服务状态
curl http://localhost:8000/api/v1/health

# 检查端口占用
netstat -an | grep 8000
```

2. **依赖缺失**
```bash
# 重新安装依赖
pip install -r requirements.txt --force-reinstall
```

3. **权限问题**
```bash
# 检查文件权限
ls -la examples/

# 修改执行权限
chmod +x examples/*.py
```

4. **内存不足**
```bash
# 检查系统资源
free -h
top

# 调整测试参数
export BENCHMARK_ITERATIONS=50
export BENCHMARK_CONCURRENT_USERS=5
```

### 调试模式

启用详细日志：
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 📚 相关文档

- [API文档](../docs/api.md)
- [部署指南](../docs/deployment.md)
- [性能优化](../docs/performance.md)
- [故障排除](../docs/troubleshooting.md)

## 🤝 贡献指南

欢迎贡献新的示例和改进现有示例：

1. Fork项目
2. 创建特性分支
3. 添加示例代码
4. 编写文档
5. 提交Pull Request

### 示例代码规范

- 使用清晰的函数和变量命名
- 添加详细的注释和文档字符串
- 包含错误处理和异常捕获
- 提供使用说明和配置选项
- 遵循PEP 8代码风格

## 📄 许可证

本项目采用MIT许可证，详见[LICENSE](../LICENSE)文件。

## 📞 支持

如有问题或建议，请：
- 提交Issue
- 发送邮件至support@example.com
- 查看FAQ文档

---

**注意**: 运行示例前请确保聊天机器人服务正在运行，并且网络连接正常。某些示例可能需要额外的硬件资源（如昇腾310B芯片）才能完全发挥功能。