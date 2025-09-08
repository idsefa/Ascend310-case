import React, { useState, useCallback, useRef } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Box,
  Typography,
  LinearProgress,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  ListItemSecondaryAction,
  IconButton,
  Alert,
  Chip,
  Stack,
  Divider,
  Paper,
} from '@mui/material';
import {
  CloudUpload,
  PhotoLibrary,
  Delete,
  CheckCircle,
  Error,
  Warning,
  Folder,
  Image,
} from '@mui/icons-material';
import { useDropzone } from 'react-dropzone';
import { useApp } from '../contexts/AppContext';
import { uploadAPI } from '../services/api';

const PhotoUploadDialog = ({ open, onClose, onSuccess }) => {
  const { actions } = useApp();
  
  // 状态管理
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({});
  const [uploadResults, setUploadResults] = useState({});
  const [completed, setCompleted] = useState(false);
  
  const fileInputRef = useRef(null);
  const folderInputRef = useRef(null);

  // 重置状态
  const resetState = () => {
    setFiles([]);
    setUploading(false);
    setUploadProgress({});
    setUploadResults({});
    setCompleted(false);
  };

  // 处理对话框关闭
  const handleClose = () => {
    if (!uploading) {
      resetState();
      onClose();
    }
  };

  // 验证文件类型
  const validateFile = (file) => {
    const allowedTypes = [
      'image/jpeg',
      'image/jpg',
      'image/png',
      'image/gif',
      'image/bmp',
      'image/webp',
      'image/tiff',
      'image/svg+xml',
    ];
    
    const maxSize = 50 * 1024 * 1024; // 50MB
    
    if (!allowedTypes.includes(file.type)) {
      return {
        valid: false,
        error: '不支持的文件类型',
      };
    }
    
    if (file.size > maxSize) {
      return {
        valid: false,
        error: '文件大小超过50MB限制',
      };
    }
    
    return { valid: true };
  };

  // 处理文件选择
  const handleFilesSelected = (selectedFiles) => {
    const validFiles = [];
    const invalidFiles = [];
    
    Array.from(selectedFiles).forEach((file) => {
      const validation = validateFile(file);
      if (validation.valid) {
        validFiles.push({
          file,
          id: `${file.name}_${file.size}_${file.lastModified}`,
          name: file.name,
          size: file.size,
          type: file.type,
          status: 'pending', // pending, uploading, success, error
          error: null,
        });
      } else {
        invalidFiles.push({
          name: file.name,
          error: validation.error,
        });
      }
    });
    
    if (invalidFiles.length > 0) {
      const errorMessage = invalidFiles
        .map(f => `${f.name}: ${f.error}`)
        .join('\n');
      actions.showError(`以下文件无法上传:\n${errorMessage}`);
    }
    
    setFiles(prev => [...prev, ...validFiles]);
  };

  // 拖拽上传配置
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: {
      'image/*': ['.jpeg', '.jpg', '.png', '.gif', '.bmp', '.webp', '.tiff', '.svg'],
    },
    multiple: true,
    onDrop: handleFilesSelected,
    disabled: uploading,
  });

  // 处理文件输入
  const handleFileInputChange = (event) => {
    const selectedFiles = event.target.files;
    if (selectedFiles && selectedFiles.length > 0) {
      handleFilesSelected(selectedFiles);
    }
    // 清空input值，允许重复选择同一文件
    event.target.value = '';
  };

  // 处理文件夹输入
  const handleFolderInputChange = (event) => {
    const selectedFiles = event.target.files;
    if (selectedFiles && selectedFiles.length > 0) {
      handleFilesSelected(selectedFiles);
    }
    // 清空input值
    event.target.value = '';
  };

  // 移除文件
  const removeFile = (fileId) => {
    setFiles(prev => prev.filter(f => f.id !== fileId));
    setUploadProgress(prev => {
      const newProgress = { ...prev };
      delete newProgress[fileId];
      return newProgress;
    });
    setUploadResults(prev => {
      const newResults = { ...prev };
      delete newResults[fileId];
      return newResults;
    });
  };

  // 上传单个文件
  const uploadFile = async (fileItem) => {
    try {
      // 更新文件状态
      setFiles(prev => prev.map(f => 
        f.id === fileItem.id ? { ...f, status: 'uploading' } : f
      ));
      
      // 上传文件
      const response = await uploadAPI.uploadPhoto(
        fileItem.file,
        (progress) => {
          setUploadProgress(prev => ({
            ...prev,
            [fileItem.id]: progress,
          }));
        }
      );
      
      // 上传成功
      setFiles(prev => prev.map(f => 
        f.id === fileItem.id ? { ...f, status: 'success' } : f
      ));
      
      setUploadResults(prev => ({
        ...prev,
        [fileItem.id]: {
          success: true,
          data: response.data.data,
        },
      }));
      
    } catch (error) {
      console.error('Upload failed:', error);
      
      // 上传失败
      setFiles(prev => prev.map(f => 
        f.id === fileItem.id ? { 
          ...f, 
          status: 'error',
          error: error.message || '上传失败',
        } : f
      ));
      
      setUploadResults(prev => ({
        ...prev,
        [fileItem.id]: {
          success: false,
          error: error.message || '上传失败',
        },
      }));
    }
  };

  // 开始上传
  const startUpload = async () => {
    if (files.length === 0) return;
    
    setUploading(true);
    
    try {
      // 并发上传，但限制并发数
      const concurrency = 3;
      const chunks = [];
      
      for (let i = 0; i < files.length; i += concurrency) {
        chunks.push(files.slice(i, i + concurrency));
      }
      
      for (const chunk of chunks) {
        await Promise.all(chunk.map(uploadFile));
      }
      
      setCompleted(true);
      
      // 统计结果
      const successCount = Object.values(uploadResults).filter(r => r.success).length;
      const errorCount = Object.values(uploadResults).filter(r => !r.success).length;
      
      if (successCount > 0) {
        actions.showSuccess(`成功上传 ${successCount} 张照片`);
        if (onSuccess) {
          onSuccess();
        }
      }
      
      if (errorCount > 0) {
        actions.showWarning(`${errorCount} 张照片上传失败`);
      }
      
    } catch (error) {
      console.error('Upload process failed:', error);
      actions.showError('上传过程中发生错误');
    } finally {
      setUploading(false);
    }
  };

  // 获取文件状态图标
  const getFileStatusIcon = (file) => {
    switch (file.status) {
      case 'uploading':
        return <LinearProgress variant="determinate" value={uploadProgress[file.id] || 0} />;
      case 'success':
        return <CheckCircle color="success" />;
      case 'error':
        return <Error color="error" />;
      default:
        return <Image color="action" />;
    }
  };

  // 获取文件状态颜色
  const getFileStatusColor = (file) => {
    switch (file.status) {
      case 'success':
        return 'success';
      case 'error':
        return 'error';
      case 'uploading':
        return 'primary';
      default:
        return 'default';
    }
  };

  // 格式化文件大小
  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  // 计算总体进度
  const getTotalProgress = () => {
    if (files.length === 0) return 0;
    
    const totalProgress = files.reduce((sum, file) => {
      if (file.status === 'success') return sum + 100;
      if (file.status === 'uploading') return sum + (uploadProgress[file.id] || 0);
      return sum;
    }, 0);
    
    return Math.round(totalProgress / files.length);
  };

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      maxWidth="md"
      fullWidth
      PaperProps={{
        sx: { minHeight: '60vh' },
      }}
    >
      <DialogTitle>
        <Stack direction="row" alignItems="center" spacing={1}>
          <CloudUpload />
          <Typography variant="h6">上传照片</Typography>
          {files.length > 0 && (
            <Chip
              label={`${files.length} 个文件`}
              size="small"
              color="primary"
            />
          )}
        </Stack>
      </DialogTitle>
      
      <DialogContent>
        {/* 上传区域 */}
        {!uploading && !completed && (
          <Paper
            {...getRootProps()}
            sx={{
              p: 4,
              mb: 3,
              border: '2px dashed',
              borderColor: isDragActive ? 'primary.main' : 'grey.300',
              bgcolor: isDragActive ? 'primary.light' : 'grey.50',
              cursor: 'pointer',
              textAlign: 'center',
              transition: 'all 0.2s',
              '&:hover': {
                borderColor: 'primary.main',
                bgcolor: 'primary.light',
              },
            }}
          >
            <input {...getInputProps()} />
            <CloudUpload sx={{ fontSize: 48, color: 'primary.main', mb: 2 }} />
            <Typography variant="h6" gutterBottom>
              {isDragActive ? '释放文件开始上传' : '拖拽照片到这里'}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              支持 JPEG、PNG、GIF、BMP、WebP、TIFF、SVG 格式，单个文件最大 50MB
            </Typography>
            
            <Stack direction="row" spacing={2} justifyContent="center">
              <Button
                variant="outlined"
                startIcon={<PhotoLibrary />}
                onClick={(e) => {
                  e.stopPropagation();
                  fileInputRef.current?.click();
                }}
              >
                选择文件
              </Button>
              <Button
                variant="outlined"
                startIcon={<Folder />}
                onClick={(e) => {
                  e.stopPropagation();
                  folderInputRef.current?.click();
                }}
              >
                选择文件夹
              </Button>
            </Stack>
            
            {/* 隐藏的文件输入 */}
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="image/*"
              style={{ display: 'none' }}
              onChange={handleFileInputChange}
            />
            <input
              ref={folderInputRef}
              type="file"
              webkitdirectory=""
              multiple
              accept="image/*"
              style={{ display: 'none' }}
              onChange={handleFolderInputChange}
            />
          </Paper>
        )}
        
        {/* 上传进度 */}
        {uploading && (
          <Box sx={{ mb: 3 }}>
            <Typography variant="subtitle1" gutterBottom>
              上传进度: {getTotalProgress()}%
            </Typography>
            <LinearProgress
              variant="determinate"
              value={getTotalProgress()}
              sx={{ height: 8, borderRadius: 4 }}
            />
          </Box>
        )}
        
        {/* 文件列表 */}
        {files.length > 0 && (
          <Box>
            <Typography variant="subtitle1" gutterBottom>
              文件列表
            </Typography>
            <List sx={{ maxHeight: 300, overflow: 'auto' }}>
              {files.map((file) => (
                <ListItem key={file.id} divider>
                  <ListItemIcon>
                    {getFileStatusIcon(file)}
                  </ListItemIcon>
                  <ListItemText
                    primary={
                      <Stack direction="row" alignItems="center" spacing={1}>
                        <Typography variant="body2" noWrap>
                          {file.name}
                        </Typography>
                        <Chip
                          label={file.status === 'uploading' 
                            ? `${uploadProgress[file.id] || 0}%` 
                            : file.status
                          }
                          size="small"
                          color={getFileStatusColor(file)}
                        />
                      </Stack>
                    }
                    secondary={
                      <Stack direction="row" alignItems="center" spacing={1}>
                        <Typography variant="caption">
                          {formatFileSize(file.size)}
                        </Typography>
                        {file.error && (
                          <Typography variant="caption" color="error">
                            {file.error}
                          </Typography>
                        )}
                      </Stack>
                    }
                  />
                  {!uploading && (
                    <ListItemSecondaryAction>
                      <IconButton
                        edge="end"
                        onClick={() => removeFile(file.id)}
                        size="small"
                      >
                        <Delete />
                      </IconButton>
                    </ListItemSecondaryAction>
                  )}
                </ListItem>
              ))}
            </List>
          </Box>
        )}
        
        {/* 完成提示 */}
        {completed && (
          <Alert severity="success" sx={{ mt: 2 }}>
            上传完成！您可以关闭此对话框查看上传的照片。
          </Alert>
        )}
      </DialogContent>
      
      <DialogActions>
        <Button onClick={handleClose} disabled={uploading}>
          {completed ? '关闭' : '取消'}
        </Button>
        {!completed && (
          <Button
            variant="contained"
            onClick={startUpload}
            disabled={files.length === 0 || uploading}
            startIcon={<CloudUpload />}
          >
            {uploading ? '上传中...' : `上传 ${files.length} 个文件`}
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
};

export default PhotoUploadDialog;