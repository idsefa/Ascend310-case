import React, { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardMedia,
  CardContent,
  CardActions,
  Button,
  IconButton,
  Chip,
  Stack,
  TextField,
  InputAdornment,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  List,
  ListItem,
  ListItemText,
  ListItemSecondaryAction,
  Fab,
  Menu,
  MenuItem,
  Alert,
  CircularProgress,
  Paper,
  Divider,
  Tooltip,
  Badge,
  SpeedDial,
  SpeedDialAction,
  SpeedDialIcon,
  FormControl,
  InputLabel,
  Select,
  Pagination,
  Switch,
  FormControlLabel,
  Checkbox,
  ListItemIcon,
  Avatar,
  AvatarGroup,
} from '@mui/material';
import {
  Search,
  Add,
  Edit,
  Delete,
  PhotoLibrary,
  Collections,
  MoreVert,
  FilterList,
  Sort,
  ViewModule,
  ViewList,
  Refresh,
  Upload,
  Download,
  Settings,
  Share,
  Favorite,
  FavoriteBorder,
  Public,
  Lock,
  AutoAwesome,
  PlaylistAdd,
  Slideshow,
  GridView,
  CalendarToday,
  LocationOn,
  Person,
  Tag,
  Visibility,
  VisibilityOff,
} from '@mui/icons-material';
import { albumAPI, photoAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';

const AlbumManagement = () => {
  const { actions } = useApp();
  
  // 状态管理
  const [albums, setAlbums] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [viewMode, setViewMode] = useState('grid'); // 'grid' | 'list'
  const [sortBy, setSortBy] = useState('created_at'); // 'name' | 'photo_count' | 'created_at' | 'updated_at'
  const [sortOrder, setSortOrder] = useState('desc'); // 'asc' | 'desc'
  const [filterBy, setFilterBy] = useState('all'); // 'all' | 'manual' | 'auto' | 'favorite' | 'public' | 'private'
  
  // 分页
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const pageSize = 20;
  
  // 对话框状态
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [photosDialogOpen, setPhotosDialogOpen] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [addPhotosDialogOpen, setAddPhotosDialogOpen] = useState(false);
  
  // 选中的相册
  const [selectedAlbum, setSelectedAlbum] = useState(null);
  const [albumPhotos, setAlbumPhotos] = useState([]);
  const [availablePhotos, setAvailablePhotos] = useState([]);
  const [selectedPhotos, setSelectedPhotos] = useState([]);
  
  // 菜单状态
  const [anchorEl, setAnchorEl] = useState(null);
  const [menuAlbumId, setMenuAlbumId] = useState(null);
  
  // 表单数据
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    is_auto: false,
    is_favorite: false,
    is_public: false,
    auto_rules: {
      date_range: { start: '', end: '' },
      tags: [],
      persons: [],
      locations: [],
    },
  });

  // 加载相册列表
  const loadAlbums = async () => {
    try {
      setLoading(true);
      const params = {
        page,
        limit: pageSize,
        search: searchQuery,
        sort_by: sortBy,
        sort_order: sortOrder,
      };
      
      if (filterBy !== 'all') {
        switch (filterBy) {
          case 'manual':
            params.is_auto = false;
            break;
          case 'auto':
            params.is_auto = true;
            break;
          case 'favorite':
            params.is_favorite = true;
            break;
          case 'public':
            params.is_public = true;
            break;
          case 'private':
            params.is_public = false;
            break;
        }
      }
      
      const response = await albumAPI.getAlbums(params);
      const data = response.data;
      
      setAlbums(data.data || []);
      setTotalPages(Math.ceil((data.total || 0) / pageSize));
      setTotalCount(data.total || 0);
    } catch (error) {
      console.error('Failed to load albums:', error);
      actions.showError('加载相册列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 初始加载
  useEffect(() => {
    loadAlbums();
  }, [page, searchQuery, sortBy, sortOrder, filterBy]);

  // 处理搜索
  const handleSearch = (query) => {
    setSearchQuery(query);
    setPage(1);
  };

  // 处理排序
  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortBy(field);
      setSortOrder('asc');
    }
    setPage(1);
  };

  // 处理过滤
  const handleFilter = (filter) => {
    setFilterBy(filter);
    setPage(1);
  };

  // 处理菜单打开
  const handleMenuOpen = (event, albumId) => {
    setAnchorEl(event.currentTarget);
    setMenuAlbumId(albumId);
  };

  // 处理菜单关闭
  const handleMenuClose = () => {
    setAnchorEl(null);
    setMenuAlbumId(null);
  };

  // 处理创建相册
  const handleCreateAlbum = async () => {
    try {
      const response = await albumAPI.createAlbum(formData);
      actions.showSuccess('创建相册成功');
      setCreateDialogOpen(false);
      resetFormData();
      loadAlbums();
    } catch (error) {
      console.error('Failed to create album:', error);
      actions.showError('创建相册失败');
    }
  };

  // 处理编辑相册
  const handleEditAlbum = async () => {
    try {
      await albumAPI.updateAlbum(selectedAlbum.id, formData);
      actions.showSuccess('更新相册信息成功');
      setEditDialogOpen(false);
      setSelectedAlbum(null);
      loadAlbums();
    } catch (error) {
      console.error('Failed to update album:', error);
      actions.showError('更新相册信息失败');
    }
  };

  // 处理删除相册
  const handleDeleteAlbum = async () => {
    try {
      await albumAPI.deleteAlbum(selectedAlbum.id);
      actions.showSuccess('删除相册成功');
      setDeleteDialogOpen(false);
      setSelectedAlbum(null);
      loadAlbums();
    } catch (error) {
      console.error('Failed to delete album:', error);
      actions.showError('删除相册失败');
    }
  };

  // 处理收藏相册
  const handleToggleFavorite = async (album) => {
    try {
      await albumAPI.updateAlbum(album.id, { is_favorite: !album.is_favorite });
      actions.showSuccess(album.is_favorite ? '取消收藏成功' : '收藏成功');
      loadAlbums();
    } catch (error) {
      console.error('Failed to toggle favorite:', error);
      actions.showError('操作失败');
    }
  };

  // 加载相册照片
  const loadAlbumPhotos = async (albumId) => {
    try {
      const response = await albumAPI.getAlbumPhotos(albumId, { limit: 100 });
      setAlbumPhotos(response.data.data || []);
    } catch (error) {
      console.error('Failed to load album photos:', error);
      actions.showError('加载相册照片失败');
    }
  };

  // 加载可用照片
  const loadAvailablePhotos = async () => {
    try {
      const response = await photoAPI.getPhotos({ limit: 100 });
      setAvailablePhotos(response.data.data || []);
    } catch (error) {
      console.error('Failed to load available photos:', error);
      actions.showError('加载照片失败');
    }
  };

  // 添加照片到相册
  const handleAddPhotos = async () => {
    try {
      await albumAPI.addPhotos(selectedAlbum.id, selectedPhotos);
      actions.showSuccess('添加照片成功');
      setAddPhotosDialogOpen(false);
      setSelectedPhotos([]);
      loadAlbumPhotos(selectedAlbum.id);
    } catch (error) {
      console.error('Failed to add photos:', error);
      actions.showError('添加照片失败');
    }
  };

  // 重置表单数据
  const resetFormData = () => {
    setFormData({
      name: '',
      description: '',
      is_auto: false,
      is_favorite: false,
      is_public: false,
      auto_rules: {
        date_range: { start: '', end: '' },
        tags: [],
        persons: [],
        locations: [],
      },
    });
  };

  // 打开编辑对话框
  const openEditDialog = (album) => {
    setSelectedAlbum(album);
    setFormData({
      name: album.name || '',
      description: album.description || '',
      is_auto: album.is_auto || false,
      is_favorite: album.is_favorite || false,
      is_public: album.is_public || false,
      auto_rules: album.auto_rules || {
        date_range: { start: '', end: '' },
        tags: [],
        persons: [],
        locations: [],
      },
    });
    setEditDialogOpen(true);
    handleMenuClose();
  };

  // 打开照片对话框
  const openPhotosDialog = (album) => {
    setSelectedAlbum(album);
    loadAlbumPhotos(album.id);
    setPhotosDialogOpen(true);
    handleMenuClose();
  };

  // 打开添加照片对话框
  const openAddPhotosDialog = (album) => {
    setSelectedAlbum(album);
    loadAvailablePhotos();
    setAddPhotosDialogOpen(true);
    handleMenuClose();
  };

  // 打开删除对话框
  const openDeleteDialog = (album) => {
    setSelectedAlbum(album);
    setDeleteDialogOpen(true);
    handleMenuClose();
  };

  // 获取相册封面
  const getAlbumCover = (album) => {
    if (album.cover_photo_id) {
      return photoAPI.getThumbnail(album.cover_photo_id, 'medium');
    }
    return null;
  };

  // 渲染相册卡片
  const renderAlbumCard = (album) => (
    <Card
      key={album.id}
      sx={{
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        '&:hover': {
          boxShadow: 4,
        },
      }}
    >
      <Box sx={{ position: 'relative' }}>
        <CardMedia
          sx={{
            height: 200,
            bgcolor: 'grey.100',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          {getAlbumCover(album) ? (
            <img
              src={getAlbumCover(album)}
              alt={album.name}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
              }}
            />
          ) : (
            <Collections sx={{ fontSize: 64, color: 'grey.400' }} />
          )}
        </CardMedia>
        
        <IconButton
          sx={{
            position: 'absolute',
            top: 8,
            right: 8,
            bgcolor: 'rgba(255, 255, 255, 0.8)',
            '&:hover': {
              bgcolor: 'rgba(255, 255, 255, 0.9)',
            },
          }}
          onClick={(e) => handleMenuOpen(e, album.id)}
        >
          <MoreVert />
        </IconButton>
        
        <Stack
          direction="row"
          spacing={1}
          sx={{
            position: 'absolute',
            top: 8,
            left: 8,
          }}
        >
          {album.is_favorite && (
            <Chip
              icon={<Favorite />}
              label="收藏"
              color="error"
              size="small"
            />
          )}
          {album.is_auto && (
            <Chip
              icon={<AutoAwesome />}
              label="智能"
              color="primary"
              size="small"
            />
          )}
          {album.is_public ? (
            <Chip
              icon={<Public />}
              label="公开"
              color="success"
              size="small"
            />
          ) : (
            <Chip
              icon={<Lock />}
              label="私密"
              color="default"
              size="small"
            />
          )}
        </Stack>
      </Box>
      
      <CardContent sx={{ flex: 1 }}>
        <Typography variant="h6" noWrap gutterBottom>
          {album.name || '未命名相册'}
        </Typography>
        
        {album.description && (
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
              overflow: 'hidden',
              mb: 1,
            }}
          >
            {album.description}
          </Typography>
        )}
        
        <Stack direction="row" spacing={1} alignItems="center">
          <Chip
            icon={<PhotoLibrary />}
            label={`${album.photo_count || 0} 张照片`}
            size="small"
            variant="outlined"
          />
          <Typography variant="caption" color="text.secondary">
            {new Date(album.created_at).toLocaleDateString()}
          </Typography>
        </Stack>
      </CardContent>
      
      <CardActions>
        <Button
          size="small"
          startIcon={<PhotoLibrary />}
          onClick={() => openPhotosDialog(album)}
        >
          查看照片
        </Button>
        <Button
          size="small"
          startIcon={<Edit />}
          onClick={() => openEditDialog(album)}
        >
          编辑
        </Button>
        <IconButton
          size="small"
          onClick={() => handleToggleFavorite(album)}
        >
          {album.is_favorite ? <Favorite color="error" /> : <FavoriteBorder />}
        </IconButton>
      </CardActions>
    </Card>
  );

  // 渲染相册列表项
  const renderAlbumListItem = (album) => (
    <ListItem
      key={album.id}
      divider
      secondaryAction={
        <IconButton onClick={(e) => handleMenuOpen(e, album.id)}>
          <MoreVert />
        </IconButton>
      }
    >
      <ListItemIcon>
        <Avatar
          src={getAlbumCover(album)}
          sx={{ width: 56, height: 56 }}
        >
          <Collections />
        </Avatar>
      </ListItemIcon>
      
      <ListItemText
        primary={
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Typography variant="h6">
              {album.name || '未命名相册'}
            </Typography>
            {album.is_favorite && <Favorite color="error" sx={{ fontSize: 16 }} />}
            {album.is_auto && <AutoAwesome color="primary" sx={{ fontSize: 16 }} />}
            {album.is_public ? (
              <Public color="success" sx={{ fontSize: 16 }} />
            ) : (
              <Lock color="disabled" sx={{ fontSize: 16 }} />
            )}
          </Box>
        }
        secondary={
          <Stack spacing={1}>
            {album.description && (
              <Typography variant="body2" color="text.secondary">
                {album.description}
              </Typography>
            )}
            <Stack direction="row" spacing={2} alignItems="center">
              <Chip
                icon={<PhotoLibrary />}
                label={`${album.photo_count || 0} 张照片`}
                size="small"
                variant="outlined"
              />
              <Typography variant="caption" color="text.secondary">
                创建于 {new Date(album.created_at).toLocaleDateString()}
              </Typography>
            </Stack>
          </Stack>
        }
      />
    </ListItem>
  );

  return (
    <Box sx={{ p: 3 }}>
      {/* 页面标题和工具栏 */}
      <Box sx={{ mb: 3 }}>
        <Typography variant="h4" gutterBottom>
          相册管理
        </Typography>
        
        <Stack direction="row" spacing={2} alignItems="center" sx={{ mb: 2 }}>
          <TextField
            placeholder="搜索相册..."
            value={searchQuery}
            onChange={(e) => handleSearch(e.target.value)}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <Search />
                </InputAdornment>
              ),
            }}
            sx={{ minWidth: 300 }}
          />
          
          <FormControl size="small" sx={{ minWidth: 120 }}>
            <InputLabel>排序</InputLabel>
            <Select
              value={`${sortBy}_${sortOrder}`}
              onChange={(e) => {
                const [field, order] = e.target.value.split('_');
                setSortBy(field);
                setSortOrder(order);
              }}
              label="排序"
            >
              <MenuItem value="name_asc">名称 A-Z</MenuItem>
              <MenuItem value="name_desc">名称 Z-A</MenuItem>
              <MenuItem value="photo_count_desc">照片数量 多-少</MenuItem>
              <MenuItem value="photo_count_asc">照片数量 少-多</MenuItem>
              <MenuItem value="created_at_desc">创建时间 新-旧</MenuItem>
              <MenuItem value="created_at_asc">创建时间 旧-新</MenuItem>
              <MenuItem value="updated_at_desc">更新时间 新-旧</MenuItem>
              <MenuItem value="updated_at_asc">更新时间 旧-新</MenuItem>
            </Select>
          </FormControl>
          
          <FormControl size="small" sx={{ minWidth: 120 }}>
            <InputLabel>过滤</InputLabel>
            <Select
              value={filterBy}
              onChange={(e) => handleFilter(e.target.value)}
              label="过滤"
            >
              <MenuItem value="all">全部</MenuItem>
              <MenuItem value="manual">手动相册</MenuItem>
              <MenuItem value="auto">智能相册</MenuItem>
              <MenuItem value="favorite">收藏相册</MenuItem>
              <MenuItem value="public">公开相册</MenuItem>
              <MenuItem value="private">私密相册</MenuItem>
            </Select>
          </FormControl>
          
          <Box sx={{ flex: 1 }} />
          
          <IconButton
            onClick={() => setViewMode(viewMode === 'grid' ? 'list' : 'grid')}
            title={viewMode === 'grid' ? '列表视图' : '网格视图'}
          >
            {viewMode === 'grid' ? <ViewList /> : <ViewModule />}
          </IconButton>
          
          <IconButton onClick={loadAlbums} title="刷新">
            <Refresh />
          </IconButton>
        </Stack>
        
        <Typography variant="body2" color="text.secondary">
          共 {totalCount} 个相册
        </Typography>
      </Box>
      
      {/* 相册列表 */}
      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      ) : albums.length === 0 ? (
        <Alert severity="info">
          {searchQuery ? '没有找到匹配的相册' : '还没有任何相册，点击右下角的按钮创建第一个相册'}
        </Alert>
      ) : viewMode === 'grid' ? (
        <Grid container spacing={3}>
          {albums.map((album) => (
            <Grid item xs={12} sm={6} md={4} lg={3} key={album.id}>
              {renderAlbumCard(album)}
            </Grid>
          ))}
        </Grid>
      ) : (
        <Paper>
          <List>
            {albums.map((album) => renderAlbumListItem(album))}
          </List>
        </Paper>
      )}
      
      {/* 分页 */}
      {totalPages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 4 }}>
          <Pagination
            count={totalPages}
            page={page}
            onChange={(e, newPage) => setPage(newPage)}
            color="primary"
            size="large"
          />
        </Box>
      )}
      
      {/* 悬浮操作按钮 */}
      <SpeedDial
        ariaLabel="相册管理操作"
        sx={{ position: 'fixed', bottom: 16, right: 16 }}
        icon={<SpeedDialIcon />}
      >
        <SpeedDialAction
          icon={<Add />}
          tooltipTitle="创建相册"
          onClick={() => setCreateDialogOpen(true)}
        />
        <SpeedDialAction
          icon={<AutoAwesome />}
          tooltipTitle="智能相册"
          onClick={() => {
            setFormData({ ...formData, is_auto: true });
            setCreateDialogOpen(true);
          }}
        />
      </SpeedDial>
      
      {/* 右键菜单 */}
      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={handleMenuClose}
      >
        <MenuItem onClick={() => {
          const album = albums.find(a => a.id === menuAlbumId);
          openEditDialog(album);
        }}>
          <Edit sx={{ mr: 1 }} />
          编辑
        </MenuItem>
        <MenuItem onClick={() => {
          const album = albums.find(a => a.id === menuAlbumId);
          openPhotosDialog(album);
        }}>
          <PhotoLibrary sx={{ mr: 1 }} />
          查看照片
        </MenuItem>
        <MenuItem onClick={() => {
          const album = albums.find(a => a.id === menuAlbumId);
          openAddPhotosDialog(album);
        }}>
          <PlaylistAdd sx={{ mr: 1 }} />
          添加照片
        </MenuItem>
        <Divider />
        <MenuItem onClick={() => {
          const album = albums.find(a => a.id === menuAlbumId);
          openDeleteDialog(album);
        }}>
          <Delete sx={{ mr: 1 }} color="error" />
          删除
        </MenuItem>
      </Menu>
      
      {/* 创建相册对话框 */}
      <Dialog open={createDialogOpen} onClose={() => setCreateDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>创建新相册</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="相册名称"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              fullWidth
              required
            />
            <TextField
              label="描述"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              fullWidth
              multiline
              rows={3}
            />
            <Stack direction="row" spacing={2}>
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.is_auto}
                    onChange={(e) => setFormData({ ...formData, is_auto: e.target.checked })}
                  />
                }
                label="智能相册"
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.is_favorite}
                    onChange={(e) => setFormData({ ...formData, is_favorite: e.target.checked })}
                  />
                }
                label="收藏"
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.is_public}
                    onChange={(e) => setFormData({ ...formData, is_public: e.target.checked })}
                  />
                }
                label="公开"
              />
            </Stack>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreateDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            onClick={handleCreateAlbum}
            disabled={!formData.name.trim()}
          >
            创建
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 编辑相册对话框 */}
      <Dialog open={editDialogOpen} onClose={() => setEditDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>编辑相册</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="相册名称"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              fullWidth
              required
            />
            <TextField
              label="描述"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              fullWidth
              multiline
              rows={3}
            />
            <Stack direction="row" spacing={2}>
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.is_auto}
                    onChange={(e) => setFormData({ ...formData, is_auto: e.target.checked })}
                  />
                }
                label="智能相册"
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.is_favorite}
                    onChange={(e) => setFormData({ ...formData, is_favorite: e.target.checked })}
                  />
                }
                label="收藏"
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.is_public}
                    onChange={(e) => setFormData({ ...formData, is_public: e.target.checked })}
                  />
                }
                label="公开"
              />
            </Stack>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEditDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            onClick={handleEditAlbum}
            disabled={!formData.name.trim()}
          >
            保存
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 删除确认对话框 */}
      <Dialog open={deleteDialogOpen} onClose={() => setDeleteDialogOpen(false)}>
        <DialogTitle>确认删除</DialogTitle>
        <DialogContent>
          <Typography>
            确定要删除相册 "{selectedAlbum?.name}" 吗？此操作不可撤销。
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            color="error"
            onClick={handleDeleteAlbum}
          >
            删除
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 相册照片对话框 */}
      <Dialog
        open={photosDialogOpen}
        onClose={() => setPhotosDialogOpen(false)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          {selectedAlbum?.name} ({albumPhotos.length} 张照片)
        </DialogTitle>
        <DialogContent>
          {albumPhotos.length === 0 ? (
            <Alert severity="info">此相册还没有照片</Alert>
          ) : (
            <Grid container spacing={2}>
              {albumPhotos.map((photo) => (
                <Grid item xs={6} sm={4} md={3} key={photo.id}>
                  <Card>
                    <CardMedia
                      component="img"
                      sx={{ aspectRatio: '1', objectFit: 'cover' }}
                      image={photoAPI.getThumbnail(photo.id, 'small')}
                      alt={photo.filename}
                    />
                  </Card>
                </Grid>
              ))}
            </Grid>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPhotosDialogOpen(false)}>关闭</Button>
        </DialogActions>
      </Dialog>
      
      {/* 添加照片对话框 */}
      <Dialog
        open={addPhotosDialogOpen}
        onClose={() => setAddPhotosDialogOpen(false)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          添加照片到 "{selectedAlbum?.name}"
        </DialogTitle>
        <DialogContent>
          <Grid container spacing={2}>
            {availablePhotos.map((photo) => (
              <Grid item xs={6} sm={4} md={3} key={photo.id}>
                <Card
                  sx={{
                    cursor: 'pointer',
                    border: selectedPhotos.includes(photo.id) ? 2 : 0,
                    borderColor: 'primary.main',
                  }}
                  onClick={() => {
                    if (selectedPhotos.includes(photo.id)) {
                      setSelectedPhotos(selectedPhotos.filter(id => id !== photo.id));
                    } else {
                      setSelectedPhotos([...selectedPhotos, photo.id]);
                    }
                  }}
                >
                  <Box sx={{ position: 'relative' }}>
                    <CardMedia
                      component="img"
                      sx={{ aspectRatio: '1', objectFit: 'cover' }}
                      image={photoAPI.getThumbnail(photo.id, 'small')}
                      alt={photo.filename}
                    />
                    {selectedPhotos.includes(photo.id) && (
                      <Checkbox
                        checked
                        sx={{
                          position: 'absolute',
                          top: 8,
                          right: 8,
                          bgcolor: 'rgba(255, 255, 255, 0.8)',
                        }}
                      />
                    )}
                  </Box>
                </Card>
              </Grid>
            ))}
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setAddPhotosDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            onClick={handleAddPhotos}
            disabled={selectedPhotos.length === 0}
          >
            添加 ({selectedPhotos.length}) 张照片
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default AlbumManagement;