import React, { useState, useEffect } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Box,
  Typography,
  IconButton,
  Chip,
  Stack,
  Divider,
  Grid,
  Card,
  CardMedia,
  Avatar,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Tabs,
  Tab,
  Paper,
  Tooltip,
  CircularProgress,
  Alert,
} from '@mui/material';
import {
  Close,
  Edit,
  Delete,
  Download,
  Share,
  Favorite,
  FavoriteBorder,
  PhotoCamera,
  LocationOn,
  DateRange,
  AspectRatio,
  Storage,
  Palette,
  Person,
  LocalOffer,
  Visibility,
  ZoomIn,
  ZoomOut,
  RotateLeft,
  RotateRight,
  Fullscreen,
  Info,
  Timeline,
} from '@mui/icons-material';
import { photoAPI, searchAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';

const PhotoDetailDialog = ({ open, onClose, photo, onEdit, onDelete }) => {
  const { actions } = useApp();
  
  // 状态管理
  const [currentTab, setCurrentTab] = useState(0);
  const [similarPhotos, setSimilarPhotos] = useState([]);
  const [loading, setLoading] = useState(false);
  const [imageLoaded, setImageLoaded] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [isFavorite, setIsFavorite] = useState(false);

  // 重置状态
  const resetState = () => {
    setCurrentTab(0);
    setSimilarPhotos([]);
    setImageLoaded(false);
    setZoom(1);
    setRotation(0);
    setIsFavorite(false);
  };

  // 当照片变化时重置状态
  useEffect(() => {
    if (photo) {
      resetState();
      setIsFavorite(photo.is_favorite || false);
      if (currentTab === 2) {
        fetchSimilarPhotos();
      }
    }
  }, [photo]);

  // 获取相似照片
  const fetchSimilarPhotos = async () => {
    if (!photo) return;
    
    try {
      setLoading(true);
      const response = await searchAPI.findSimilarPhotos(photo.id, 12);
      setSimilarPhotos(response.data.data || []);
    } catch (error) {
      console.error('Failed to fetch similar photos:', error);
      actions.showError('获取相似照片失败');
    } finally {
      setLoading(false);
    }
  };

  // 处理标签页变化
  const handleTabChange = (event, newValue) => {
    setCurrentTab(newValue);
    if (newValue === 2 && similarPhotos.length === 0) {
      fetchSimilarPhotos();
    }
  };

  // 处理收藏
  const handleFavorite = async () => {
    try {
      await photoAPI.updatePhoto(photo.id, { is_favorite: !isFavorite });
      setIsFavorite(!isFavorite);
      actions.showSuccess(isFavorite ? '已取消收藏' : '已添加到收藏');
    } catch (error) {
      console.error('Failed to update favorite:', error);
      actions.showError('更新收藏状态失败');
    }
  };

  // 处理下载
  const handleDownload = () => {
    const link = document.createElement('a');
    link.href = photoAPI.getPhotoFile(photo.id);
    link.download = photo.filename;
    link.click();
  };

  // 处理分享
  const handleShare = async () => {
    if (navigator.share) {
      try {
        await navigator.share({
          title: photo.filename,
          text: `查看这张照片: ${photo.filename}`,
          url: window.location.href,
        });
      } catch (error) {
        console.error('Share failed:', error);
      }
    } else {
      // 复制链接到剪贴板
      try {
        await navigator.clipboard.writeText(window.location.href);
        actions.showSuccess('链接已复制到剪贴板');
      } catch (error) {
        actions.showError('分享失败');
      }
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

  // 格式化日期
  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleString('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  // 渲染基本信息
  const renderBasicInfo = () => {
    if (!photo) return null;
    
    return (
      <Stack spacing={2}>
        {/* 文件信息 */}
        <Paper sx={{ p: 2 }}>
          <Typography variant="h6" gutterBottom>
            <Info sx={{ mr: 1, verticalAlign: 'middle' }} />
            基本信息
          </Typography>
          <Grid container spacing={2}>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">文件名</Typography>
              <Typography variant="body1">{photo.filename}</Typography>
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">文件大小</Typography>
              <Typography variant="body1">{formatFileSize(photo.file_size)}</Typography>
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">尺寸</Typography>
              <Typography variant="body1">{photo.width} × {photo.height}</Typography>
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">格式</Typography>
              <Typography variant="body1">{photo.format?.toUpperCase()}</Typography>
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">创建时间</Typography>
              <Typography variant="body1">{formatDate(photo.created_at)}</Typography>
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">修改时间</Typography>
              <Typography variant="body1">{formatDate(photo.updated_at)}</Typography>
            </Grid>
          </Grid>
        </Paper>
        
        {/* 拍摄信息 */}
        {photo.exif && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <PhotoCamera sx={{ mr: 1, verticalAlign: 'middle' }} />
              拍摄信息
            </Typography>
            <Grid container spacing={2}>
              {photo.exif.camera_make && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">相机品牌</Typography>
                  <Typography variant="body1">{photo.exif.camera_make}</Typography>
                </Grid>
              )}
              {photo.exif.camera_model && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">相机型号</Typography>
                  <Typography variant="body1">{photo.exif.camera_model}</Typography>
                </Grid>
              )}
              {photo.exif.lens_model && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">镜头</Typography>
                  <Typography variant="body1">{photo.exif.lens_model}</Typography>
                </Grid>
              )}
              {photo.exif.focal_length && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">焦距</Typography>
                  <Typography variant="body1">{photo.exif.focal_length}mm</Typography>
                </Grid>
              )}
              {photo.exif.aperture && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">光圈</Typography>
                  <Typography variant="body1">f/{photo.exif.aperture}</Typography>
                </Grid>
              )}
              {photo.exif.shutter_speed && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">快门速度</Typography>
                  <Typography variant="body1">{photo.exif.shutter_speed}s</Typography>
                </Grid>
              )}
              {photo.exif.iso && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">ISO</Typography>
                  <Typography variant="body1">{photo.exif.iso}</Typography>
                </Grid>
              )}
              {photo.exif.flash && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">闪光灯</Typography>
                  <Typography variant="body1">{photo.exif.flash}</Typography>
                </Grid>
              )}
            </Grid>
          </Paper>
        )}
        
        {/* 位置信息 */}
        {photo.location && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <LocationOn sx={{ mr: 1, verticalAlign: 'middle' }} />
              位置信息
            </Typography>
            <Grid container spacing={2}>
              {photo.location.address && (
                <Grid item xs={12}>
                  <Typography variant="body2" color="text.secondary">地址</Typography>
                  <Typography variant="body1">{photo.location.address}</Typography>
                </Grid>
              )}
              {photo.location.city && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">城市</Typography>
                  <Typography variant="body1">{photo.location.city}</Typography>
                </Grid>
              )}
              {photo.location.country && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">国家</Typography>
                  <Typography variant="body1">{photo.location.country}</Typography>
                </Grid>
              )}
              {photo.location.latitude && photo.location.longitude && (
                <Grid item xs={12}>
                  <Typography variant="body2" color="text.secondary">坐标</Typography>
                  <Typography variant="body1">
                    {photo.location.latitude.toFixed(6)}, {photo.location.longitude.toFixed(6)}
                  </Typography>
                </Grid>
              )}
            </Grid>
          </Paper>
        )}
        
        {/* 标签 */}
        {photo.tags && photo.tags.length > 0 && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <LocalOffer sx={{ mr: 1, verticalAlign: 'middle' }} />
              标签
            </Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              {photo.tags.map((tag) => (
                <Chip
                  key={tag.id}
                  label={tag.name}
                  variant="outlined"
                  size="small"
                  sx={{ mb: 1 }}
                />
              ))}
            </Stack>
          </Paper>
        )}
        
        {/* 人物 */}
        {photo.faces && photo.faces.length > 0 && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <Person sx={{ mr: 1, verticalAlign: 'middle' }} />
              人物
            </Typography>
            <Stack direction="row" spacing={2} flexWrap="wrap">
              {photo.faces.map((face) => (
                <Box key={face.id} sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
                  <Avatar sx={{ width: 32, height: 32 }}>
                    {face.person?.name?.charAt(0) || '?'}
                  </Avatar>
                  <Typography variant="body2">
                    {face.person?.name || '未知人物'}
                  </Typography>
                </Box>
              ))}
            </Stack>
          </Paper>
        )}
      </Stack>
    );
  };

  // 渲染AI分析结果
  const renderAIAnalysis = () => {
    if (!photo) return null;
    
    return (
      <Stack spacing={2}>
        {/* 场景分析 */}
        {photo.scene_analysis && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <Visibility sx={{ mr: 1, verticalAlign: 'middle' }} />
              场景分析
            </Typography>
            <Grid container spacing={2}>
              {photo.scene_analysis.scene_type && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">场景类型</Typography>
                  <Typography variant="body1">{photo.scene_analysis.scene_type}</Typography>
                </Grid>
              )}
              {photo.scene_analysis.confidence && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">置信度</Typography>
                  <Typography variant="body1">{(photo.scene_analysis.confidence * 100).toFixed(1)}%</Typography>
                </Grid>
              )}
              {photo.scene_analysis.description && (
                <Grid item xs={12}>
                  <Typography variant="body2" color="text.secondary">描述</Typography>
                  <Typography variant="body1">{photo.scene_analysis.description}</Typography>
                </Grid>
              )}
            </Grid>
          </Paper>
        )}
        
        {/* 物体检测 */}
        {photo.objects && photo.objects.length > 0 && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <Timeline sx={{ mr: 1, verticalAlign: 'middle' }} />
              物体检测
            </Typography>
            <List dense>
              {photo.objects.map((object, index) => (
                <ListItem key={index}>
                  <ListItemText
                    primary={object.name}
                    secondary={`置信度: ${(object.confidence * 100).toFixed(1)}%`}
                  />
                </ListItem>
              ))}
            </List>
          </Paper>
        )}
        
        {/* 颜色分析 */}
        {photo.color_analysis && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <Palette sx={{ mr: 1, verticalAlign: 'middle' }} />
              颜色分析
            </Typography>
            <Grid container spacing={2}>
              {photo.color_analysis.dominant_colors && (
                <Grid item xs={12}>
                  <Typography variant="body2" color="text.secondary" gutterBottom>
                    主要颜色
                  </Typography>
                  <Stack direction="row" spacing={1}>
                    {photo.color_analysis.dominant_colors.map((color, index) => (
                      <Box
                        key={index}
                        sx={{
                          width: 32,
                          height: 32,
                          bgcolor: color,
                          border: '1px solid',
                          borderColor: 'divider',
                          borderRadius: 1,
                        }}
                        title={color}
                      />
                    ))}
                  </Stack>
                </Grid>
              )}
              {photo.color_analysis.brightness && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">亮度</Typography>
                  <Typography variant="body1">{(photo.color_analysis.brightness * 100).toFixed(1)}%</Typography>
                </Grid>
              )}
              {photo.color_analysis.contrast && (
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">对比度</Typography>
                  <Typography variant="body1">{(photo.color_analysis.contrast * 100).toFixed(1)}%</Typography>
                </Grid>
              )}
            </Grid>
          </Paper>
        )}
        
        {/* 处理状态 */}
        <Paper sx={{ p: 2 }}>
          <Typography variant="h6" gutterBottom>
            <Storage sx={{ mr: 1, verticalAlign: 'middle' }} />
            处理状态
          </Typography>
          <Grid container spacing={2}>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">处理状态</Typography>
              <Chip
                label={photo.is_processed ? '已处理' : '未处理'}
                color={photo.is_processed ? 'success' : 'warning'}
                size="small"
              />
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">人脸检测</Typography>
              <Chip
                label={photo.faces_detected ? '已完成' : '未完成'}
                color={photo.faces_detected ? 'success' : 'default'}
                size="small"
              />
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">物体检测</Typography>
              <Chip
                label={photo.objects_detected ? '已完成' : '未完成'}
                color={photo.objects_detected ? 'success' : 'default'}
                size="small"
              />
            </Grid>
            <Grid item xs={6}>
              <Typography variant="body2" color="text.secondary">场景分析</Typography>
              <Chip
                label={photo.scene_analyzed ? '已完成' : '未完成'}
                color={photo.scene_analyzed ? 'success' : 'default'}
                size="small"
              />
            </Grid>
          </Grid>
        </Paper>
      </Stack>
    );
  };

  // 渲染相似照片
  const renderSimilarPhotos = () => {
    if (loading) {
      return (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      );
    }
    
    if (similarPhotos.length === 0) {
      return (
        <Alert severity="info">
          没有找到相似的照片
        </Alert>
      );
    }
    
    return (
      <Grid container spacing={2}>
        {similarPhotos.map((similarPhoto) => (
          <Grid item xs={4} key={similarPhoto.id}>
            <Card
              sx={{
                cursor: 'pointer',
                '&:hover': {
                  boxShadow: 4,
                },
              }}
              onClick={() => {
                // TODO: 打开相似照片的详情
                actions.showInfo('点击查看相似照片详情');
              }}
            >
              <CardMedia
                component="img"
                sx={{
                  aspectRatio: '1',
                  objectFit: 'cover',
                }}
                image={photoAPI.getThumbnail(similarPhoto.id, 'small')}
                alt={similarPhoto.filename}
              />
              <Box sx={{ p: 1 }}>
                <Typography variant="caption" noWrap>
                  {similarPhoto.filename}
                </Typography>
                <Typography variant="caption" color="text.secondary" display="block">
                  相似度: {(similarPhoto.similarity * 100).toFixed(1)}%
                </Typography>
              </Box>
            </Card>
          </Grid>
        ))}
      </Grid>
    );
  };

  if (!photo) return null;

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="lg"
      fullWidth
      PaperProps={{
        sx: { height: '90vh' },
      }}
    >
      <DialogTitle>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <Typography variant="h6" noWrap sx={{ flex: 1, mr: 2 }}>
            {photo.filename}
          </Typography>
          <Stack direction="row" spacing={1}>
            <Tooltip title={isFavorite ? '取消收藏' : '添加收藏'}>
              <IconButton onClick={handleFavorite}>
                {isFavorite ? <Favorite color="error" /> : <FavoriteBorder />}
              </IconButton>
            </Tooltip>
            <Tooltip title="下载">
              <IconButton onClick={handleDownload}>
                <Download />
              </IconButton>
            </Tooltip>
            <Tooltip title="分享">
              <IconButton onClick={handleShare}>
                <Share />
              </IconButton>
            </Tooltip>
            <Tooltip title="编辑">
              <IconButton onClick={() => onEdit && onEdit(photo)}>
                <Edit />
              </IconButton>
            </Tooltip>
            <Tooltip title="删除">
              <IconButton onClick={() => onDelete && onDelete(photo)} color="error">
                <Delete />
              </IconButton>
            </Tooltip>
            <IconButton onClick={onClose}>
              <Close />
            </IconButton>
          </Stack>
        </Box>
      </DialogTitle>
      
      <DialogContent sx={{ p: 0 }}>
        <Grid container sx={{ height: '100%' }}>
          {/* 左侧图片预览 */}
          <Grid item xs={12} md={6} sx={{ position: 'relative', bgcolor: 'black' }}>
            <Box
              sx={{
                position: 'relative',
                width: '100%',
                height: '100%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                overflow: 'hidden',
              }}
            >
              <img
                src={photoAPI.getPhotoFile(photo.id)}
                alt={photo.filename}
                style={
                  {
                    maxWidth: '100%',
                    maxHeight: '100%',
                    transform: `scale(${zoom}) rotate(${rotation}deg)`,
                    transition: 'transform 0.2s',
                  }
                }
                onLoad={() => setImageLoaded(true)}
              />
              
              {!imageLoaded && (
                <CircularProgress
                  sx={{
                    position: 'absolute',
                    top: '50%',
                    left: '50%',
                    transform: 'translate(-50%, -50%)',
                  }}
                />
              )}
              
              {/* 图片控制工具栏 */}
              <Box
                sx={{
                  position: 'absolute',
                  bottom: 16,
                  left: '50%',
                  transform: 'translateX(-50%)',
                  bgcolor: 'rgba(0, 0, 0, 0.7)',
                  borderRadius: 2,
                  p: 1,
                }}
              >
                <Stack direction="row" spacing={1}>
                  <IconButton
                    size="small"
                    onClick={() => setZoom(Math.max(0.1, zoom - 0.1))}
                    sx={{ color: 'white' }}
                  >
                    <ZoomOut />
                  </IconButton>
                  <IconButton
                    size="small"
                    onClick={() => setZoom(Math.min(3, zoom + 0.1))}
                    sx={{ color: 'white' }}
                  >
                    <ZoomIn />
                  </IconButton>
                  <IconButton
                    size="small"
                    onClick={() => setRotation(rotation - 90)}
                    sx={{ color: 'white' }}
                  >
                    <RotateLeft />
                  </IconButton>
                  <IconButton
                    size="small"
                    onClick={() => setRotation(rotation + 90)}
                    sx={{ color: 'white' }}
                  >
                    <RotateRight />
                  </IconButton>
                  <IconButton
                    size="small"
                    onClick={() => {
                      setZoom(1);
                      setRotation(0);
                    }}
                    sx={{ color: 'white' }}
                  >
                    <AspectRatio />
                  </IconButton>
                </Stack>
              </Box>
            </Box>
          </Grid>
          
          {/* 右侧信息面板 */}
          <Grid item xs={12} md={6}>
            <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
              <Tabs
                value={currentTab}
                onChange={handleTabChange}
                sx={{ borderBottom: 1, borderColor: 'divider' }}
              >
                <Tab label="基本信息" />
                <Tab label="AI分析" />
                <Tab label="相似照片" />
              </Tabs>
              
              <Box sx={{ flex: 1, overflow: 'auto', p: 2 }}>
                {currentTab === 0 && renderBasicInfo()}
                {currentTab === 1 && renderAIAnalysis()}
                {currentTab === 2 && renderSimilarPhotos()}
              </Box>
            </Box>
          </Grid>
        </Grid>
      </DialogContent>
    </Dialog>
  );
};

export default PhotoDetailDialog;