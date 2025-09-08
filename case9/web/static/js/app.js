/**
 * 昇腾310B智能聊天机器人前端应用
 */

class ChatBot {
    constructor() {
        this.apiBase = '/api/v1';
        this.websocket = null;
        this.currentSessionId = null;
        this.userId = this.generateUserId();
        this.isRecording = false;
        this.mediaRecorder = null;
        this.recordingTimer = null;
        this.recordingStartTime = null;
        
        // 设置
        this.settings = {
            username: localStorage.getItem('username') || '用户',
            theme: localStorage.getItem('theme') || 'light',
            language: localStorage.getItem('language') || 'zh-CN',
            enableTTS: localStorage.getItem('enableTTS') !== 'false',
            enableASR: localStorage.getItem('enableASR') !== 'false',
            speechRate: parseInt(localStorage.getItem('speechRate')) || 150,
            speechVolume: parseInt(localStorage.getItem('speechVolume')) || 80,
            maxTurns: parseInt(localStorage.getItem('maxTurns')) || 20,
            responseTimeout: parseInt(localStorage.getItem('responseTimeout')) || 30,
            enableDebug: localStorage.getItem('enableDebug') === 'true'
        };
        
        this.init();
    }
    
    init() {
        this.initElements();
        this.bindEvents();
        this.loadSettings();
        this.connectWebSocket();
        this.loadChatHistory();
        
        // 应用主题
        this.applyTheme();
        
        // 检查浏览器支持
        this.checkBrowserSupport();
        
        console.log('ChatBot initialized');
    }
    
    initElements() {
        // 主要元素
        this.chatMessages = document.getElementById('chatMessages');
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.voiceBtn = document.getElementById('voiceBtn');
        this.newChatBtn = document.getElementById('newChatBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.exportBtn = document.getElementById('exportBtn');
        this.charCount = document.getElementById('charCount');
        
        // 状态元素
        this.chatStatus = document.getElementById('chatStatus');
        this.connectionStatus = document.getElementById('connectionStatus');
        this.modelStatus = document.getElementById('modelStatus');
        this.chatTitle = document.getElementById('chatTitle');
        
        // 模态框元素
        this.settingsModal = new bootstrap.Modal(document.getElementById('settingsModal'));
        this.voiceModal = new bootstrap.Modal(document.getElementById('voiceModal'));
        
        // 设置表单元素
        this.usernameInput = document.getElementById('usernameInput');
        this.themeSelect = document.getElementById('themeSelect');
        this.languageSelect = document.getElementById('languageSelect');
        this.enableTTSCheck = document.getElementById('enableTTS');
        this.enableASRCheck = document.getElementById('enableASR');
        this.speechRateRange = document.getElementById('speechRate');
        this.speechVolumeRange = document.getElementById('speechVolume');
        this.speechRateValue = document.getElementById('speechRateValue');
        this.speechVolumeValue = document.getElementById('speechVolumeValue');
        this.maxTurnsInput = document.getElementById('maxTurns');
        this.responseTimeoutInput = document.getElementById('responseTimeout');
        this.enableDebugCheck = document.getElementById('enableDebug');
        this.saveSettingsBtn = document.getElementById('saveSettingsBtn');
        
        // 语音录制元素
        this.startRecordBtn = document.getElementById('startRecordBtn');
        this.stopRecordBtn = document.getElementById('stopRecordBtn');
        this.voiceStatus = document.getElementById('voiceStatus');
        this.recordingTime = document.getElementById('recordingTime');
        this.micIcon = document.getElementById('micIcon');
        
        // 其他元素
        this.loadingOverlay = document.getElementById('loadingOverlay');
        this.chatHistoryList = document.getElementById('chatHistoryList');
    }
    
    bindEvents() {
        // 发送消息
        this.sendBtn.addEventListener('click', () => this.sendMessage());
        this.messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });
        
        // 字符计数
        this.messageInput.addEventListener('input', () => {
            const length = this.messageInput.value.length;
            this.charCount.textContent = length;
            
            if (length > 900) {
                this.charCount.style.color = '#dc3545';
            } else if (length > 800) {
                this.charCount.style.color = '#ffc107';
            } else {
                this.charCount.style.color = '#6c757d';
            }
        });
        
        // 语音功能
        this.voiceBtn.addEventListener('click', () => this.toggleVoiceModal());
        this.startRecordBtn.addEventListener('click', () => this.startRecording());
        this.stopRecordBtn.addEventListener('click', () => this.stopRecording());
        
        // 聊天控制
        this.newChatBtn.addEventListener('click', () => this.startNewChat());
        this.clearBtn.addEventListener('click', () => this.clearChat());
        this.exportBtn.addEventListener('click', () => this.exportChat());
        
        // 设置
        this.saveSettingsBtn.addEventListener('click', () => this.saveSettings());
        
        // 设置范围滑块
        this.speechRateRange.addEventListener('input', () => {
            this.speechRateValue.textContent = this.speechRateRange.value;
        });
        
        this.speechVolumeRange.addEventListener('input', () => {
            this.speechVolumeValue.textContent = this.speechVolumeRange.value;
        });
        
        // 窗口事件
        window.addEventListener('beforeunload', () => {
            if (this.websocket) {
                this.websocket.close();
            }
        });
        
        // 响应式侧边栏
        if (window.innerWidth <= 768) {
            this.initMobileSidebar();
        }
    }
    
    generateUserId() {
        let userId = localStorage.getItem('userId');
        if (!userId) {
            userId = 'user_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
            localStorage.setItem('userId', userId);
        }
        return userId;
    }
    
    connectWebSocket() {
        const wsUrl = `ws://${window.location.host}${this.apiBase}/ws/${this.userId}`;
        
        try {
            this.websocket = new WebSocket(wsUrl);
            
            this.websocket.onopen = () => {
                console.log('WebSocket connected');
                this.updateConnectionStatus(true);
                this.chatStatus.textContent = '已连接';
            };
            
            this.websocket.onmessage = (event) => {
                const data = JSON.parse(event.data);
                this.handleWebSocketMessage(data);
            };
            
            this.websocket.onclose = () => {
                console.log('WebSocket disconnected');
                this.updateConnectionStatus(false);
                this.chatStatus.textContent = '连接断开';
                
                // 尝试重连
                setTimeout(() => {
                    if (!this.websocket || this.websocket.readyState === WebSocket.CLOSED) {
                        this.connectWebSocket();
                    }
                }, 3000);
            };
            
            this.websocket.onerror = (error) => {
                console.error('WebSocket error:', error);
                this.updateConnectionStatus(false);
                this.showError('WebSocket连接错误');
            };
            
        } catch (error) {
            console.error('Failed to create WebSocket:', error);
            this.updateConnectionStatus(false);
        }
    }
    
    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'chat_response':
                this.handleChatResponse(data.data);
                break;
            case 'system':
                this.showSystemMessage(data.message);
                break;
            case 'error':
                this.showError(data.message);
                break;
            case 'pong':
                // 心跳响应
                break;
            default:
                console.log('Unknown message type:', data.type);
        }
    }
    
    async sendMessage() {
        const message = this.messageInput.value.trim();
        if (!message) return;
        
        // 禁用输入
        this.setInputEnabled(false);
        
        // 显示用户消息
        this.addMessage(message, 'user');
        
        // 清空输入框
        this.messageInput.value = '';
        this.charCount.textContent = '0';
        
        // 显示打字指示器
        this.showTypingIndicator();
        
        try {
            if (this.websocket && this.websocket.readyState === WebSocket.OPEN) {
                // 使用WebSocket发送
                this.websocket.send(JSON.stringify({
                    type: 'chat',
                    message: message,
                    session_id: this.currentSessionId,
                    metadata: {
                        timestamp: Date.now(),
                        settings: this.settings
                    }
                }));
            } else {
                // 使用HTTP API发送
                await this.sendMessageHTTP(message);
            }
        } catch (error) {
            console.error('Send message error:', error);
            this.showError('发送消息失败: ' + error.message);
            this.setInputEnabled(true);
        }
    }
    
    async sendMessageHTTP(message) {
        const response = await fetch(`${this.apiBase}/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: message,
                user_id: this.userId,
                session_id: this.currentSessionId,
                metadata: {
                    timestamp: Date.now(),
                    settings: this.settings
                }
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        const data = await response.json();
        this.handleChatResponse(data);
    }
    
    handleChatResponse(data) {
        // 隐藏打字指示器
        this.hideTypingIndicator();
        
        // 显示机器人回复
        this.addMessage(data.response, 'bot', {
            intent: data.intent,
            confidence: data.confidence,
            entities: data.entities,
            latency: data.latency
        });
        
        // 更新会话ID
        if (data.session_id) {
            this.currentSessionId = data.session_id;
        }
        
        // 语音合成
        if (this.settings.enableTTS && data.response) {
            this.speakText(data.response);
        }
        
        // 重新启用输入
        this.setInputEnabled(true);
        
        // 更新聊天历史
        this.updateChatHistory();
    }
    
    addMessage(text, sender, metadata = {}) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;
        
        const avatarDiv = document.createElement('div');
        avatarDiv.className = 'message-avatar';
        avatarDiv.innerHTML = sender === 'user' ? '<i class="fas fa-user"></i>' : '<i class="fas fa-robot"></i>';
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        const textDiv = document.createElement('div');
        textDiv.className = 'message-text';
        textDiv.innerHTML = this.formatMessage(text);
        
        const timeDiv = document.createElement('div');
        timeDiv.className = 'message-time';
        timeDiv.innerHTML = `<small class="text-muted">${this.formatTime(new Date())}</small>`;
        
        contentDiv.appendChild(textDiv);
        contentDiv.appendChild(timeDiv);
        
        // 添加元数据（仅机器人消息）
        if (sender === 'bot' && metadata.intent) {
            const metaDiv = document.createElement('div');
            metaDiv.className = 'message-metadata';
            metaDiv.innerHTML = `
                <small class="text-muted">
                    意图: ${metadata.intent} | 
                    置信度: ${(metadata.confidence * 100).toFixed(1)}% | 
                    延迟: ${metadata.latency?.toFixed(2)}s
                </small>
            `;
            contentDiv.appendChild(metaDiv);
        }
        
        // 添加操作按钮
        if (sender === 'bot') {
            const actionsDiv = document.createElement('div');
            actionsDiv.className = 'message-actions';
            actionsDiv.innerHTML = `
                <button class="btn btn-sm btn-outline-secondary" onclick="chatBot.copyMessage(this)" title="复制">
                    <i class="fas fa-copy"></i>
                </button>
                <button class="btn btn-sm btn-outline-secondary" onclick="chatBot.speakMessage(this)" title="朗读">
                    <i class="fas fa-volume-up"></i>
                </button>
            `;
            contentDiv.appendChild(actionsDiv);
        }
        
        messageDiv.appendChild(avatarDiv);
        messageDiv.appendChild(contentDiv);
        
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }
    
    formatMessage(text) {
        // 简单的Markdown支持
        return text
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`(.*?)`/g, '<code>$1</code>')
            .replace(/\n/g, '<br>')
            .replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank">$1</a>');
    }
    
    formatTime(date) {
        return date.toLocaleTimeString('zh-CN', {
            hour: '2-digit',
            minute: '2-digit'
        });
    }
    
    showTypingIndicator() {
        const existingIndicator = document.querySelector('.typing-indicator');
        if (existingIndicator) return;
        
        const indicatorDiv = document.createElement('div');
        indicatorDiv.className = 'typing-indicator';
        indicatorDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fas fa-robot"></i>
            </div>
            <div class="typing-text">
                正在输入
                <div class="typing-dots">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        `;
        
        this.chatMessages.appendChild(indicatorDiv);
        this.scrollToBottom();
    }
    
    hideTypingIndicator() {
        const indicator = document.querySelector('.typing-indicator');
        if (indicator) {
            indicator.remove();
        }
    }
    
    setInputEnabled(enabled) {
        this.messageInput.disabled = !enabled;
        this.sendBtn.disabled = !enabled;
        this.voiceBtn.disabled = !enabled;
        
        if (enabled) {
            this.messageInput.focus();
        }
    }
    
    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    updateConnectionStatus(connected) {
        if (connected) {
            this.connectionStatus.innerHTML = '<i class="fas fa-circle"></i> 已连接';
            this.connectionStatus.className = 'badge bg-success';
        } else {
            this.connectionStatus.innerHTML = '<i class="fas fa-circle"></i> 未连接';
            this.connectionStatus.className = 'badge bg-danger';
        }
    }
    
    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'error-message';
        errorDiv.innerHTML = `
            <i class="fas fa-exclamation-triangle"></i>
            <span>${message}</span>
            <button type="button" class="btn-close" onclick="this.parentElement.remove()"></button>
        `;
        
        this.chatMessages.appendChild(errorDiv);
        this.scrollToBottom();
        
        // 自动移除错误消息
        setTimeout(() => {
            if (errorDiv.parentElement) {
                errorDiv.remove();
            }
        }, 5000);
    }
    
    showSystemMessage(message) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'success-message';
        systemDiv.innerHTML = `
            <i class="fas fa-info-circle"></i>
            <span>${message}</span>
        `;
        
        this.chatMessages.appendChild(systemDiv);
        this.scrollToBottom();
        
        // 自动移除系统消息
        setTimeout(() => {
            if (systemDiv.parentElement) {
                systemDiv.remove();
            }
        }, 3000);
    }
    
    // 语音功能
    toggleVoiceModal() {
        if (this.settings.enableASR) {
            this.voiceModal.show();
        } else {
            this.showError('语音识别功能已禁用，请在设置中启用');
        }
    }
    
    async startRecording() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            this.showError('您的浏览器不支持语音录制功能');
            return;
        }
        
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            
            this.mediaRecorder = new MediaRecorder(stream);
            this.audioChunks = [];
            
            this.mediaRecorder.ondataavailable = (event) => {
                this.audioChunks.push(event.data);
            };
            
            this.mediaRecorder.onstop = () => {
                this.processRecording();
            };
            
            this.mediaRecorder.start();
            this.isRecording = true;
            
            // 更新UI
            this.startRecordBtn.classList.add('d-none');
            this.stopRecordBtn.classList.remove('d-none');
            this.voiceStatus.textContent = '正在录音...';
            this.micIcon.parentElement.classList.add('active');
            
            // 开始计时
            this.recordingStartTime = Date.now();
            this.recordingTimer = setInterval(() => {
                const elapsed = Math.floor((Date.now() - this.recordingStartTime) / 1000);
                const minutes = Math.floor(elapsed / 60);
                const seconds = elapsed % 60;
                this.recordingTime.textContent = `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
            }, 1000);
            
        } catch (error) {
            console.error('Recording error:', error);
            this.showError('无法访问麦克风: ' + error.message);
        }
    }
    
    stopRecording() {
        if (this.mediaRecorder && this.isRecording) {
            this.mediaRecorder.stop();
            this.isRecording = false;
            
            // 停止所有音频轨道
            this.mediaRecorder.stream.getTracks().forEach(track => track.stop());
            
            // 清除计时器
            if (this.recordingTimer) {
                clearInterval(this.recordingTimer);
                this.recordingTimer = null;
            }
            
            // 更新UI
            this.startRecordBtn.classList.remove('d-none');
            this.stopRecordBtn.classList.add('d-none');
            this.voiceStatus.textContent = '正在处理录音...';
            this.micIcon.parentElement.classList.remove('active');
        }
    }
    
    async processRecording() {
        try {
            const audioBlob = new Blob(this.audioChunks, { type: 'audio/wav' });
            
            // 这里应该发送音频到后端进行语音识别
            // 由于演示目的，我们模拟一个结果
            setTimeout(() => {
                this.voiceStatus.textContent = '录音完成';
                this.voiceModal.hide();
                
                // 模拟识别结果
                const mockResult = '这是语音识别的结果';
                this.messageInput.value = mockResult;
                this.messageInput.focus();
                
                // 重置录音时间
                this.recordingTime.textContent = '00:00';
            }, 1000);
            
        } catch (error) {
            console.error('Process recording error:', error);
            this.showError('处理录音失败: ' + error.message);
        }
    }
    
    // 语音合成
    speakText(text) {
        if (!this.settings.enableTTS || !window.speechSynthesis) {
            return;
        }
        
        // 停止当前语音
        window.speechSynthesis.cancel();
        
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = this.settings.language;
        utterance.rate = this.settings.speechRate / 150; // 转换为标准速率
        utterance.volume = this.settings.speechVolume / 100;
        
        window.speechSynthesis.speak(utterance);
    }
    
    // 聊天控制
    startNewChat() {
        this.currentSessionId = null;
        this.chatMessages.innerHTML = '';
        
        // 添加欢迎消息
        this.addMessage(
            '您好！我是基于昇腾310B平台的智能聊天机器人。我可以帮助您进行自然对话，支持文字和语音交互。请问有什么可以帮助您的吗？',
            'bot'
        );
        
        this.chatTitle.textContent = '新对话';
        this.updateChatHistory();
    }
    
    clearChat() {
        if (confirm('确定要清空当前对话吗？')) {
            this.chatMessages.innerHTML = '';
            this.currentSessionId = null;
            
            // 添加欢迎消息
            this.addMessage(
                '对话已清空。有什么可以帮助您的吗？',
                'bot'
            );
        }
    }
    
    exportChat() {
        const messages = Array.from(this.chatMessages.querySelectorAll('.message')).map(msg => {
            const sender = msg.classList.contains('user-message') ? '用户' : '机器人';
            const text = msg.querySelector('.message-text').textContent;
            const time = msg.querySelector('.message-time').textContent;
            return `[${time}] ${sender}: ${text}`;
        }).join('\n');
        
        const blob = new Blob([messages], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        
        const a = document.createElement('a');
        a.href = url;
        a.download = `chat_${new Date().toISOString().slice(0, 10)}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        
        URL.revokeObjectURL(url);
    }
    
    // 消息操作
    copyMessage(button) {
        const messageText = button.closest('.message-content').querySelector('.message-text').textContent;
        navigator.clipboard.writeText(messageText).then(() => {
            button.innerHTML = '<i class="fas fa-check"></i>';
            setTimeout(() => {
                button.innerHTML = '<i class="fas fa-copy"></i>';
            }, 1000);
        });
    }
    
    speakMessage(button) {
        const messageText = button.closest('.message-content').querySelector('.message-text').textContent;
        this.speakText(messageText);
    }
    
    // 设置管理
    loadSettings() {
        this.usernameInput.value = this.settings.username;
        this.themeSelect.value = this.settings.theme;
        this.languageSelect.value = this.settings.language;
        this.enableTTSCheck.checked = this.settings.enableTTS;
        this.enableASRCheck.checked = this.settings.enableASR;
        this.speechRateRange.value = this.settings.speechRate;
        this.speechVolumeRange.value = this.settings.speechVolume;
        this.speechRateValue.textContent = this.settings.speechRate;
        this.speechVolumeValue.textContent = this.settings.speechVolume;
        this.maxTurnsInput.value = this.settings.maxTurns;
        this.responseTimeoutInput.value = this.settings.responseTimeout;
        this.enableDebugCheck.checked = this.settings.enableDebug;
    }
    
    saveSettings() {
        this.settings.username = this.usernameInput.value;
        this.settings.theme = this.themeSelect.value;
        this.settings.language = this.languageSelect.value;
        this.settings.enableTTS = this.enableTTSCheck.checked;
        this.settings.enableASR = this.enableASRCheck.checked;
        this.settings.speechRate = parseInt(this.speechRateRange.value);
        this.settings.speechVolume = parseInt(this.speechVolumeRange.value);
        this.settings.maxTurns = parseInt(this.maxTurnsInput.value);
        this.settings.responseTimeout = parseInt(this.responseTimeoutInput.value);
        this.settings.enableDebug = this.enableDebugCheck.checked;
        
        // 保存到localStorage
        Object.keys(this.settings).forEach(key => {
            localStorage.setItem(key, this.settings[key]);
        });
        
        // 应用主题
        this.applyTheme();
        
        this.settingsModal.hide();
        this.showSystemMessage('设置已保存');
    }
    
    applyTheme() {
        document.documentElement.setAttribute('data-theme', this.settings.theme);
    }
    
    // 聊天历史
    async loadChatHistory() {
        try {
            // 这里应该从后端加载聊天历史
            // 暂时使用模拟数据
            const mockHistory = [
                { id: '1', title: '关于AI的讨论', preview: '什么是人工智能？', time: '2小时前' },
                { id: '2', title: '技术咨询', preview: '如何学习编程？', time: '昨天' },
                { id: '3', title: '日常聊天', preview: '今天天气怎么样？', time: '3天前' }
            ];
            
            this.renderChatHistory(mockHistory);
        } catch (error) {
            console.error('Load chat history error:', error);
        }
    }
    
    renderChatHistory(history) {
        this.chatHistoryList.innerHTML = '';
        
        history.forEach(chat => {
            const chatItem = document.createElement('div');
            chatItem.className = 'chat-history-item';
            chatItem.innerHTML = `
                <div class="chat-title">${chat.title}</div>
                <div class="chat-preview">${chat.preview}</div>
                <div class="chat-time">${chat.time}</div>
            `;
            
            chatItem.addEventListener('click', () => {
                this.loadChat(chat.id);
            });
            
            this.chatHistoryList.appendChild(chatItem);
        });
    }
    
    async loadChat(chatId) {
        try {
            // 这里应该从后端加载具体的聊天记录
            console.log('Loading chat:', chatId);
        } catch (error) {
            console.error('Load chat error:', error);
        }
    }
    
    updateChatHistory() {
        // 更新聊天历史列表
        // 这里应该向后端发送更新请求
    }
    
    // 浏览器支持检查
    checkBrowserSupport() {
        const features = {
            websocket: 'WebSocket' in window,
            mediaRecorder: 'MediaRecorder' in window,
            speechSynthesis: 'speechSynthesis' in window,
            getUserMedia: navigator.mediaDevices && navigator.mediaDevices.getUserMedia
        };
        
        if (this.settings.enableDebug) {
            console.log('Browser support:', features);
        }
        
        // 如果不支持某些功能，显示警告
        if (!features.websocket) {
            this.showError('您的浏览器不支持WebSocket，将使用HTTP API');
        }
        
        if (!features.mediaRecorder && this.settings.enableASR) {
            this.showError('您的浏览器不支持录音功能');
        }
        
        if (!features.speechSynthesis && this.settings.enableTTS) {
            this.showError('您的浏览器不支持语音合成功能');
        }
    }
    
    // 移动端侧边栏
    initMobileSidebar() {
        const toggleBtn = document.createElement('button');
        toggleBtn.className = 'btn btn-outline-secondary d-md-none';
        toggleBtn.innerHTML = '<i class="fas fa-bars"></i>';
        toggleBtn.style.position = 'fixed';
        toggleBtn.style.top = '1rem';
        toggleBtn.style.left = '1rem';
        toggleBtn.style.zIndex = '1001';
        
        toggleBtn.addEventListener('click', () => {
            document.querySelector('.sidebar').classList.toggle('show');
        });
        
        document.body.appendChild(toggleBtn);
        
        // 点击主内容区域关闭侧边栏
        document.querySelector('.main-content').addEventListener('click', () => {
            document.querySelector('.sidebar').classList.remove('show');
        });
    }
}

// 初始化应用
let chatBot;
document.addEventListener('DOMContentLoaded', () => {
    chatBot = new ChatBot();
});

// 全局函数（供HTML调用）
window.chatBot = chatBot;