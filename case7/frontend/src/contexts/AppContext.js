import React, { createContext, useContext, useReducer, useEffect } from 'react';
import { toast } from 'react-toastify';

// 创建上下文
const AppContext = createContext();

// 初始状态
const initialState = {
  // 用户信息
  user: {
    id: 'user_001',
    name: '用户',
    avatar: null,
    preferences: {
      theme: 'light',
      language: 'zh-CN',
      autoProcess: true,
      notifications: true,
    },
  },
  
  // 应用设置
  settings: {
    darkMode: false,
    sidebarCollapsed: false,
    gridSize: 'medium', // small, medium, large
    sortBy: 'date', // date, name, size
    sortOrder: 'desc', // asc, desc
    showMetadata: true,
    autoBackup: true,
  },
  
  // 系统状态
  system: {
    loading: false,
    error: null,
    notifications: [],
    uploadProgress: {},
    processingQueue: [],
  },
  
  // 统计信息
  stats: {
    totalPhotos: 0,
    totalAlbums: 0,
    totalPeople: 0,
    totalTags: 0,
    storageUsed: 0,
    storageTotal: 0,
  },
};

// Action类型
const ActionTypes = {
  // 用户相关
  SET_USER: 'SET_USER',
  UPDATE_USER_PREFERENCES: 'UPDATE_USER_PREFERENCES',
  
  // 设置相关
  UPDATE_SETTINGS: 'UPDATE_SETTINGS',
  TOGGLE_DARK_MODE: 'TOGGLE_DARK_MODE',
  TOGGLE_SIDEBAR: 'TOGGLE_SIDEBAR',
  
  // 系统状态
  SET_LOADING: 'SET_LOADING',
  SET_ERROR: 'SET_ERROR',
  CLEAR_ERROR: 'CLEAR_ERROR',
  ADD_NOTIFICATION: 'ADD_NOTIFICATION',
  REMOVE_NOTIFICATION: 'REMOVE_NOTIFICATION',
  
  // 上传进度
  SET_UPLOAD_PROGRESS: 'SET_UPLOAD_PROGRESS',
  CLEAR_UPLOAD_PROGRESS: 'CLEAR_UPLOAD_PROGRESS',
  
  // 处理队列
  ADD_TO_PROCESSING_QUEUE: 'ADD_TO_PROCESSING_QUEUE',
  REMOVE_FROM_PROCESSING_QUEUE: 'REMOVE_FROM_PROCESSING_QUEUE',
  UPDATE_PROCESSING_STATUS: 'UPDATE_PROCESSING_STATUS',
  
  // 统计信息
  UPDATE_STATS: 'UPDATE_STATS',
};

// Reducer函数
function appReducer(state, action) {
  switch (action.type) {
    case ActionTypes.SET_USER:
      return {
        ...state,
        user: { ...state.user, ...action.payload },
      };
    
    case ActionTypes.UPDATE_USER_PREFERENCES:
      return {
        ...state,
        user: {
          ...state.user,
          preferences: { ...state.user.preferences, ...action.payload },
        },
      };
    
    case ActionTypes.UPDATE_SETTINGS:
      return {
        ...state,
        settings: { ...state.settings, ...action.payload },
      };
    
    case ActionTypes.TOGGLE_DARK_MODE:
      return {
        ...state,
        settings: {
          ...state.settings,
          darkMode: !state.settings.darkMode,
        },
      };
    
    case ActionTypes.TOGGLE_SIDEBAR:
      return {
        ...state,
        settings: {
          ...state.settings,
          sidebarCollapsed: !state.settings.sidebarCollapsed,
        },
      };
    
    case ActionTypes.SET_LOADING:
      return {
        ...state,
        system: {
          ...state.system,
          loading: action.payload,
        },
      };
    
    case ActionTypes.SET_ERROR:
      return {
        ...state,
        system: {
          ...state.system,
          error: action.payload,
        },
      };
    
    case ActionTypes.CLEAR_ERROR:
      return {
        ...state,
        system: {
          ...state.system,
          error: null,
        },
      };
    
    case ActionTypes.ADD_NOTIFICATION:
      return {
        ...state,
        system: {
          ...state.system,
          notifications: [...state.system.notifications, action.payload],
        },
      };
    
    case ActionTypes.REMOVE_NOTIFICATION:
      return {
        ...state,
        system: {
          ...state.system,
          notifications: state.system.notifications.filter(
            (notification) => notification.id !== action.payload
          ),
        },
      };
    
    case ActionTypes.SET_UPLOAD_PROGRESS:
      return {
        ...state,
        system: {
          ...state.system,
          uploadProgress: {
            ...state.system.uploadProgress,
            [action.payload.id]: action.payload.progress,
          },
        },
      };
    
    case ActionTypes.CLEAR_UPLOAD_PROGRESS:
      const { [action.payload]: removed, ...remainingProgress } = state.system.uploadProgress;
      return {
        ...state,
        system: {
          ...state.system,
          uploadProgress: remainingProgress,
        },
      };
    
    case ActionTypes.ADD_TO_PROCESSING_QUEUE:
      return {
        ...state,
        system: {
          ...state.system,
          processingQueue: [...state.system.processingQueue, action.payload],
        },
      };
    
    case ActionTypes.REMOVE_FROM_PROCESSING_QUEUE:
      return {
        ...state,
        system: {
          ...state.system,
          processingQueue: state.system.processingQueue.filter(
            (item) => item.id !== action.payload
          ),
        },
      };
    
    case ActionTypes.UPDATE_PROCESSING_STATUS:
      return {
        ...state,
        system: {
          ...state.system,
          processingQueue: state.system.processingQueue.map((item) =>
            item.id === action.payload.id
              ? { ...item, status: action.payload.status }
              : item
          ),
        },
      };
    
    case ActionTypes.UPDATE_STATS:
      return {
        ...state,
        stats: { ...state.stats, ...action.payload },
      };
    
    default:
      return state;
  }
}

// Provider组件
export function AppProvider({ children }) {
  const [state, dispatch] = useReducer(appReducer, initialState);

  // 从localStorage加载设置
  useEffect(() => {
    const savedSettings = localStorage.getItem('photoManagerSettings');
    if (savedSettings) {
      try {
        const settings = JSON.parse(savedSettings);
        dispatch({ type: ActionTypes.UPDATE_SETTINGS, payload: settings });
      } catch (error) {
        console.error('Failed to load settings from localStorage:', error);
      }
    }
  }, []);

  // 保存设置到localStorage
  useEffect(() => {
    localStorage.setItem('photoManagerSettings', JSON.stringify(state.settings));
  }, [state.settings]);

  // Action创建器
  const actions = {
    // 用户相关
    setUser: (user) => {
      dispatch({ type: ActionTypes.SET_USER, payload: user });
    },
    
    updateUserPreferences: (preferences) => {
      dispatch({ type: ActionTypes.UPDATE_USER_PREFERENCES, payload: preferences });
    },
    
    // 设置相关
    updateSettings: (settings) => {
      dispatch({ type: ActionTypes.UPDATE_SETTINGS, payload: settings });
    },
    
    toggleDarkMode: () => {
      dispatch({ type: ActionTypes.TOGGLE_DARK_MODE });
    },
    
    toggleSidebar: () => {
      dispatch({ type: ActionTypes.TOGGLE_SIDEBAR });
    },
    
    // 系统状态
    setLoading: (loading) => {
      dispatch({ type: ActionTypes.SET_LOADING, payload: loading });
    },
    
    setError: (error) => {
      dispatch({ type: ActionTypes.SET_ERROR, payload: error });
      if (error) {
        toast.error(error);
      }
    },
    
    clearError: () => {
      dispatch({ type: ActionTypes.CLEAR_ERROR });
    },
    
    // 通知相关
    addNotification: (notification) => {
      const id = Date.now().toString();
      const notificationWithId = { ...notification, id };
      dispatch({ type: ActionTypes.ADD_NOTIFICATION, payload: notificationWithId });
      
      // 根据类型显示toast
      switch (notification.type) {
        case 'success':
          toast.success(notification.message);
          break;
        case 'error':
          toast.error(notification.message);
          break;
        case 'warning':
          toast.warning(notification.message);
          break;
        case 'info':
        default:
          toast.info(notification.message);
          break;
      }
      
      // 自动移除通知
      if (notification.autoRemove !== false) {
        setTimeout(() => {
          actions.removeNotification(id);
        }, notification.duration || 5000);
      }
      
      return id;
    },
    
    removeNotification: (id) => {
      dispatch({ type: ActionTypes.REMOVE_NOTIFICATION, payload: id });
    },
    
    // 上传进度
    setUploadProgress: (id, progress) => {
      dispatch({ 
        type: ActionTypes.SET_UPLOAD_PROGRESS, 
        payload: { id, progress } 
      });
    },
    
    clearUploadProgress: (id) => {
      dispatch({ type: ActionTypes.CLEAR_UPLOAD_PROGRESS, payload: id });
    },
    
    // 处理队列
    addToProcessingQueue: (item) => {
      const itemWithId = { ...item, id: Date.now().toString() };
      dispatch({ type: ActionTypes.ADD_TO_PROCESSING_QUEUE, payload: itemWithId });
      return itemWithId.id;
    },
    
    removeFromProcessingQueue: (id) => {
      dispatch({ type: ActionTypes.REMOVE_FROM_PROCESSING_QUEUE, payload: id });
    },
    
    updateProcessingStatus: (id, status) => {
      dispatch({ 
        type: ActionTypes.UPDATE_PROCESSING_STATUS, 
        payload: { id, status } 
      });
    },
    
    // 统计信息
    updateStats: (stats) => {
      dispatch({ type: ActionTypes.UPDATE_STATS, payload: stats });
    },
    
    // 便捷方法
    showSuccess: (message) => {
      actions.addNotification({ type: 'success', message });
    },
    
    showError: (message) => {
      actions.addNotification({ type: 'error', message });
    },
    
    showWarning: (message) => {
      actions.addNotification({ type: 'warning', message });
    },
    
    showInfo: (message) => {
      actions.addNotification({ type: 'info', message });
    },
  };

  const value = {
    state,
    actions,
    // 便捷的状态访问器
    user: state.user,
    settings: state.settings,
    system: state.system,
    stats: state.stats,
    isLoading: state.system.loading,
    error: state.system.error,
    notifications: state.system.notifications,
    uploadProgress: state.system.uploadProgress,
    processingQueue: state.system.processingQueue,
  };

  return (
    <AppContext.Provider value={value}>
      {children}
    </AppContext.Provider>
  );
}

// Hook for using the context
export function useApp() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
}

// 导出ActionTypes供其他组件使用
export { ActionTypes };