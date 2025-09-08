/**
 * 昇腾310B智能监控系统 - 主JavaScript文件
 * 提供Web界面的交互功能和实时数据更新
 */

// 全局变量
window.MonitoringApp = {
    socket: null,
    charts: {},
    config: {
        updateInterval: 5000,
        chartMaxPoints: 50,
        reconnectAttempts: 5,
        reconnectDelay: 3000
    },
    state: {
        connected: false,
        reconnectCount: 0,
        lastUpdate: null
    }
};

// Socket.IO连接管理
class SocketManager {
    constructor() {
        this.socket = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = MonitoringApp.config.reconnectAttempts;
        this.reconnectDelay = MonitoringApp.config.reconnectDelay;
        this.eventHandlers = new Map();
    }
    
    connect() {
        try {
            this.socket = io({
                transports: ['websocket', 'polling'],
                timeout: 10000,
                forceNew: true
            });
            
            this.setupEventHandlers();
            MonitoringApp.socket = this.socket;
            
        } catch (error) {
            console.error('Socket连接失败:', error);
            this.handleReconnect();
        }
    }
    
    setupEventHandlers() {
        this.socket.on('connect', () => {
            console.log('Socket连接成功');
            MonitoringApp.state.connected = true;
            this.reconnectAttempts = 0;
            this.updateConnectionStatus(true);
        });
        
        this.socket.on('disconnect', (reason) => {
            console.log('Socket连接断开:', reason);
            MonitoringApp.state.connected = false;
            this.updateConnectionStatus(false);
            
            if (reason === 'io server disconnect') {
                this.socket.connect();
            }
        });
        
        this.socket.on('connect_error', (error) => {
            console.error('Socket连接错误:', error);
            this.handleReconnect();
        });
        
        // 注册自定义事件处理器
        this.eventHandlers.forEach((handler, event) => {
            this.socket.on(event, handler);
        });
    }
    
    handleReconnect() {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            console.log(`尝试重连 (${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
            
            setTimeout(() => {
                this.connect();
            }, this.reconnectDelay * this.reconnectAttempts);
        } else {
            console.error('达到最大重连次数，停止重连');
            this.showConnectionError();
        }
    }
    
    updateConnectionStatus(connected) {
        const indicator = document.querySelector('.real-time-indicator');
        if (indicator) {
            indicator.style.backgroundColor = connected ? '#28a745' : '#dc3545';
        }
        
        const statusText = document.querySelector('.connection-status');
        if (statusText) {
            statusText.textContent = connected ? '已连接' : '连接断开';
            statusText.className = `connection-status text-${connected ? 'success' : 'danger'}`;
        }
    }
    
    showConnectionError() {
        showAlert('WebSocket连接失败，请刷新页面重试', 'danger');
    }
    
    on(event, handler) {
        this.eventHandlers.set(event, handler);
        if (this.socket) {
            this.socket.on(event, handler);
        }
    }
    
    emit(event, data) {
        if (this.socket && MonitoringApp.state.connected) {
            this.socket.emit(event, data);
        }
    }
    
    disconnect() {
        if (this.socket) {
            this.socket.disconnect();
        }
    }
}

// 图表管理器
class ChartManager {
    constructor() {
        this.charts = {};
        this.defaultOptions = {
            responsive: true,
            maintainAspectRatio: false,
            animation: {
                duration: 750,
                easing: 'easeInOutQuart'
            },
            interaction: {
                intersect: false,
                mode: 'index'
            },
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        usePointStyle: true,
                        padding: 20
                    }
                },
                tooltip: {
                    backgroundColor: 'rgba(0,0,0,0.8)',
                    titleColor: 'white',
                    bodyColor: 'white',
                    borderColor: 'rgba(255,255,255,0.1)',
                    borderWidth: 1,
                    cornerRadius: 8,
                    displayColors: true
                }
            }
        };
    }
    
    createLineChart(canvasId, config) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) {
            console.error(`Canvas元素 ${canvasId} 不存在`);
            return null;
        }
        
        const chartConfig = {
            type: 'line',
            data: config.data || { labels: [], datasets: [] },
            options: {
                ...this.defaultOptions,
                ...config.options,
                scales: {
                    x: {
                        display: true,
                        grid: {
                            color: 'rgba(0,0,0,0.1)'
                        }
                    },
                    y: {
                        display: true,
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(0,0,0,0.1)'
                        },
                        ...config.options?.scales?.y
                    }
                }
            }
        };
        
        const chart = new Chart(ctx, chartConfig);
        this.charts[canvasId] = chart;
        return chart;
    }
    
    createDoughnutChart(canvasId, config) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) {
            console.error(`Canvas元素 ${canvasId} 不存在`);
            return null;
        }
        
        const chartConfig = {
            type: 'doughnut',
            data: config.data || { labels: [], datasets: [] },
            options: {
                ...this.defaultOptions,
                ...config.options,
                cutout: '70%',
                plugins: {
                    ...this.defaultOptions.plugins,
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        };
        
        const chart = new Chart(ctx, chartConfig);
        this.charts[canvasId] = chart;
        return chart;
    }
    
    createBarChart(canvasId, config) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) {
            console.error(`Canvas元素 ${canvasId} 不存在`);
            return null;
        }
        
        const chartConfig = {
            type: 'bar',
            data: config.data || { labels: [], datasets: [] },
            options: {
                ...this.defaultOptions,
                ...config.options,
                scales: {
                    x: {
                        display: true,
                        grid: {
                            display: false
                        }
                    },
                    y: {
                        display: true,
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(0,0,0,0.1)'
                        },
                        ...config.options?.scales?.y
                    }
                }
            }
        };
        
        const chart = new Chart(ctx, chartConfig);
        this.charts[canvasId] = chart;
        return chart;
    }
    
    updateChart(chartId, data) {
        const chart = this.charts[chartId];
        if (!chart) {
            console.error(`图表 ${chartId} 不存在`);
            return;
        }
        
        // 更新数据
        if (data.labels) {
            chart.data.labels = data.labels;
        }
        
        if (data.datasets) {
            data.datasets.forEach((dataset, index) => {
                if (chart.data.datasets[index]) {
                    Object.assign(chart.data.datasets[index], dataset);
                }
            });
        }
        
        chart.update('none');
    }
    
    addDataPoint(chartId, label, dataPoints) {
        const chart = this.charts[chartId];
        if (!chart) {
            console.error(`图表 ${chartId} 不存在`);
            return;
        }
        
        // 添加新标签
        chart.data.labels.push(label);
        
        // 添加数据点
        dataPoints.forEach((value, index) => {
            if (chart.data.datasets[index]) {
                chart.data.datasets[index].data.push(value);
            }
        });
        
        // 限制数据点数量
        const maxPoints = MonitoringApp.config.chartMaxPoints;
        if (chart.data.labels.length > maxPoints) {
            chart.data.labels.shift();
            chart.data.datasets.forEach(dataset => {
                dataset.data.shift();
            });
        }
        
        chart.update('none');
    }
    
    destroyChart(chartId) {
        const chart = this.charts[chartId];
        if (chart) {
            chart.destroy();
            delete this.charts[chartId];
        }
    }
    
    destroyAllCharts() {
        Object.keys(this.charts).forEach(chartId => {
            this.destroyChart(chartId);
        });
    }
}

// 数据管理器
class DataManager {
    constructor() {
        this.cache = new Map();
        this.subscribers = new Map();
    }
    
    async fetchData(url, options = {}) {
        const cacheKey = `${url}_${JSON.stringify(options)}`;
        const cached = this.cache.get(cacheKey);
        
        // 检查缓存
        if (cached && Date.now() - cached.timestamp < (options.cacheTime || 30000)) {
            return cached.data;
        }
        
        try {
            const response = await fetch(url, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers
                },
                ...options
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            
            // 缓存数据
            this.cache.set(cacheKey, {
                data,
                timestamp: Date.now()
            });
            
            // 通知订阅者
            this.notifySubscribers(url, data);
            
            return data;
            
        } catch (error) {
            console.error('数据获取失败:', error);
            throw error;
        }
    }
    
    async postData(url, data, options = {}) {
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers
                },
                body: JSON.stringify(data),
                ...options
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            return await response.json();
            
        } catch (error) {
            console.error('数据提交失败:', error);
            throw error;
        }
    }
    
    subscribe(url, callback) {
        if (!this.subscribers.has(url)) {
            this.subscribers.set(url, new Set());
        }
        this.subscribers.get(url).add(callback);
    }
    
    unsubscribe(url, callback) {
        const subscribers = this.subscribers.get(url);
        if (subscribers) {
            subscribers.delete(callback);
        }
    }
    
    notifySubscribers(url, data) {
        const subscribers = this.subscribers.get(url);
        if (subscribers) {
            subscribers.forEach(callback => {
                try {
                    callback(data);
                } catch (error) {
                    console.error('订阅者回调执行失败:', error);
                }
            });
        }
    }
    
    clearCache() {
        this.cache.clear();
    }
}

// 通知管理器
class NotificationManager {
    constructor() {
        this.notifications = [];
        this.maxNotifications = 5;
    }
    
    show(message, type = 'info', duration = 5000) {
        const notification = {
            id: Date.now(),
            message,
            type,
            timestamp: new Date()
        };
        
        this.notifications.unshift(notification);
        
        // 限制通知数量
        if (this.notifications.length > this.maxNotifications) {
            this.notifications = this.notifications.slice(0, this.maxNotifications);
        }
        
        this.render();
        
        // 自动移除
        if (duration > 0) {
            setTimeout(() => {
                this.remove(notification.id);
            }, duration);
        }
        
        return notification.id;
    }
    
    remove(id) {
        this.notifications = this.notifications.filter(n => n.id !== id);
        this.render();
    }
    
    clear() {
        this.notifications = [];
        this.render();
    }
    
    render() {
        let container = document.getElementById('notification-container');
        
        if (!container) {
            container = document.createElement('div');
            container.id = 'notification-container';
            container.style.cssText = `
                position: fixed;
                top: 20px;
                right: 20px;
                z-index: 9999;
                max-width: 400px;
            `;
            document.body.appendChild(container);
        }
        
        container.innerHTML = this.notifications.map(notification => `
            <div class="alert alert-${this.getBootstrapType(notification.type)} alert-dismissible fade show mb-2" 
                 style="animation: slideInRight 0.3s ease-out;">
                <strong>${this.getTypeIcon(notification.type)}</strong>
                ${notification.message}
                <button type="button" class="btn-close" onclick="notificationManager.remove(${notification.id})"></button>
            </div>
        `).join('');
    }
    
    getBootstrapType(type) {
        const typeMap = {
            'success': 'success',
            'error': 'danger',
            'warning': 'warning',
            'info': 'info'
        };
        return typeMap[type] || 'info';
    }
    
    getTypeIcon(type) {
        const iconMap = {
            'success': '<i class="fas fa-check-circle me-1"></i>',
            'error': '<i class="fas fa-exclamation-circle me-1"></i>',
            'warning': '<i class="fas fa-exclamation-triangle me-1"></i>',
            'info': '<i class="fas fa-info-circle me-1"></i>'
        };
        return iconMap[type] || iconMap['info'];
    }
}

// 工具函数
const Utils = {
    formatBytes(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    },
    
    formatNumber(num) {
        return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    },
    
    formatDuration(seconds) {
        const hours = Math.floor(seconds / 3600);
        const minutes = Math.floor((seconds % 3600) / 60);
        const secs = seconds % 60;
        
        if (hours > 0) {
            return `${hours}h ${minutes}m ${secs}s`;
        } else if (minutes > 0) {
            return `${minutes}m ${secs}s`;
        } else {
            return `${secs}s`;
        }
    },
    
    formatTimestamp(timestamp) {
        const date = new Date(timestamp);
        return date.toLocaleString('zh-CN', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
    },
    
    getStatusColor(status) {
        const colorMap = {
            'online': 'success',
            'running': 'success',
            'healthy': 'success',
            'offline': 'danger',
            'stopped': 'danger',
            'error': 'danger',
            'failed': 'danger',
            'warning': 'warning',
            'degraded': 'warning',
            'unknown': 'secondary'
        };
        return colorMap[status.toLowerCase()] || 'secondary';
    },
    
    getStatusText(status) {
        const textMap = {
            'online': '在线',
            'running': '运行中',
            'healthy': '健康',
            'offline': '离线',
            'stopped': '已停止',
            'error': '错误',
            'failed': '失败',
            'warning': '警告',
            'degraded': '降级',
            'unknown': '未知'
        };
        return textMap[status.toLowerCase()] || '未知';
    },
    
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    throttle(func, limit) {
        let inThrottle;
        return function() {
            const args = arguments;
            const context = this;
            if (!inThrottle) {
                func.apply(context, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    },
    
    generateId() {
        return Math.random().toString(36).substr(2, 9);
    },
    
    copyToClipboard(text) {
        if (navigator.clipboard) {
            return navigator.clipboard.writeText(text);
        } else {
            // 兼容旧浏览器
            const textArea = document.createElement('textarea');
            textArea.value = text;
            document.body.appendChild(textArea);
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            return Promise.resolve();
        }
    }
};

// 全局实例
const socketManager = new SocketManager();
const chartManager = new ChartManager();
const dataManager = new DataManager();
const notificationManager = new NotificationManager();

// 全局函数
function showAlert(message, type = 'info', duration = 5000) {
    return notificationManager.show(message, type, duration);
}

function showLoading(element) {
    if (element) {
        element.innerHTML = '<div class="loading"></div>';
    }
}

function hideLoading(element, content) {
    if (element) {
        element.innerHTML = content || '';
    }
}

function formatBytes(bytes) {
    return Utils.formatBytes(bytes);
}

function formatNumber(num) {
    return Utils.formatNumber(num);
}

function getStatusColor(status) {
    return Utils.getStatusColor(status);
}

function getStatusText(status) {
    return Utils.getStatusText(status);
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('昇腾310B智能监控系统初始化...');
    
    // 初始化Socket连接
    socketManager.connect();
    
    // 设置全局引用
    MonitoringApp.socketManager = socketManager;
    MonitoringApp.chartManager = chartManager;
    MonitoringApp.dataManager = dataManager;
    MonitoringApp.notificationManager = notificationManager;
    MonitoringApp.utils = Utils;
    
    // 主题切换功能
    const themeToggle = document.getElementById('themeToggle');
    if (themeToggle) {
        themeToggle.addEventListener('click', function() {
            document.body.classList.toggle('dark-theme');
            const icon = this.querySelector('i');
            if (document.body.classList.contains('dark-theme')) {
                icon.className = 'fas fa-sun';
                localStorage.setItem('theme', 'dark');
            } else {
                icon.className = 'fas fa-moon';
                localStorage.setItem('theme', 'light');
            }
        });
        
        // 加载保存的主题
        const savedTheme = localStorage.getItem('theme');
        if (savedTheme === 'dark') {
            document.body.classList.add('dark-theme');
            themeToggle.querySelector('i').className = 'fas fa-sun';
        }
    }
    
    // 设置页面可见性变化监听
    document.addEventListener('visibilitychange', function() {
        if (document.hidden) {
            console.log('页面隐藏，暂停实时更新');
        } else {
            console.log('页面显示，恢复实时更新');
            // 重新连接Socket
            if (!MonitoringApp.state.connected) {
                socketManager.connect();
            }
        }
    });
    
    // 设置窗口关闭前清理
    window.addEventListener('beforeunload', function() {
        socketManager.disconnect();
        chartManager.destroyAllCharts();
        dataManager.clearCache();
    });
    
    console.log('系统初始化完成');
});

// 导出到全局
window.socketManager = socketManager;
window.chartManager = chartManager;
window.dataManager = dataManager;
window.notificationManager = notificationManager;
window.Utils = Utils;
window.showAlert = showAlert;
window.showLoading = showLoading;
window.hideLoading = hideLoading;
window.formatBytes = formatBytes;
window.formatNumber = formatNumber;
window.getStatusColor = getStatusColor;
window.getStatusText = getStatusText;