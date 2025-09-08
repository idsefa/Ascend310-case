import React, { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Box,
  Grid,
  Card,
  CardMedia,
  CardContent,
  Typography,
  IconButton,
  Checkbox,
  Fab,
  Menu,
  MenuItem,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  TextField,
  FormControl,
  InputLabel,
  Select,
  Chip,
  Stack,
  Pagination,
  CircularProgress,
  Alert,
  Tooltip,
  SpeedDial,
  SpeedDialAction,
  SpeedDialIcon,
} from '@mui/material';
import {
  PhotoLibrary as PhotoLibraryIcon,
  CloudUpload,
  Delete,
  Edit,
  Share,
  Download,
  Favorite,
  FavoriteBorder,
  MoreVert,
  ViewModule,
  ViewList,
  FilterList,
  Sort,
  Search,
  Add,
  Folder,
  PhotoCamera,
  Collections,
} from '@mui/icons-material';
import { useApp } from '../contexts/AppContext';
import { photoAPI, uploadAPI } from '../services/api';
import PhotoUploadDialog from '../components/PhotoUploadDialog';
import PhotoDetailDialog from '../components/PhotoDetailDialog';
import PhotoEditDialog from '../components/PhotoEditDialog';
import SearchBar from '../components/SearchBar';
import FilterPanel from '../components/FilterPanel';

const PhotoLibrary = () => {
  const { actions, settings, isLoading } = useApp();
  
  // 状态管理
  const [photos, setPhotos] = useState([]);
  const [selectedPhotos, setSelectedPhotos] = useState(new Set());
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalPhotos, setTotalPhotos] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  
  // 视图和排序状态
  const [viewMode, setViewMode] = useState(settings.gridSize || 'medium');
  const [sortBy, setSortBy] = useState(settings.sortBy || 'date');
  const [sortOrder, setSortOrder] = useState(settings.sortOrder || 'desc');
  const [searchQuery, setSearchQuery] = useState('');
  const [filters, setFilters] = useState({});
  
  // 对话框状态
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [detailDialogOpen, setDetailDialogOpen] = useState(false);
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [filterPanelOpen, setFilterPanelOpen] = useState(false);
  const [selectedPhoto, setSelectedPhoto] = useState(null);
  
  // 菜单状态
  const [anchorEl, setAnchorEl] = useState(null);
  const [menuPhoto, setMenuPhoto] = useState(null);
  
  // SpeedDial状态
  const [speedDialOpen, setSpeedDialOpen] = useState(false);

  // 获取照片列表
  const fetchPhotos = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      
      const params = {
        page: currentPage,
        per_page: getPhotosPerPage(),
        sort_by: sortBy,
        sort_order: sortOrder,
        search: searchQuery,
        ...filters,
      };
      
      const response = await photoAPI.getPhotos(params);
      const { data } = response.data;
      
      setPhotos(data.photos || []);
      setTotalPages(data.total_pages || 1);
      setTotalPhotos(data.total || 0);
      
    } catch (error) {
      console.error('Failed to fetch photos:', error);
      setError('获取照片列表失败');
      actions.showError('获取照片列表失败');
    } finally {
      setLoading(false);
    }
  }, [currentPage, sortBy, sortOrder, searchQuery, filters, actions]);

  // 根据视图模式计算每页照片数量
  const getPhotosPerPage = () => {
    switch (viewMode) {
      case 'small': return 50;
      case 'medium': return 30;
      case 'large': return 20;
      case 'list': return 25;
      default: return 30;
    }
  };

  // 获取网格列数
  const getGridColumns = () => {
    switch (viewMode) {
      case 'small': return { xs: 3, sm: 4, md: 6, lg: 8, xl: 10 };
      case 'medium': return { xs: 2, sm: 3, md: 4, lg: 6, xl: 8 };
      case 'large': return { xs: 1, sm: 2, md: 3, lg: 4, xl: 6 };
      case 'list': return { xs: 1 };
      default: return { xs: 2, sm: 3, md: 4, lg: 6, xl: 8 };
    }
  };

  // 初始加载
  useEffect(() => {
    fetchPhotos();
  }, [fetchPhotos]);

  // 处理照片选择
  const handlePhotoSelect = (photoId, selected) => {
    const newSelected = new Set(selectedPhotos);
    if (selected) {
      newSelected.add(photoId);
    } else {
      newSelected.delete(photoId);
    }
    setSelectedPhotos(newSelected);
  };

  // 全选/取消全选
  const handleSelectAll = () => {
    if (selectedPhotos.size === photos.length) {
      setSelectedPhotos(new Set());
    } else {
      setSelectedPhotos(new Set(photos.map(photo => photo.id)));
    }
  };

  // 处理照片点击
  const handlePhotoClick = (photo) => {
    setSelectedPhoto(photo);
    setDetailDialogOpen(true);
  };

  // 处理菜单打开
  const handleMenuOpen = (event, photo) => {
    event.stopPropagation();
    setAnchorEl(event.currentTarget);
    setMenuPhoto(photo);
  };

  // 处理菜单关闭
  const handleMenuClose = () => {
    setAnchorEl(null);
    setMenuPhoto(null);
  };

  // 处理照片编辑
  const handleEditPhoto = (photo) => {
    setSelectedPhoto(photo);
    setEditDialogOpen(true);
    handleMenuClose();
  };

  // 处理照片删除
  const handleDeletePhoto = async (photo) => {
    try {
      await photoAPI.deletePhoto(photo.id);
      actions.showSuccess('照片删除成功');
      fetchPhotos();
    } catch (error) {
      console.error('Failed to delete photo:', error);
      actions.showError('删除照片失败');
    }
    handleMenuClose();
  };

  // 处理批量删除
  const handleBatchDelete = async () => {
    if (selectedPhotos.size === 0) return;
    
    try {
      await photoAPI.deletePhotos(Array.from(selectedPhotos));
      actions.showSuccess(`成功删除 ${selectedPhotos.size} 张照片`);
      setSelectedPhotos(new Set());
      fetchPhotos();
    } catch (error) {
      console.error('Failed to delete photos:', error);
      actions.showError('批量删除失败');
    }
  };

  // 处理搜索
  const handleSearch = (query) => {
    setSearchQuery(query);
    setCurrentPage(1);
  };

  // 处理过滤器变化
  const handleFilterChange = (newFilters) => {
    setFilters(newFilters);
    setCurrentPage(1);
  };

  // 处理排序变化
  const handleSortChange = (newSortBy, newSortOrder) => {
    setSortBy(newSortBy);
    setSortOrder(newSortOrder);
    setCurrentPage(1);
    
    // 保存到设置
    actions.updateSettings({
      sortBy: newSortBy,
      sortOrder: newSortOrder,
    });
  };

  // 处理视图模式变化
  const handleViewModeChange = (newViewMode) => {
    setViewMode(newViewMode);
    setCurrentPage(1);
    
    // 保存到设置
    actions.updateSettings({
      gridSize: newViewMode,
    });
  };

  // SpeedDial操作
  const speedDialActions = [
    {
      icon: <CloudUpload />,
      name: '上传照片',
      onClick: () => setUploadDialogOpen(true),
    },
    {
      icon: <Folder />,
      name: '导入文件夹',
      onClick: () => {
        // TODO: 实现文件夹导入
        actions.showInfo('文件夹导入功能开发中');
      },
    },
    {
      icon: <PhotoCamera />,
      name: '拍照上传',
      onClick: () => {
        // TODO: 实现相机拍照
        actions.showInfo('相机拍照功能开发中');
      },
    },
    {
      icon: <Collections />,
      name: '创建相册',
      onClick: () => {
        // TODO: 实现创建相册
        actions.showInfo('创建相册功能开发中');
      },
    },
  ];

  // 渲染照片卡片
  const renderPhotoCard = (photo) => {
    const isSelected = selectedPhotos.has(photo.id);
    const thumbnailUrl = photoAPI.getThumbnail(photo.id, viewMode);
    
    if (viewMode === 'list') {
      return (
        <Card
          key={photo.id}
          sx={{
            display: 'flex',
            mb: 1,
            cursor: 'pointer',
            border: isSelected ? 2 : 0,
            borderColor: 'primary.main',
            '&:hover': {
              boxShadow: 4,
            },
          }}
          onClick={() => handlePhotoClick(photo)}
        >
          <Box sx={{ position: 'relative' }}>
            <CardMedia
              component="img"
              sx={{ width: 120, height: 80, objectFit: 'cover' }}
              image={thumbnailUrl}
              alt={photo.filename}
            />
            <Checkbox
              checked={isSelected}
              onChange={(e) => {
                e.stopPropagation();
                handlePhotoSelect(photo.id, e.target.checked);
              }}
              sx={{
                position: 'absolute',
                top: 4,
                left: 4,
                bgcolor: 'rgba(255, 255, 255, 0.8)',
                '&:hover': {
                  bgcolor: 'rgba(255, 255, 255, 0.9)',
                },
              }}
            />
          </Box>
          <CardContent sx={{ flex: 1, py: 1 }}>
            <Typography variant="subtitle1" noWrap>
              {photo.filename}
            </Typography>
            <Typography variant="body2" color="text.secondary" noWrap>
              {new Date(photo.created_at).toLocaleDateString()}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {photo.width} × {photo.height} • {(photo.file_size / 1024 / 1024).toFixed(1)} MB
            </Typography>
            {photo.tags && photo.tags.length > 0 && (
              <Stack direction="row" spacing={0.5} sx={{ mt: 0.5 }}>
                {photo.tags.slice(0, 3).map((tag) => (
                  <Chip
                    key={tag.id}
                    label={tag.name}
                    size="small"
                    variant="outlined"
                  />
                ))}
                {photo.tags.length > 3 && (
                  <Chip
                    label={`+${photo.tags.length - 3}`}
                    size="small"
                    variant="outlined"
                  />
                )}
              </Stack>
            )}
          </CardContent>
          <Box sx={{ display: 'flex', alignItems: 'center', pr: 1 }}>
            <IconButton
              onClick={(e) => handleMenuOpen(e, photo)}
              size="small"
            >
              <MoreVert />
            </IconButton>
          </Box>
        </Card>
      );
    }
    
    return (
      <Grid item {...getGridColumns()} key={photo.id}>
        <Card
          sx={{
            position: 'relative',
            cursor: 'pointer',
            border: isSelected ? 2 : 0,
            borderColor: 'primary.main',
            '&:hover': {
              boxShadow: 4,
              '& .photo-overlay': {
                opacity: 1,
              },
            },
          }}
          onClick={() => handlePhotoClick(photo)}
        >
          <CardMedia
            component="img"
            sx={{
              aspectRatio: '1',
              objectFit: 'cover',
            }}
            image={thumbnailUrl}
            alt={photo.filename}
          />
          
          {/* 选择框 */}
          <Checkbox
            checked={isSelected}
            onChange={(e) => {
              e.stopPropagation();
              handlePhotoSelect(photo.id, e.target.checked);
            }}
            sx={{
              position: 'absolute',
              top: 8,
              left: 8,
              bgcolor: 'rgba(255, 255, 255, 0.8)',
              '&:hover': {
                bgcolor: 'rgba(255, 255, 255, 0.9)',
              },
            }}
          />
          
          {/* 悬浮操作栏 */}
          <Box
            className="photo-overlay"
            sx={{
              position: 'absolute',
              top: 0,
              right: 0,
              bottom: 0,
              left: 0,
              bgcolor: 'rgba(0, 0, 0, 0.3)',
              opacity: 0,
              transition: 'opacity 0.2s',
              display: 'flex',
              alignItems: 'flex-end',
              justifyContent: 'space-between',
              p: 1,
            }}
          >
            <Box>
              {viewMode !== 'small' && (
                <Typography
                  variant="caption"
                  sx={{
                    color: 'white',
                    bgcolor: 'rgba(0, 0, 0, 0.6)',
                    px: 1,
                    py: 0.5,
                    borderRadius: 1,
                  }}
                >
                  {photo.filename}
                </Typography>
              )}
            </Box>
            <IconButton
              size="small"
              onClick={(e) => handleMenuOpen(e, photo)}
              sx={{ color: 'white' }}
            >
              <MoreVert />
            </IconButton>
          </Box>
        </Card>
      </Grid>
    );
  };

  return (
    <Box sx={{ p: 3 }}>
      {/* 顶部工具栏 */}
      <Box sx={{ mb: 3 }}>
        <Stack direction="row" spacing={2} alignItems="center" sx={{ mb: 2 }}>
          <SearchBar
            value={searchQuery}
            onChange={handleSearch}
            placeholder="搜索照片..."
            sx={{ flex: 1 }}
          />
          
          <Tooltip title="过滤器">
            <IconButton
              onClick={() => setFilterPanelOpen(true)}
              color={Object.keys(filters).length > 0 ? 'primary' : 'default'}
            >
              <FilterList />
            </IconButton>
          </Tooltip>
          
          <FormControl size="small" sx={{ minWidth: 120 }}>
            <InputLabel>排序</InputLabel>
            <Select
              value={`${sortBy}_${sortOrder}`}
              label="排序"
              onChange={(e) => {
                const [newSortBy, newSortOrder] = e.target.value.split('_');
                handleSortChange(newSortBy, newSortOrder);
              }}
            >
              <MenuItem value="date_desc">最新优先</MenuItem>
              <MenuItem value="date_asc">最旧优先</MenuItem>
              <MenuItem value="name_asc">名称 A-Z</MenuItem>
              <MenuItem value="name_desc">名称 Z-A</MenuItem>
              <MenuItem value="size_desc">大小降序</MenuItem>
              <MenuItem value="size_asc">大小升序</MenuItem>
            </Select>
          </FormControl>
          
          <FormControl size="small" sx={{ minWidth: 100 }}>
            <InputLabel>视图</InputLabel>
            <Select
              value={viewMode}
              label="视图"
              onChange={(e) => handleViewModeChange(e.target.value)}
            >
              <MenuItem value="small">小图</MenuItem>
              <MenuItem value="medium">中图</MenuItem>
              <MenuItem value="large">大图</MenuItem>
              <MenuItem value="list">列表</MenuItem>
            </Select>
          </FormControl>
        </Stack>
        
        {/* 批量操作栏 */}
        {selectedPhotos.size > 0 && (
          <Box
            sx={{
              bgcolor: 'primary.light',
              color: 'primary.contrastText',
              p: 2,
              borderRadius: 1,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <Typography>
              已选择 {selectedPhotos.size} 张照片
            </Typography>
            <Stack direction="row" spacing={1}>
              <Button
                variant="outlined"
                size="small"
                onClick={handleSelectAll}
                sx={{ color: 'inherit', borderColor: 'inherit' }}
              >
                {selectedPhotos.size === photos.length ? '取消全选' : '全选'}
              </Button>
              <Button
                variant="outlined"
                size="small"
                startIcon={<Delete />}
                onClick={handleBatchDelete}
                sx={{ color: 'inherit', borderColor: 'inherit' }}
              >
                删除
              </Button>
            </Stack>
          </Box>
        )}
      </Box>

      {/* 照片网格 */}
      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      ) : photos.length === 0 ? (
        <Box sx={{ textAlign: 'center', py: 8 }}>
          <PhotoLibraryIcon sx={{ fontSize: 64, color: 'text.secondary', mb: 2 }} />
          <Typography variant="h6" color="text.secondary" gutterBottom>
            {searchQuery || Object.keys(filters).length > 0
              ? '没有找到匹配的照片'
              : '还没有照片'}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            {searchQuery || Object.keys(filters).length > 0
              ? '尝试调整搜索条件或过滤器'
              : '点击右下角的按钮开始上传照片'}
          </Typography>
          {!searchQuery && Object.keys(filters).length === 0 && (
            <Button
              variant="contained"
              startIcon={<CloudUpload />}
              onClick={() => setUploadDialogOpen(true)}
            >
              上传照片
            </Button>
          )}
        </Box>
      ) : (
        <>
          {viewMode === 'list' ? (
            <Box>
              {photos.map(renderPhotoCard)}
            </Box>
          ) : (
            <Grid container spacing={1}>
              {photos.map(renderPhotoCard)}
            </Grid>
          )}
          
          {/* 分页 */}
          {totalPages > 1 && (
            <Box sx={{ display: 'flex', justifyContent: 'center', mt: 4 }}>
              <Pagination
                count={totalPages}
                page={currentPage}
                onChange={(e, page) => setCurrentPage(page)}
                color="primary"
                showFirstButton
                showLastButton
              />
            </Box>
          )}
        </>
      )}

      {/* SpeedDial */}
      <SpeedDial
        ariaLabel="照片操作"
        sx={{ position: 'fixed', bottom: 24, right: 24 }}
        icon={<SpeedDialIcon />}
        open={speedDialOpen}
        onOpen={() => setSpeedDialOpen(true)}
        onClose={() => setSpeedDialOpen(false)}
      >
        {speedDialActions.map((action) => (
          <SpeedDialAction
            key={action.name}
            icon={action.icon}
            tooltipTitle={action.name}
            onClick={() => {
              action.onClick();
              setSpeedDialOpen(false);
            }}
          />
        ))}
      </SpeedDial>

      {/* 右键菜单 */}
      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={handleMenuClose}
      >
        <MenuItem onClick={() => handleEditPhoto(menuPhoto)}>
          <Edit sx={{ mr: 1 }} />
          编辑
        </MenuItem>
        <MenuItem onClick={() => {
          // TODO: 实现分享功能
          actions.showInfo('分享功能开发中');
          handleMenuClose();
        }}>
          <Share sx={{ mr: 1 }} />
          分享
        </MenuItem>
        <MenuItem onClick={() => {
          // TODO: 实现下载功能
          const link = document.createElement('a');
          link.href = photoAPI.getPhotoFile(menuPhoto.id);
          link.download = menuPhoto.filename;
          link.click();
          handleMenuClose();
        }}>
          <Download sx={{ mr: 1 }} />
          下载
        </MenuItem>
        <MenuItem onClick={() => handleDeletePhoto(menuPhoto)}>
          <Delete sx={{ mr: 1 }} />
          删除
        </MenuItem>
      </Menu>

      {/* 对话框 */}
      <PhotoUploadDialog
        open={uploadDialogOpen}
        onClose={() => setUploadDialogOpen(false)}
        onSuccess={() => {
          fetchPhotos();
          setUploadDialogOpen(false);
        }}
      />
      
      <PhotoDetailDialog
        open={detailDialogOpen}
        onClose={() => setDetailDialogOpen(false)}
        photo={selectedPhoto}
        onEdit={(photo) => {
          setSelectedPhoto(photo);
          setDetailDialogOpen(false);
          setEditDialogOpen(true);
        }}
        onDelete={(photo) => {
          handleDeletePhoto(photo);
          setDetailDialogOpen(false);
        }}
      />
      
      <PhotoEditDialog
        open={editDialogOpen}
        onClose={() => setEditDialogOpen(false)}
        photo={selectedPhoto}
        onSave={() => {
          fetchPhotos();
          setEditDialogOpen(false);
        }}
      />
      
      <FilterPanel
        open={filterPanelOpen}
        onClose={() => setFilterPanelOpen(false)}
        filters={filters}
        onChange={handleFilterChange}
      />
    </Box>
  );
};

export default PhotoLibrary;