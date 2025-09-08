import React, { useState, useEffect } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Box,
  Typography,
  TextField,
  IconButton,
  Chip,
  Stack,
  Grid,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Autocomplete,
  Switch,
  FormControlLabel,
  Divider,
  Alert,
  CircularProgress,
  Paper,
  Avatar,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  ListItemSecondaryAction,
  Tabs,
  Tab,
} from '@mui/material';
import {
  Close,
  Save,
  Add,
  Delete,
  Edit,
  Person,
  LocalOffer,
  LocationOn,
  Info,
  PhotoCamera,
  Palette,
} from '@mui/icons-material';
import { DateTimePicker } from '@mui/x-date-pickers/DateTimePicker';
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider';
import { AdapterDateFns } from '@mui/x-date-pickers/AdapterDateFns';
import { zhCN } from 'date-fns/locale';
import { photoAPI, tagAPI, personAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';

const PhotoEditDialog = ({ open, onClose, photo, onSave }) => {
  const { actions } = useApp();
  
  // 状态管理
  const [currentTab, setCurrentTab] = useState(0);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  
  // 表单数据
  const [formData, setFormData] = useState({
    filename: '',
    description: '',
    taken_at: null,
    is_favorite: false,
    is_private: false,
    rating: 0,
    tags: [],
    faces: [],
    location: {
      address: '',
      city: '',
      country: '',
      latitude: null,
      longitude: null,
    },
  });
  
  // 选项数据
  const [availableTags, setAvailableTags] = useState([]);
  const [availablePersons, setAvailablePersons] = useState([]);
  const [tagInput, setTagInput] = useState('');
  const [personInput, setPersonInput] = useState('');

  // 初始化表单数据
  useEffect(() => {
    if (photo && open) {
      setFormData({
        filename: photo.filename || '',
        description: photo.description || '',
        taken_at: photo.taken_at ? new Date(photo.taken_at) : null,
        is_favorite: photo.is_favorite || false,
        is_private: photo.is_private || false,
        rating: photo.rating || 0,
        tags: photo.tags || [],
        faces: photo.faces || [],
        location: {
          address: photo.location?.address || '',
          city: photo.location?.city || '',
          country: photo.location?.country || '',
          latitude: photo.location?.latitude || null,
          longitude: photo.location?.longitude || null,
        },
      });
      
      // 加载选项数据
      loadOptions();
    }
  }, [photo, open]);

  // 加载选项数据
  const loadOptions = async () => {
    try {
      setLoading(true);
      const [tagsResponse, personsResponse] = await Promise.all([
        tagAPI.getTags({ limit: 100 }),
        personAPI.getPersons({ limit: 100 }),
      ]);
      
      setAvailableTags(tagsResponse.data.data || []);
      setAvailablePersons(personsResponse.data.data || []);
    } catch (error) {
      console.error('Failed to load options:', error);
      actions.showError('加载选项数据失败');
    } finally {
      setLoading(false);
    }
  };

  // 处理表单字段变化
  const handleFieldChange = (field, value) => {
    if (field.includes('.')) {
      const [parent, child] = field.split('.');
      setFormData(prev => ({
        ...prev,
        [parent]: {
          ...prev[parent],
          [child]: value,
        },
      }));
    } else {
      setFormData(prev => ({
        ...prev,
        [field]: value,
      }));
    }
  };

  // 处理标签变化
  const handleTagsChange = (event, newTags) => {
    setFormData(prev => ({
      ...prev,
      tags: newTags,
    }));
  };

  // 添加新标签
  const handleAddTag = async () => {
    if (!tagInput.trim()) return;
    
    try {
      // 检查标签是否已存在
      const existingTag = availableTags.find(tag => 
        tag.name.toLowerCase() === tagInput.toLowerCase()
      );
      
      if (existingTag) {
        // 添加已存在的标签
        if (!formData.tags.find(tag => tag.id === existingTag.id)) {
          setFormData(prev => ({
            ...prev,
            tags: [...prev.tags, existingTag],
          }));
        }
      } else {
        // 创建新标签
        const response = await tagAPI.createTag({ name: tagInput.trim() });
        const newTag = response.data;
        
        setAvailableTags(prev => [...prev, newTag]);
        setFormData(prev => ({
          ...prev,
          tags: [...prev.tags, newTag],
        }));
      }
      
      setTagInput('');
    } catch (error) {
      console.error('Failed to add tag:', error);
      actions.showError('添加标签失败');
    }
  };

  // 移除标签
  const handleRemoveTag = (tagToRemove) => {
    setFormData(prev => ({
      ...prev,
      tags: prev.tags.filter(tag => tag.id !== tagToRemove.id),
    }));
  };

  // 处理人脸标注
  const handleFacePersonChange = async (faceId, personId) => {
    try {
      if (personId) {
        // 分配人脸给人物
        await personAPI.assignFace(personId, faceId);
        
        // 更新本地状态
        const person = availablePersons.find(p => p.id === personId);
        setFormData(prev => ({
          ...prev,
          faces: prev.faces.map(face => 
            face.id === faceId ? { ...face, person } : face
          ),
        }));
        
        actions.showSuccess('人脸标注成功');
      } else {
        // 取消人脸标注
        const face = formData.faces.find(f => f.id === faceId);
        if (face?.person) {
          await personAPI.unassignFace(face.person.id, faceId);
          
          setFormData(prev => ({
            ...prev,
            faces: prev.faces.map(f => 
              f.id === faceId ? { ...f, person: null } : f
            ),
          }));
          
          actions.showSuccess('取消人脸标注成功');
        }
      }
    } catch (error) {
      console.error('Failed to update face annotation:', error);
      actions.showError('更新人脸标注失败');
    }
  };

  // 添加新人物
  const handleAddPerson = async () => {
    if (!personInput.trim()) return;
    
    try {
      const response = await personAPI.createPerson({ name: personInput.trim() });
      const newPerson = response.data;
      
      setAvailablePersons(prev => [...prev, newPerson]);
      setPersonInput('');
      actions.showSuccess('添加人物成功');
    } catch (error) {
      console.error('Failed to add person:', error);
      actions.showError('添加人物失败');
    }
  };

  // 保存更改
  const handleSave = async () => {
    try {
      setSaving(true);
      
      // 准备更新数据
      const updateData = {
        filename: formData.filename,
        description: formData.description,
        taken_at: formData.taken_at?.toISOString(),
        is_favorite: formData.is_favorite,
        is_private: formData.is_private,
        rating: formData.rating,
        tag_ids: formData.tags.map(tag => tag.id),
        location: formData.location.address || formData.location.city ? formData.location : null,
      };
      
      // 更新照片信息
      const response = await photoAPI.updatePhoto(photo.id, updateData);
      
      actions.showSuccess('照片信息更新成功');
      
      // 调用回调函数
      if (onSave) {
        onSave(response.data);
      }
      
      onClose();
    } catch (error) {
      console.error('Failed to save photo:', error);
      actions.showError('保存失败');
    } finally {
      setSaving(false);
    }
  };

  // 渲染基本信息标签页
  const renderBasicInfo = () => (
    <Stack spacing={3}>
      <TextField
        label="文件名"
        value={formData.filename}
        onChange={(e) => handleFieldChange('filename', e.target.value)}
        fullWidth
        variant="outlined"
      />
      
      <TextField
        label="描述"
        value={formData.description}
        onChange={(e) => handleFieldChange('description', e.target.value)}
        fullWidth
        multiline
        rows={3}
        variant="outlined"
      />
      
      <LocalizationProvider dateAdapter={AdapterDateFns} adapterLocale={zhCN}>
        <DateTimePicker
          label="拍摄时间"
          value={formData.taken_at}
          onChange={(value) => handleFieldChange('taken_at', value)}
          renderInput={(params) => <TextField {...params} fullWidth />}
        />
      </LocalizationProvider>
      
      <Grid container spacing={2}>
        <Grid item xs={6}>
          <FormControlLabel
            control={
              <Switch
                checked={formData.is_favorite}
                onChange={(e) => handleFieldChange('is_favorite', e.target.checked)}
              />
            }
            label="收藏"
          />
        </Grid>
        <Grid item xs={6}>
          <FormControlLabel
            control={
              <Switch
                checked={formData.is_private}
                onChange={(e) => handleFieldChange('is_private', e.target.checked)}
              />
            }
            label="私密"
          />
        </Grid>
      </Grid>
      
      <FormControl fullWidth>
        <InputLabel>评分</InputLabel>
        <Select
          value={formData.rating}
          onChange={(e) => handleFieldChange('rating', e.target.value)}
          label="评分"
        >
          {[0, 1, 2, 3, 4, 5].map(rating => (
            <MenuItem key={rating} value={rating}>
              {rating === 0 ? '无评分' : `${rating} 星`}
            </MenuItem>
          ))}
        </Select>
      </FormControl>
    </Stack>
  );

  // 渲染标签标签页
  const renderTags = () => (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h6" gutterBottom>
          <LocalOffer sx={{ mr: 1, verticalAlign: 'middle' }} />
          标签管理
        </Typography>
        
        <Box sx={{ mb: 2 }}>
          <Grid container spacing={1} alignItems="center">
            <Grid item xs>
              <TextField
                label="添加标签"
                value={tagInput}
                onChange={(e) => setTagInput(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && handleAddTag()}
                size="small"
                fullWidth
              />
            </Grid>
            <Grid item>
              <Button
                variant="contained"
                onClick={handleAddTag}
                startIcon={<Add />}
                disabled={!tagInput.trim()}
              >
                添加
              </Button>
            </Grid>
          </Grid>
        </Box>
        
        <Autocomplete
          multiple
          options={availableTags}
          getOptionLabel={(option) => option.name}
          value={formData.tags}
          onChange={handleTagsChange}
          renderTags={(value, getTagProps) =>
            value.map((option, index) => (
              <Chip
                variant="outlined"
                label={option.name}
                {...getTagProps({ index })}
                key={option.id}
              />
            ))
          }
          renderInput={(params) => (
            <TextField
              {...params}
              label="选择标签"
              placeholder="搜索或选择标签"
            />
          )}
        />
        
        {formData.tags.length > 0 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="body2" color="text.secondary" gutterBottom>
              当前标签:
            </Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              {formData.tags.map((tag) => (
                <Chip
                  key={tag.id}
                  label={tag.name}
                  onDelete={() => handleRemoveTag(tag)}
                  color="primary"
                  variant="outlined"
                  sx={{ mb: 1 }}
                />
              ))}
            </Stack>
          </Box>
        )}
      </Box>
    </Stack>
  );

  // 渲染人物标签页
  const renderPersons = () => (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h6" gutterBottom>
          <Person sx={{ mr: 1, verticalAlign: 'middle' }} />
          人物标注
        </Typography>
        
        <Box sx={{ mb: 2 }}>
          <Grid container spacing={1} alignItems="center">
            <Grid item xs>
              <TextField
                label="添加新人物"
                value={personInput}
                onChange={(e) => setPersonInput(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && handleAddPerson()}
                size="small"
                fullWidth
              />
            </Grid>
            <Grid item>
              <Button
                variant="contained"
                onClick={handleAddPerson}
                startIcon={<Add />}
                disabled={!personInput.trim()}
              >
                添加
              </Button>
            </Grid>
          </Grid>
        </Box>
        
        {formData.faces && formData.faces.length > 0 ? (
          <List>
            {formData.faces.map((face, index) => (
              <ListItem key={face.id} divider>
                <ListItemIcon>
                  <Avatar sx={{ width: 40, height: 40 }}>
                    {face.person?.name?.charAt(0) || (index + 1)}
                  </Avatar>
                </ListItemIcon>
                <ListItemText
                  primary={`人脸 ${index + 1}`}
                  secondary={face.person ? `已标注: ${face.person.name}` : '未标注'}
                />
                <ListItemSecondaryAction>
                  <FormControl size="small" sx={{ minWidth: 120 }}>
                    <InputLabel>选择人物</InputLabel>
                    <Select
                      value={face.person?.id || ''}
                      onChange={(e) => handleFacePersonChange(face.id, e.target.value)}
                      label="选择人物"
                    >
                      <MenuItem value="">
                        <em>未标注</em>
                      </MenuItem>
                      {availablePersons.map((person) => (
                        <MenuItem key={person.id} value={person.id}>
                          {person.name}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </ListItemSecondaryAction>
              </ListItem>
            ))}
          </List>
        ) : (
          <Alert severity="info">
            此照片中没有检测到人脸
          </Alert>
        )}
      </Box>
    </Stack>
  );

  // 渲染位置标签页
  const renderLocation = () => (
    <Stack spacing={3}>
      <Typography variant="h6" gutterBottom>
        <LocationOn sx={{ mr: 1, verticalAlign: 'middle' }} />
        位置信息
      </Typography>
      
      <TextField
        label="地址"
        value={formData.location.address}
        onChange={(e) => handleFieldChange('location.address', e.target.value)}
        fullWidth
        variant="outlined"
      />
      
      <Grid container spacing={2}>
        <Grid item xs={6}>
          <TextField
            label="城市"
            value={formData.location.city}
            onChange={(e) => handleFieldChange('location.city', e.target.value)}
            fullWidth
            variant="outlined"
          />
        </Grid>
        <Grid item xs={6}>
          <TextField
            label="国家"
            value={formData.location.country}
            onChange={(e) => handleFieldChange('location.country', e.target.value)}
            fullWidth
            variant="outlined"
          />
        </Grid>
      </Grid>
      
      <Grid container spacing={2}>
        <Grid item xs={6}>
          <TextField
            label="纬度"
            type="number"
            value={formData.location.latitude || ''}
            onChange={(e) => handleFieldChange('location.latitude', parseFloat(e.target.value) || null)}
            fullWidth
            variant="outlined"
            inputProps={{ step: 'any' }}
          />
        </Grid>
        <Grid item xs={6}>
          <TextField
            label="经度"
            type="number"
            value={formData.location.longitude || ''}
            onChange={(e) => handleFieldChange('location.longitude', parseFloat(e.target.value) || null)}
            fullWidth
            variant="outlined"
            inputProps={{ step: 'any' }}
          />
        </Grid>
      </Grid>
      
      {formData.location.latitude && formData.location.longitude && (
        <Alert severity="info">
          坐标: {formData.location.latitude.toFixed(6)}, {formData.location.longitude.toFixed(6)}
        </Alert>
      )}
    </Stack>
  );

  if (!photo) return null;

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="md"
      fullWidth
      PaperProps={{
        sx: { height: '80vh' },
      }}
    >
      <DialogTitle>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <Typography variant="h6">
            编辑照片信息
          </Typography>
          <IconButton onClick={onClose}>
            <Close />
          </IconButton>
        </Box>
      </DialogTitle>
      
      <DialogContent sx={{ p: 0 }}>
        {loading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress />
          </Box>
        ) : (
          <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
            <Tabs
              value={currentTab}
              onChange={(e, newValue) => setCurrentTab(newValue)}
              sx={{ borderBottom: 1, borderColor: 'divider' }}
            >
              <Tab label="基本信息" />
              <Tab label="标签" />
              <Tab label="人物" />
              <Tab label="位置" />
            </Tabs>
            
            <Box sx={{ flex: 1, overflow: 'auto', p: 3 }}>
              {currentTab === 0 && renderBasicInfo()}
              {currentTab === 1 && renderTags()}
              {currentTab === 2 && renderPersons()}
              {currentTab === 3 && renderLocation()}
            </Box>
          </Box>
        )}
      </DialogContent>
      
      <DialogActions sx={{ p: 2 }}>
        <Button onClick={onClose} disabled={saving}>
          取消
        </Button>
        <Button
          variant="contained"
          onClick={handleSave}
          disabled={saving}
          startIcon={saving ? <CircularProgress size={20} /> : <Save />}
        >
          {saving ? '保存中...' : '保存'}
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default PhotoEditDialog;