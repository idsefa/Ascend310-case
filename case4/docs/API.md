# API 文档

## 概述

本文档详细描述了昇腾310B掌纹识别系统的所有API接口，包括类定义、方法签名、参数说明和返回值格式。

## 核心类

### PalmRecognitionSystem

主系统类，提供完整的掌纹识别功能。

#### 构造函数

```python
PalmRecognitionSystem(config_path: str = None)
```

**参数:**
- `config_path` (str, optional): 配置文件路径，默认为 `config/config.yaml`

**示例:**
```python
# 使用默认配置
system = PalmRecognitionSystem()

# 使用自定义配置
system = PalmRecognitionSystem("custom_config.yaml")
```

#### 方法

##### register_user

```python
register_user(user_id: str, user_name: str) -> Dict[str, Any]
```

注册新用户到系统中。

**参数:**
- `user_id` (str): 用户唯一标识符
- `user_name` (str): 用户显示名称

**返回值:**
```python
{
    'success': bool,           # 注册是否成功
    'message': str,            # 结果消息
    'user_id': str,            # 用户ID
    'user_name': str,          # 用户名称
    'images_count': int,       # 采集的图像数量
    'feature_extracted': bool, # 特征是否提取成功
    'quality_scores': List[float]  # 图像质量分数列表
}
```

**异常:**
- `ValueError`: 用户ID或用户名为空
- `RuntimeError`: 系统组件未初始化

**示例:**
```python
result = system.register_user("user001", "张三")
if result['success']:
    print(f"用户 {result['user_name']} 注册成功")
else:
    print(f"注册失败: {result['message']}")
```

##### identify_user

```python
identify_user(image: np.ndarray = None) -> Dict[str, Any]
```

识别用户身份。

**参数:**
- `image` (np.ndarray, optional): 输入图像，为None时从摄像头采集

**返回值:**
```python
{
    'success': bool,              # 识别是否成功
    'message': str,               # 结果消息
    'user_id': str,               # 识别出的用户ID
    'user_name': str,             # 识别出的用户名称
    'similarity': float,          # 相似度分数 (0-1)
    'quality_score': float,       # 图像质量分数 (0-1)
    'all_matches': List[Tuple],   # 所有匹配结果 [(user_id, user_name, similarity)]
    'processing_time': float      # 处理时间 (秒)
}
```

**示例:**
```python
result = system.identify_user()
if result['success']:
    print(f"识别成功: {result['user_name']}")
    print(f"相似度: {result['similarity']:.3f}")
else:
    print(f"识别失败: {result['message']}")
```

##### verify_user

```python
verify_user(user_id: str, image: np.ndarray = None) -> Dict[str, Any]
```

验证特定用户的身份。

**参数:**
- `user_id` (str): 要验证的用户ID
- `image` (np.ndarray, optional): 输入图像，为None时从摄像头采集

**返回值:**
```python
{
    'success': bool,          # 验证过程是否成功
    'user_id': str,           # 用户ID
    'is_match': bool,         # 是否匹配
    'similarity': float,      # 相似度分数
    'quality_score': float,   # 图像质量分数
    'threshold': float,       # 验证阈值
    'processing_time': float  # 处理时间
}
```

**示例:**
```python
result = system.verify_user("user001")
if result['success'] and result['is_match']:
    print("验证成功")
else:
    print("验证失败")
```

##### get_system_info

```python
get_system_info() -> Dict[str, Any]
```

获取系统状态信息。

**返回值:**
```python
{
    'system_name': str,           # 系统名称
    'version': str,               # 版本号
    'status': str,                # 系统状态
    'platform': str,              # 硬件平台
    'components': Dict[str, bool], # 组件状态
    'database_stats': Dict,       # 数据库统计
    'config_loaded': bool,        # 配置是否加载
    'timestamp': str              # 时间戳
}
```

##### save_system_state

```python
save_system_state(filepath: str = None) -> bool
```

保存系统状态到文件。

**参数:**
- `filepath` (str, optional): 保存路径，为None时使用默认路径

**返回值:**
- `bool`: 保存是否成功

##### load_system_state

```python
load_system_state(filepath: str) -> bool
```

从文件加载系统状态。

**参数:**
- `filepath` (str): 状态文件路径

**返回值:**
- `bool`: 加载是否成功

##### cleanup

```python
cleanup() -> None
```

清理系统资源。

## 数据采集模块

### PalmCaptureSystem

掌纹图像采集系统。

#### 方法

##### capture_single_image

```python
capture_single_image() -> np.ndarray
```

采集单张掌纹图像。

**返回值:**
- `np.ndarray`: 采集的图像，失败时返回None

##### capture_multiple_images

```python
capture_multiple_images(count: int = 5) -> List[np.ndarray]
```

采集多张掌纹图像。

**参数:**
- `count` (int): 采集数量，默认5张

**返回值:**
- `List[np.ndarray]`: 图像列表

##### assess_image_quality

```python
assess_image_quality(image: np.ndarray) -> float
```

评估图像质量。

**参数:**
- `image` (np.ndarray): 输入图像

**返回值:**
- `float`: 质量分数 (0-1)

## 图像预处理模块

### ImageProcessor

图像预处理器。

#### 方法

##### process_image

```python
process_image(image: np.ndarray) -> np.ndarray
```

处理单张图像。

**参数:**
- `image` (np.ndarray): 输入图像

**返回值:**
- `np.ndarray`: 处理后的图像

##### enhance_image

```python
enhance_image(image: np.ndarray) -> np.ndarray
```

增强图像质量。

##### extract_roi

```python
extract_roi(image: np.ndarray) -> np.ndarray
```

提取感兴趣区域。

## 特征提取模块

### PalmFeatureExtractor

掌纹特征提取器。

#### 方法

##### extract_features

```python
extract_features(image: np.ndarray) -> np.ndarray
```

提取掌纹特征。

**参数:**
- `image` (np.ndarray): 预处理后的图像

**返回值:**
- `np.ndarray`: 特征向量

##### load_model

```python
load_model(model_path: str) -> bool
```

加载特征提取模型。

**参数:**
- `model_path` (str): 模型文件路径

**返回值:**
- `bool`: 加载是否成功

## 识别匹配模块

### PalmMatcher

掌纹匹配器。

#### 方法

##### register_palm

```python
register_palm(user_id: str, user_name: str, feature: np.ndarray) -> bool
```

注册掌纹特征。

**参数:**
- `user_id` (str): 用户ID
- `user_name` (str): 用户名称
- `feature` (np.ndarray): 特征向量

**返回值:**
- `bool`: 注册是否成功

##### identify_palm

```python
identify_palm(feature: np.ndarray, top_k: int = 1) -> List[Tuple]
```

识别掌纹身份。

**参数:**
- `feature` (np.ndarray): 查询特征向量
- `top_k` (int): 返回前k个匹配结果

**返回值:**
- `List[Tuple]`: 匹配结果列表 [(user_id, user_name, similarity)]

##### verify_palm

```python
verify_palm(user_id: str, feature: np.ndarray) -> Tuple[bool, float]
```

验证掌纹身份。

**参数:**
- `user_id` (str): 用户ID
- `feature` (np.ndarray): 查询特征向量

**返回值:**
- `Tuple[bool, float]`: (是否匹配, 相似度分数)

##### get_database_stats

```python
get_database_stats() -> Dict[str, Any]
```

获取数据库统计信息。

**返回值:**
```python
{
    'total_users': int,        # 总用户数
    'total_templates': int,    # 总模板数
    'database_size': int,      # 数据库大小(字节)
    'last_updated': str        # 最后更新时间
}
```

## 昇腾部署模块

### AscendInferenceService

昇腾推理服务。

#### 方法

##### load_model

```python
load_model(model_path: str) -> bool
```

加载昇腾模型。

**参数:**
- `model_path` (str): OM模型文件路径

**返回值:**
- `bool`: 加载是否成功

##### inference

```python
inference(input_data: np.ndarray) -> np.ndarray
```

执行推理。

**参数:**
- `input_data` (np.ndarray): 输入数据

**返回值:**
- `np.ndarray`: 推理结果

##### get_performance_stats

```python
get_performance_stats() -> Dict[str, float]
```

获取性能统计。

**返回值:**
```python
{
    'avg_inference_time': float,  # 平均推理时间(ms)
    'throughput': float,          # 吞吐量(fps)
    'memory_usage': float,        # 内存使用率(%)
    'device_utilization': float   # 设备利用率(%)
}
```

## 错误处理

### 异常类型

- `SystemNotInitializedException`: 系统未初始化
- `CameraNotFoundException`: 摄像头未找到
- `ModelLoadException`: 模型加载失败
- `FeatureExtractionException`: 特征提取失败
- `DatabaseException`: 数据库操作失败

### 错误码

| 错误码 | 描述 | 解决方案 |
|--------|------|----------|
| E001 | 摄像头初始化失败 | 检查摄像头连接和权限 |
| E002 | 模型文件不存在 | 检查模型文件路径 |
| E003 | 图像质量过低 | 改善光照条件，重新采集 |
| E004 | 特征提取失败 | 检查图像预处理结果 |
| E005 | 数据库连接失败 | 检查数据库文件权限 |
| E006 | 昇腾设备初始化失败 | 检查昇腾驱动和环境 |

## 配置参数

### 系统配置

```yaml
system:
  name: str              # 系统名称
  version: str           # 版本号
  device: str            # 设备类型 (cpu/gpu/ascend)
  data_dir: str          # 数据目录
  log_level: str         # 日志级别
```

### 采集配置

```yaml
capture:
  camera_id: int         # 摄像头ID
  resolution: [int, int] # 分辨率 [宽, 高]
  fps: int               # 帧率
  quality_threshold: float # 质量阈值
  capture_count: int     # 采集数量
```

### 识别配置

```yaml
recognition:
  similarity_threshold: float # 相似度阈值
  max_candidates: int         # 最大候选数
  database_path: str          # 数据库路径
```

## 性能优化建议

1. **图像预处理优化**
   - 使用GPU加速图像处理
   - 批量处理多张图像
   - 缓存预处理结果

2. **特征提取优化**
   - 使用昇腾310B加速推理
   - 量化模型减少内存占用
   - 并行处理多个请求

3. **数据库优化**
   - 建立适当的索引
   - 使用内存数据库
   - 定期清理过期数据

## 版本兼容性

| API版本 | 系统版本 | 兼容性 |
|---------|----------|--------|
| v1.0 | v1.0.0 | ✓ |
| v1.1 | v1.0.0+ | ✓ |
| v2.0 | v2.0.0+ | ✗ |

## 更新日志

### v1.0.0 (2024-01-15)
- 初始API版本
- 基础掌纹识别功能
- 昇腾310B支持

### v1.1.0 (计划中)
- 增加批量处理API
- 性能监控接口
- 更多配置选项