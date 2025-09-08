import axios from 'axios';

// 创建axios实例
const api = axios.create({
  baseURL: process.env.REACT_APP_API_BASE_URL || 'http://localhost:5000/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    // 添加认证token（如果有）
    const token = localStorage.getItem('authToken');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    
    // 添加请求ID用于追踪
    config.headers['X-Request-ID'] = Date.now().toString();
    
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器
api.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    // 统一错误处理
    if (error.response) {
      // 服务器响应错误
      const { status, data } = error.response;
      
      switch (status) {
        case 401:
          // 未授权，清除token并跳转到登录页
          localStorage.removeItem('authToken');
          window.location.href = '/login';
          break;
        case 403:
          // 禁止访问
          console.error('Access forbidden:', data.message);
          break;
        case 404:
          // 资源不存在
          console.error('Resource not found:', data.message);
          break;
        case 500:
          // 服务器内部错误
          console.error('Server error:', data.message);
          break;
        default:
          console.error('API error:', data.message || error.message);
      }
      
      // 返回格式化的错误信息
      return Promise.reject({
        status,
        message: data.message || error.message,
        data: data.data,
      });
    } else if (error.request) {
      // 网络错误
      console.error('Network error:', error.message);
      return Promise.reject({
        status: 0,
        message: '网络连接失败，请检查网络设置',
        data: null,
      });
    } else {
      // 其他错误
      console.error('Request error:', error.message);
      return Promise.reject({
        status: -1,
        message: error.message,
        data: null,
      });
    }
  }
);

// 照片相关API
export const photoAPI = {
  // 获取照片列表
  getPhotos: (params = {}) => {
    return api.get('/photos', { params });
  },
  
  // 获取照片详情
  getPhoto: (id) => {
    return api.get(`/photos/${id}`);
  },
  
  // 更新照片信息
  updatePhoto: (id, data) => {
    return api.put(`/photos/${id}`, data);
  },
  
  // 删除照片
  deletePhoto: (id) => {
    return api.delete(`/photos/${id}`);
  },
  
  // 批量删除照片
  deletePhotos: (ids) => {
    return api.delete('/photos/batch', { data: { photo_ids: ids } });
  },
  
  // 获取照片文件
  getPhotoFile: (id, size = 'original') => {
    return `${api.defaults.baseURL}/photos/${id}/file?size=${size}`;
  },
  
  // 获取缩略图
  getThumbnail: (id, size = 'medium') => {
    return `${api.defaults.baseURL}/photos/${id}/thumbnail?size=${size}`;
  },
  
  // 手动处理照片
  processPhoto: (id) => {
    return api.post(`/photos/${id}/process`);
  },
  
  // 批量处理照片
  processPhotos: (ids) => {
    return api.post('/photos/batch/process', { photo_ids: ids });
  },
  
  // 获取未处理的照片
  getUnprocessedPhotos: () => {
    return api.get('/photos/unprocessed');
  },
  
  // 获取照片统计信息
  getPhotoStats: () => {
    return api.get('/photos/stats');
  },
};

// 上传相关API
export const uploadAPI = {
  // 单张照片上传
  uploadPhoto: (file, onProgress) => {
    const formData = new FormData();
    formData.append('file', file);
    
    return api.post('/upload/single', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress) {
          const progress = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          onProgress(progress);
        }
      },
    });
  },
  
  // 多张照片上传
  uploadPhotos: (files, onProgress) => {
    const formData = new FormData();
    files.forEach((file) => {
      formData.append('files', file);
    });
    
    return api.post('/upload/multiple', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress) {
          const progress = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          onProgress(progress);
        }
      },
    });
  },
  
  // 目录批量上传
  uploadDirectory: (path) => {
    return api.post('/upload/directory', { directory_path: path });
  },
  
  // 获取上传状态
  getUploadStatus: (uploadId) => {
    return api.get(`/upload/status/${uploadId}`);
  },
};

// 搜索相关API
export const searchAPI = {
  // 智能搜索
  searchPhotos: (query, filters = {}) => {
    return api.post('/search/photos', { query, filters });
  },
  
  // 获取搜索建议
  getSearchSuggestions: (query) => {
    return api.get('/search/suggestions', { params: { q: query } });
  },
  
  // 相似照片搜索
  findSimilarPhotos: (photoId, limit = 20) => {
    return api.get(`/search/similar/${photoId}`, { params: { limit } });
  },
  
  // 获取搜索历史
  getSearchHistory: () => {
    return api.get('/search/history');
  },
  
  // 删除搜索历史
  deleteSearchHistory: (id) => {
    return api.delete(`/search/history/${id}`);
  },
  
  // 清空搜索历史
  clearSearchHistory: () => {
    return api.delete('/search/history');
  },
  
  // 获取热门搜索
  getPopularSearches: () => {
    return api.get('/search/popular');
  },
  
  // 获取搜索过滤器选项
  getSearchFilters: () => {
    return api.get('/search/filters');
  },
  
  // 高级搜索
  advancedSearch: (criteria) => {
    return api.post('/search/advanced', criteria);
  },
};

// 人物相关API
export const personAPI = {
  // 获取人物列表
  getPersons: (params = {}) => {
    return api.get('/persons', { params });
  },
  
  // 获取人物详情
  getPerson: (id) => {
    return api.get(`/persons/${id}`);
  },
  
  // 更新人物信息
  updatePerson: (id, data) => {
    return api.put(`/persons/${id}`, data);
  },
  
  // 删除人物
  deletePerson: (id) => {
    return api.delete(`/persons/${id}`);
  },
  
  // 合并人物
  mergePersons: (sourceId, targetId) => {
    return api.post(`/persons/${targetId}/merge`, { source_person_id: sourceId });
  },
  
  // 获取人物的人脸
  getPersonFaces: (id) => {
    return api.get(`/persons/${id}/faces`);
  },
  
  // 获取人物的照片
  getPersonPhotos: (id, params = {}) => {
    return api.get(`/persons/${id}/photos`, { params });
  },
  
  // 获取未识别的人脸
  getUnknownFaces: () => {
    return api.get('/persons/unknown-faces');
  },
  
  // 分配人脸到人物
  assignFaceToPerson: (faceId, personId) => {
    return api.post(`/persons/${personId}/assign-face`, { face_id: faceId });
  },
  
  // 获取人物统计信息
  getPersonStats: () => {
    return api.get('/persons/stats');
  },
};

// 相册相关API
export const albumAPI = {
  // 获取相册列表
  getAlbums: (params = {}) => {
    return api.get('/albums', { params });
  },
  
  // 创建相册
  createAlbum: (data) => {
    return api.post('/albums', data);
  },
  
  // 获取相册详情
  getAlbum: (id) => {
    return api.get(`/albums/${id}`);
  },
  
  // 更新相册
  updateAlbum: (id, data) => {
    return api.put(`/albums/${id}`, data);
  },
  
  // 删除相册
  deleteAlbum: (id) => {
    return api.delete(`/albums/${id}`);
  },
  
  // 添加照片到相册
  addPhotosToAlbum: (id, photoIds) => {
    return api.post(`/albums/${id}/photos`, { photo_ids: photoIds });
  },
  
  // 从相册移除照片
  removePhotosFromAlbum: (id, photoIds) => {
    return api.delete(`/albums/${id}/photos`, { data: { photo_ids: photoIds } });
  },
  
  // 自动填充相册
  autoFillAlbum: (id) => {
    return api.post(`/albums/${id}/auto-fill`);
  },
  
  // 刷新相册
  refreshAlbum: (id) => {
    return api.post(`/albums/${id}/refresh`);
  },
  
  // 自动生成相册
  generateAlbums: (criteria) => {
    return api.post('/albums/generate', criteria);
  },
  
  // 获取相册统计信息
  getAlbumStats: () => {
    return api.get('/albums/stats');
  },
};

// 标签相关API
export const tagAPI = {
  // 获取标签列表
  getTags: (params = {}) => {
    return api.get('/tags', { params });
  },
  
  // 创建标签
  createTag: (data) => {
    return api.post('/tags', data);
  },
  
  // 获取标签详情
  getTag: (id) => {
    return api.get(`/tags/${id}`);
  },
  
  // 更新标签
  updateTag: (id, data) => {
    return api.put(`/tags/${id}`, data);
  },
  
  // 删除标签
  deleteTag: (id) => {
    return api.delete(`/tags/${id}`);
  },
  
  // 合并标签
  mergeTags: (sourceId, targetId) => {
    return api.post(`/tags/${targetId}/merge`, { source_tag_id: sourceId });
  },
  
  // 清理未使用的标签
  cleanupUnusedTags: () => {
    return api.delete('/tags/cleanup');
  },
  
  // 获取标签的照片
  getTagPhotos: (id, params = {}) => {
    return api.get(`/tags/${id}/photos`, { params });
  },
  
  // 添加标签到照片
  addTagsToPhoto: (photoId, tagIds) => {
    return api.post(`/photos/${photoId}/tags`, { tag_ids: tagIds });
  },
  
  // 从照片移除标签
  removeTagsFromPhoto: (photoId, tagIds) => {
    return api.delete(`/photos/${photoId}/tags`, { data: { tag_ids: tagIds } });
  },
  
  // 获取热门标签
  getPopularTags: (limit = 20) => {
    return api.get('/tags/popular', { params: { limit } });
  },
  
  // 获取标签建议
  getTagSuggestions: (query) => {
    return api.get('/tags/suggestions', { params: { q: query } });
  },
  
  // 获取标签统计信息
  getTagStats: () => {
    return api.get('/tags/stats');
  },
};

// 系统相关API
export const systemAPI = {
  // 获取系统状态
  getSystemStatus: () => {
    return api.get('/system/status');
  },
  
  // 获取系统配置
  getSystemConfig: () => {
    return api.get('/system/config');
  },
  
  // 更新系统配置
  updateSystemConfig: (config) => {
    return api.put('/system/config', config);
  },
  
  // 获取性能监控数据
  getPerformanceMetrics: () => {
    return api.get('/system/performance');
  },
  
  // 获取系统日志
  getSystemLogs: (params = {}) => {
    return api.get('/system/logs', { params });
  },
  
  // 清理系统
  cleanupSystem: () => {
    return api.post('/system/cleanup');
  },
  
  // 备份数据
  backupData: () => {
    return api.post('/system/backup');
  },
  
  // 健康检查
  healthCheck: () => {
    return api.get('/system/health');
  },
};

// 导出默认API实例
export default api;