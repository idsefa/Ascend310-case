import React, { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Paper,
  Grid,
  Card,
  CardContent,
  CardActions,
  Button,
  Switch,
  FormControlLabel,
  TextField,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  Slider,
  Divider,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  ListItemSecondaryAction,
  IconButton,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Alert,
  Chip,
  Stack,
  LinearProgress,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Tab,
  Tabs,
  Avatar,
  Badge,
  Tooltip,
  CircularProgress,
} from '@mui/material';
import {
  Settings as SettingsIcon,
  Storage,
  Security,
  Palette,
  Language,
  Notifications,
  CloudSync,
  Backup,
  Delete,
  Refresh,
  Save,
  RestoreFromTrash,
  ExpandMore,
  Edit,
  Visibility,
  VisibilityOff,
  FolderOpen,
  CloudUpload,
  CloudDownload,
  Schedule,
  Memory,
  Speed,
  PhotoLibrary,
  Person,
  Tag,
  Collections,
  Analytics,
  BugReport,
  Info,
  Warning,
  Error,
  CheckCircle,
  Cancel,
  Update,
  GetApp,
  SystemUpdate,
} from '@mui/icons-material';
import { systemAPI, configAPI } from '../services/api';
import { useApp } from '../contexts/AppContext';

const Settings = () => {
  const { state, actions } = useApp();
  const [currentTab, setCurrentTab] = useState(0);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  
  // 系统设置
  const [systemSettings, setSystemSettings] = useState({
    theme: 'auto', // 'light' | 'dark' | 'auto'
    language: 'zh-CN',
    autoSave: true,
    autoBackup: true,
    backupInterval: 24, // hours
    maxBackups: 10,
    enableNotifications: true,
    enableSounds: true,
    enableAnimations: true,
    compactMode: false,
  });
  
  // 存储设置
  const [storageSettings, setStorageSettings] = useState({
    storagePath: '',
    thumbnailPath: '',
    tempPath: '',
    maxFileSize: 100, // MB
    allowedFormats: ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff'],
    autoCleanup: true,
    cleanupInterval: 7, // days
    compressionQuality: 85,
    generateThumbnails: true,
    thumbnailSizes: ['small', 'medium', 'large'],
  });
  
  // AI设置
  const [aiSettings, setAiSettings] = useState({
    enableFaceRecognition: true,
    enableObjectDetection: true,
    enableSceneAnalysis: true,
    enableOCR: true,
    processingQuality: 'high', // 'low' | 'medium' | 'high'
    batchSize: 10,
    maxConcurrency: 4,
    confidenceThreshold: 0.7,
    enableGPUAcceleration: true,
    modelPath: '',
  });
  
  // 隐私设置
  const [privacySettings, setPrivacySettings] = useState({
    enableAnalytics: false,
    enableCrashReporting: true,
    enableUsageStats: false,
    shareAnonymousData: false,
    enableLocationTracking: false,
    enableFaceIndexing: true,
    dataRetentionDays: 365,
    enableEncryption: false,
  });
  
  // 同步设置
  const [syncSettings, setSyncSettings] = useState({
    enableCloudSync: false,
    cloudProvider: '', // 'google' | 'onedrive' | 'dropbox'
    syncInterval: 60, // minutes
    syncOnlyWiFi: true,
    syncThumbnails: true,
    syncMetadata: true,
    syncSettings: true,
    maxSyncSize: 1000, // MB
  });
  
  // 系统信息
  const [systemInfo, setSystemInfo] = useState({
    version: '',
    buildDate: '',
    platform: '',
    nodeVersion: '',
    pythonVersion: '',
    totalPhotos: 0,
    totalPersons: 0,
    totalTags: 0,
    totalAlbums: 0,
    storageUsed: 0,
    storageTotal: 0,
    memoryUsage: 0,
    cpuUsage: 0,
    uptime: 0,
  });
  
  // 对话框状态
  const [showPathDialog, setShowPathDialog] = useState(false);
  const [showResetDialog, setShowResetDialog] = useState(false);
  const [showBackupDialog, setShowBackupDialog] = useState(false);
  const [pathType, setPathType] = useState('');
  const [newPath, setNewPath] = useState('');
  
  // 备份状态
  const [backupProgress, setBackupProgress] = useState(0);
  const [backupStatus, setBackupStatus] = useState('');
  const [backupList, setBackupList] = useState([]);

  // 初始化
  useEffect(() => {
    loadSettings();
    loadSystemInfo();
    loadBackupList();
  }, []);

  // 加载设置
  const loadSettings = async () => {
    try {
      setLoading(true);
      const response = await configAPI.getConfig();
      const config = response.data;
      
      if (config.system) setSystemSettings({ ...systemSettings, ...config.system });
      if (config.storage) setStorageSettings({ ...storageSettings, ...config.storage });
      if (config.ai) setAiSettings({ ...aiSettings, ...config.ai });
      if (config.privacy) setPrivacySettings({ ...privacySettings, ...config.privacy });
      if (config.sync) setSyncSettings({ ...syncSettings, ...config.sync });
    } catch (error) {
      console.error('Failed to load settings:', error);
      actions.showError('加载设置失败');
    } finally {
      setLoading(false);
    }
  };

  // 保存设置
  const saveSettings = async () => {
    try {
      setSaving(true);
      const config = {
        system: systemSettings,
        storage: storageSettings,
        ai: aiSettings,
        privacy: privacySettings,
        sync: syncSettings,
      };
      
      await configAPI.updateConfig(config);
      actions.showSuccess('设置已保存');
    } catch (error) {
      console.error('Failed to save settings:', error);
      actions.showError('保存设置失败');
    } finally {
      setSaving(false);
    }
  };

  // 加载系统信息
  const loadSystemInfo = async () => {
    try {
      const response = await systemAPI.getSystemInfo();
      setSystemInfo(response.data);
    } catch (error) {
      console.error('Failed to load system info:', error);
    }
  };

  // 加载备份列表
  const loadBackupList = async () => {
    try {
      const response = await systemAPI.getBackups();
      setBackupList(response.data || []);
    } catch (error) {
      console.error('Failed to load backup list:', error);
    }
  };

  // 创建备份
  const createBackup = async () => {
    try {
      setBackupProgress(0);
      setBackupStatus('正在创建备份...');
      setShowBackupDialog(true);
      
      const response = await systemAPI.createBackup();
      const backupId = response.data.id;
      
      // 监控备份进度
      const interval = setInterval(async () => {
        try {
          const statusResponse = await systemAPI.getBackupStatus(backupId);
          const status = statusResponse.data;
          
          setBackupProgress(status.progress || 0);
          setBackupStatus(status.message || '');
          
          if (status.completed) {
            clearInterval(interval);
            setBackupProgress(100);
            setBackupStatus('备份完成');
            loadBackupList();
            setTimeout(() => setShowBackupDialog(false), 2000);
          }
        } catch (error) {
          clearInterval(interval);
          setBackupStatus('备份失败');
        }
      }, 1000);
    } catch (error) {
      console.error('Failed to create backup:', error);
      actions.showError('创建备份失败');
      setShowBackupDialog(false);
    }
  };

  // 恢复备份
  const restoreBackup = async (backupId) => {
    try {
      await systemAPI.restoreBackup(backupId);
      actions.showSuccess('备份恢复成功，请重启应用');
    } catch (error) {
      console.error('Failed to restore backup:', error);
      actions.showError('恢复备份失败');
    }
  };

  // 删除备份
  const deleteBackup = async (backupId) => {
    try {
      await systemAPI.deleteBackup(backupId);
      actions.showSuccess('备份已删除');
      loadBackupList();
    } catch (error) {
      console.error('Failed to delete backup:', error);
      actions.showError('删除备份失败');
    }
  };

  // 重置设置
  const resetSettings = async () => {
    try {
      await configAPI.resetConfig();
      actions.showSuccess('设置已重置');
      loadSettings();
      setShowResetDialog(false);
    } catch (error) {
      console.error('Failed to reset settings:', error);
      actions.showError('重置设置失败');
    }
  };

  // 选择路径
  const selectPath = async () => {
    try {
      // TODO: 实现文件夹选择对话框
      actions.showInfo('文件夹选择功能开发中');
    } catch (error) {
      console.error('Failed to select path:', error);
    }
  };

  // 渲染通用设置
  const renderGeneralSettings = () => (
    <Stack spacing={3}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Palette sx={{ mr: 1, verticalAlign: 'middle' }} />
            外观设置
          </Typography>
          
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6}>
              <FormControl fullWidth>
                <InputLabel>主题</InputLabel>
                <Select
                  value={systemSettings.theme}
                  onChange={(e) => setSystemSettings({ ...systemSettings, theme: e.target.value })}
                  label="主题"
                >
                  <MenuItem value="light">浅色</MenuItem>
                  <MenuItem value="dark">深色</MenuItem>
                  <MenuItem value="auto">跟随系统</MenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12} sm={6}>
              <FormControl fullWidth>
                <InputLabel>语言</InputLabel>
                <Select
                  value={systemSettings.language}
                  onChange={(e) => setSystemSettings({ ...systemSettings, language: e.target.value })}
                  label="语言"
                >
                  <MenuItem value="zh-CN">简体中文</MenuItem>
                  <MenuItem value="en-US">English</MenuItem>
                  <MenuItem value="ja-JP">日本語</MenuItem>
                </Select>
              </FormControl>
            </Grid>
          </Grid>
          
          <Box sx={{ mt: 2 }}>
            <FormControlLabel
              control={
                <Switch
                  checked={systemSettings.enableAnimations}
                  onChange={(e) => setSystemSettings({ ...systemSettings, enableAnimations: e.target.checked })}
                />
              }
              label="启用动画效果"
            />
          </Box>
          
          <FormControlLabel
            control={
              <Switch
                checked={systemSettings.compactMode}
                onChange={(e) => setSystemSettings({ ...systemSettings, compactMode: e.target.checked })}
              />
            }
            label="紧凑模式"
          />
        </CardContent>
      </Card>
      
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Notifications sx={{ mr: 1, verticalAlign: 'middle' }} />
            通知设置
          </Typography>
          
          <FormControlLabel
            control={
              <Switch
                checked={systemSettings.enableNotifications}
                onChange={(e) => setSystemSettings({ ...systemSettings, enableNotifications: e.target.checked })}
              />
            }
            label="启用通知"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={systemSettings.enableSounds}
                onChange={(e) => setSystemSettings({ ...systemSettings, enableSounds: e.target.checked })}
              />
            }
            label="启用声音"
          />
        </CardContent>
      </Card>
      
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Save sx={{ mr: 1, verticalAlign: 'middle' }} />
            自动保存设置
          </Typography>
          
          <FormControlLabel
            control={
              <Switch
                checked={systemSettings.autoSave}
                onChange={(e) => setSystemSettings({ ...systemSettings, autoSave: e.target.checked })}
              />
            }
            label="启用自动保存"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={systemSettings.autoBackup}
                onChange={(e) => setSystemSettings({ ...systemSettings, autoBackup: e.target.checked })}
              />
            }
            label="启用自动备份"
          />
          
          {systemSettings.autoBackup && (
            <Box sx={{ mt: 2 }}>
              <Typography gutterBottom>
                备份间隔: {systemSettings.backupInterval} 小时
              </Typography>
              <Slider
                value={systemSettings.backupInterval}
                onChange={(e, value) => setSystemSettings({ ...systemSettings, backupInterval: value })}
                min={1}
                max={168}
                step={1}
                valueLabelDisplay="auto"
                marks={[
                  { value: 1, label: '1h' },
                  { value: 24, label: '1d' },
                  { value: 168, label: '1w' },
                ]}
              />
            </Box>
          )}
        </CardContent>
      </Card>
    </Stack>
  );

  // 渲染存储设置
  const renderStorageSettings = () => (
    <Stack spacing={3}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <FolderOpen sx={{ mr: 1, verticalAlign: 'middle' }} />
            存储路径
          </Typography>
          
          <List>
            <ListItem>
              <ListItemText
                primary="照片存储路径"
                secondary={storageSettings.storagePath || '未设置'}
              />
              <ListItemSecondaryAction>
                <IconButton
                  onClick={() => {
                    setPathType('storage');
                    setNewPath(storageSettings.storagePath);
                    setShowPathDialog(true);
                  }}
                >
                  <Edit />
                </IconButton>
              </ListItemSecondaryAction>
            </ListItem>
            
            <ListItem>
              <ListItemText
                primary="缩略图路径"
                secondary={storageSettings.thumbnailPath || '未设置'}
              />
              <ListItemSecondaryAction>
                <IconButton
                  onClick={() => {
                    setPathType('thumbnail');
                    setNewPath(storageSettings.thumbnailPath);
                    setShowPathDialog(true);
                  }}
                >
                  <Edit />
                </IconButton>
              </ListItemSecondaryAction>
            </ListItem>
            
            <ListItem>
              <ListItemText
                primary="临时文件路径"
                secondary={storageSettings.tempPath || '未设置'}
              />
              <ListItemSecondaryAction>
                <IconButton
                  onClick={() => {
                    setPathType('temp');
                    setNewPath(storageSettings.tempPath);
                    setShowPathDialog(true);
                  }}
                >
                  <Edit />
                </IconButton>
              </ListItemSecondaryAction>
            </ListItem>
          </List>
        </CardContent>
      </Card>
      
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Storage sx={{ mr: 1, verticalAlign: 'middle' }} />
            文件设置
          </Typography>
          
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="最大文件大小 (MB)"
                type="number"
                value={storageSettings.maxFileSize}
                onChange={(e) => setStorageSettings({ ...storageSettings, maxFileSize: parseInt(e.target.value) })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="压缩质量 (%)"
                type="number"
                value={storageSettings.compressionQuality}
                onChange={(e) => setStorageSettings({ ...storageSettings, compressionQuality: parseInt(e.target.value) })}
                inputProps={{ min: 1, max: 100 }}
              />
            </Grid>
          </Grid>
          
          <Box sx={{ mt: 2 }}>
            <Typography gutterBottom>支持的文件格式:</Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              {['jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'webp'].map((format) => (
                <Chip
                  key={format}
                  label={format.toUpperCase()}
                  variant={storageSettings.allowedFormats.includes(format) ? 'filled' : 'outlined'}
                  onClick={() => {
                    const formats = storageSettings.allowedFormats.includes(format)
                      ? storageSettings.allowedFormats.filter(f => f !== format)
                      : [...storageSettings.allowedFormats, format];
                    setStorageSettings({ ...storageSettings, allowedFormats: formats });
                  }}
                  sx={{ mb: 1 }}
                />
              ))}
            </Stack>
          </Box>
          
          <Box sx={{ mt: 2 }}>
            <FormControlLabel
              control={
                <Switch
                  checked={storageSettings.generateThumbnails}
                  onChange={(e) => setStorageSettings({ ...storageSettings, generateThumbnails: e.target.checked })}
                />
              }
              label="自动生成缩略图"
            />
          </Box>
          
          <FormControlLabel
            control={
              <Switch
                checked={storageSettings.autoCleanup}
                onChange={(e) => setStorageSettings({ ...storageSettings, autoCleanup: e.target.checked })}
              />
            }
            label="自动清理临时文件"
          />
        </CardContent>
      </Card>
    </Stack>
  );

  // 渲染AI设置
  const renderAISettings = () => (
    <Stack spacing={3}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Memory sx={{ mr: 1, verticalAlign: 'middle' }} />
            AI功能
          </Typography>
          
          <FormControlLabel
            control={
              <Switch
                checked={aiSettings.enableFaceRecognition}
                onChange={(e) => setAiSettings({ ...aiSettings, enableFaceRecognition: e.target.checked })}
              />
            }
            label="人脸识别"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={aiSettings.enableObjectDetection}
                onChange={(e) => setAiSettings({ ...aiSettings, enableObjectDetection: e.target.checked })}
              />
            }
            label="物体检测"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={aiSettings.enableSceneAnalysis}
                onChange={(e) => setAiSettings({ ...aiSettings, enableSceneAnalysis: e.target.checked })}
              />
            }
            label="场景分析"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={aiSettings.enableOCR}
                onChange={(e) => setAiSettings({ ...aiSettings, enableOCR: e.target.checked })}
              />
            }
            label="文字识别 (OCR)"
          />
        </CardContent>
      </Card>
      
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Speed sx={{ mr: 1, verticalAlign: 'middle' }} />
            性能设置
          </Typography>
          
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6}>
              <FormControl fullWidth>
                <InputLabel>处理质量</InputLabel>
                <Select
                  value={aiSettings.processingQuality}
                  onChange={(e) => setAiSettings({ ...aiSettings, processingQuality: e.target.value })}
                  label="处理质量"
                >
                  <MenuItem value="low">低 (快速)</MenuItem>
                  <MenuItem value="medium">中等</MenuItem>
                  <MenuItem value="high">高 (精确)</MenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="批处理大小"
                type="number"
                value={aiSettings.batchSize}
                onChange={(e) => setAiSettings({ ...aiSettings, batchSize: parseInt(e.target.value) })}
                inputProps={{ min: 1, max: 100 }}
              />
            </Grid>
          </Grid>
          
          <Box sx={{ mt: 2 }}>
            <Typography gutterBottom>
              最大并发数: {aiSettings.maxConcurrency}
            </Typography>
            <Slider
              value={aiSettings.maxConcurrency}
              onChange={(e, value) => setAiSettings({ ...aiSettings, maxConcurrency: value })}
              min={1}
              max={16}
              step={1}
              valueLabelDisplay="auto"
              marks={[
                { value: 1, label: '1' },
                { value: 4, label: '4' },
                { value: 8, label: '8' },
                { value: 16, label: '16' },
              ]}
            />
          </Box>
          
          <Box sx={{ mt: 2 }}>
            <Typography gutterBottom>
              置信度阈值: {(aiSettings.confidenceThreshold * 100).toFixed(0)}%
            </Typography>
            <Slider
              value={aiSettings.confidenceThreshold}
              onChange={(e, value) => setAiSettings({ ...aiSettings, confidenceThreshold: value })}
              min={0.1}
              max={1.0}
              step={0.1}
              valueLabelDisplay="auto"
              valueLabelFormat={(value) => `${(value * 100).toFixed(0)}%`}
            />
          </Box>
          
          <FormControlLabel
            control={
              <Switch
                checked={aiSettings.enableGPUAcceleration}
                onChange={(e) => setAiSettings({ ...aiSettings, enableGPUAcceleration: e.target.checked })}
              />
            }
            label="启用GPU加速"
          />
        </CardContent>
      </Card>
    </Stack>
  );

  // 渲染隐私设置
  const renderPrivacySettings = () => (
    <Stack spacing={3}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Security sx={{ mr: 1, verticalAlign: 'middle' }} />
            数据隐私
          </Typography>
          
          <FormControlLabel
            control={
              <Switch
                checked={privacySettings.enableAnalytics}
                onChange={(e) => setPrivacySettings({ ...privacySettings, enableAnalytics: e.target.checked })}
              />
            }
            label="启用使用分析"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={privacySettings.enableCrashReporting}
                onChange={(e) => setPrivacySettings({ ...privacySettings, enableCrashReporting: e.target.checked })}
              />
            }
            label="启用崩溃报告"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={privacySettings.shareAnonymousData}
                onChange={(e) => setPrivacySettings({ ...privacySettings, shareAnonymousData: e.target.checked })}
              />
            }
            label="分享匿名数据"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={privacySettings.enableLocationTracking}
                onChange={(e) => setPrivacySettings({ ...privacySettings, enableLocationTracking: e.target.checked })}
              />
            }
            label="启用位置跟踪"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={privacySettings.enableFaceIndexing}
                onChange={(e) => setPrivacySettings({ ...privacySettings, enableFaceIndexing: e.target.checked })}
              />
            }
            label="启用人脸索引"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={privacySettings.enableEncryption}
                onChange={(e) => setPrivacySettings({ ...privacySettings, enableEncryption: e.target.checked })}
              />
            }
            label="启用数据加密"
          />
          
          <Box sx={{ mt: 2 }}>
            <TextField
              fullWidth
              label="数据保留天数"
              type="number"
              value={privacySettings.dataRetentionDays}
              onChange={(e) => setPrivacySettings({ ...privacySettings, dataRetentionDays: parseInt(e.target.value) })}
              inputProps={{ min: 1, max: 3650 }}
            />
          </Box>
        </CardContent>
      </Card>
    </Stack>
  );

  // 渲染备份设置
  const renderBackupSettings = () => (
    <Stack spacing={3}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Backup sx={{ mr: 1, verticalAlign: 'middle' }} />
            备份管理
          </Typography>
          
          <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
            <Button
              variant="contained"
              startIcon={<Backup />}
              onClick={createBackup}
            >
              创建备份
            </Button>
            <Button
              variant="outlined"
              startIcon={<Refresh />}
              onClick={loadBackupList}
            >
              刷新列表
            </Button>
          </Stack>
          
          <Typography variant="subtitle1" gutterBottom>
            备份列表:
          </Typography>
          
          {backupList.length === 0 ? (
            <Alert severity="info">暂无备份文件</Alert>
          ) : (
            <List>
              {backupList.map((backup) => (
                <ListItem key={backup.id}>
                  <ListItemIcon>
                    <Backup />
                  </ListItemIcon>
                  <ListItemText
                    primary={backup.name}
                    secondary={`创建时间: ${new Date(backup.created_at).toLocaleString()} | 大小: ${(backup.size / 1024 / 1024).toFixed(2)} MB`}
                  />
                  <ListItemSecondaryAction>
                    <IconButton
                      onClick={() => restoreBackup(backup.id)}
                      color="primary"
                    >
                      <RestoreFromTrash />
                    </IconButton>
                    <IconButton
                      onClick={() => deleteBackup(backup.id)}
                      color="error"
                    >
                      <Delete />
                    </IconButton>
                  </ListItemSecondaryAction>
                </ListItem>
              ))}
            </List>
          )}
        </CardContent>
      </Card>
    </Stack>
  );

  // 渲染系统信息
  const renderSystemInfo = () => (
    <Stack spacing={3}>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <Info sx={{ mr: 1, verticalAlign: 'middle' }} />
            系统信息
          </Typography>
          
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6}>
              <List dense>
                <ListItem>
                  <ListItemText primary="版本" secondary={systemInfo.version || 'N/A'} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="构建日期" secondary={systemInfo.buildDate || 'N/A'} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="平台" secondary={systemInfo.platform || 'N/A'} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="Node.js版本" secondary={systemInfo.nodeVersion || 'N/A'} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="Python版本" secondary={systemInfo.pythonVersion || 'N/A'} />
                </ListItem>
              </List>
            </Grid>
            <Grid item xs={12} sm={6}>
              <List dense>
                <ListItem>
                  <ListItemText primary="照片总数" secondary={systemInfo.totalPhotos || 0} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="人物总数" secondary={systemInfo.totalPersons || 0} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="标签总数" secondary={systemInfo.totalTags || 0} />
                </ListItem>
                <ListItem>
                  <ListItemText primary="相册总数" secondary={systemInfo.totalAlbums || 0} />
                </ListItem>
                <ListItem>
                  <ListItemText
                    primary="存储使用"
                    secondary={`${(systemInfo.storageUsed / 1024 / 1024 / 1024).toFixed(2)} GB / ${(systemInfo.storageTotal / 1024 / 1024 / 1024).toFixed(2)} GB`}
                  />
                </ListItem>
              </List>
            </Grid>
          </Grid>
          
          <Box sx={{ mt: 2 }}>
            <Typography variant="subtitle2" gutterBottom>
              内存使用: {systemInfo.memoryUsage}%
            </Typography>
            <LinearProgress
              variant="determinate"
              value={systemInfo.memoryUsage || 0}
              sx={{ mb: 2 }}
            />
            
            <Typography variant="subtitle2" gutterBottom>
              CPU使用: {systemInfo.cpuUsage}%
            </Typography>
            <LinearProgress
              variant="determinate"
              value={systemInfo.cpuUsage || 0}
            />
          </Box>
        </CardContent>
      </Card>
      
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            <SystemUpdate sx={{ mr: 1, verticalAlign: 'middle' }} />
            系统操作
          </Typography>
          
          <Stack direction="row" spacing={2}>
            <Button
              variant="outlined"
              startIcon={<Update />}
              onClick={() => actions.showInfo('检查更新功能开发中')}
            >
              检查更新
            </Button>
            <Button
              variant="outlined"
              startIcon={<BugReport />}
              onClick={() => actions.showInfo('诊断工具开发中')}
            >
              系统诊断
            </Button>
            <Button
              variant="outlined"
              color="warning"
              startIcon={<RestoreFromTrash />}
              onClick={() => setShowResetDialog(true)}
            >
              重置设置
            </Button>
          </Stack>
        </CardContent>
      </Card>
    </Stack>
  );

  return (
    <Box sx={{ p: 3 }}>
      <Typography variant="h4" gutterBottom>
        系统设置
      </Typography>
      
      <Paper sx={{ mb: 3 }}>
        <Tabs
          value={currentTab}
          onChange={(e, newValue) => setCurrentTab(newValue)}
          variant="scrollable"
          scrollButtons="auto"
          sx={{ borderBottom: 1, borderColor: 'divider' }}
        >
          <Tab label="通用" icon={<SettingsIcon />} iconPosition="start" />
          <Tab label="存储" icon={<Storage />} iconPosition="start" />
          <Tab label="AI设置" icon={<Memory />} iconPosition="start" />
          <Tab label="隐私" icon={<Security />} iconPosition="start" />
          <Tab label="备份" icon={<Backup />} iconPosition="start" />
          <Tab label="系统信息" icon={<Info />} iconPosition="start" />
        </Tabs>
      </Paper>
      
      <Box sx={{ mb: 3 }}>
        {currentTab === 0 && renderGeneralSettings()}
        {currentTab === 1 && renderStorageSettings()}
        {currentTab === 2 && renderAISettings()}
        {currentTab === 3 && renderPrivacySettings()}
        {currentTab === 4 && renderBackupSettings()}
        {currentTab === 5 && renderSystemInfo()}
      </Box>
      
      {/* 保存按钮 */}
      {currentTab < 4 && (
        <Box sx={{ position: 'fixed', bottom: 24, right: 24 }}>
          <Button
            variant="contained"
            size="large"
            startIcon={saving ? <CircularProgress size={20} /> : <Save />}
            onClick={saveSettings}
            disabled={saving}
          >
            {saving ? '保存中...' : '保存设置'}
          </Button>
        </Box>
      )}
      
      {/* 路径选择对话框 */}
      <Dialog open={showPathDialog} onClose={() => setShowPathDialog(false)} maxWidth="sm" fullWidth>
        <DialogTitle>选择路径</DialogTitle>
        <DialogContent>
          <TextField
            fullWidth
            label="路径"
            value={newPath}
            onChange={(e) => setNewPath(e.target.value)}
            sx={{ mt: 1 }}
            InputProps={{
              endAdornment: (
                <IconButton onClick={selectPath}>
                  <FolderOpen />
                </IconButton>
              ),
            }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setShowPathDialog(false)}>取消</Button>
          <Button
            onClick={() => {
              if (pathType === 'storage') {
                setStorageSettings({ ...storageSettings, storagePath: newPath });
              } else if (pathType === 'thumbnail') {
                setStorageSettings({ ...storageSettings, thumbnailPath: newPath });
              } else if (pathType === 'temp') {
                setStorageSettings({ ...storageSettings, tempPath: newPath });
              }
              setShowPathDialog(false);
            }}
            variant="contained"
          >
            确定
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 重置确认对话框 */}
      <Dialog open={showResetDialog} onClose={() => setShowResetDialog(false)}>
        <DialogTitle>重置设置</DialogTitle>
        <DialogContent>
          <Alert severity="warning">
            此操作将重置所有设置到默认值，无法撤销。确定要继续吗？
          </Alert>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setShowResetDialog(false)}>取消</Button>
          <Button onClick={resetSettings} color="warning" variant="contained">
            重置
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* 备份进度对话框 */}
      <Dialog open={showBackupDialog} onClose={() => {}} disableEscapeKeyDown>
        <DialogTitle>创建备份</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            <Typography gutterBottom>{backupStatus}</Typography>
            <LinearProgress variant="determinate" value={backupProgress} />
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              {backupProgress.toFixed(0)}%
            </Typography>
          </Box>
        </DialogContent>
      </Dialog>
    </Box>
  );
};

export default Settings;