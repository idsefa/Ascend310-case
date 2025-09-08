#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
仪表板组件
实现系统监控和数据可视化的核心功能
"""

import json
import logging
from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum

from flask import Blueprint, render_template, jsonify, request, session
from flask_socketio import emit

from .config import DashboardConfig
from .exceptions import DashboardError
from ..monitoring import SystemMonitor, MetricType
from ..storage import DataManager
from ..ai_engine import AIEngine
from ..anomaly_detection import AnomalyDetector
from ..prediction import TimeSeriesPredictor


class WidgetType(Enum):
    """组件类型"""
    CHART = "chart"
    TABLE = "table"
    METRIC = "metric"
    GAUGE = "gauge"
    MAP = "map"
    TEXT = "text"
    ALERT = "alert"
    LOG = "log"


class ChartType(Enum):
    """图表类型"""
    LINE = "line"
    BAR = "bar"
    PIE = "pie"
    SCATTER = "scatter"
    AREA = "area"
    HEATMAP = "heatmap"
    RADAR = "radar"


@dataclass
class Widget:
    """仪表板组件"""
    id: str
    title: str
    type: WidgetType
    config: Dict[str, Any] = field(default_factory=dict)
    data_source: str = ""
    refresh_interval: int = 5000  # 毫秒
    position: Dict[str, int] = field(default_factory=lambda: {"x": 0, "y": 0, "w": 4, "h": 3})
    visible: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'id': self.id,
            'title': self.title,
            'type': self.type.value,
            'config': self.config,
            'data_source': self.data_source,
            'refresh_interval': self.refresh_interval,
            'position': self.position,
            'visible': self.visible,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


@dataclass
class DashboardLayout:
    """仪表板布局"""
    id: str
    name: str
    description: str = ""
    widgets: List[Widget] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def add_widget(self, widget: Widget):
        """添加组件"""
        self.widgets.append(widget)
        self.updated_at = datetime.now()
    
    def remove_widget(self, widget_id: str):
        """移除组件"""
        self.widgets = [w for w in self.widgets if w.id != widget_id]
        self.updated_at = datetime.now()
    
    def get_widget(self, widget_id: str) -> Optional[Widget]:
        """获取组件"""
        for widget in self.widgets:
            if widget.id == widget_id:
                return widget
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'widgets': [w.to_dict() for w in self.widgets],
            'config': self.config,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


class Dashboard:
    """仪表板主类"""
    
    def __init__(self, config: Optional[DashboardConfig] = None):
        """初始化仪表板
        
        Args:
            config: 仪表板配置
        """
        self.config = config or DashboardConfig()
        self.logger = logging.getLogger(__name__)
        
        # 组件实例
        self.system_monitor = None
        self.data_manager = None
        self.ai_engine = None
        self.anomaly_detector = None
        self.predictor = None
        
        # 仪表板布局
        self.layouts: Dict[str, DashboardLayout] = {}
        self.current_layout_id = "default"
        
        # 数据缓存
        self.data_cache: Dict[str, Any] = {}
        self.cache_timestamps: Dict[str, datetime] = {}
        
        # 创建默认布局
        self._create_default_layout()
        
        # 创建Blueprint
        self.blueprint = self._create_blueprint()
    
    def _create_blueprint(self) -> Blueprint:
        """创建Flask Blueprint"""
        bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')
        
        @bp.route('/')
        def index():
            """仪表板主页"""
            layout = self.get_current_layout()
            return render_template('dashboard/index.html', 
                                 layout=layout.to_dict(),
                                 config=self.config.to_dict())
        
        @bp.route('/api/layouts')
        def get_layouts():
            """获取所有布局"""
            layouts = {lid: layout.to_dict() for lid, layout in self.layouts.items()}
            return jsonify(layouts)
        
        @bp.route('/api/layouts/<layout_id>')
        def get_layout(layout_id: str):
            """获取指定布局"""
            if layout_id not in self.layouts:
                return jsonify({'error': '布局不存在'}), 404
            
            return jsonify(self.layouts[layout_id].to_dict())
        
        @bp.route('/api/layouts/<layout_id>/widgets/<widget_id>/data')
        def get_widget_data(layout_id: str, widget_id: str):
            """获取组件数据"""
            try:
                data = self._get_widget_data(layout_id, widget_id)
                return jsonify(data)
            except Exception as e:
                self.logger.error(f"获取组件数据失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        @bp.route('/api/metrics/realtime')
        def get_realtime_metrics():
            """获取实时指标"""
            try:
                metrics = self._get_realtime_metrics()
                return jsonify(metrics)
            except Exception as e:
                self.logger.error(f"获取实时指标失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        @bp.route('/api/alerts')
        def get_alerts():
            """获取告警信息"""
            try:
                alerts = self._get_alerts()
                return jsonify(alerts)
            except Exception as e:
                self.logger.error(f"获取告警信息失败: {e}")
                return jsonify({'error': str(e)}), 500
        
        return bp
    
    def _create_default_layout(self):
        """创建默认布局"""
        layout = DashboardLayout(
            id="default",
            name="默认布局",
            description="系统默认仪表板布局"
        )
        
        # 系统概览组件
        system_overview = Widget(
            id="system_overview",
            title="系统概览",
            type=WidgetType.METRIC,
            data_source="system_metrics",
            position={"x": 0, "y": 0, "w": 6, "h": 2}
        )
        
        # CPU使用率图表
        cpu_chart = Widget(
            id="cpu_chart",
            title="CPU使用率",
            type=WidgetType.CHART,
            config={
                "chart_type": ChartType.LINE.value,
                "time_range": "1h",
                "y_axis": {"min": 0, "max": 100, "unit": "%"}
            },
            data_source="cpu_metrics",
            position={"x": 6, "y": 0, "w": 6, "h": 3}
        )
        
        # 内存使用率图表
        memory_chart = Widget(
            id="memory_chart",
            title="内存使用率",
            type=WidgetType.CHART,
            config={
                "chart_type": ChartType.AREA.value,
                "time_range": "1h",
                "y_axis": {"min": 0, "max": 100, "unit": "%"}
            },
            data_source="memory_metrics",
            position={"x": 0, "y": 2, "w": 6, "h": 3}
        )
        
        # AI引擎状态
        ai_status = Widget(
            id="ai_status",
            title="AI引擎状态",
            type=WidgetType.GAUGE,
            config={
                "min": 0,
                "max": 100,
                "thresholds": [50, 80],
                "colors": ["#52c41a", "#faad14", "#f5222d"]
            },
            data_source="ai_metrics",
            position={"x": 6, "y": 3, "w": 3, "h": 2}
        )
        
        # 异常检测结果
        anomaly_table = Widget(
            id="anomaly_table",
            title="异常检测结果",
            type=WidgetType.TABLE,
            config={
                "columns": ["时间", "类型", "严重程度", "描述"],
                "page_size": 10
            },
            data_source="anomaly_results",
            position={"x": 9, "y": 3, "w": 3, "h": 2}
        )
        
        # 告警信息
        alerts_widget = Widget(
            id="alerts",
            title="系统告警",
            type=WidgetType.ALERT,
            config={
                "max_items": 5,
                "auto_refresh": True
            },
            data_source="system_alerts",
            position={"x": 0, "y": 5, "w": 12, "h": 2}
        )
        
        # 添加组件到布局
        layout.add_widget(system_overview)
        layout.add_widget(cpu_chart)
        layout.add_widget(memory_chart)
        layout.add_widget(ai_status)
        layout.add_widget(anomaly_table)
        layout.add_widget(alerts_widget)
        
        self.layouts["default"] = layout
    
    def _get_widget_data(self, layout_id: str, widget_id: str) -> Dict[str, Any]:
        """获取组件数据
        
        Args:
            layout_id: 布局ID
            widget_id: 组件ID
            
        Returns:
            Dict[str, Any]: 组件数据
        """
        if layout_id not in self.layouts:
            raise DashboardError(f"布局不存在: {layout_id}")
        
        layout = self.layouts[layout_id]
        widget = layout.get_widget(widget_id)
        if not widget:
            raise DashboardError(f"组件不存在: {widget_id}")
        
        # 检查缓存
        cache_key = f"{layout_id}_{widget_id}"
        if self._is_cache_valid(cache_key):
            return self.data_cache[cache_key]
        
        # 根据数据源获取数据
        data = self._fetch_data_by_source(widget.data_source, widget)
        
        # 更新缓存
        self.data_cache[cache_key] = data
        self.cache_timestamps[cache_key] = datetime.now()
        
        return data
    
    def _fetch_data_by_source(self, data_source: str, widget: Widget) -> Dict[str, Any]:
        """根据数据源获取数据
        
        Args:
            data_source: 数据源名称
            widget: 组件对象
            
        Returns:
            Dict[str, Any]: 数据
        """
        if data_source == "system_metrics":
            return self._get_system_metrics_data(widget)
        elif data_source == "cpu_metrics":
            return self._get_cpu_metrics_data(widget)
        elif data_source == "memory_metrics":
            return self._get_memory_metrics_data(widget)
        elif data_source == "ai_metrics":
            return self._get_ai_metrics_data(widget)
        elif data_source == "anomaly_results":
            return self._get_anomaly_results_data(widget)
        elif data_source == "system_alerts":
            return self._get_system_alerts_data(widget)
        else:
            raise DashboardError(f"未知数据源: {data_source}")
    
    def _get_system_metrics_data(self, widget: Widget) -> Dict[str, Any]:
        """获取系统指标数据"""
        if not self.system_monitor:
            return {'error': '系统监控未初始化'}
        
        try:
            metrics = self.system_monitor.get_metrics()
            return {
                'timestamp': datetime.now().isoformat(),
                'data': {
                    'cpu_usage': metrics.get('cpu_usage', 0),
                    'memory_usage': metrics.get('memory_usage', 0),
                    'disk_usage': metrics.get('disk_usage', 0),
                    'network_io': metrics.get('network_io', {}),
                    'temperature': metrics.get('temperature', 0)
                }
            }
        except Exception as e:
            self.logger.error(f"获取系统指标失败: {e}")
            return {'error': str(e)}
    
    def _get_cpu_metrics_data(self, widget: Widget) -> Dict[str, Any]:
        """获取CPU指标数据"""
        if not self.system_monitor:
            return {'error': '系统监控未初始化'}
        
        try:
            # 获取时间范围
            time_range = widget.config.get('time_range', '1h')
            end_time = datetime.now()
            
            if time_range == '1h':
                start_time = end_time - timedelta(hours=1)
                interval = timedelta(minutes=1)
            elif time_range == '24h':
                start_time = end_time - timedelta(hours=24)
                interval = timedelta(hours=1)
            else:
                start_time = end_time - timedelta(hours=1)
                interval = timedelta(minutes=1)
            
            # 生成时间序列数据（模拟）
            timestamps = []
            values = []
            current_time = start_time
            
            while current_time <= end_time:
                timestamps.append(current_time.isoformat())
                # 这里应该从实际数据源获取历史数据
                cpu_usage = self.system_monitor.get_metrics().get('cpu_usage', 0)
                values.append(cpu_usage)
                current_time += interval
            
            return {
                'timestamp': datetime.now().isoformat(),
                'data': {
                    'timestamps': timestamps,
                    'values': values,
                    'unit': '%',
                    'title': 'CPU使用率'
                }
            }
        except Exception as e:
            self.logger.error(f"获取CPU指标失败: {e}")
            return {'error': str(e)}
    
    def _get_memory_metrics_data(self, widget: Widget) -> Dict[str, Any]:
        """获取内存指标数据"""
        if not self.system_monitor:
            return {'error': '系统监控未初始化'}
        
        try:
            # 类似CPU指标的处理逻辑
            time_range = widget.config.get('time_range', '1h')
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=1)
            
            # 生成模拟数据
            timestamps = []
            values = []
            current_time = start_time
            
            while current_time <= end_time:
                timestamps.append(current_time.isoformat())
                memory_usage = self.system_monitor.get_metrics().get('memory_usage', 0)
                values.append(memory_usage)
                current_time += timedelta(minutes=1)
            
            return {
                'timestamp': datetime.now().isoformat(),
                'data': {
                    'timestamps': timestamps,
                    'values': values,
                    'unit': '%',
                    'title': '内存使用率'
                }
            }
        except Exception as e:
            self.logger.error(f"获取内存指标失败: {e}")
            return {'error': str(e)}
    
    def _get_ai_metrics_data(self, widget: Widget) -> Dict[str, Any]:
        """获取AI引擎指标数据"""
        if not self.ai_engine:
            return {'error': 'AI引擎未初始化'}
        
        try:
            status = self.ai_engine.get_status()
            return {
                'timestamp': datetime.now().isoformat(),
                'data': {
                    'value': status.get('performance_score', 0),
                    'status': status.get('status', 'unknown'),
                    'model_count': status.get('model_count', 0),
                    'inference_count': status.get('inference_count', 0)
                }
            }
        except Exception as e:
            self.logger.error(f"获取AI指标失败: {e}")
            return {'error': str(e)}
    
    def _get_anomaly_results_data(self, widget: Widget) -> Dict[str, Any]:
        """获取异常检测结果数据"""
        if not self.anomaly_detector:
            return {'error': '异常检测器未初始化'}
        
        try:
            # 获取最近的异常检测结果
            results = []
            # 这里应该从异常检测器获取实际结果
            # 模拟数据
            for i in range(5):
                results.append({
                    'timestamp': (datetime.now() - timedelta(minutes=i*10)).isoformat(),
                    'type': 'CPU异常',
                    'severity': 'medium',
                    'description': f'CPU使用率异常，当前值: {85 + i}%'
                })
            
            return {
                'timestamp': datetime.now().isoformat(),
                'data': {
                    'results': results,
                    'total_count': len(results)
                }
            }
        except Exception as e:
            self.logger.error(f"获取异常检测结果失败: {e}")
            return {'error': str(e)}
    
    def _get_system_alerts_data(self, widget: Widget) -> Dict[str, Any]:
        """获取系统告警数据"""
        try:
            # 模拟告警数据
            alerts = [
                {
                    'id': 'alert_001',
                    'level': 'warning',
                    'title': 'CPU使用率过高',
                    'message': 'CPU使用率已达到85%，请检查系统负载',
                    'timestamp': datetime.now().isoformat(),
                    'source': 'system_monitor'
                },
                {
                    'id': 'alert_002',
                    'level': 'info',
                    'title': 'AI模型更新',
                    'message': '异常检测模型已更新到版本1.2',
                    'timestamp': (datetime.now() - timedelta(minutes=5)).isoformat(),
                    'source': 'ai_engine'
                }
            ]
            
            return {
                'timestamp': datetime.now().isoformat(),
                'data': {
                    'alerts': alerts,
                    'total_count': len(alerts)
                }
            }
        except Exception as e:
            self.logger.error(f"获取系统告警失败: {e}")
            return {'error': str(e)}
    
    def _get_realtime_metrics(self) -> Dict[str, Any]:
        """获取实时指标"""
        try:
            metrics = {}
            
            if self.system_monitor:
                system_metrics = self.system_monitor.get_metrics()
                metrics['system'] = system_metrics
            
            if self.ai_engine:
                ai_status = self.ai_engine.get_status()
                metrics['ai'] = ai_status
            
            return {
                'timestamp': datetime.now().isoformat(),
                'metrics': metrics
            }
        except Exception as e:
            self.logger.error(f"获取实时指标失败: {e}")
            return {'error': str(e)}
    
    def _get_alerts(self) -> Dict[str, Any]:
        """获取告警信息"""
        try:
            # 这里应该从告警系统获取实际告警
            alerts = [
                {
                    'id': 'alert_001',
                    'level': 'critical',
                    'title': '系统温度过高',
                    'message': '系统温度已达到80°C，请检查散热系统',
                    'timestamp': datetime.now().isoformat(),
                    'acknowledged': False
                }
            ]
            
            return {
                'timestamp': datetime.now().isoformat(),
                'alerts': alerts,
                'total_count': len(alerts),
                'unacknowledged_count': len([a for a in alerts if not a['acknowledged']])
            }
        except Exception as e:
            self.logger.error(f"获取告警信息失败: {e}")
            return {'error': str(e)}
    
    def _is_cache_valid(self, cache_key: str) -> bool:
        """检查缓存是否有效
        
        Args:
            cache_key: 缓存键
            
        Returns:
            bool: 缓存是否有效
        """
        if cache_key not in self.cache_timestamps:
            return False
        
        cache_time = self.cache_timestamps[cache_key]
        timeout = timedelta(seconds=self.config.data_cache_timeout)
        
        return datetime.now() - cache_time < timeout
    
    def set_system_monitor(self, monitor: SystemMonitor):
        """设置系统监控器
        
        Args:
            monitor: 系统监控器实例
        """
        self.system_monitor = monitor
    
    def set_data_manager(self, manager: DataManager):
        """设置数据管理器
        
        Args:
            manager: 数据管理器实例
        """
        self.data_manager = manager
    
    def set_ai_engine(self, engine: AIEngine):
        """设置AI引擎
        
        Args:
            engine: AI引擎实例
        """
        self.ai_engine = engine
    
    def set_anomaly_detector(self, detector: AnomalyDetector):
        """设置异常检测器
        
        Args:
            detector: 异常检测器实例
        """
        self.anomaly_detector = detector
    
    def set_predictor(self, predictor: TimeSeriesPredictor):
        """设置预测器
        
        Args:
            predictor: 预测器实例
        """
        self.predictor = predictor
    
    def get_current_layout(self) -> DashboardLayout:
        """获取当前布局
        
        Returns:
            DashboardLayout: 当前布局
        """
        return self.layouts[self.current_layout_id]
    
    def set_current_layout(self, layout_id: str):
        """设置当前布局
        
        Args:
            layout_id: 布局ID
        """
        if layout_id in self.layouts:
            self.current_layout_id = layout_id
        else:
            raise DashboardError(f"布局不存在: {layout_id}")
    
    def add_layout(self, layout: DashboardLayout):
        """添加布局
        
        Args:
            layout: 布局对象
        """
        self.layouts[layout.id] = layout
    
    def remove_layout(self, layout_id: str):
        """移除布局
        
        Args:
            layout_id: 布局ID
        """
        if layout_id == "default":
            raise DashboardError("不能删除默认布局")
        
        if layout_id in self.layouts:
            del self.layouts[layout_id]
            
            # 如果删除的是当前布局，切换到默认布局
            if self.current_layout_id == layout_id:
                self.current_layout_id = "default"
    
    def get_blueprint(self) -> Blueprint:
        """获取Flask Blueprint
        
        Returns:
            Blueprint: Flask Blueprint
        """
        return self.blueprint
    
    def clear_cache(self):
        """清除缓存"""
        self.data_cache.clear()
        self.cache_timestamps.clear()
    
    def export_layout(self, layout_id: str) -> Dict[str, Any]:
        """导出布局配置
        
        Args:
            layout_id: 布局ID
            
        Returns:
            Dict[str, Any]: 布局配置
        """
        if layout_id not in self.layouts:
            raise DashboardError(f"布局不存在: {layout_id}")
        
        return self.layouts[layout_id].to_dict()
    
    def import_layout(self, layout_data: Dict[str, Any]):
        """导入布局配置
        
        Args:
            layout_data: 布局数据
        """
        try:
            # 创建布局对象
            layout = DashboardLayout(
                id=layout_data['id'],
                name=layout_data['name'],
                description=layout_data.get('description', ''),
                config=layout_data.get('config', {})
            )
            
            # 添加组件
            for widget_data in layout_data.get('widgets', []):
                widget = Widget(
                    id=widget_data['id'],
                    title=widget_data['title'],
                    type=WidgetType(widget_data['type']),
                    config=widget_data.get('config', {}),
                    data_source=widget_data.get('data_source', ''),
                    refresh_interval=widget_data.get('refresh_interval', 5000),
                    position=widget_data.get('position', {"x": 0, "y": 0, "w": 4, "h": 3}),
                    visible=widget_data.get('visible', True)
                )
                layout.add_widget(widget)
            
            # 添加到布局列表
            self.layouts[layout.id] = layout
            
        except Exception as e:
            raise DashboardError(f"导入布局失败: {e}")


def create_dashboard(config: Optional[DashboardConfig] = None) -> Dashboard:
    """创建仪表板
    
    Args:
        config: 仪表板配置
        
    Returns:
        Dashboard: 仪表板实例
    """
    return Dashboard(config)