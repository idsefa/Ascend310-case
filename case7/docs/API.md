# API 文档

智能照片管理系统 REST API 接口文档

## 目录

- [概述](#概述)
- [认证](#认证)
- [响应格式](#响应格式)
- [错误处理](#错误处理)
- [照片管理API](#照片管理api)
- [搜索API](#搜索api)
- [相册管理API](#相册管理api)
- [人物管理API](#人物管理api)
- [标签管理API](#标签管理api)
- [推荐系统API](#推荐系统api)
- [系统管理API](#系统管理api)
- [上传API](#上传api)
- [SDK示例](#sdk示例)

## 概述

本API基于REST架构设计，使用JSON格式进行数据交换。所有API端点都以 `/api` 为前缀。

**基础URL**: `http://localhost:5000/api`

**支持的HTTP方法**:
- `GET` - 获取资源
- `POST` - 创建资源
- `PUT` - 更新资源
- `DELETE` - 删除资源

## 认证

### JWT Token认证

所有API请求都需要在请求头中包含JWT Token:

```http
Authorization: Bearer <jwt_token>
```

### 获取Token

```http
POST /api/auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "password"
}
```

**响应**:
```json
{
  "success": true,
  "data": {
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "expires_in": 3600
  }
}
```

### 刷新Token

```http
POST /api/auth/refresh
Content-Type: application/json

{
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
}
```

## 响应格式

### 成功响应

```json
{
  "success": true,
  "data": {
    // 响应数据
  },
  "message": "操作成功",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### 分页响应

```json
{
  "success": true,
  "data": {
    "items": [
      // 数据项列表
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 100,
      "pages": 5
    }
  }
}
```

## 错误处理

### 错误响应格式

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数验证失败",
    "details": {
      "field": "email",
      "reason": "邮箱格式不正确"
    }
  },
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### HTTP状态码

- `200` - 请求成功
- `201` - 资源创建成功
- `400` - 请求参数错误
- `401` - 未授权访问
- `403` - 权限不足
- `404` - 资源不存在
- `409` - 资源冲突
- `422` - 请求参数验证失败
- `500` - 服务器内部错误

### 错误代码

- `VALIDATION_ERROR` - 参数验证错误
- `AUTHENTICATION_ERROR` - 认证失败
- `AUTHORIZATION_ERROR` - 权限不足
- `RESOURCE_NOT_FOUND` - 资源不存在
- `RESOURCE_CONFLICT` - 资源冲突
- `INTERNAL_ERROR` - 内部错误
- `AI_PROCESSING_ERROR` - AI处理错误
- `STORAGE_ERROR` - 存储错误

## 照片管理API

### 获取照片列表

```http
GET /api/photos
```

**查询参数**:
- `page` (int, optional): 页码，默认1
- `limit` (int, optional): 每页数量，默认20，最大100
- `sort` (string, optional): 排序字段，可选值: `created_at`, `taken_at`, `file_name`, `file_size`
- `order` (string, optional): 排序方向，可选值: `asc`, `desc`，默认`desc`
- `tag` (string, optional): 按标签筛选
- `person` (string, optional): 按人物筛选
- `date_from` (string, optional): 开始日期，格式: YYYY-MM-DD
- `date_to` (string, optional): 结束日期，格式: YYYY-MM-DD

**响应**:
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": 1,
        "file_name": "IMG_001.jpg",
        "file_path": "/data/photos/2024/01/IMG_001.jpg",
        "file_size": 2048576,
        "width": 1920,
        "height": 1080,
        "taken_at": "2024-01-01T10:30:00Z",
        "created_at": "2024-01-01T12:00:00Z",
        "updated_at": "2024-01-01T12:00:00Z",
        "description": "美丽的风景照片",
        "latitude": 39.9042,
        "longitude": 116.4074,
        "camera_make": "Canon",
        "camera_model": "EOS R5",
        "thumbnail_url": "/api/photos/1/thumbnail",
        "tags": [
          {
            "id": 1,
            "name": "风景",
            "confidence": 0.95
          }
        ],
        "faces": [
          {
            "id": 1,
            "person_id": 1,
            "person_name": "张三",
            "confidence": 0.98,
            "bbox": [100, 100, 200, 200]
          }
        ]
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 100,
      "pages": 5
    }
  }
}
```

### 获取照片详情

```http
GET /api/photos/{photo_id}
```

**路径参数**:
- `photo_id` (int): 照片ID

**响应**: 返回单个照片对象，格式同上

### 更新照片信息

```http
PUT /api/photos/{photo_id}
Content-Type: application/json

{
  "description": "更新的描述",
  "tags": ["新标签1", "新标签2"]
}
```

### 删除照片

```http
DELETE /api/photos/{photo_id}
```

### 获取照片缩略图

```http
GET /api/photos/{photo_id}/thumbnail?size=medium
```

**查询参数**:
- `size` (string, optional): 缩略图尺寸，可选值: `small`, `medium`, `large`，默认`medium`

### 下载原图

```http
GET /api/photos/{photo_id}/download
```

## 搜索API

### 文本搜索

```http
GET /api/search?q={query}&type=text&page=1&limit=20
```

**查询参数**:
- `q` (string, required): 搜索关键词
- `type` (string, optional): 搜索类型，可选值: `text`, `tag`, `person`，默认`text`
- `page` (int, optional): 页码
- `limit` (int, optional): 每页数量

### 相似照片搜索

```http
GET /api/search/similar/{photo_id}?limit=10&threshold=0.7
```

**路径参数**:
- `photo_id` (int): 参考照片ID

**查询参数**:
- `limit` (int, optional): 返回数量，默认10
- `threshold` (float, optional): 相似度阈值，默认0.7

### 高级搜索

```http
POST /api/search/advanced
Content-Type: application/json

{
  "query": "风景",
  "tags": ["山", "水"],
  "people": ["张三"],
  "date_range": {
    "start": "2023-01-01",
    "end": "2023-12-31"
  },
  "location": {
    "latitude": 39.9042,
    "longitude": 116.4074,
    "radius": 1000
  },
  "camera": {
    "make": "Canon",
    "model": "EOS R5"
  },
  "file_size": {
    "min": 1048576,
    "max": 10485760
  },
  "resolution": {
    "min_width": 1920,
    "min_height": 1080
  },
  "sort": "relevance",
  "page": 1,
  "limit": 20
}
```

### 搜索建议

```http
GET /api/search/suggestions?q={partial_query}&limit=10
```

## 相册管理API

### 获取相册列表

```http
GET /api/albums?page=1&limit=20&type=all
```

**查询参数**:
- `type` (string, optional): 相册类型，可选值: `all`, `manual`, `smart`，默认`all`

### 创建相册

```http
POST /api/albums
Content-Type: application/json

{
  "name": "我的相册",
  "description": "相册描述",
  "type": "manual",
  "cover_photo_id": 1,
  "is_public": false
}
```

### 获取相册详情

```http
GET /api/albums/{album_id}
```

### 更新相册

```http
PUT /api/albums/{album_id}
Content-Type: application/json

{
  "name": "更新的相册名",
  "description": "更新的描述"
}
```

### 删除相册

```http
DELETE /api/albums/{album_id}
```

### 添加照片到相册

```http
POST /api/albums/{album_id}/photos
Content-Type: application/json

{
  "photo_ids": [1, 2, 3, 4, 5]
}
```

### 从相册移除照片

```http
DELETE /api/albums/{album_id}/photos
Content-Type: application/json

{
  "photo_ids": [1, 2, 3]
}
```

### 获取相册照片

```http
GET /api/albums/{album_id}/photos?page=1&limit=20
```

## 人物管理API

### 获取人物列表

```http
GET /api/persons?page=1&limit=20
```

### 创建人物

```http
POST /api/persons
Content-Type: application/json

{
  "name": "张三",
  "description": "朋友",
  "avatar_photo_id": 1
}
```

### 获取人物详情

```http
GET /api/persons/{person_id}
```

### 更新人物信息

```http
PUT /api/persons/{person_id}
Content-Type: application/json

{
  "name": "张三丰",
  "description": "武当派创始人"
}
```

### 删除人物

```http
DELETE /api/persons/{person_id}
```

### 获取人物照片

```http
GET /api/persons/{person_id}/photos?page=1&limit=20
```

### 合并人物

```http
POST /api/persons/{person_id}/merge
Content-Type: application/json

{
  "target_person_id": 2
}
```

## 标签管理API

### 获取标签列表

```http
GET /api/tags?page=1&limit=50&sort=usage_count
```

### 创建标签

```http
POST /api/tags
Content-Type: application/json

{
  "name": "新标签",
  "description": "标签描述",
  "color": "#FF5722"
}
```

### 获取标签详情

```http
GET /api/tags/{tag_id}
```

### 更新标签

```http
PUT /api/tags/{tag_id}
Content-Type: application/json

{
  "name": "更新的标签",
  "color": "#2196F3"
}
```

### 删除标签

```http
DELETE /api/tags/{tag_id}
```

### 获取标签照片

```http
GET /api/tags/{tag_id}/photos?page=1&limit=20
```

### 批量添加标签

```http
POST /api/tags/batch
Content-Type: application/json

{
  "photo_ids": [1, 2, 3],
  "tag_names": ["风景", "旅行"]
}
```

## 推荐系统API

### 获取个性化推荐

```http
GET /api/recommendations/personalized?limit=20&user_id=1
```

**响应**:
```json
{
  "success": true,
  "data": {
    "recommendations": [
      {
        "photo": {
          // 照片对象
        },
        "score": 0.95,
        "reasons": ["匹配搜索偏好: 风景", "高质量照片"]
      }
    ],
    "total": 20
  }
}
```

### 获取智能相册建议

```http
GET /api/recommendations/smart-albums
```

### 获取相似照片

```http
GET /api/recommendations/similar/{photo_id}?limit=10
```

### 获取趋势内容

```http
GET /api/recommendations/trending?days=7
```

### 提交反馈

```http
POST /api/recommendations/feedback
Content-Type: application/json

{
  "photo_id": 1,
  "action": "like",
  "context": "personalized_recommendation"
}
```

### 获取推荐统计

```http
GET /api/recommendations/stats
```

## 系统管理API

### 获取系统信息

```http
GET /api/system/info
```

**响应**:
```json
{
  "success": true,
  "data": {
    "version": "1.0.0",
    "uptime": 86400,
    "storage": {
      "total": 1073741824,
      "used": 536870912,
      "available": 536870912
    },
    "database": {
      "photos_count": 1000,
      "albums_count": 50,
      "persons_count": 20,
      "tags_count": 100
    },
    "ai_models": {
      "face_recognition": "loaded",
      "object_detection": "loaded",
      "scene_classification": "loaded"
    }
  }
}
```

### 获取系统统计

```http
GET /api/system/stats?period=7d
```

### 系统健康检查

```http
GET /api/system/health
```

### 清理缓存

```http
POST /api/system/cache/clear
```

### 重建索引

```http
POST /api/system/index/rebuild
```

### 导出数据

```http
POST /api/system/export
Content-Type: application/json

{
  "format": "json",
  "include_photos": false,
  "date_range": {
    "start": "2023-01-01",
    "end": "2023-12-31"
  }
}
```

## 上传API

### 单文件上传

```http
POST /api/upload/single
Content-Type: multipart/form-data

file: <photo_file>
description: <optional_description>
tags: <optional_tags_comma_separated>
```

### 批量上传

```http
POST /api/upload/batch
Content-Type: multipart/form-data

files[]: <photo_file_1>
files[]: <photo_file_2>
files[]: <photo_file_3>
```

### 获取上传进度

```http
GET /api/upload/progress/{upload_id}
```

### 取消上传

```http
DELETE /api/upload/{upload_id}
```

## SDK示例

### Python SDK

```python
import requests
import json

class PhotoManagementAPI:
    def __init__(self, base_url, token):
        self.base_url = base_url
        self.headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
    
    def get_photos(self, page=1, limit=20, **kwargs):
        params = {'page': page, 'limit': limit, **kwargs}
        response = requests.get(
            f'{self.base_url}/api/photos',
            headers=self.headers,
            params=params
        )
        return response.json()
    
    def upload_photo(self, file_path, description=None):
        files = {'file': open(file_path, 'rb')}
        data = {}
        if description:
            data['description'] = description
        
        headers = {'Authorization': self.headers['Authorization']}
        response = requests.post(
            f'{self.base_url}/api/upload/single',
            headers=headers,
            files=files,
            data=data
        )
        return response.json()
    
    def search_photos(self, query, search_type='text'):
        params = {'q': query, 'type': search_type}
        response = requests.get(
            f'{self.base_url}/api/search',
            headers=self.headers,
            params=params
        )
        return response.json()

# 使用示例
api = PhotoManagementAPI('http://localhost:5000', 'your_jwt_token')

# 获取照片列表
photos = api.get_photos(page=1, limit=10)
print(f"找到 {photos['data']['pagination']['total']} 张照片")

# 上传照片
result = api.upload_photo('/path/to/photo.jpg', '美丽的风景')
if result['success']:
    print(f"照片上传成功，ID: {result['data']['id']}")

# 搜索照片
search_results = api.search_photos('风景')
print(f"搜索到 {len(search_results['data']['items'])} 张相关照片")
```

### JavaScript SDK

```javascript
class PhotoManagementAPI {
    constructor(baseUrl, token) {
        this.baseUrl = baseUrl;
        this.headers = {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
        };
    }

    async getPhotos(page = 1, limit = 20, options = {}) {
        const params = new URLSearchParams({
            page,
            limit,
            ...options
        });
        
        const response = await fetch(
            `${this.baseUrl}/api/photos?${params}`,
            { headers: this.headers }
        );
        
        return await response.json();
    }

    async uploadPhoto(file, description = null) {
        const formData = new FormData();
        formData.append('file', file);
        if (description) {
            formData.append('description', description);
        }

        const headers = {
            'Authorization': this.headers['Authorization']
        };

        const response = await fetch(
            `${this.baseUrl}/api/upload/single`,
            {
                method: 'POST',
                headers,
                body: formData
            }
        );

        return await response.json();
    }

    async searchPhotos(query, type = 'text') {
        const params = new URLSearchParams({ q: query, type });
        
        const response = await fetch(
            `${this.baseUrl}/api/search?${params}`,
            { headers: this.headers }
        );
        
        return await response.json();
    }
}

// 使用示例
const api = new PhotoManagementAPI('http://localhost:5000', 'your_jwt_token');

// 获取照片列表
api.getPhotos(1, 10).then(photos => {
    console.log(`找到 ${photos.data.pagination.total} 张照片`);
});

// 上传照片
const fileInput = document.getElementById('file-input');
const file = fileInput.files[0];
api.uploadPhoto(file, '美丽的风景').then(result => {
    if (result.success) {
        console.log(`照片上传成功，ID: ${result.data.id}`);
    }
});

// 搜索照片
api.searchPhotos('风景').then(results => {
    console.log(`搜索到 ${results.data.items.length} 张相关照片`);
});
```

### cURL 示例

```bash
# 获取照片列表
curl -X GET "http://localhost:5000/api/photos?page=1&limit=10" \
  -H "Authorization: Bearer your_jwt_token"

# 上传照片
curl -X POST "http://localhost:5000/api/upload/single" \
  -H "Authorization: Bearer your_jwt_token" \
  -F "file=@/path/to/photo.jpg" \
  -F "description=美丽的风景"

# 搜索照片
curl -X GET "http://localhost:5000/api/search?q=风景&type=text" \
  -H "Authorization: Bearer your_jwt_token"

# 创建相册
curl -X POST "http://localhost:5000/api/albums" \
  -H "Authorization: Bearer your_jwt_token" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "我的相册",
    "description": "相册描述",
    "type": "manual"
  }'
```

## 速率限制

为了保护系统资源，API实施了速率限制:

- **一般API**: 每分钟100次请求
- **搜索API**: 每分钟50次请求
- **上传API**: 每分钟10次请求
- **AI处理API**: 每分钟20次请求

超出限制时，API将返回HTTP 429状态码。

## 版本控制

API支持版本控制，可以通过以下方式指定版本:

1. **URL路径**: `/api/v1/photos`
2. **请求头**: `Accept: application/vnd.api+json;version=1`
3. **查询参数**: `/api/photos?version=1`

当前版本: `v1`

## 更新日志

### v1.0.0 (2024-01-01)
- 初始版本发布
- 支持基础照片管理功能
- 实现AI分析和推荐系统
- 提供完整的REST API

---

*最后更新: 2024年1月*