import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import { CssBaseline, Box } from '@mui/material';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';

// 组件导入
import Navbar from './components/Navbar';
import Sidebar from './components/Sidebar';
import PhotoGallery from './pages/PhotoGallery';
import PhotoUpload from './pages/PhotoUpload';
import PhotoSearch from './pages/PhotoSearch';
import Albums from './pages/Albums';
import People from './pages/People';
import Settings from './pages/Settings';
import Dashboard from './pages/Dashboard';
import PhotoDetail from './pages/PhotoDetail';
import AlbumDetail from './pages/AlbumDetail';
import PersonDetail from './pages/PersonDetail';

// 上下文导入
import { AppProvider } from './contexts/AppContext';
import { PhotoProvider } from './contexts/PhotoContext';

// 主题配置
const theme = createTheme({
  palette: {
    mode: 'light',
    primary: {
      main: '#1976d2',
      light: '#42a5f5',
      dark: '#1565c0',
    },
    secondary: {
      main: '#dc004e',
    },
    background: {
      default: '#f5f5f5',
      paper: '#ffffff',
    },
  },
  typography: {
    fontFamily: '"Roboto", "Helvetica", "Arial", sans-serif',
    h4: {
      fontWeight: 600,
    },
    h5: {
      fontWeight: 500,
    },
  },
  components: {
    MuiCard: {
      styleOverrides: {
        root: {
          boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
          borderRadius: 12,
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: 8,
          textTransform: 'none',
          fontWeight: 500,
        },
      },
    },
  },
});

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [darkMode, setDarkMode] = useState(false);

  // 响应式侧边栏
  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth < 768) {
        setSidebarOpen(false);
      } else {
        setSidebarOpen(true);
      }
    };

    window.addEventListener('resize', handleResize);
    handleResize(); // 初始检查

    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const toggleSidebar = () => {
    setSidebarOpen(!sidebarOpen);
  };

  const toggleDarkMode = () => {
    setDarkMode(!darkMode);
  };

  // 动态主题
  const currentTheme = createTheme({
    ...theme,
    palette: {
      ...theme.palette,
      mode: darkMode ? 'dark' : 'light',
      background: {
        default: darkMode ? '#121212' : '#f5f5f5',
        paper: darkMode ? '#1e1e1e' : '#ffffff',
      },
    },
  });

  return (
    <ThemeProvider theme={currentTheme}>
      <CssBaseline />
      <AppProvider>
        <PhotoProvider>
          <Router>
            <Box sx={{ display: 'flex', minHeight: '100vh' }}>
              {/* 导航栏 */}
              <Navbar 
                onToggleSidebar={toggleSidebar}
                onToggleDarkMode={toggleDarkMode}
                darkMode={darkMode}
              />
              
              {/* 侧边栏 */}
              <Sidebar 
                open={sidebarOpen}
                onClose={() => setSidebarOpen(false)}
              />
              
              {/* 主内容区域 */}
              <Box
                component="main"
                sx={{
                  flexGrow: 1,
                  p: 3,
                  mt: 8, // 为导航栏留出空间
                  ml: sidebarOpen ? '240px' : 0,
                  transition: 'margin-left 0.3s ease',
                  '@media (max-width: 768px)': {
                    ml: 0,
                    p: 2,
                  },
                }}
              >
                <Routes>
                  {/* 默认路由 */}
                  <Route path="/" element={<Navigate to="/dashboard" replace />} />
                  
                  {/* 主要页面 */}
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/photos" element={<PhotoGallery />} />
                  <Route path="/photos/:id" element={<PhotoDetail />} />
                  <Route path="/upload" element={<PhotoUpload />} />
                  <Route path="/search" element={<PhotoSearch />} />
                  <Route path="/albums" element={<Albums />} />
                  <Route path="/albums/:id" element={<AlbumDetail />} />
                  <Route path="/people" element={<People />} />
                  <Route path="/people/:id" element={<PersonDetail />} />
                  <Route path="/settings" element={<Settings />} />
                  
                  {/* 404页面 */}
                  <Route path="*" element={
                    <Box sx={{ textAlign: 'center', mt: 4 }}>
                      <h2>页面未找到</h2>
                      <p>您访问的页面不存在</p>
                    </Box>
                  } />
                </Routes>
              </Box>
            </Box>
            
            {/* 全局通知 */}
            <ToastContainer
              position="top-right"
              autoClose={3000}
              hideProgressBar={false}
              newestOnTop={false}
              closeOnClick
              rtl={false}
              pauseOnFocusLoss
              draggable
              pauseOnHover
              theme={darkMode ? 'dark' : 'light'}
            />
          </Router>
        </PhotoProvider>
      </AppProvider>
    </ThemeProvider>
  );
}

export default App;