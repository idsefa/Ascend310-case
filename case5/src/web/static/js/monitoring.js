/**
 * 昇腾310B智能监控系统 - 监控页面JavaScript
 * 实现系统监控页面的实时数据更新和图表管理
 */

// 监控页面管理器
class MonitoringPage {
    constructor() {
        this.charts = {};
        this.updateInterval = null;
        this.isInitialized = false;
        this.lastUpdateTime = null;
        
        // 数据缓存
        this.dataCache = {
            systemMetrics: null,
            aiEngineStatus: null,
            alerts: [],
            predictions: null
        };
        
        // 图表配置
        this.chartConfigs = {
            cpuChart: {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'CPU使用率 (%)',
                        data: [],
                        borderColor: '#007bff',
                        backgroundColor: 'rgba(0, 123, 255, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.4
                    }]
                },
                options: {
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100,
                            ticks: {
                                callback: function(value) {
                                    return value + '%';
                                }
                            }
                        }
                    }
                }
            },
            
            memoryChart: {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: '内存使用率 (%)',
                        data: [],
                        borderColor: '#28a745',
                        backgroundColor: 'rgba(40, 167, 69, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.4
                    }]
                },
                options: {
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100,
                            ticks: {
                                callback: function(value) {
                                    return value + '%';
                                }
                            }
                        }
                    }
                }
            },
            
            networkChart: {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: '网络接收 (MB/s)',
                            data: [],
                            borderColor: '#ffc107',
                            backgroundColor: 'rgba(255, 193, 7, 0.1)',
                            borderWidth: 2,
                            fill: false,
                            tension: 0.4
                        },
                        {
                            label: '网络发送 (MB/s)',
                            data: [],
                            borderColor: '#dc3545',
                            backgroundColor: 'rgba(220, 53, 69, 0.1)',
                            borderWidth: 2,
                            fill: false,
                            tension: 0.4
                        }
                    ]
                },
                options: {
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: function(value) {
                                    return value + ' MB/s';
                                }
                            }
                        }
                    }
                }
            },
            
            aiPerformanceChart: {
                type: 'bar',
                data: {
                    labels: ['异常检测', '趋势预测', '数据预处理', '特征提取'],
                    datasets: [{
                        label: '处理时间 (ms)',
                        data: [0, 0, 0, 0],
                        backgroundColor: [
                            'rgba(255, 99, 132, 0.8)',
                            'rgba(54, 162, 235, 0.8)',
                            'rgba(255, 205, 86, 0.8)',
                            'rgba(75, 192, 192, 0.8)'
                        ],
                        borderColor: [
                            'rgba(255, 99, 132, 1)',
                            'rgba(54, 162, 235, 1)',
                            'rgba(255, 205, 86, 1)',
                            'rgba(75, 192, 192, 1)'
                        ],
                        borderWidth: 1
                    }]
                },
                options: {
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: function(value) {
                                    return value + ' ms';
                                }
                            }
                        }
                    }
                }
            },
            
            storageChart: {
                type: 'doughnut',
                data: {
                    labels: ['已使用', '可用空间'],
                    datasets: [{
                        data: [0, 100],
                        backgroundColor: [
                            '#dc3545',
                            '#e9ecef'
                        ],
                        borderWidth: 0
                    }]
                },
                options: {
                    plugins: {
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            }
        };
    }
    
    async initialize() {
        if (this.isInitialized) {
            return;
        }
        
        console.log('初始化监控页面...');
        
        try {
            // 初始化图表
            this.initializeCharts();
            
            // 设置Socket事件监听
            this.setupSocketListeners();
            
            // 开始数据更新
            this.startDataUpdates();
            
            // 加载初始数据
            await this.loadInitialData();
            
            this.isInitialized = true;
            console.log('监控页面初始化完成');
            
        } catch (error) {
            console.error('监控页面初始化失败:', error);
            showAlert('监控页面初始化失败: ' + error.message, 'error');
        }
    }
    
    initializeCharts() {
        // 创建所有图表
        Object.keys(this.chartConfigs).forEach(chartId => {
            const config = this.chartConfigs[chartId];
            let chart;
            
            switch (config.type) {
                case 'line':
                    chart = chartManager.createLineChart(chartId, config);
                    break;
                case 'bar':
                    chart = chartManager.createBarChart(chartId, config);
                    break;
                case 'doughnut':
                    chart = chartManager.createDoughnutChart(chartId, config);
                    break;
                default:
                    console.warn(`未知的图表类型: ${config.type}`);
                    continue;
            }
            
            if (chart) {
                this.charts[chartId] = chart;
                console.log(`图表 ${chartId} 创建成功`);
            }
        });
    }
    
    setupSocketListeners() {
        // 监听系统指标更新
        socketManager.on('system_metrics', (data) => {
            this.updateSystemMetrics(data);
        });
        
        // 监听AI引擎状态更新
        socketManager.on('ai_engine_status', (data) => {
            this.updateAIEngineStatus(data);
        });
        
        // 监听告警信息
        socketManager.on('alert', (data) => {
            this.handleAlert(data);
        });
        
        // 监听预测结果
        socketManager.on('prediction_result', (data) => {
            this.updatePredictions(data);
        });
        
        // 监听异常检测结果
        socketManager.on('anomaly_detected', (data) => {
            this.handleAnomalyDetection(data);
        });
    }
    
    async loadInitialData() {
        try {
            // 并行加载初始数据
            const [systemMetrics, aiStatus, alerts] = await Promise.all([
                dataManager.fetchData('/api/system/metrics'),
                dataManager.fetchData('/api/ai/status'),
                dataManager.fetchData('/api/alerts')
            ]);
            
            // 更新界面
            this.updateSystemMetrics(systemMetrics);
            this.updateAIEngineStatus(aiStatus);
            this.updateAlerts(alerts);
            
        } catch (error) {
            console.error('加载初始数据失败:', error);
            showAlert('加载初始数据失败', 'error');
        }
    }
    
    startDataUpdates() {
        // 定期更新数据
        this.updateInterval = setInterval(async () => {
            try {
                await this.updateData();
            } catch (error) {
                console.error('数据更新失败:', error);
            }
        }, MonitoringApp.config.updateInterval);
    }
    
    async updateData() {
        try {
            const systemMetrics = await dataManager.fetchData('/api/system/metrics');
            this.updateSystemMetrics(systemMetrics);
            
            this.lastUpdateTime = new Date();
            this.updateLastUpdateTime();
            
        } catch (error) {
            console.error('更新系统指标失败:', error);
        }
    }
    
    updateSystemMetrics(data) {
        if (!data) return;
        
        this.dataCache.systemMetrics = data;
        
        // 更新指标卡片
        this.updateMetricCards(data);
        
        // 更新图表
        this.updateSystemCharts(data);
    }
    
    updateMetricCards(data) {
        // 更新CPU使用率
        const cpuElement = document.getElementById('cpu-usage');
        if (cpuElement && data.cpu) {
            cpuElement.textContent = data.cpu.usage.toFixed(1) + '%';
            cpuElement.parentElement.className = `metric-card ${this.getMetricCardClass(data.cpu.usage, 80, 90)}`;
        }
        
        // 更新内存使用率
        const memoryElement = document.getElementById('memory-usage');
        if (memoryElement && data.memory) {
            const usage = (data.memory.used / data.memory.total * 100);
            memoryElement.textContent = usage.toFixed(1) + '%';
            memoryElement.parentElement.className = `metric-card ${this.getMetricCardClass(usage, 80, 90)}`;
        }
        
        // 更新磁盘使用率
        const diskElement = document.getElementById('disk-usage');
        if (diskElement && data.disk) {
            const usage = (data.disk.used / data.disk.total * 100);
            diskElement.textContent = usage.toFixed(1) + '%';
            diskElement.parentElement.className = `metric-card ${this.getMetricCardClass(usage, 85, 95)}`;
        }
        
        // 更新网络流量
        const networkElement = document.getElementById('network-traffic');
        if (networkElement && data.network) {
            const totalTraffic = (data.network.bytes_sent + data.network.bytes_recv) / 1024 / 1024;
            networkElement.textContent = totalTraffic.toFixed(2) + ' MB/s';
        }
    }
    
    updateSystemCharts(data) {
        const timestamp = new Date().toLocaleTimeString();
        
        // 更新CPU图表
        if (data.cpu && this.charts.cpuChart) {
            chartManager.addDataPoint('cpuChart', timestamp, [data.cpu.usage]);
        }
        
        // 更新内存图表
        if (data.memory && this.charts.memoryChart) {
            const usage = (data.memory.used / data.memory.total * 100);
            chartManager.addDataPoint('memoryChart', timestamp, [usage]);
        }
        
        // 更新网络图表
        if (data.network && this.charts.networkChart) {
            const recv = data.network.bytes_recv / 1024 / 1024; // MB/s
            const sent = data.network.bytes_sent / 1024 / 1024; // MB/s
            chartManager.addDataPoint('networkChart', timestamp, [recv, sent]);
        }
        
        // 更新存储图表
        if (data.disk && this.charts.storageChart) {
            const used = (data.disk.used / data.disk.total * 100);
            const free = 100 - used;
            chartManager.updateChart('storageChart', {
                datasets: [{
                    data: [used, free]
                }]
            });
        }
    }
    
    updateAIEngineStatus(data) {
        if (!data) return;
        
        this.dataCache.aiEngineStatus = data;
        
        // 更新AI引擎状态
        const statusElement = document.getElementById('ai-engine-status');
        if (statusElement) {
            statusElement.innerHTML = `
                <div class="d-flex justify-content-between align-items-center mb-2">
                    <span>异常检测引擎</span>
                    <span class="badge bg-${getStatusColor(data.anomaly_detection?.status || 'unknown')}">
                        ${getStatusText(data.anomaly_detection?.status || 'unknown')}
                    </span>
                </div>
                <div class="d-flex justify-content-between align-items-center mb-2">
                    <span>趋势预测引擎</span>
                    <span class="badge bg-${getStatusColor(data.trend_prediction?.status || 'unknown')}">
                        ${getStatusText(data.trend_prediction?.status || 'unknown')}
                    </span>
                </div>
                <div class="d-flex justify-content-between align-items-center">
                    <span>数据预处理</span>
                    <span class="badge bg-${getStatusColor(data.preprocessing?.status || 'unknown')}">
                        ${getStatusText(data.preprocessing?.status || 'unknown')}
                    </span>
                </div>
            `;
        }
        
        // 更新AI性能图表
        if (this.charts.aiPerformanceChart && data.performance) {
            const performanceData = [
                data.performance.anomaly_detection || 0,
                data.performance.trend_prediction || 0,
                data.performance.preprocessing || 0,
                data.performance.feature_extraction || 0
            ];
            
            chartManager.updateChart('aiPerformanceChart', {
                datasets: [{
                    data: performanceData
                }]
            });
        }
    }
    
    updateAlerts(alerts) {
        if (!Array.isArray(alerts)) return;
        
        this.dataCache.alerts = alerts;
        
        const alertsContainer = document.getElementById('alerts-container');
        if (!alertsContainer) return;
        
        if (alerts.length === 0) {
            alertsContainer.innerHTML = '<div class="text-muted text-center py-3">暂无告警信息</div>';
            return;
        }
        
        alertsContainer.innerHTML = alerts.slice(0, 5).map(alert => `
            <div class="alert alert-${this.getAlertClass(alert.level)} alert-dismissible fade show mb-2" role="alert">
                <div class="d-flex justify-content-between align-items-start">
                    <div>
                        <strong>${alert.title}</strong>
                        <div class="small text-muted">${alert.message}</div>
                        <div class="small text-muted">${Utils.formatTimestamp(alert.timestamp)}</div>
                    </div>
                    <button type="button" class="btn-close" onclick="dismissAlert('${alert.id}')"></button>
                </div>
            </div>
        `).join('');
    }
    
    handleAlert(alert) {
        // 添加到告警列表
        this.dataCache.alerts.unshift(alert);
        
        // 限制告警数量
        if (this.dataCache.alerts.length > 50) {
            this.dataCache.alerts = this.dataCache.alerts.slice(0, 50);
        }
        
        // 更新界面
        this.updateAlerts(this.dataCache.alerts);
        
        // 显示通知
        if (alert.level === 'critical' || alert.level === 'high') {
            showAlert(alert.message, 'error', 10000);
        } else if (alert.level === 'medium') {
            showAlert(alert.message, 'warning', 8000);
        }
    }
    
    handleAnomalyDetection(data) {
        if (data.anomaly_detected) {
            const alert = {
                id: Utils.generateId(),
                title: '异常检测告警',
                message: `检测到异常: ${data.description}`,
                level: data.severity || 'medium',
                timestamp: Date.now()
            };
            
            this.handleAlert(alert);
        }
    }
    
    updatePredictions(data) {
        this.dataCache.predictions = data;
        
        // 更新预测结果显示
        const predictionsContainer = document.getElementById('predictions-container');
        if (predictionsContainer && data.predictions) {
            predictionsContainer.innerHTML = data.predictions.map(prediction => `
                <div class="prediction-item mb-2 p-2 border rounded">
                    <div class="d-flex justify-content-between">
                        <span class="fw-bold">${prediction.metric}</span>
                        <span class="badge bg-${this.getPredictionClass(prediction.trend)}">
                            ${prediction.trend}
                        </span>
                    </div>
                    <div class="small text-muted">
                        预测值: ${prediction.predicted_value}
                        (置信度: ${(prediction.confidence * 100).toFixed(1)}%)
                    </div>
                </div>
            `).join('');
        }
    }
    
    updateLastUpdateTime() {
        const element = document.getElementById('last-update-time');
        if (element && this.lastUpdateTime) {
            element.textContent = `最后更新: ${this.lastUpdateTime.toLocaleTimeString()}`;
        }
    }
    
    getMetricCardClass(value, warningThreshold, criticalThreshold) {
        if (value >= criticalThreshold) {
            return 'metric-card-critical';
        } else if (value >= warningThreshold) {
            return 'metric-card-warning';
        }
        return 'metric-card-normal';
    }
    
    getAlertClass(level) {
        const classMap = {
            'low': 'info',
            'medium': 'warning',
            'high': 'warning',
            'critical': 'danger'
        };
        return classMap[level] || 'info';
    }
    
    getPredictionClass(trend) {
        const classMap = {
            'increasing': 'danger',
            'decreasing': 'success',
            'stable': 'info',
            'volatile': 'warning'
        };
        return classMap[trend] || 'secondary';
    }
    
    destroy() {
        // 清理定时器
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
            this.updateInterval = null;
        }
        
        // 销毁图表
        Object.keys(this.charts).forEach(chartId => {
            chartManager.destroyChart(chartId);
        });
        this.charts = {};
        
        // 清理数据
        this.dataCache = {
            systemMetrics: null,
            aiEngineStatus: null,
            alerts: [],
            predictions: null
        };
        
        this.isInitialized = false;
        console.log('监控页面已清理');
    }
}

// 全局函数
function dismissAlert(alertId) {
    if (window.monitoringPage && window.monitoringPage.dataCache.alerts) {
        window.monitoringPage.dataCache.alerts = window.monitoringPage.dataCache.alerts.filter(
            alert => alert.id !== alertId
        );
        window.monitoringPage.updateAlerts(window.monitoringPage.dataCache.alerts);
    }
}

function exportSystemData() {
    if (!window.monitoringPage) {
        showAlert('监控页面未初始化', 'error');
        return;
    }
    
    const data = {
        timestamp: new Date().toISOString(),
        systemMetrics: window.monitoringPage.dataCache.systemMetrics,
        aiEngineStatus: window.monitoringPage.dataCache.aiEngineStatus,
        alerts: window.monitoringPage.dataCache.alerts,
        predictions: window.monitoringPage.dataCache.predictions
    };
    
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `system_data_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    
    showAlert('系统数据导出成功', 'success');
}

function refreshData() {
    if (window.monitoringPage) {
        window.monitoringPage.updateData();
        showAlert('数据刷新成功', 'success');
    }
}

// 页面加载完成后初始化监控页面
document.addEventListener('DOMContentLoaded', function() {
    // 检查是否在监控页面
    if (document.body.classList.contains('monitoring-page') || 
        window.location.pathname.includes('monitoring')) {
        
        console.log('初始化监控页面管理器...');
        
        // 创建监控页面实例
        window.monitoringPage = new MonitoringPage();
        
        // 等待基础组件初始化完成后再初始化监控页面
        setTimeout(() => {
            window.monitoringPage.initialize();
        }, 1000);
        
        // 页面卸载时清理
        window.addEventListener('beforeunload', function() {
            if (window.monitoringPage) {
                window.monitoringPage.destroy();
            }
        });
    }
});

// 导出到全局
window.MonitoringPage = MonitoringPage;
window.dismissAlert = dismissAlert;
window.exportSystemData = exportSystemData;
window.refreshData = refreshData;