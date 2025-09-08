# AI智能照片管理系统 - 前端应用

基于React和Material-UI构建的现代化照片管理前端应用，集成了AI智能分析功能。

## 功能特性

### 📸 照片管理
- 批量照片上传（支持拖拽）
- 多种视图模式（网格、列表、瀑布流）
- 照片预览和详情查看
- 照片编辑和标注
- 批量操作（删除、移动、标记）

### 🤖 AI智能功能
- 人脸识别和人物管理
- 物体检测和场景分析
- 智能标签自动生成
- 相似照片查找
- 智能分类和推荐

### 🔍 智能搜索
- 自然语言搜索
- 高级过滤器
- 相似图片搜索
- 搜索建议和历史
- 保存搜索条件

### 📱 用户体验
- 响应式设计，支持移动端
- 深色/浅色主题切换
- 多语言支持
- 无障碍访问支持
- 离线缓存功能

## 技术栈

- **框架**: React 18
- **UI库**: Material-UI (MUI) 5
- **路由**: React Router 6
- **状态管理**: React Context + useReducer
- **HTTP客户端**: Axios
- **日期处理**: date-fns
- **文件上传**: react-dropzone
- **通知**: react-toastify
- **虚拟滚动**: react-virtualized
- **构建工具**: Create React App

## 项目结构

```
frontend/
├── public/                 # 静态资源
│   ├── index.html         # HTML模板
│   ├── manifest.json      # PWA配置
│   └── favicon.ico        # 网站图标
├── src/                   # 源代码
│   ├── components/        # 可复用组件
│   │   ├── FilterPanel.js
│   │   ├── PhotoDetailDialog.js
│   │   ├── PhotoEditDialog.js
│   │   ├── PhotoUploadDialog.js
│   │   └── SearchBar.js
│   ├── contexts/          # React上下文
│   │   └── AppContext.js
│   ├── pages/             # 页面组件
│   │   ├── AlbumManagement.js
│   │   ├── PersonManagement.js
│   │   ├── PhotoLibrary.js
│   │   ├── Settings.js
│   │   └── SmartSearch.js
│   ├── services/          # API服务
│   │   └── api.js
│   ├── utils/             # 工具函数
│   ├── App.js             # 主应用组件
│   ├── index.js           # 应用入口
│   └── index.css          # 全局样式
├── package.json           # 项目配置
└── README.md             # 项目文档
```

## 快速开始

### 环境要求

- Node.js >= 16.0.0
- npm >= 8.0.0

### 安装依赖

```bash
cd frontend
npm install
```

### 开发模式

```bash
npm start
```

应用将在 http://localhost:3000 启动，支持热重载。

### 生产构建

```bash
npm run build
```

构建文件将输出到 `build/` 目录。

### 代码检查

```bash
# 检查代码规范
npm run lint

# 自动修复代码问题
npm run lint:fix

# 格式化代码
npm run format
```

### 运行测试

```bash
npm test
```

### 分析构建包大小

```bash
npm run analyze
```

## 配置说明

### 环境变量

在项目根目录创建 `.env` 文件：

```env
# API服务器地址
REACT_APP_API_BASE_URL=http://localhost:8000

# 应用标题
REACT_APP_TITLE=AI智能照片管理系统

# 启用调试模式
REACT_APP_DEBUG=true

# 上传文件大小限制 (MB)
REACT_APP_MAX_FILE_SIZE=100

# 支持的文件格式
REACT_APP_SUPPORTED_FORMATS=jpg,jpeg,png,gif,bmp,tiff,webp
```

### 代理配置

开发环境下，API请求会自动代理到后端服务器（配置在 `package.json` 中）：

```json
{
  "proxy": "http://localhost:8000"
}
```

## 组件说明

### 核心组件

#### AppContext
全局状态管理，包含：
- 用户信息
- 应用设置
- 通知系统
- 加载状态

#### PhotoLibrary
照片库主页面，功能包括：
- 照片网格显示
- 搜索和过滤
- 批量操作
- 视图模式切换

#### SmartSearch
智能搜索页面，支持：
- 自然语言搜索
- 高级过滤器
- 相似图片搜索
- 搜索历史管理

#### PersonManagement
人物管理页面，功能：
- 人物识别结果
- 人物信息编辑
- 人物照片查看
- 人物合并操作

### 通用组件

#### PhotoUploadDialog
照片上传对话框，支持：
- 拖拽上传
- 批量选择
- 上传进度显示
- 文件格式验证

#### SearchBar
搜索栏组件，包含：
- 实时搜索建议
- 搜索历史
- 热门搜索
- 高级搜索入口

## API集成

### 服务模块

所有API调用都通过 `services/api.js` 模块进行，包含：

- `photoAPI` - 照片相关接口
- `uploadAPI` - 文件上传接口
- `searchAPI` - 搜索相关接口
- `personAPI` - 人物管理接口
- `albumAPI` - 相册管理接口
- `tagAPI` - 标签管理接口
- `systemAPI` - 系统管理接口
- `configAPI` - 配置管理接口

### 请求拦截器

自动处理：
- 认证token添加
- 请求超时设置
- 错误状态码处理
- 加载状态管理

## 性能优化

### 代码分割
- 路由级别的懒加载
- 组件级别的动态导入
- 第三方库按需加载

### 图片优化
- 缩略图预加载
- 图片懒加载
- 虚拟滚动
- 图片压缩

### 缓存策略
- API响应缓存
- 静态资源缓存
- Service Worker缓存

## 浏览器支持

- Chrome >= 88
- Firefox >= 85
- Safari >= 14
- Edge >= 88

## 开发指南

### 代码规范

- 使用ESLint进行代码检查
- 使用Prettier进行代码格式化
- 遵循React Hooks最佳实践
- 组件命名使用PascalCase
- 文件命名使用camelCase

### 提交规范

使用约定式提交格式：

```
type(scope): description

[optional body]

[optional footer]
```

类型说明：
- `feat`: 新功能
- `fix`: 修复bug
- `docs`: 文档更新
- `style`: 代码格式调整
- `refactor`: 代码重构
- `test`: 测试相关
- `chore`: 构建过程或辅助工具的变动

### 组件开发

1. 使用函数组件和Hooks
2. 合理使用useCallback和useMemo优化性能
3. 组件props使用PropTypes或TypeScript定义
4. 编写单元测试
5. 添加JSDoc注释

## 部署

### 静态部署

构建后的文件可以部署到任何静态文件服务器：

```bash
npm run build
# 将build目录内容部署到服务器
```

### Docker部署

```dockerfile
FROM node:16-alpine as builder
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/build /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### 环境配置

生产环境需要配置：
- API服务器地址
- CDN资源路径
- 错误监控服务
- 性能监控服务

## 故障排除

### 常见问题

1. **依赖安装失败**
   ```bash
   rm -rf node_modules package-lock.json
   npm install
   ```

2. **端口占用**
   ```bash
   # 修改启动端口
   PORT=3001 npm start
   ```

3. **API请求失败**
   - 检查后端服务是否启动
   - 确认API地址配置正确
   - 查看浏览器网络面板

4. **构建失败**
   - 检查代码语法错误
   - 确认所有依赖已安装
   - 清理缓存重新构建

### 调试技巧

1. 使用React Developer Tools
2. 启用Redux DevTools（如果使用Redux）
3. 使用浏览器Performance面板分析性能
4. 使用Network面板监控API请求

## 贡献指南

1. Fork项目
2. 创建功能分支
3. 提交代码
4. 创建Pull Request

## 许可证

MIT License

## 联系方式

- 项目地址: https://github.com/your-org/ai-photo-manager
- 问题反馈: https://github.com/your-org/ai-photo-manager/issues
- 邮箱: support@example.com