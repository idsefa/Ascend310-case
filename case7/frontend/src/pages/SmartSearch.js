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
  Paper,
  Divider,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Slider,
  Autocomplete,
  Switch,
  FormControlLabel,
  Alert,
  CircularProgress,
  Tabs,
  Tab,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Avatar,
  Badge,
  Tooltip,
  Pagination,
  SpeedDial,
  SpeedDialAction,
  SpeedDialIcon,
} from '@mui/material';
import {
  Search,
  ExpandMore,
  FilterList,
  Clear,
  PhotoLibrary,
  Person,
  LocationOn,
  DateRange,
  Palette,
  Tag,
  Face,
  AutoAwesome,
  Visibility,
  Star,
  StarBorder,
  Download,
  Share,
  Edit,
  Delete,
  Collections,
  Timeline,
  TrendingUp,
  History,
  Bookmark,
  BookmarkBorder,
  Refresh,
  SavedSearch,
  SearchOff,
  ImageSearch,
  CameraAlt,
} from '@mui/icons-material';
import { DatePicker } from '@mui/x-date-pickers/DatePicker';
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider';
import { AdapterDateFns } from '@mui/x-date-pickers/AdapterDateFns';
import { zhCN } from 'date-fns/locale';
import { searchAPI, photoAPI, tagAPI, personAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';

const SmartSearch = () => {
  const { actions } = useApp();
  
  // 状态管理
  const [searchResults, setSearchResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [currentTab, setCurrentTab] = useState(0); // 0: 智能搜索, 1: 高级搜索, 2: 相似搜索
  
  // 搜索参数
  const [searchQuery, setSearchQuery] = useState('');
  const [searchHistory, setSearchHistory] = useState([]);
  const [searchSuggestions, setSuggestions] = useState([]);
  const [savedSearches, setSavedSearches] = useState([]);
  
  // 高级搜索参数
  const [advancedFilters, setAdvancedFilters] = useState({
    tags: [],
    persons: [],
    dateRange: { start: null, end: null },
    location: '',
    fileType: '',
    resolution: { min: '', max: '' },
    fileSize: { min: 0, max: 100 }, // MB
    colors: [],
    orientation: '', // 'landscape' | 'portrait' | 'square'
    hasLocation: null,
    hasFaces: null,
    isProcessed: null,
    isFavorite: null,
    rating: { min: 0, max: 5 },
  });
  
  // 相似搜索参数
  const [similarSearchImage, setSimilarSearchImage] = useState(null);
  const [similarityThreshold, setSimilarityThreshold] = useState(0.7);
  
  // 选项数据
  const [availableTags, setAvailableTags] = useState([]);
  const [availablePersons, setAvailablePersons] = useState([]);
  const [popularTags, setPopularTags] = useState([]);
  const [trendingSearches, setTrendingSearches] = useState([]);
  
  // 分页
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const pageSize = 20;
  
  // 结果显示
  const [selectedPhotos, setSelectedPhotos] = useState([]);
  const [viewMode, setViewMode] = useState('grid');

  // 初始化数据
  useEffect(() => {
    loadInitialData();
    loadSearchHistory();
    loadSavedSearches();
  }, []);

  // 加载初始数据
  const loadInitialData = async () => {
    try {
      const [tagsResponse, personsResponse, popularTagsResponse, trendingResponse] = await Promise.all([
        tagAPI.getTags({ limit: 100 }),
        personAPI.getPersons({ limit: 100 }),
        tagAPI.getPopularTags(10),
        searchAPI.getTrendingSearches(10),
      ]);
      
      setAvailableTags(tagsResponse.data.data || []);
      setAvailablePersons(personsResponse.data.data || []);
      setPopularTags(popularTagsResponse.data || []);
      setTrendingSearches(trendingResponse.data || []);
    } catch (error) {
      console.error('Failed to load initial data:', error);
    }
  };

  // 加载搜索历史
  const loadSearchHistory = () => {
    const history = JSON.parse(localStorage.getItem('searchHistory') || '[]');
    setSearchHistory(history.slice(0, 10)); // 只保留最近10条
  };

  // 保存搜索历史
  const saveSearchHistory = (query) => {
    if (!query.trim()) return;
    
    const history = JSON.parse(localStorage.getItem('searchHistory') || '[]');
    const newHistory = [query, ...history.filter(h => h !== query)].slice(0, 10);
    localStorage.setItem('searchHistory', JSON.stringify(newHistory));
    setSearchHistory(newHistory);
  };

  // 加载保存的搜索
  const loadSavedSearches = async () => {
    try {
      const response = await searchAPI.getSavedSearches();
      setSavedSearches(response.data || []);
    } catch (error) {
      console.error('Failed to load saved searches:', error);
    }
  };

  // 智能搜索
  const handleSmartSearch = async (query = searchQuery) => {
    if (!query.trim()) return;
    
    try {
      setLoading(true);
      const response = await searchAPI.smartSearch({
        query,
        page,
        limit: pageSize,
      });
      
      const data = response.data;
      setSearchResults(data.data || []);
      setTotalPages(Math.ceil((data.total || 0) / pageSize));
      setTotalCount(data.total || 0);
      
      saveSearchHistory(query);
    } catch (error) {
      console.error('Smart search failed:', error);
      actions.showError('搜索失败');
    } finally {
      setLoading(false);
    }
  };

  // 高级搜索
  const handleAdvancedSearch = async () => {
    try {
      setLoading(true);
      const response = await searchAPI.advancedSearch({
        ...advancedFilters,
        page,
        limit: pageSize,
      });
      
      const data = response.data;
      setSearchResults(data.data || []);
      setTotalPages(Math.ceil((data.total || 0) / pageSize));
      setTotalCount(data.total || 0);
    } catch (error) {
      console.error('Advanced search failed:', error);
      actions.showError('高级搜索失败');
    } finally {
      setLoading(false);
    }
  };

  // 相似搜索
  const handleSimilarSearch = async (imageId = similarSearchImage) => {
    if (!imageId) return;
    
    try {
      setLoading(true);
      const response = await searchAPI.findSimilarPhotos(imageId, pageSize, {
        threshold: similarityThreshold,
        page,
      });
      
      const data = response.data;
      setSearchResults(data.data || []);
      setTotalPages(Math.ceil((data.total || 0) / pageSize));
      setTotalCount(data.total || 0);
    } catch (error) {
      console.error('Similar search failed:', error);
      actions.showError('相似搜索失败');
    } finally {
      setLoading(false);
    }
  };

  // 获取搜索建议
  const getSearchSuggestions = async (query) => {
    if (!query.trim()) {
      setSuggestions([]);
      return;
    }
    
    try {
      const response = await searchAPI.getSearchSuggestions(query);
      setSuggestions(response.data || []);
    } catch (error) {
      console.error('Failed to get suggestions:', error);
    }
  };

  // 保存搜索
  const handleSaveSearch = async () => {
    try {
      const searchData = {
        name: `搜索 - ${new Date().toLocaleString()}`,
        query: searchQuery,
        filters: currentTab === 1 ? advancedFilters : null,
        type: currentTab === 0 ? 'smart' : currentTab === 1 ? 'advanced' : 'similar',
      };
      
      await searchAPI.saveSearch(searchData);
      actions.showSuccess('搜索已保存');
      loadSavedSearches();
    } catch (error) {
      console.error('Failed to save search:', error);
      actions.showError('保存搜索失败');
    }
  };

  // 清除搜索结果
  const clearSearchResults = () => {
    setSearchResults([]);
    setSearchQuery('');
    setPage(1);
    setTotalPages(1);
    setTotalCount(0);
  };

  // 重置高级搜索过滤器
  const resetAdvancedFilters = () => {
    setAdvancedFilters({
      tags: [],
      persons: [],
      dateRange: { start: null, end: null },
      location: '',
      fileType: '',
      resolution: { min: '', max: '' },
      fileSize: { min: 0, max: 100 },
      colors: [],
      orientation: '',
      hasLocation: null,
      hasFaces: null,
      isProcessed: null,
      isFavorite: null,
      rating: { min: 0, max: 5 },
    });
  };

  // 渲染智能搜索面板
  const renderSmartSearchPanel = () => (
    <Box sx={{ mb: 3 }}>
      <Stack spacing={2}>
        <TextField
          fullWidth
          placeholder="输入任何内容进行智能搜索..."
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            getSearchSuggestions(e.target.value);
          }}
          onKeyPress={(e) => e.key === 'Enter' && handleSmartSearch()}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <Search />
              </InputAdornment>
            ),
            endAdornment: (
              <InputAdornment position="end">
                <IconButton onClick={() => handleSmartSearch()}>
                  <Search />
                </IconButton>
              </InputAdornment>
            ),
          }}
        />
        
        {/* 搜索建议 */}
        {searchSuggestions.length > 0 && (
          <Paper sx={{ p: 1 }}>
            <Typography variant="body2" color="text.secondary" gutterBottom>
              搜索建议:
            </Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              {searchSuggestions.map((suggestion, index) => (
                <Chip
                  key={index}
                  label={suggestion}
                  size="small"
                  onClick={() => {
                    setSearchQuery(suggestion);
                    handleSmartSearch(suggestion);
                  }}
                  sx={{ mb: 1 }}
                />
              ))}
            </Stack>
          </Paper>
        )}
        
        {/* 热门标签 */}
        {popularTags.length > 0 && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <TrendingUp sx={{ mr: 1, verticalAlign: 'middle' }} />
              热门标签
            </Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              {popularTags.map((tag) => (
                <Chip
                  key={tag.id}
                  label={tag.name}
                  variant="outlined"
                  onClick={() => {
                    setSearchQuery(tag.name);
                    handleSmartSearch(tag.name);
                  }}
                  sx={{ mb: 1 }}
                />
              ))}
            </Stack>
          </Paper>
        )}
        
        {/* 搜索历史 */}
        {searchHistory.length > 0 && (
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>
              <History sx={{ mr: 1, verticalAlign: 'middle' }} />
              搜索历史
            </Typography>
            <List dense>
              {searchHistory.map((query, index) => (
                <ListItem
                  key={index}
                  button
                  onClick={() => {
                    setSearchQuery(query);
                    handleSmartSearch(query);
                  }}
                >
                  <ListItemIcon>
                    <History fontSize="small" />
                  </ListItemIcon>
                  <ListItemText primary={query} />
                </ListItem>
              ))}
            </List>
          </Paper>
        )}
      </Stack>
    </Box>
  );

  // 渲染高级搜索面板
  const renderAdvancedSearchPanel = () => (
    <Box sx={{ mb: 3 }}>
      <Stack spacing={2}>
        {/* 基本搜索 */}
        <TextField
          fullWidth
          label="关键词"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="输入搜索关键词..."
        />
        
        {/* 标签过滤 */}
        <Autocomplete
          multiple
          options={availableTags}
          getOptionLabel={(option) => option.name}
          value={advancedFilters.tags}
          onChange={(e, newValue) => setAdvancedFilters({ ...advancedFilters, tags: newValue })}
          renderInput={(params) => (
            <TextField {...params} label="标签" placeholder="选择标签" />
          )}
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
        />
        
        {/* 人物过滤 */}
        <Autocomplete
          multiple
          options={availablePersons}
          getOptionLabel={(option) => option.name}
          value={advancedFilters.persons}
          onChange={(e, newValue) => setAdvancedFilters({ ...advancedFilters, persons: newValue })}
          renderInput={(params) => (
            <TextField {...params} label="人物" placeholder="选择人物" />
          )}
          renderTags={(value, getTagProps) =>
            value.map((option, index) => (
              <Chip
                variant="outlined"
                label={option.name}
                avatar={<Avatar sx={{ width: 24, height: 24 }}>{option.name.charAt(0)}</Avatar>}
                {...getTagProps({ index })}
                key={option.id}
              />
            ))
          }
        />
        
        {/* 日期范围 */}
        <LocalizationProvider dateAdapter={AdapterDateFns} adapterLocale={zhCN}>
          <Grid container spacing={2}>
            <Grid item xs={6}>
              <DatePicker
                label="开始日期"
                value={advancedFilters.dateRange.start}
                onChange={(value) => setAdvancedFilters({
                  ...advancedFilters,
                  dateRange: { ...advancedFilters.dateRange, start: value }
                })}
                renderInput={(params) => <TextField {...params} fullWidth />}
              />
            </Grid>
            <Grid item xs={6}>
              <DatePicker
                label="结束日期"
                value={advancedFilters.dateRange.end}
                onChange={(value) => setAdvancedFilters({
                  ...advancedFilters,
                  dateRange: { ...advancedFilters.dateRange, end: value }
                })}
                renderInput={(params) => <TextField {...params} fullWidth />}
              />
            </Grid>
          </Grid>
        </LocalizationProvider>
        
        {/* 位置 */}
        <TextField
          fullWidth
          label="位置"
          value={advancedFilters.location}
          onChange={(e) => setAdvancedFilters({ ...advancedFilters, location: e.target.value })}
          placeholder="输入位置信息..."
        />
        
        {/* 文件类型和方向 */}
        <Grid container spacing={2}>
          <Grid item xs={6}>
            <FormControl fullWidth>
              <InputLabel>文件类型</InputLabel>
              <Select
                value={advancedFilters.fileType}
                onChange={(e) => setAdvancedFilters({ ...advancedFilters, fileType: e.target.value })}
                label="文件类型"
              >
                <MenuItem value="">全部</MenuItem>
                <MenuItem value="jpg">JPG</MenuItem>
                <MenuItem value="png">PNG</MenuItem>
                <MenuItem value="gif">GIF</MenuItem>
                <MenuItem value="bmp">BMP</MenuItem>
                <MenuItem value="tiff">TIFF</MenuItem>
              </Select>
            </FormControl>
          </Grid>
          <Grid item xs={6}>
            <FormControl fullWidth>
              <InputLabel>方向</InputLabel>
              <Select
                value={advancedFilters.orientation}
                onChange={(e) => setAdvancedFilters({ ...advancedFilters, orientation: e.target.value })}
                label="方向"
              >
                <MenuItem value="">全部</MenuItem>
                <MenuItem value="landscape">横向</MenuItem>
                <MenuItem value="portrait">纵向</MenuItem>
                <MenuItem value="square">正方形</MenuItem>
              </Select>
            </FormControl>
          </Grid>
        </Grid>
        
        {/* 文件大小 */}
        <Box>
          <Typography gutterBottom>文件大小 (MB)</Typography>
          <Slider
            value={[advancedFilters.fileSize.min, advancedFilters.fileSize.max]}
            onChange={(e, newValue) => setAdvancedFilters({
              ...advancedFilters,
              fileSize: { min: newValue[0], max: newValue[1] }
            })}
            valueLabelDisplay="auto"
            min={0}
            max={100}
            marks={[
              { value: 0, label: '0MB' },
              { value: 50, label: '50MB' },
              { value: 100, label: '100MB+' },
            ]}
          />
        </Box>
        
        {/* 评分 */}
        <Box>
          <Typography gutterBottom>评分</Typography>
          <Slider
            value={[advancedFilters.rating.min, advancedFilters.rating.max]}
            onChange={(e, newValue) => setAdvancedFilters({
              ...advancedFilters,
              rating: { min: newValue[0], max: newValue[1] }
            })}
            valueLabelDisplay="auto"
            min={0}
            max={5}
            step={1}
            marks={[
              { value: 0, label: '0星' },
              { value: 3, label: '3星' },
              { value: 5, label: '5星' },
            ]}
          />
        </Box>
        
        {/* 布尔过滤器 */}
        <Grid container spacing={2}>
          <Grid item xs={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={advancedFilters.hasLocation === true}
                  onChange={(e) => setAdvancedFilters({
                    ...advancedFilters,
                    hasLocation: e.target.checked ? true : null
                  })}
                />
              }
              label="有位置信息"
            />
          </Grid>
          <Grid item xs={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={advancedFilters.hasFaces === true}
                  onChange={(e) => setAdvancedFilters({
                    ...advancedFilters,
                    hasFaces: e.target.checked ? true : null
                  })}
                />
              }
              label="包含人脸"
            />
          </Grid>
          <Grid item xs={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={advancedFilters.isProcessed === true}
                  onChange={(e) => setAdvancedFilters({
                    ...advancedFilters,
                    isProcessed: e.target.checked ? true : null
                  })}
                />
              }
              label="已处理"
            />
          </Grid>
          <Grid item xs={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={advancedFilters.isFavorite === true}
                  onChange={(e) => setAdvancedFilters({
                    ...advancedFilters,
                    isFavorite: e.target.checked ? true : null
                  })}
                />
              }
              label="收藏"
            />
          </Grid>
        </Grid>
        
        {/* 操作按钮 */}
        <Stack direction="row" spacing={2}>
          <Button
            variant="contained"
            onClick={handleAdvancedSearch}
            startIcon={<Search />}
            disabled={loading}
          >
            搜索
          </Button>
          <Button
            variant="outlined"
            onClick={resetAdvancedFilters}
            startIcon={<Clear />}
          >
            重置
          </Button>
        </Stack>
      </Stack>
    </Box>
  );

  // 渲染相似搜索面板
  const renderSimilarSearchPanel = () => (
    <Box sx={{ mb: 3 }}>
      <Stack spacing={2}>
        <Alert severity="info">
          上传一张图片或选择一张现有照片来查找相似的图片
        </Alert>
        
        {/* 图片上传区域 */}
        <Paper
          sx={{
            p: 4,
            textAlign: 'center',
            border: '2px dashed',
            borderColor: 'divider',
            cursor: 'pointer',
            '&:hover': {
              borderColor: 'primary.main',
              bgcolor: 'action.hover',
            },
          }}
          onClick={() => {
            // TODO: 实现图片上传
            actions.showInfo('图片上传功能开发中');
          }}
        >
          <CameraAlt sx={{ fontSize: 48, color: 'text.secondary', mb: 2 }} />
          <Typography variant="h6" gutterBottom>
            点击上传图片
          </Typography>
          <Typography variant="body2" color="text.secondary">
            支持 JPG、PNG、GIF 格式
          </Typography>
        </Paper>
        
        {/* 相似度阈值 */}
        <Box>
          <Typography gutterBottom>
            相似度阈值: {(similarityThreshold * 100).toFixed(0)}%
          </Typography>
          <Slider
            value={similarityThreshold}
            onChange={(e, newValue) => setSimilarityThreshold(newValue)}
            min={0.1}
            max={1.0}
            step={0.1}
            valueLabelDisplay="auto"
            valueLabelFormat={(value) => `${(value * 100).toFixed(0)}%`}
            marks={[
              { value: 0.1, label: '10%' },
              { value: 0.5, label: '50%' },
              { value: 0.9, label: '90%' },
            ]}
          />
        </Box>
        
        <Button
          variant="contained"
          onClick={() => handleSimilarSearch()}
          startIcon={<ImageSearch />}
          disabled={!similarSearchImage || loading}
        >
          查找相似图片
        </Button>
      </Stack>
    </Box>
  );

  // 渲染搜索结果
  const renderSearchResults = () => {
    if (loading) {
      return (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      );
    }
    
    if (searchResults.length === 0) {
      return (
        <Alert severity="info" icon={<SearchOff />}>
          没有找到匹配的照片，请尝试其他搜索条件
        </Alert>
      );
    }
    
    return (
      <Box>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6">
            搜索结果 ({totalCount} 张照片)
          </Typography>
          <Stack direction="row" spacing={1}>
            <Button
              variant="outlined"
              startIcon={<SavedSearch />}
              onClick={handleSaveSearch}
              size="small"
            >
              保存搜索
            </Button>
            <Button
              variant="outlined"
              startIcon={<Clear />}
              onClick={clearSearchResults}
              size="small"
            >
              清除结果
            </Button>
          </Stack>
        </Box>
        
        <Grid container spacing={2}>
          {searchResults.map((photo) => (
            <Grid item xs={12} sm={6} md={4} lg={3} key={photo.id}>
              <Card
                sx={{
                  '&:hover': {
                    boxShadow: 4,
                  },
                }}
              >
                <CardMedia
                  component="img"
                  sx={{
                    aspectRatio: '1',
                    objectFit: 'cover',
                  }}
                  image={photoAPI.getThumbnail(photo.id, 'medium')}
                  alt={photo.filename}
                />
                <CardContent sx={{ p: 1 }}>
                  <Typography variant="body2" noWrap>
                    {photo.filename}
                  </Typography>
                  {photo.similarity && (
                    <Typography variant="caption" color="text.secondary">
                      相似度: {(photo.similarity * 100).toFixed(1)}%
                    </Typography>
                  )}
                </CardContent>
                <CardActions sx={{ p: 1, pt: 0 }}>
                  <IconButton size="small">
                    {photo.is_favorite ? <Star color="warning" /> : <StarBorder />}
                  </IconButton>
                  <IconButton size="small">
                    <Download />
                  </IconButton>
                  <IconButton size="small">
                    <Share />
                  </IconButton>
                </CardActions>
              </Card>
            </Grid>
          ))}
        </Grid>
        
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
      </Box>
    );
  };

  return (
    <Box sx={{ p: 3 }}>
      <Typography variant="h4" gutterBottom>
        智能搜索
      </Typography>
      
      {/* 搜索标签页 */}
      <Paper sx={{ mb: 3 }}>
        <Tabs
          value={currentTab}
          onChange={(e, newValue) => setCurrentTab(newValue)}
          sx={{ borderBottom: 1, borderColor: 'divider' }}
        >
          <Tab
            label="智能搜索"
            icon={<AutoAwesome />}
            iconPosition="start"
          />
          <Tab
            label="高级搜索"
            icon={<FilterList />}
            iconPosition="start"
          />
          <Tab
            label="相似搜索"
            icon={<ImageSearch />}
            iconPosition="start"
          />
        </Tabs>
        
        <Box sx={{ p: 3 }}>
          {currentTab === 0 && renderSmartSearchPanel()}
          {currentTab === 1 && renderAdvancedSearchPanel()}
          {currentTab === 2 && renderSimilarSearchPanel()}
        </Box>
      </Paper>
      
      {/* 搜索结果 */}
      {renderSearchResults()}
      
      {/* 保存的搜索 */}
      {savedSearches.length > 0 && (
        <SpeedDial
          ariaLabel="保存的搜索"
          sx={{ position: 'fixed', bottom: 16, right: 16 }}
          icon={<SpeedDialIcon icon={<Bookmark />} openIcon={<BookmarkBorder />} />}
        >
          {savedSearches.slice(0, 5).map((search) => (
            <SpeedDialAction
              key={search.id}
              icon={<SavedSearch />}
              tooltipTitle={search.name}
              onClick={() => {
                // TODO: 加载保存的搜索
                actions.showInfo('加载保存的搜索功能开发中');
              }}
            />
          ))}
        </SpeedDial>
      )}
    </Box>
  );
};

export default SmartSearch;