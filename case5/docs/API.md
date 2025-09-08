# API 文档

昇腾310B智能监控系统 REST API 接口文档

## 基础信息

- **Base URL**: `http://localhost:5000/api`
- **API版本**: v1
- **数据格式**: JSON
- **字符编码**: UTF-8

## 认证

目前API使用基础认证，后续版本将支持JWT Token认证。

```http
Authorization: Bearer <token>
```

## 通用响应格式

### 成功响应
```json
{
  "success": true,
  "data": {},
  "message": "操作成功",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### 错误响应
```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "错误描述",
    "details": {}
  },
  "timestamp": "2024-01-01T12:00:00Z"
}
```

## 系统管理 API

### 获取系统状态

获取系统整体运行状态信息。

**请求**
```http
GET /api/system/status
```

**响应**
```json
{
  "success": true,
  "data": {
    "status": "running",
    "uptime": 86400,
    "version": "1.0.0",
    "components": {
      "ai_engine": "running",
      "sensor_manager": "running",
      "database": "connected",
      "cache": "connected"
    }
  }
}
```

### 获取系统指标

获取系统性能指标信息。

**请求**
```http
GET /api/system/metrics
```

**响应**
```json
{
  "success": true,
  "data": {
    "cpu": {
      "usage": 45.2,
      "cores": 8,
      "frequency": 2400
    },
    "memory": {
      "total": 8589934592,
      "used": 4294967296,
      "available": 4294967296,
      "usage_percent": 50.0
    },
    "disk": {
      "total": 107374182400,
      "used": 53687091200,
      "free": 53687091200,
      "usage_percent": 50.0
    },
    "network": {
      "bytes_sent": 1048576,
      "bytes_recv": 2097152,
      "packets_sent": 1000,
      "packets_recv": 1500
    }
  }
}
```

### 获取系统配置

**请求**
```http
GET /api/system/config
```

**响应**
```json
{
  "success": true,
  "data": {
    "system": {
      "name": "昇腾310B智能监控系统",
      "version": "1.0.0",
      "debug": false
    },
    "web": {
      "host": "0.0.0.0",
      "port": 5000
    },
    "database": {
      "type": "sqlite",
      "path": "data/monitoring.db"
    }
  }
}
```

### 更新系统配置

**请求**
```http
PUT /api/system/config
Content-Type: application/json

{
  "web": {
    "port": 8000
  },
  "logging": {
    "level": "DEBUG"
  }
}
```

**响应**
```json
{
  "success": true,
  "message": "配置更新成功"
}
```

## AI引擎 API

### 获取AI引擎状态

**请求**
```http
GET /api/ai/status
```

**响应**
```json
{
  "success": true,
  "data": {
    "status": "running",
    "models_loaded": 3,
    "inference_count": 12345,
    "average_latency": 15.6,
    "components": {
      "anomaly_detection": {
        "status": "running",
        "model": "anomaly_v1.0",
        "accuracy": 0.95
      },
      "trend_prediction": {
        "status": "running",
        "model": "prediction_v1.0",
        "accuracy": 0.92
      },
      "preprocessing": {
        "status": "running",
        "throughput": 1000
      }
    },
    "performance": {
      "anomaly_detection": 12.5,
      "trend_prediction": 18.3,
      "preprocessing": 5.2,
      "feature_extraction": 8.7
    }
  }
}
```

### 执行AI推理

**请求**
```http
POST /api/ai/inference
Content-Type: application/json

{
  "model": "anomaly_detection",
  "data": {
    "temperature": 25.5,
    "humidity": 60.2,
    "pressure": 1013.25
  }
}
```

**响应**
```json
{
  "success": true,
  "data": {
    "result": {
      "anomaly_score": 0.15,
      "is_anomaly": false,
      "confidence": 0.92
    },
    "inference_time": 12.5,
    "model_version": "v1.0"
  }
}
```

### 获取模型信息

**请求**
```http
GET /api/ai/models
```

**响应**
```json
{
  "success": true,
  "data": [
    {
      "id": "anomaly_v1.0",
      "name": "异常检测模型",
      "version": "1.0",
      "type": "anomaly_detection",
      "status": "loaded",
      "accuracy": 0.95,
      "created_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "prediction_v1.0",
      "name": "趋势预测模型",
      "version": "1.0",
      "type": "trend_prediction",
      "status": "loaded",
      "accuracy": 0.92,
      "created_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

## 传感器管理 API

### 获取传感器列表

**请求**
```http
GET /api/sensors
```

**查询参数**
- `type`: 传感器类型过滤
- `status`: 状态过滤 (active, inactive, error)
- `limit`: 返回数量限制
- `offset`: 分页偏移

**响应**
```json
{
  "success": true,
  "data": {
    "sensors": [
      {
        "id": "temp_001",
        "name": "温度传感器1",
        "type": "temperature",
        "status": "active",
        "location": "机房A",
        "interface": "i2c",
        "address": "0x48",
        "last_reading": {
          "value": 25.5,
          "unit": "°C",
          "timestamp": "2024-01-01T12:00:00Z"
        }
      }
    ],
    "total": 10,
    "limit": 20,
    "offset": 0
  }
}
```

### 获取传感器详情

**请求**
```http
GET /api/sensors/{sensor_id}
```

**响应**
```json
{
  "success": true,
  "data": {
    "id": "temp_001",
    "name": "温度传感器1",
    "type": "temperature",
    "status": "active",
    "location": "机房A",
    "interface": "i2c",
    "address": "0x48",
    "config": {
      "sampling_rate": 1.0,
      "resolution": 12,
      "range": [-40, 125]
    },
    "statistics": {
      "readings_count": 86400,
      "last_reading": "2024-01-01T12:00:00Z",
      "uptime": 99.5
    }
  }
}
```

### 获取传感器数据

**请求**
```http
GET /api/sensors/{sensor_id}/data
```

**查询参数**
- `start_time`: 开始时间 (ISO 8601)
- `end_time`: 结束时间 (ISO 8601)
- `limit`: 数据点数量限制
- `aggregation`: 聚合方式 (avg, min, max, sum)
- `interval`: 聚合间隔 (1m, 5m, 1h, 1d)

**响应**
```json
{
  "success": true,
  "data": {
    "sensor_id": "temp_001",
    "readings": [
      {
        "value": 25.5,
        "unit": "°C",
        "timestamp": "2024-01-01T12:00:00Z",
        "quality": "good"
      }
    ],
    "total": 1440,
    "start_time": "2024-01-01T00:00:00Z",
    "end_time": "2024-01-01T23:59:59Z"
  }
}
```

### 创建传感器

**请求**
```http
POST /api/sensors
Content-Type: application/json

{
  "name": "新温度传感器",
  "type": "temperature",
  "location": "机房B",
  "interface": "i2c",
  "address": "0x49",
  "config": {
    "sampling_rate": 2.0,
    "resolution": 16
  }
}
```

**响应**
```json
{
  "success": true,
  "data": {
    "id": "temp_002",
    "message": "传感器创建成功"
  }
}
```

### 更新传感器配置

**请求**
```http
PUT /api/sensors/{sensor_id}
Content-Type: application/json

{
  "name": "更新的传感器名称",
  "config": {
    "sampling_rate": 0.5
  }
}
```

**响应**
```json
{
  "success": true,
  "message": "传感器配置更新成功"
}
```

### 删除传感器

**请求**
```http
DELETE /api/sensors/{sensor_id}
```

**响应**
```json
{
  "success": true,
  "message": "传感器删除成功"
}
```

## 告警管理 API

### 获取告警列表

**请求**
```http
GET /api/alerts
```

**查询参数**
- `level`: 告警级别 (low, medium, high, critical)
- `status`: 告警状态 (active, acknowledged, resolved)
- `start_time`: 开始时间
- `end_time`: 结束时间
- `limit`: 返回数量限制
- `offset`: 分页偏移

**响应**
```json
{
  "success": true,
  "data": {
    "alerts": [
      {
        "id": "alert_001",
        "title": "温度异常告警",
        "message": "温度传感器temp_001检测到异常高温",
        "level": "high",
        "status": "active",
        "source": {
          "type": "sensor",
          "id": "temp_001"
        },
        "data": {
          "current_value": 85.5,
          "threshold": 80.0
        },
        "created_at": "2024-01-01T12:00:00Z",
        "updated_at": "2024-01-01T12:00:00Z"
      }
    ],
    "total": 25,
    "active_count": 5,
    "critical_count": 1
  }
}
```

### 获取告警详情

**请求**
```http
GET /api/alerts/{alert_id}
```

**响应**
```json
{
  "success": true,
  "data": {
    "id": "alert_001",
    "title": "温度异常告警",
    "message": "温度传感器temp_001检测到异常高温",
    "level": "high",
    "status": "active",
    "source": {
      "type": "sensor",
      "id": "temp_001",
      "name": "温度传感器1"
    },
    "data": {
      "current_value": 85.5,
      "threshold": 80.0,
      "duration": 300
    },
    "actions": [
      {
        "type": "email",
        "status": "sent",
        "timestamp": "2024-01-01T12:01:00Z"
      }
    ],
    "created_at": "2024-01-01T12:00:00Z",
    "updated_at": "2024-01-01T12:00:00Z"
  }
}
```

### 创建告警

**请求**
```http
POST /api/alerts
Content-Type: application/json

{
  "title": "自定义告警",
  "message": "这是一个手动创建的告警",
  "level": "medium",
  "source": {
    "type": "manual",
    "id": "user_001"
  },
  "data": {
    "custom_field": "custom_value"
  }
}
```

**响应**
```json
{
  "success": true,
  "data": {
    "id": "alert_002",
    "message": "告警创建成功"
  }
}
```

### 确认告警

**请求**
```http
PUT /api/alerts/{alert_id}/acknowledge
Content-Type: application/json

{
  "user": "admin",
  "comment": "已确认，正在处理"
}
```

**响应**
```json
{
  "success": true,
  "message": "告警确认成功"
}
```

### 解决告警

**请求**
```http
PUT /api/alerts/{alert_id}/resolve
Content-Type: application/json

{
  "user": "admin",
  "comment": "问题已解决",
  "resolution": "更换了故障传感器"
}
```

**响应**
```json
{
  "success": true,
  "message": "告警解决成功"
}
```

## 数据分析 API

### 获取异常检测结果

**请求**
```http
GET /api/analysis/anomalies
```

**查询参数**
- `sensor_id`: 传感器ID
- `start_time`: 开始时间
- `end_time`: 结束时间
- `threshold`: 异常阈值

**响应**
```json
{
  "success": true,
  "data": {
    "anomalies": [
      {
        "id": "anomaly_001",
        "sensor_id": "temp_001",
        "timestamp": "2024-01-01T12:00:00Z",
        "value": 85.5,
        "anomaly_score": 0.95,
        "severity": "high",
        "description": "温度值异常偏高"
      }
    ],
    "total": 10,
    "summary": {
      "total_anomalies": 10,
      "high_severity": 2,
      "medium_severity": 5,
      "low_severity": 3
    }
  }
}
```

### 获取趋势预测

**请求**
```http
GET /api/analysis/predictions
```

**查询参数**
- `sensor_id`: 传感器ID
- `horizon`: 预测时间范围 (1h, 6h, 24h, 7d)
- `confidence`: 置信度阈值

**响应**
```json
{
  "success": true,
  "data": {
    "predictions": [
      {
        "sensor_id": "temp_001",
        "metric": "temperature",
        "current_value": 25.5,
        "predicted_value": 26.2,
        "confidence": 0.92,
        "trend": "increasing",
        "forecast_time": "2024-01-01T13:00:00Z",
        "model_version": "v1.0"
      }
    ],
    "model_info": {
      "algorithm": "LSTM",
      "training_data_size": 10000,
      "last_trained": "2024-01-01T00:00:00Z"
    }
  }
}
```

## 数据导出 API

### 导出传感器数据

**请求**
```http
GET /api/export/sensors/{sensor_id}
```

**查询参数**
- `format`: 导出格式 (json, csv, xlsx)
- `start_time`: 开始时间
- `end_time`: 结束时间
- `fields`: 导出字段列表

**响应**
```json
{
  "success": true,
  "data": {
    "download_url": "/api/downloads/sensor_data_20240101.csv",
    "file_size": 1048576,
    "record_count": 1440,
    "expires_at": "2024-01-01T18:00:00Z"
  }
}
```

### 导出系统报告

**请求**
```http
POST /api/export/report
Content-Type: application/json

{
  "type": "daily",
  "date": "2024-01-01",
  "sections": ["system_metrics", "alerts", "anomalies"],
  "format": "pdf"
}
```

**响应**
```json
{
  "success": true,
  "data": {
    "report_id": "report_001",
    "status": "generating",
    "estimated_time": 30
  }
}
```

## WebSocket API

### 连接WebSocket

```javascript
const socket = io('http://localhost:5000');

// 监听系统指标更新
socket.on('system_metrics', (data) => {
  console.log('系统指标更新:', data);
});

// 监听告警
socket.on('alert', (data) => {
  console.log('新告警:', data);
});

// 监听传感器数据
socket.on('sensor_data', (data) => {
  console.log('传感器数据:', data);
});
```

### WebSocket事件

- `system_metrics`: 系统指标更新
- `sensor_data`: 传感器数据更新
- `alert`: 新告警通知
- `ai_engine_status`: AI引擎状态更新
- `anomaly_detected`: 异常检测结果
- `prediction_result`: 预测结果更新

## 错误代码

| 错误代码 | HTTP状态码 | 描述 |
|---------|-----------|------|
| INVALID_REQUEST | 400 | 请求参数无效 |
| UNAUTHORIZED | 401 | 未授权访问 |
| FORBIDDEN | 403 | 禁止访问 |
| NOT_FOUND | 404 | 资源不存在 |
| METHOD_NOT_ALLOWED | 405 | 方法不允许 |
| CONFLICT | 409 | 资源冲突 |
| VALIDATION_ERROR | 422 | 数据验证失败 |
| RATE_LIMIT_EXCEEDED | 429 | 请求频率超限 |
| INTERNAL_ERROR | 500 | 内部服务器错误 |
| SERVICE_UNAVAILABLE | 503 | 服务不可用 |

## 限制说明

- API请求频率限制: 100次/分钟
- 单次查询数据量限制: 10000条记录
- 文件上传大小限制: 10MB
- WebSocket连接数限制: 100个并发连接

## 版本更新

### v1.0.0 (2024-01-01)
- 初始版本发布
- 基础API功能实现
- WebSocket实时通信支持

---

更多详细信息请参考项目文档或联系技术支持。