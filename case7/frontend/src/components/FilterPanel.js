import React, { useState, useEffect } from 'react';
import {
  Drawer,
  Box,
  Typography,
  IconButton,
  Divider,
  FormControl,
  FormLabel,
  FormGroup,
  FormControlLabel,
  Checkbox,
  RadioGroup,
  Radio,
  Slider,
  TextField,
  Chip,
  Stack,
  Button,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Select,
  MenuItem,
  InputLabel,
  Autocomplete,
  DatePicker,
  Alert,
} from '@mui/material';
import {
  Close,
  ExpandMore,
  FilterList,
  Clear,
  Check,
} from '@mui/icons-material';
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider';
import { AdapterDateFns } from '@mui/x-date-pickers/AdapterDateFns';
import { DatePicker as MuiDatePicker } from '@mui/x-date-pickers/DatePicker';
import { searchAPI, tagAPI, personAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';
import zhCN from 'date-fns/locale/zh-CN';

const FilterPanel = ({ open, onClose, filters, onChange }) => {
  const { actions } = useApp();
  
  // 状态管理
  const [localFilters, setLocalFilters] = useState(filters || {});
  const [availableFilters, setAvailableFilters] = useState({});
  const [tags, setTags] = useState([]);
  const [persons, setPersons] = useState([]);
  const [loading, setLoading] = useState(false);
  const [expandedPanels, setExpandedPanels] = useState({
    dateRange: true,
    fileType: false,
    fileSize: false,
    dimensions: false,
    tags: false,
    persons: false,
    location: false,
    camera: false,
    processing: false,
  });

  // 初始化过滤器选项
  useEffect(() => {
    if (open) {
      fetchFilterOptions();
    }
  }, [open]);

  // 同步外部filters
  useEffect(() => {
    setLocalFilters(filters || {});
  }, [filters]);

  // 获取过滤器选项
  const fetchFilterOptions = async () => {
    try {
      setLoading(true);
      
      const [filtersResponse, tagsResponse, personsResponse] = await Promise.all([
        searchAPI.getSearchFilters(),
        tagAPI.getTags({ limit: 100 }),
        personAPI.getPersons({ limit: 100 }),
      ]);
      
      setAvailableFilters(filtersResponse.data.data || {});
      setTags(tagsResponse.data.data?.tags || []);
      setPersons(personsResponse.data.data?.persons || []);
      
    } catch (error) {
      console.error('Failed to fetch filter options:', error);
      actions.showError('获取过滤器选项失败');
    } finally {
      setLoading(false);
    }
  };

  // 处理面板展开/收起
  const handlePanelChange = (panel) => (event, isExpanded) => {
    setExpandedPanels(prev => ({
      ...prev,
      [panel]: isExpanded,
    }));
  };

  // 更新本地过滤器
  const updateLocalFilter = (key, value) => {
    setLocalFilters(prev => {
      const newFilters = { ...prev };
      if (value === null || value === undefined || value === '' || 
          (Array.isArray(value) && value.length === 0)) {
        delete newFilters[key];
      } else {
        newFilters[key] = value;
      }
      return newFilters;
    });
  };

  // 应用过滤器
  const applyFilters = () => {
    if (onChange) {
      onChange(localFilters);
    }
    onClose();
  };

  // 重置过滤器
  const resetFilters = () => {
    setLocalFilters({});
    if (onChange) {
      onChange({});
    }
  };

  // 格式化文件大小
  const formatFileSize = (bytes) => {
    if (bytes < 1024 * 1024) {
      return `${Math.round(bytes / 1024)} KB`;
    } else if (bytes < 1024 * 1024 * 1024) {
      return `${Math.round(bytes / (1024 * 1024))} MB`;
    } else {
      return `${Math.round(bytes / (1024 * 1024 * 1024))} GB`;
    }
  };

  // 获取活跃过滤器数量
  const getActiveFiltersCount = () => {
    return Object.keys(localFilters).length;
  };

  return (
    <LocalizationProvider dateAdapter={AdapterDateFns} adapterLocale={zhCN}>
      <Drawer
        anchor="right"
        open={open}
        onClose={onClose}
        PaperProps={{
          sx: { width: 400, maxWidth: '90vw' },
        }}
      >
        <Box sx={{ p: 2 }}>
          {/* 头部 */}
          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <FilterList />
              <Typography variant="h6">过滤器</Typography>
              {getActiveFiltersCount() > 0 && (
                <Chip
                  label={getActiveFiltersCount()}
                  size="small"
                  color="primary"
                />
              )}
            </Box>
            <IconButton onClick={onClose}>
              <Close />
            </IconButton>
          </Box>
          
          {/* 快速操作 */}
          <Stack direction="row" spacing={1} sx={{ mb: 2 }}>
            <Button
              variant="outlined"
              size="small"
              startIcon={<Clear />}
              onClick={resetFilters}
              disabled={getActiveFiltersCount() === 0}
            >
              清空
            </Button>
            <Button
              variant="contained"
              size="small"
              startIcon={<Check />}
              onClick={applyFilters}
            >
              应用
            </Button>
          </Stack>
          
          <Divider sx={{ mb: 2 }} />
        </Box>
        
        <Box sx={{ flex: 1, overflow: 'auto', px: 2 }}>
          {/* 日期范围 */}
          <Accordion 
            expanded={expandedPanels.dateRange} 
            onChange={handlePanelChange('dateRange')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>日期范围</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <MuiDatePicker
                  label="开始日期"
                  value={localFilters.start_date ? new Date(localFilters.start_date) : null}
                  onChange={(date) => updateLocalFilter('start_date', date?.toISOString().split('T')[0])}
                  renderInput={(params) => <TextField {...params} size="small" />}
                />
                <MuiDatePicker
                  label="结束日期"
                  value={localFilters.end_date ? new Date(localFilters.end_date) : null}
                  onChange={(date) => updateLocalFilter('end_date', date?.toISOString().split('T')[0])}
                  renderInput={(params) => <TextField {...params} size="small" />}
                />
                
                {/* 快速日期选择 */}
                <FormControl component="fieldset">
                  <FormLabel component="legend">快速选择</FormLabel>
                  <RadioGroup
                    value={localFilters.date_preset || ''}
                    onChange={(e) => {
                      const preset = e.target.value;
                      updateLocalFilter('date_preset', preset);
                      
                      const now = new Date();
                      let startDate, endDate;
                      
                      switch (preset) {
                        case 'today':
                          startDate = endDate = now.toISOString().split('T')[0];
                          break;
                        case 'week':
                          startDate = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0];
                          endDate = now.toISOString().split('T')[0];
                          break;
                        case 'month':
                          startDate = new Date(now.getFullYear(), now.getMonth(), 1).toISOString().split('T')[0];
                          endDate = now.toISOString().split('T')[0];
                          break;
                        case 'year':
                          startDate = new Date(now.getFullYear(), 0, 1).toISOString().split('T')[0];
                          endDate = now.toISOString().split('T')[0];
                          break;
                        default:
                          startDate = endDate = null;
                      }
                      
                      updateLocalFilter('start_date', startDate);
                      updateLocalFilter('end_date', endDate);
                    }}
                  >
                    <FormControlLabel value="today" control={<Radio size="small" />} label="今天" />
                    <FormControlLabel value="week" control={<Radio size="small" />} label="最近一周" />
                    <FormControlLabel value="month" control={<Radio size="small" />} label="本月" />
                    <FormControlLabel value="year" control={<Radio size="small" />} label="今年" />
                  </RadioGroup>
                </FormControl>
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 文件类型 */}
          <Accordion 
            expanded={expandedPanels.fileType} 
            onChange={handlePanelChange('fileType')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>文件类型</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <FormGroup>
                {['JPEG', 'PNG', 'GIF', 'BMP', 'WebP', 'TIFF', 'SVG'].map((type) => (
                  <FormControlLabel
                    key={type}
                    control={
                      <Checkbox
                        size="small"
                        checked={localFilters.file_types?.includes(type.toLowerCase()) || false}
                        onChange={(e) => {
                          const currentTypes = localFilters.file_types || [];
                          const newTypes = e.target.checked
                            ? [...currentTypes, type.toLowerCase()]
                            : currentTypes.filter(t => t !== type.toLowerCase());
                          updateLocalFilter('file_types', newTypes);
                        }}
                      />
                    }
                    label={type}
                  />
                ))}
              </FormGroup>
            </AccordionDetails>
          </Accordion>
          
          {/* 文件大小 */}
          <Accordion 
            expanded={expandedPanels.fileSize} 
            onChange={handlePanelChange('fileSize')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>文件大小</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <Typography variant="body2" color="text.secondary">
                  大小范围: {formatFileSize(localFilters.min_size || 0)} - {formatFileSize(localFilters.max_size || 100 * 1024 * 1024)}
                </Typography>
                <Box>
                  <Typography gutterBottom>最小大小 (MB)</Typography>
                  <Slider
                    value={(localFilters.min_size || 0) / (1024 * 1024)}
                    onChange={(e, value) => updateLocalFilter('min_size', value * 1024 * 1024)}
                    min={0}
                    max={100}
                    step={0.1}
                    valueLabelDisplay="auto"
                    valueLabelFormat={(value) => `${value.toFixed(1)} MB`}
                  />
                </Box>
                <Box>
                  <Typography gutterBottom>最大大小 (MB)</Typography>
                  <Slider
                    value={(localFilters.max_size || 100 * 1024 * 1024) / (1024 * 1024)}
                    onChange={(e, value) => updateLocalFilter('max_size', value * 1024 * 1024)}
                    min={0}
                    max={100}
                    step={0.1}
                    valueLabelDisplay="auto"
                    valueLabelFormat={(value) => `${value.toFixed(1)} MB`}
                  />
                </Box>
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 图片尺寸 */}
          <Accordion 
            expanded={expandedPanels.dimensions} 
            onChange={handlePanelChange('dimensions')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>图片尺寸</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <FormControl size="small">
                  <InputLabel>方向</InputLabel>
                  <Select
                    value={localFilters.orientation || ''}
                    label="方向"
                    onChange={(e) => updateLocalFilter('orientation', e.target.value)}
                  >
                    <MenuItem value="">全部</MenuItem>
                    <MenuItem value="landscape">横向</MenuItem>
                    <MenuItem value="portrait">纵向</MenuItem>
                    <MenuItem value="square">正方形</MenuItem>
                  </Select>
                </FormControl>
                
                <TextField
                  label="最小宽度"
                  type="number"
                  size="small"
                  value={localFilters.min_width || ''}
                  onChange={(e) => updateLocalFilter('min_width', parseInt(e.target.value) || null)}
                />
                
                <TextField
                  label="最大宽度"
                  type="number"
                  size="small"
                  value={localFilters.max_width || ''}
                  onChange={(e) => updateLocalFilter('max_width', parseInt(e.target.value) || null)}
                />
                
                <TextField
                  label="最小高度"
                  type="number"
                  size="small"
                  value={localFilters.min_height || ''}
                  onChange={(e) => updateLocalFilter('min_height', parseInt(e.target.value) || null)}
                />
                
                <TextField
                  label="最大高度"
                  type="number"
                  size="small"
                  value={localFilters.max_height || ''}
                  onChange={(e) => updateLocalFilter('max_height', parseInt(e.target.value) || null)}
                />
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 标签 */}
          <Accordion 
            expanded={expandedPanels.tags} 
            onChange={handlePanelChange('tags')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>标签</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <Autocomplete
                  multiple
                  options={tags}
                  getOptionLabel={(option) => option.name}
                  value={tags.filter(tag => localFilters.tags?.includes(tag.id)) || []}
                  onChange={(e, value) => {
                    updateLocalFilter('tags', value.map(tag => tag.id));
                  }}
                  renderInput={(params) => (
                    <TextField
                      {...params}
                      label="选择标签"
                      size="small"
                      placeholder="搜索标签..."
                    />
                  )}
                  renderTags={(value, getTagProps) =>
                    value.map((option, index) => (
                      <Chip
                        variant="outlined"
                        label={option.name}
                        size="small"
                        {...getTagProps({ index })}
                      />
                    ))
                  }
                />
                
                <FormControl component="fieldset">
                  <FormLabel component="legend">标签匹配方式</FormLabel>
                  <RadioGroup
                    value={localFilters.tags_match || 'any'}
                    onChange={(e) => updateLocalFilter('tags_match', e.target.value)}
                  >
                    <FormControlLabel value="any" control={<Radio size="small" />} label="包含任一标签" />
                    <FormControlLabel value="all" control={<Radio size="small" />} label="包含所有标签" />
                  </RadioGroup>
                </FormControl>
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 人物 */}
          <Accordion 
            expanded={expandedPanels.persons} 
            onChange={handlePanelChange('persons')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>人物</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <Autocomplete
                  multiple
                  options={persons}
                  getOptionLabel={(option) => option.name || `未知人物 ${option.id}`}
                  value={persons.filter(person => localFilters.persons?.includes(person.id)) || []}
                  onChange={(e, value) => {
                    updateLocalFilter('persons', value.map(person => person.id));
                  }}
                  renderInput={(params) => (
                    <TextField
                      {...params}
                      label="选择人物"
                      size="small"
                      placeholder="搜索人物..."
                    />
                  )}
                  renderTags={(value, getTagProps) =>
                    value.map((option, index) => (
                      <Chip
                        variant="outlined"
                        label={option.name || `未知人物 ${option.id}`}
                        size="small"
                        {...getTagProps({ index })}
                      />
                    ))
                  }
                />
                
                <FormControlLabel
                  control={
                    <Checkbox
                      size="small"
                      checked={localFilters.has_faces || false}
                      onChange={(e) => updateLocalFilter('has_faces', e.target.checked || null)}
                    />
                  }
                  label="包含人脸"
                />
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 位置信息 */}
          <Accordion 
            expanded={expandedPanels.location} 
            onChange={handlePanelChange('location')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>位置信息</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <FormControlLabel
                  control={
                    <Checkbox
                      size="small"
                      checked={localFilters.has_location || false}
                      onChange={(e) => updateLocalFilter('has_location', e.target.checked || null)}
                    />
                  }
                  label="包含位置信息"
                />
                
                <TextField
                  label="城市"
                  size="small"
                  value={localFilters.city || ''}
                  onChange={(e) => updateLocalFilter('city', e.target.value)}
                />
                
                <TextField
                  label="国家"
                  size="small"
                  value={localFilters.country || ''}
                  onChange={(e) => updateLocalFilter('country', e.target.value)}
                />
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 相机信息 */}
          <Accordion 
            expanded={expandedPanels.camera} 
            onChange={handlePanelChange('camera')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>相机信息</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <TextField
                  label="相机品牌"
                  size="small"
                  value={localFilters.camera_make || ''}
                  onChange={(e) => updateLocalFilter('camera_make', e.target.value)}
                />
                
                <TextField
                  label="相机型号"
                  size="small"
                  value={localFilters.camera_model || ''}
                  onChange={(e) => updateLocalFilter('camera_model', e.target.value)}
                />
                
                <TextField
                  label="镜头型号"
                  size="small"
                  value={localFilters.lens_model || ''}
                  onChange={(e) => updateLocalFilter('lens_model', e.target.value)}
                />
              </Stack>
            </AccordionDetails>
          </Accordion>
          
          {/* 处理状态 */}
          <Accordion 
            expanded={expandedPanels.processing} 
            onChange={handlePanelChange('processing')}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography>处理状态</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <FormGroup>
                <FormControlLabel
                  control={
                    <Checkbox
                      size="small"
                      checked={localFilters.is_processed || false}
                      onChange={(e) => updateLocalFilter('is_processed', e.target.checked || null)}
                    />
                  }
                  label="已处理"
                />
                
                <FormControlLabel
                  control={
                    <Checkbox
                      size="small"
                      checked={localFilters.has_faces_detected || false}
                      onChange={(e) => updateLocalFilter('has_faces_detected', e.target.checked || null)}
                    />
                  }
                  label="已检测人脸"
                />
                
                <FormControlLabel
                  control={
                    <Checkbox
                      size="small"
                      checked={localFilters.has_objects_detected || false}
                      onChange={(e) => updateLocalFilter('has_objects_detected', e.target.checked || null)}
                    />
                  }
                  label="已检测物体"
                />
                
                <FormControlLabel
                  control={
                    <Checkbox
                      size="small"
                      checked={localFilters.has_scene_analyzed || false}
                      onChange={(e) => updateLocalFilter('has_scene_analyzed', e.target.checked || null)}
                    />
                  }
                  label="已分析场景"
                />
              </FormGroup>
            </AccordionDetails>
          </Accordion>
        </Box>
        
        {/* 底部操作栏 */}
        <Box sx={{ p: 2, borderTop: '1px solid', borderColor: 'divider' }}>
          <Stack direction="row" spacing={1}>
            <Button
              variant="outlined"
              onClick={resetFilters}
              disabled={getActiveFiltersCount() === 0}
              sx={{ flex: 1 }}
            >
              重置
            </Button>
            <Button
              variant="contained"
              onClick={applyFilters}
              sx={{ flex: 1 }}
            >
              应用过滤器
            </Button>
          </Stack>
        </Box>
      </Drawer>
    </LocalizationProvider>
  );
};

export default FilterPanel;