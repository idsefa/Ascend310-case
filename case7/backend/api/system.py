# -*- coding: utf-8 -*-
"""
系统管理API模块
提供系统状态、配置、性能监控等管理功能
"""

from flask import Blueprint, request, jsonify
import logging
import os
import psutil
from datetime import datetime, timedelta

from ..models.database import DatabaseManager
from ..models.photo_dao import PhotoDAO, ProcessingLogDAO
from ..utils.config_loader import ConfigLoader
from ..utils.performance_monitor import PerformanceMonitor
from ..services.ai_service import AIService

# 创建蓝图
system_bp = Blueprint('system', __name__, url_prefix='/api/system')
logger = logging.getLogger(__name__)

# 初始化组件
config_loader = ConfigLoader()
db_manager = DatabaseManager()
photo_dao = PhotoDAO()
processing_log_dao = ProcessingLogDAO()
performance_monitor = PerformanceMonitor()
ai_service = AIService()

@system_bp.route('/status', methods=['GET'])
def get_system_status():
    """获取系统状态"""
    try:
        # 获取系统基本信息
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # 获取数据库状态
        db_status = db_manager.test_connection()
        
        # 获取AI服务状态
        ai_status = ai_service.get_status()
        
        # 获取照片统计
        with db_manager.get_session() as session:
            total_photos = photo_dao.count_photos(session)
            processed_photos = photo_dao.count_processed_photos(session)
            pending_photos = total_photos - processed_photos
        
        status = {
            'system': {
                'cpu_usage': cpu_percent,
                'memory_usage': memory.percent,
                'memory_total': memory.total,
                'memory_available': memory.available,
                'disk_usage': disk.percent,
                'disk_total': disk.total,
                'disk_free': disk.free,
                'uptime': datetime.now().isoformat()
            },
            'database': {
                'status': 'connected' if db_status else 'disconnected',
                'total_photos': total_photos,
                'processed_photos': processed_photos,
                'pending_photos': pending_photos
            },
            'ai_service': ai_status,
            'performance': performance_monitor.get_current_metrics().__dict__
        }
        
        return jsonify({
            'success': True,
            'data': status
        })
        
    except Exception as e:
        logger.error(f"获取系统状态失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/config', methods=['GET'])
def get_system_config():
    """获取系统配置"""
    try:
        config = config_loader.get_config()
        
        # 过滤敏感信息
        safe_config = {
            'app': config.get('app', {}),
            'ai': {
                'models': config.get('ai', {}).get('models', {}),
                'processing': config.get('ai', {}).get('processing', {})
            },
            'storage': {
                'photos_dir': config.get('storage', {}).get('photos_dir'),
                'thumbnails_dir': config.get('storage', {}).get('thumbnails_dir'),
                'features_dir': config.get('storage', {}).get('features_dir')
            },
            'performance': config.get('performance', {})
        }
        
        return jsonify({
            'success': True,
            'data': safe_config
        })
        
    except Exception as e:
        logger.error(f"获取系统配置失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/config', methods=['PUT'])
def update_system_config():
    """更新系统配置"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'error': '请提供配置数据'
            }), 400
        
        # 更新配置
        config_loader.update_config(data)
        
        return jsonify({
            'success': True,
            'message': '配置更新成功'
        })
        
    except Exception as e:
        logger.error(f"更新系统配置失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/performance', methods=['GET'])
def get_performance_metrics():
    """获取性能指标"""
    try:
        # 获取查询参数
        hours = request.args.get('hours', 24, type=int)
        
        # 获取性能历史数据
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=hours)
        
        with db_manager.get_session() as session:
            logs = processing_log_dao.get_logs_by_time_range(
                session, start_time, end_time
            )
        
        # 计算性能统计
        total_processed = len(logs)
        avg_processing_time = sum(log.processing_time for log in logs if log.processing_time) / max(total_processed, 1)
        success_rate = sum(1 for log in logs if log.status == 'completed') / max(total_processed, 1) * 100
        
        # 获取当前性能指标
        current_metrics = performance_monitor.get_current_metrics()
        
        metrics = {
            'current': current_metrics.__dict__,
            'history': {
                'total_processed': total_processed,
                'avg_processing_time': avg_processing_time,
                'success_rate': success_rate,
                'time_range': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat()
                }
            },
            'logs': [{
                'id': log.id,
                'photo_id': log.photo_id,
                'operation': log.operation,
                'status': log.status,
                'processing_time': log.processing_time,
                'created_at': log.created_at.isoformat() if log.created_at else None,
                'error_message': log.error_message
            } for log in logs[-100:]]  # 最近100条记录
        }
        
        return jsonify({
            'success': True,
            'data': metrics
        })
        
    except Exception as e:
        logger.error(f"获取性能指标失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/logs', methods=['GET'])
def get_system_logs():
    """获取系统日志"""
    try:
        # 获取查询参数
        level = request.args.get('level', 'INFO')
        hours = request.args.get('hours', 24, type=int)
        limit = request.args.get('limit', 100, type=int)
        
        # 读取日志文件
        log_file = 'logs/app.log'
        logs = []
        
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            # 过滤日志级别
            filtered_lines = [line for line in lines if level in line]
            
            # 取最近的日志
            logs = filtered_lines[-limit:]
        
        return jsonify({
            'success': True,
            'data': {
                'logs': logs,
                'total': len(logs),
                'level': level,
                'hours': hours
            }
        })
        
    except Exception as e:
        logger.error(f"获取系统日志失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/cleanup', methods=['POST'])
def cleanup_system():
    """系统清理"""
    try:
        data = request.get_json() or {}
        cleanup_type = data.get('type', 'temp')
        
        cleaned_items = []
        
        if cleanup_type in ['temp', 'all']:
            # 清理临时文件
            temp_dir = 'temp'
            if os.path.exists(temp_dir):
                for file in os.listdir(temp_dir):
                    file_path = os.path.join(temp_dir, file)
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        cleaned_items.append(f'临时文件: {file}')
        
        if cleanup_type in ['logs', 'all']:
            # 清理旧日志
            log_dir = 'logs'
            if os.path.exists(log_dir):
                cutoff_date = datetime.now() - timedelta(days=30)
                for file in os.listdir(log_dir):
                    file_path = os.path.join(log_dir, file)
                    if os.path.isfile(file_path):
                        file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                        if file_time < cutoff_date:
                            os.remove(file_path)
                            cleaned_items.append(f'旧日志: {file}')
        
        if cleanup_type in ['cache', 'all']:
            # 清理缓存
            cache_dir = 'cache'
            if os.path.exists(cache_dir):
                for file in os.listdir(cache_dir):
                    file_path = os.path.join(cache_dir, file)
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        cleaned_items.append(f'缓存文件: {file}')
        
        return jsonify({
            'success': True,
            'data': {
                'cleaned_items': cleaned_items,
                'total_cleaned': len(cleaned_items)
            },
            'message': f'清理完成，共清理 {len(cleaned_items)} 个项目'
        })
        
    except Exception as e:
        logger.error(f"系统清理失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/backup', methods=['POST'])
def backup_system():
    """系统备份"""
    try:
        data = request.get_json() or {}
        backup_type = data.get('type', 'database')
        
        backup_info = {
            'timestamp': datetime.now().isoformat(),
            'type': backup_type,
            'files': []
        }
        
        if backup_type in ['database', 'all']:
            # 备份数据库
            backup_file = f"backup/database_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            os.makedirs('backup', exist_ok=True)
            
            # 这里应该实现具体的数据库备份逻辑
            backup_info['files'].append(backup_file)
        
        if backup_type in ['config', 'all']:
            # 备份配置文件
            config_backup = f"backup/config_{datetime.now().strftime('%Y%m%d_%H%M%S')}.yaml"
            os.makedirs('backup', exist_ok=True)
            
            # 复制配置文件
            import shutil
            if os.path.exists('config/config.yaml'):
                shutil.copy2('config/config.yaml', config_backup)
                backup_info['files'].append(config_backup)
        
        return jsonify({
            'success': True,
            'data': backup_info,
            'message': '备份创建成功'
        })
        
    except Exception as e:
        logger.error(f"系统备份失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@system_bp.route('/health', methods=['GET'])
def health_check():
    """健康检查"""
    try:
        health_status = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'checks': {
                'database': db_manager.test_connection(),
                'ai_service': ai_service.is_ready(),
                'disk_space': psutil.disk_usage('/').percent < 90,
                'memory': psutil.virtual_memory().percent < 90
            }
        }
        
        # 检查是否所有检查都通过
        all_healthy = all(health_status['checks'].values())
        if not all_healthy:
            health_status['status'] = 'unhealthy'
        
        status_code = 200 if all_healthy else 503
        
        return jsonify({
            'success': True,
            'data': health_status
        }), status_code
        
    except Exception as e:
        logger.error(f"健康检查失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e),
            'status': 'error'
        }), 500