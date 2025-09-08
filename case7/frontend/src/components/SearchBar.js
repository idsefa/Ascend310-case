import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Box,
  TextField,
  InputAdornment,
  IconButton,
  Paper,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Typography,
  Chip,
  Stack,
  Divider,
  CircularProgress,
  Popper,
  ClickAwayListener,
} from '@mui/material';
import {
  Search,
  Clear,
  History,
  TrendingUp,
  PhotoLibrary,
  Person,
  LocalOffer,
  Place,
  DateRange,
  Camera,
} from '@mui/icons-material';
import { searchAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { debounce } from 'lodash';

const SearchBar = ({ value, onChange, placeholder = '搜索照片...', sx, ...props }) => {
  const { actions } = useApp();
  
  // 状态管理
  const [inputValue, setInputValue] = useState(value || '');
  const [suggestions, setSuggestions] = useState([]);
  const [searchHistory, setSearchHistory] = useState([]);
  const [popularSearches, setPopularSearches] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  
  const inputRef = useRef(null);
  const popperRef = useRef(null);

  // 同步外部value
  useEffect(() => {
    setInputValue(value || '');
  }, [value]);

  // 获取搜索建议
  const fetchSuggestions = useCallback(
    debounce(async (query) => {
      if (!query.trim()) {
        setSuggestions([]);
        return;
      }
      
      try {
        setLoading(true);
        const response = await searchAPI.getSearchSuggestions(query);
        setSuggestions(response.data.data || []);
      } catch (error) {
        console.error('Failed to fetch suggestions:', error);
        setSuggestions([]);
      } finally {
        setLoading(false);
      }
    }, 300),
    []
  );

  // 获取搜索历史
  const fetchSearchHistory = useCallback(async () => {
    try {
      const response = await searchAPI.getSearchHistory();
      setSearchHistory(response.data.data || []);
    } catch (error) {
      console.error('Failed to fetch search history:', error);
      setSearchHistory([]);
    }
  }, []);

  // 获取热门搜索
  const fetchPopularSearches = useCallback(async () => {
    try {
      const response = await searchAPI.getPopularSearches();
      setPopularSearches(response.data.data || []);
    } catch (error) {
      console.error('Failed to fetch popular searches:', error);
      setPopularSearches([]);
    }
  }, []);

  // 初始化数据
  useEffect(() => {
    fetchSearchHistory();
    fetchPopularSearches();
  }, [fetchSearchHistory, fetchPopularSearches]);

  // 处理输入变化
  const handleInputChange = (event) => {
    const newValue = event.target.value;
    setInputValue(newValue);
    setSelectedIndex(-1);
    
    if (newValue.trim()) {
      fetchSuggestions(newValue);
      setShowSuggestions(true);
    } else {
      setSuggestions([]);
      setShowSuggestions(false);
    }
  };

  // 处理搜索提交
  const handleSearch = (query = inputValue) => {
    const trimmedQuery = query.trim();
    if (!trimmedQuery) return;
    
    setShowSuggestions(false);
    setSelectedIndex(-1);
    
    // 调用外部onChange
    if (onChange) {
      onChange(trimmedQuery);
    }
    
    // 更新搜索历史
    fetchSearchHistory();
  };

  // 处理键盘事件
  const handleKeyDown = (event) => {
    if (!showSuggestions) return;
    
    const allItems = [
      ...suggestions.map(s => ({ ...s, type: 'suggestion' })),
      ...searchHistory.slice(0, 5).map(h => ({ ...h, type: 'history' })),
    ];
    
    switch (event.key) {
      case 'ArrowDown':
        event.preventDefault();
        setSelectedIndex(prev => 
          prev < allItems.length - 1 ? prev + 1 : prev
        );
        break;
      case 'ArrowUp':
        event.preventDefault();
        setSelectedIndex(prev => prev > -1 ? prev - 1 : -1);
        break;
      case 'Enter':
        event.preventDefault();
        if (selectedIndex >= 0 && selectedIndex < allItems.length) {
          const selectedItem = allItems[selectedIndex];
          setInputValue(selectedItem.query || selectedItem.text);
          handleSearch(selectedItem.query || selectedItem.text);
        } else {
          handleSearch();
        }
        break;
      case 'Escape':
        setShowSuggestions(false);
        setSelectedIndex(-1);
        inputRef.current?.blur();
        break;
      default:
        break;
    }
  };

  // 处理焦点
  const handleFocus = () => {
    if (inputValue.trim()) {
      fetchSuggestions(inputValue);
    }
    setShowSuggestions(true);
  };

  // 处理点击外部
  const handleClickAway = () => {
    setShowSuggestions(false);
    setSelectedIndex(-1);
  };

  // 清空输入
  const handleClear = () => {
    setInputValue('');
    setSuggestions([]);
    setShowSuggestions(false);
    setSelectedIndex(-1);
    
    if (onChange) {
      onChange('');
    }
    
    inputRef.current?.focus();
  };

  // 处理建议项点击
  const handleSuggestionClick = (item) => {
    const query = item.query || item.text;
    setInputValue(query);
    handleSearch(query);
  };

  // 删除搜索历史项
  const handleDeleteHistory = async (event, historyId) => {
    event.stopPropagation();
    try {
      await searchAPI.deleteSearchHistory(historyId);
      fetchSearchHistory();
    } catch (error) {
      console.error('Failed to delete search history:', error);
      actions.showError('删除搜索历史失败');
    }
  };

  // 获取建议项图标
  const getSuggestionIcon = (suggestion) => {
    switch (suggestion.type) {
      case 'person':
        return <Person />;
      case 'tag':
        return <LocalOffer />;
      case 'location':
        return <Place />;
      case 'date':
        return <DateRange />;
      case 'camera':
        return <Camera />;
      default:
        return <PhotoLibrary />;
    }
  };

  // 渲染建议列表
  const renderSuggestions = () => {
    const hasInput = inputValue.trim().length > 0;
    const hasSuggestions = suggestions.length > 0;
    const hasHistory = searchHistory.length > 0;
    const hasPopular = popularSearches.length > 0;
    
    if (!hasInput && !hasHistory && !hasPopular) {
      return (
        <Box sx={{ p: 2, textAlign: 'center' }}>
          <Typography variant="body2" color="text.secondary">
            开始输入以搜索照片
          </Typography>
        </Box>
      );
    }
    
    let currentIndex = 0;
    
    return (
      <List sx={{ py: 0, maxHeight: 400, overflow: 'auto' }}>
        {/* 搜索建议 */}
        {hasSuggestions && (
          <>
            <ListItem sx={{ py: 0.5, px: 2 }}>
              <Typography variant="caption" color="text.secondary">
                搜索建议
              </Typography>
            </ListItem>
            {suggestions.map((suggestion, index) => {
              const itemIndex = currentIndex++;
              return (
                <ListItem
                  key={`suggestion-${index}`}
                  button
                  selected={selectedIndex === itemIndex}
                  onClick={() => handleSuggestionClick(suggestion)}
                  sx={{ py: 0.5 }}
                >
                  <ListItemIcon sx={{ minWidth: 36 }}>
                    {getSuggestionIcon(suggestion)}
                  </ListItemIcon>
                  <ListItemText
                    primary={suggestion.text}
                    secondary={suggestion.description}
                  />
                  {suggestion.count && (
                    <Chip
                      label={suggestion.count}
                      size="small"
                      variant="outlined"
                    />
                  )}
                </ListItem>
              );
            })}
            {(hasHistory || hasPopular) && <Divider />}
          </>
        )}
        
        {/* 搜索历史 */}
        {hasHistory && (
          <>
            <ListItem sx={{ py: 0.5, px: 2 }}>
              <Typography variant="caption" color="text.secondary">
                最近搜索
              </Typography>
            </ListItem>
            {searchHistory.slice(0, 5).map((history, index) => {
              const itemIndex = currentIndex++;
              return (
                <ListItem
                  key={`history-${history.id}`}
                  button
                  selected={selectedIndex === itemIndex}
                  onClick={() => handleSuggestionClick(history)}
                  sx={{ py: 0.5 }}
                >
                  <ListItemIcon sx={{ minWidth: 36 }}>
                    <History />
                  </ListItemIcon>
                  <ListItemText
                    primary={history.query}
                    secondary={new Date(history.created_at).toLocaleDateString()}
                  />
                  <IconButton
                    size="small"
                    onClick={(e) => handleDeleteHistory(e, history.id)}
                  >
                    <Clear fontSize="small" />
                  </IconButton>
                </ListItem>
              );
            })}
            {hasPopular && <Divider />}
          </>
        )}
        
        {/* 热门搜索 */}
        {hasPopular && !hasInput && (
          <>
            <ListItem sx={{ py: 0.5, px: 2 }}>
              <Typography variant="caption" color="text.secondary">
                热门搜索
              </Typography>
            </ListItem>
            <ListItem sx={{ py: 1, px: 2 }}>
              <Stack direction="row" spacing={1} flexWrap="wrap">
                {popularSearches.slice(0, 10).map((popular, index) => (
                  <Chip
                    key={`popular-${index}`}
                    label={popular.query}
                    size="small"
                    variant="outlined"
                    icon={<TrendingUp />}
                    onClick={() => handleSuggestionClick(popular)}
                    sx={{ mb: 0.5 }}
                  />
                ))}
              </Stack>
            </ListItem>
          </>
        )}
        
        {/* 加载状态 */}
        {loading && (
          <ListItem sx={{ py: 2, justifyContent: 'center' }}>
            <CircularProgress size={20} />
          </ListItem>
        )}
      </List>
    );
  };

  return (
    <ClickAwayListener onClickAway={handleClickAway}>
      <Box sx={{ position: 'relative', ...sx }} {...props}>
        <TextField
          ref={inputRef}
          fullWidth
          value={inputValue}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
          onFocus={handleFocus}
          placeholder={placeholder}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <Search color="action" />
              </InputAdornment>
            ),
            endAdornment: inputValue && (
              <InputAdornment position="end">
                <IconButton
                  size="small"
                  onClick={handleClear}
                  edge="end"
                >
                  <Clear />
                </IconButton>
              </InputAdornment>
            ),
          }}
          onKeyPress={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              handleSearch();
            }
          }}
        />
        
        {/* 建议弹出框 */}
        <Popper
          ref={popperRef}
          open={showSuggestions}
          anchorEl={inputRef.current}
          placement="bottom-start"
          style={{ zIndex: 1300, width: inputRef.current?.offsetWidth }}
        >
          <Paper
            elevation={8}
            sx={{
              mt: 0.5,
              border: '1px solid',
              borderColor: 'divider',
              maxHeight: 400,
              overflow: 'hidden',
            }}
          >
            {renderSuggestions()}
          </Paper>
        </Popper>
      </Box>
    </ClickAwayListener>
  );
};

export default SearchBar;