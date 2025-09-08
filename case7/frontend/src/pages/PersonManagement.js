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
  Avatar,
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
  ListItemAvatar,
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
  Tabs,
  Tab,
  FormControl,
  InputLabel,
  Select,
  Pagination,
} from '@mui/material';
import {
  Search,
  Add,
  Edit,
  Delete,
  Person,
  PhotoLibrary,
  Merge,
  Face,
  MoreVert,
  FilterList,
  Sort,
  ViewModule,
  ViewList,
  Refresh,
  Upload,
  Download,
  Settings,
  Group,
  PersonAdd,
  PhotoCamera,
  Visibility,
  Star,
  StarBorder,
} from '@mui/icons-material';
import { personAPI, photoAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';

const PersonManagement = () => {
  const { actions } = useApp();
  
  // 状态管理
  const [persons, setPersons] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [viewMode, setViewMode] = useState('grid'); // 'grid' | 'list'
  const [sortBy, setSortBy] = useState('name'); // 'name' | 'photo_count' | 'created_at'
  const [sortOrder, setSortOrder] = useState('asc'); // 'asc' | 'desc'
  const [filterBy, setFilterBy] = useState('all'); // 'all' | 'with_photos' | 'without_photos'
  
  // 分页
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const pageSize = 20;
  
  // 对话框状态
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [mergeDialogOpen, setMergeDialogOpen] = useState(false);
  const [photosDialogOpen, setPhotosDialogOpen] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  
  // 选中的人物
  const [selectedPerson, setSelectedPerson] = useState(null);
  const [selectedPersons, setSelectedPersons] = useState([]);
  const [personPhotos, setPersonPhotos] = useState([]);
  
  // 菜单状态
  const [anchorEl, setAnchorEl] = useState(null);
  const [menuPersonId, setMenuPersonId] = useState(null);
  
  // 表单数据
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    birth_date: '',
    is_favorite: false,
  });

  // 加载人物列表
  const loadPersons = async () => {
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
        params.has_photos = filterBy === 'with_photos';
      }
      
      const response = await personAPI.getPersons(params);
      const data = response.data;
      
      setPersons(data.data || []);
      setTotalPages(Math.ceil((data.total || 0) / pageSize));
      setTotalCount(data.total || 0);
    } catch (error) {
      console.error('Failed to load persons:', error);
      actions.showError('加载人物列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 初始加载
  useEffect(() => {
    loadPersons();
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
  const handleMenuOpen = (event, personId) => {
    setAnchorEl(event.currentTarget);
    setMenuPersonId(personId);
  };

  // 处理菜单关闭
  const handleMenuClose = () => {
    setAnchorEl(null);
    setMenuPersonId(null);
  };

  // 处理创建人物
  const handleCreatePerson = async () => {
    try {
      const response = await personAPI.createPerson(formData);
      actions.showSuccess('创建人物成功');
      setCreateDialogOpen(false);
      setFormData({ name: '', description: '', birth_date: '', is_favorite: false });
      loadPersons();
    } catch (error) {
      console.error('Failed to create person:', error);
      actions.showError('创建人物失败');
    }
  };

  // 处理编辑人物
  const handleEditPerson = async () => {
    try {
      await personAPI.updatePerson(selectedPerson.id, formData);
      actions.showSuccess('更新人物信息成功');
      setEditDialogOpen(false);
      setSelectedPerson(null);
      loadPersons();
    } catch (error) {
      console.error('Failed to update person:', error);
      actions.showError('更新人物信息失败');
    }
  };

  // 处理删除人物
  const handleDeletePerson = async () => {
    try {
      await personAPI.deletePerson(selectedPerson.id);
      actions.showSuccess('删除人物成功');
      setDeleteDialogOpen(false);
      setSelectedPerson(null);
      loadPersons();
    } catch (error) {
      console.error('Failed to delete person:', error);
      actions.showError('删除人物失败');
    }
  };

  // 处理合并人物
  const handleMergePersons = async () => {
    if (selectedPersons.length < 2) {
      actions.showError('请选择至少两个人物进行合并');
      return;
    }
    
    try {
      const [targetId, ...sourceIds] = selectedPersons;
      await personAPI.mergePersons(targetId, sourceIds);
      actions.showSuccess('合并人物成功');
      setMergeDialogOpen(false);
      setSelectedPersons([]);
      loadPersons();
    } catch (error) {
      console.error('Failed to merge persons:', error);
      actions.showError('合并人物失败');
    }
  };

  // 加载人物照片
  const loadPersonPhotos = async (personId) => {
    try {
      const response = await personAPI.getPersonPhotos(personId, { limit: 50 });
      setPersonPhotos(response.data.data || []);
    } catch (error) {
      console.error('Failed to load person photos:', error);
      actions.showError('加载人物照片失败');
    }
  };

  // 打开编辑对话框
  const openEditDialog = (person) => {
    setSelectedPerson(person);
    setFormData({
      name: person.name || '',
      description: person.description || '',
      birth_date: person.birth_date || '',
      is_favorite: person.is_favorite || false,
    });
    setEditDialogOpen(true);
    handleMenuClose();
  };

  // 打开照片对话框
  const openPhotosDialog = (person) => {
    setSelectedPerson(person);
    loadPersonPhotos(person.id);
    setPhotosDialogOpen(true);
    handleMenuClose();
  };

  // 打开删除对话框
  const openDeleteDialog = (person) => {
    setSelectedPerson(person);
    setDeleteDialogOpen(true);
    handleMenuClose();
  };

  // 渲染人物卡片
  const renderPersonCard = (person) => (
    <Card
      key={person.id}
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
          {person.avatar_url ? (
            <img
              src={person.avatar_url}
              alt={person.name}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
              }}
            />
          ) : (
            <Avatar sx={{ width: 80, height: 80, fontSize: '2rem' }}>
              {person.name?.charAt(0) || '?'}
            </Avatar>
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
          onClick={(e) => handleMenuOpen(e, person.id)}
        >
          <MoreVert />
        </IconButton>
        
        {person.is_favorite && (
          <Chip
            icon={<Star />}
            label="收藏"
            color="warning"
            size="small"
            sx={{
              position: 'absolute',
              top: 8,
              left: 8,
            }}
          />
        )}
      </Box>
      
      <CardContent sx={{ flex: 1 }}>
        <Typography variant="h6" noWrap gutterBottom>
          {person.name || '未命名'}
        </Typography>
        
        {person.description && (
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
              overflow: 'hidden',
            }}
          >
            {person.description}
          </Typography>
        )}
        
        <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
          <Chip
            icon={<PhotoLibrary />}
            label={`${person.photo_count || 0} 张照片`}
            size="small"
            variant="outlined"
          />
          <Chip
            icon={<Face />}
            label={`${person.face_count || 0} 个人脸`}
            size="small"
            variant="outlined"
          />
        </Stack>
      </CardContent>
      
      <CardActions>
        <Button
          size="small"
          startIcon={<PhotoLibrary />}
          onClick={() => openPhotosDialog(person)}
        >
          查看照片
        </Button>
        <Button
          size="small"
          startIcon={<Edit />}
          onClick={() => openEditDialog(person)}
        >
          编辑
        </Button>
      </CardActions>
    </Card>
  );

  // 渲染人物列表项
  const renderPersonListItem = (person) => (
    <ListItem
      key={person.id}
      divider
      secondaryAction={
        <IconButton onClick={(e) => handleMenuOpen(e, person.id)}>
          <MoreVert />
        </IconButton>
      }
    >
      <ListItemAvatar>
        <Badge
          badgeContent={person.is_favorite ? <Star sx={{ fontSize: 12 }} /> : null}
          color="warning"
        >
          <Avatar
            src={person.avatar_url}
            sx={{ width: 56, height: 56 }}
          >
            {person.name?.charAt(0) || '?'}
          </Avatar>
        </Badge>
      </ListItemAvatar>
      
      <ListItemText
        primary={
          <Typography variant="h6">
            {person.name || '未命名'}
          </Typography>
        }
        secondary={
          <Stack spacing={1}>
            {person.description && (
              <Typography variant="body2" color="text.secondary">
                {person.description}
              </Typography>
            )}
            <Stack direction="row" spacing={1}>
              <Chip
                icon={<PhotoLibrary />}
                label={`${person.photo_count || 0} 张照片`}
                size="small"
                variant="outlined"
              />
              <Chip
                icon={<Face />}
                label={`${person.face_count || 0} 个人脸`}
                size="small"
                variant="outlined"
              />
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
          人物管理
        </Typography>
        
        <Stack direction="row" spacing={2} alignItems="center" sx={{ mb: 2 }}>
          <TextField
            placeholder="搜索人物..."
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
              <MenuItem value="name_asc">姓名 A-Z</MenuItem>
              <MenuItem value="name_desc">姓名 Z-A</MenuItem>
              <MenuItem value="photo_count_desc">照片数量 多-少</MenuItem>
              <MenuItem value="photo_count_asc">照片数量 少-多</MenuItem>
              <MenuItem value="created_at_desc">创建时间 新-旧</MenuItem>
              <MenuItem value="created_at_asc">创建时间 旧-新</MenuItem>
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
              <MenuItem value="with_photos">有照片</MenuItem>
              <MenuItem value="without_photos">无照片</MenuItem>
            </Select>
          </FormControl>
          
          <Box sx={{ flex: 1 }} />
          
          <IconButton
            onClick={() => setViewMode(viewMode === 'grid' ? 'list' : 'grid')}
            title={viewMode === 'grid' ? '列表视图' : '网格视图'}
          >
            {viewMode === 'grid' ? <ViewList /> : <ViewModule />}
          </IconButton>
          
          <IconButton onClick={loadPersons} title="刷新">
            <Refresh />
          </IconButton>
        </Stack>
        
        <Typography variant="body2" color="text.secondary">
          共 {totalCount} 个人物
        </Typography>
      </Box>
      
      {/* 人物列表 */}
      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      ) : persons.length === 0 ? (
        <Alert severity="info">
          {searchQuery ? '没有找到匹配的人物' : '还没有任何人物，点击右下角的按钮添加第一个人物'}
        </Alert>
      ) : viewMode === 'grid' ? (
        <Grid container spacing={3}>
          {persons.map((person) => (
            <Grid item xs={12} sm={6} md={4} lg={3} key={person.id}>
              {renderPersonCard(person)}
            </Grid>
          ))}
        </Grid>
      ) : (
        <Paper>
          <List>
            {persons.map((person) => renderPersonListItem(person))}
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
        ariaLabel="人物管理操作"
        sx={{ position: 'fixed', bottom: 16, right: 16 }}
        icon={<SpeedDialIcon />}
      >
        <SpeedDialAction
          icon={<PersonAdd />}
          tooltipTitle="添加人物"
          onClick={() => setCreateDialogOpen(true)}
        />
        <SpeedDialAction
          icon={<Merge />}
          tooltipTitle="合并人物"
          onClick={() => setMergeDialogOpen(true)}
        />
        <SpeedDialAction
          icon={<Upload />}
          tooltipTitle="导入人物"
          onClick={() => actions.showInfo('导入功能开发中')}
        />
      </SpeedDial>
      
      {/* 右键菜单 */}
      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={handleMenuClose}
      >
        <MenuItem onClick={() => {
          const person = persons.find(p => p.id === menuPersonId);
          openEditDialog(person);
        }}>
          <Edit sx={{ mr: 1 }} />
          编辑
        </MenuItem>
        <MenuItem onClick={() => {
          const person = persons.find(p => p.id === menuPersonId);
          openPhotosDialog(person);
        }}>
          <PhotoLibrary sx={{ mr: 1 }} />
          查看照片
        </MenuItem>
        <Divider />
        <MenuItem onClick={() => {
          const person = persons.find(p => p.id === menuPersonId);
          openDeleteDialog(person);
        }}>
          <Delete sx={{ mr: 1 }} color="error" />
          删除
        </MenuItem>
      </Menu>
      
      {/* 创建人物对话框 */}
      <Dialog open={createDialogOpen} onClose={() => setCreateDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>添加新人物</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="姓名"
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
            <TextField
              label="出生日期"
              type="date"
              value={formData.birth_date}
              onChange={(e) => setFormData({ ...formData, birth_date: e.target.value })}
              fullWidth
              InputLabelProps={{ shrink: true }}
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreateDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            onClick={handleCreatePerson}
            disabled={!formData.name.trim()}
          >
            创建
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 编辑人物对话框 */}
      <Dialog open={editDialogOpen} onClose={() => setEditDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>编辑人物信息</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="姓名"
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
            <TextField
              label="出生日期"
              type="date"
              value={formData.birth_date}
              onChange={(e) => setFormData({ ...formData, birth_date: e.target.value })}
              fullWidth
              InputLabelProps={{ shrink: true }}
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEditDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            onClick={handleEditPerson}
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
            确定要删除人物 "{selectedPerson?.name}" 吗？此操作不可撤销。
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteDialogOpen(false)}>取消</Button>
          <Button
            variant="contained"
            color="error"
            onClick={handleDeletePerson}
          >
            删除
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 人物照片对话框 */}
      <Dialog
        open={photosDialogOpen}
        onClose={() => setPhotosDialogOpen(false)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          {selectedPerson?.name} 的照片 ({personPhotos.length})
        </DialogTitle>
        <DialogContent>
          {personPhotos.length === 0 ? (
            <Alert severity="info">此人物还没有关联的照片</Alert>
          ) : (
            <Grid container spacing={2}>
              {personPhotos.map((photo) => (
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
    </Box>
  );
};

export default PersonManagement;