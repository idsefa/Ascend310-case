from flask import request, jsonify, send_file
from werkzeug.exceptions import NotFound
import os
import logging
from typing import Dict, Any, Optional

from . import api_bp
from ..services.photo_service import PhotoService
from ..models.database import get_db_session
from ..models.photo_dao import PhotoDAO

logger = logging.getLogger(__name__)

# 初始化照片服务
photo_service = PhotoService()

@api_bp.route('/photos', methods=['GET'])
def get_photos():
    """获取照片列表（分页）"""
    try:
        # 获取查询参数
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)  # 限制最大每页数量
        order_by = request.args.get('order_by', 'upload_date')
        order_desc = request.args.get('order_desc', 'true').lower() == 'true'
        
        # 过滤参数
        filters = {}
        
        # 文件名搜索
        if request.args.get('filename'):
            filters['filename'] = request.args.get('filename')
        
        # 日期范围
        if request.args.get('date_from'):
            try:
                from datetime import datetime
                filters['date_from'] = datetime.fromisoformat(request.args.get('date_from'))
            except ValueError:
                pass
        
        if request.args.get('date_to'):
            try:
                from datetime import datetime
                filters['date_to'] = datetime.fromisoformat(request.args.get('date_to'))
            except ValueError:
                pass
        
        # 位置搜索
        if request.args.get('location'):
            filters['location'] = request.args.get('location')
        
        # 相机信息
        if request.args.get('camera_make'):
            filters['camera_make'] = request.args.get('camera_make')
        
        if request.args.get('camera_model'):
            filters['camera_model'] = request.args.get('camera_model')
        
        # 处理状态
        if request.args.get('processed') is not None:
            filters['processed'] = request.args.get('processed').lower() == 'true'
        
        # 标签搜索
        if request.args.get('tags'):
            tags = request.args.get('tags').split(',')
            filters['tags'] = [tag.strip() for tag in tags if tag.strip()]
        
        # 人物搜索
        if request.args.get('person_name'):
            filters['person_name'] = request.args.get('person_name')
        
        # 物体搜索
        if request.args.get('object_class'):
            filters['object_class'] = request.args.get('object_class')
        
        # 场景搜索
        if request.args.get('scene_type'):
            filters['scene_type'] = request.args.get('scene_type')
        
        # 排序设置
        filters['order_by'] = order_by
        filters['order_desc'] = order_desc
        
        # 执行搜索
        photos, total, search_id = photo_service.search_photos(
            query='',  # 空查询，使用过滤器
            filters=filters,
            page=page,
            per_page=per_page
        )
        
        # 计算分页信息
        total_pages = (total + per_page - 1) // per_page
        has_next = page < total_pages
        has_prev = page > 1
        
        return jsonify({
            'success': True,
            'data': {
                'photos': photos,
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total': total,
                    'total_pages': total_pages,
                    'has_next': has_next,
                    'has_prev': has_prev
                },
                'search_id': search_id
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Failed to get photos: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/<photo_id>', methods=['GET'])
def get_photo_details(photo_id: str):
    """获取照片详细信息"""
    try:
        photo_details = photo_service.get_photo_details(photo_id)
        
        if not photo_details:
            return jsonify({
                'success': False,
                'error': 'Photo not found'
            }), 404
        
        return jsonify({
            'success': True,
            'data': photo_details
        }), 200
    
    except Exception as e:
        logger.error(f"Failed to get photo details: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/<photo_id>', methods=['PUT'])
def update_photo(photo_id: str):
    """更新照片信息"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        # 允许更新的字段
        allowed_fields = {
            'original_filename', 'location_name', 'taken_date'
        }
        
        update_data = {}
        for field, value in data.items():
            if field in allowed_fields:
                if field == 'taken_date' and value:
                    try:
                        from datetime import datetime
                        update_data[field] = datetime.fromisoformat(value)
                    except ValueError:
                        return jsonify({
                            'success': False,
                            'error': f'Invalid date format for {field}'
                        }), 400
                else:
                    update_data[field] = value
        
        if not update_data:
            return jsonify({
                'success': False,
                'error': 'No valid fields to update'
            }), 400
        
        with get_db_session() as session:
            updated_photo = PhotoDAO.update_photo(session, photo_id, update_data)
            
            if not updated_photo:
                return jsonify({
                    'success': False,
                    'error': 'Photo not found'
                }), 404
        
        # 获取更新后的详细信息
        photo_details = photo_service.get_photo_details(photo_id)
        
        return jsonify({
            'success': True,
            'message': 'Photo updated successfully',
            'data': photo_details
        }), 200
    
    except Exception as e:
        logger.error(f"Failed to update photo: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/<photo_id>', methods=['DELETE'])
def delete_photo(photo_id: str):
    """删除照片"""
    try:
        success = photo_service.delete_photo(photo_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Photo deleted successfully'
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': 'Photo not found or deletion failed'
            }), 404
    
    except Exception as e:
        logger.error(f"Failed to delete photo: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/<photo_id>/process', methods=['POST'])
def process_photo(photo_id: str):
    """手动处理照片（AI分析）"""
    try:
        success = photo_service.process_photo(photo_id)
        
        if success:
            # 获取处理后的详细信息
            photo_details = photo_service.get_photo_details(photo_id)
            
            return jsonify({
                'success': True,
                'message': 'Photo processed successfully',
                'data': photo_details
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': 'Photo processing failed'
            }), 500
    
    except Exception as e:
        logger.error(f"Failed to process photo: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/<photo_id>/file', methods=['GET'])
def get_photo_file(photo_id: str):
    """获取照片文件"""
    try:
        with get_db_session() as session:
            photo = PhotoDAO.get_photo_by_id(session, photo_id)
            
            if not photo:
                raise NotFound('Photo not found')
            
            if not os.path.exists(photo.file_path):
                return jsonify({
                    'success': False,
                    'error': 'Photo file not found on disk'
                }), 404
            
            return send_file(
                photo.file_path,
                as_attachment=False,
                download_name=photo.original_filename
            )
    
    except NotFound:
        return jsonify({
            'success': False,
            'error': 'Photo not found'
        }), 404
    
    except Exception as e:
        logger.error(f"Failed to get photo file: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/<photo_id>/thumbnail', methods=['GET'])
def get_photo_thumbnail(photo_id: str):
    """获取照片缩略图"""
    try:
        with get_db_session() as session:
            photo = PhotoDAO.get_photo_by_id(session, photo_id)
            
            if not photo:
                raise NotFound('Photo not found')
            
            if not photo.thumbnail_path or not os.path.exists(photo.thumbnail_path):
                # 如果缩略图不存在，返回原图（可以考虑动态生成缩略图）
                if os.path.exists(photo.file_path):
                    return send_file(
                        photo.file_path,
                        as_attachment=False,
                        download_name=f"thumb_{photo.original_filename}"
                    )
                else:
                    return jsonify({
                        'success': False,
                        'error': 'Thumbnail not found'
                    }), 404
            
            return send_file(
                photo.thumbnail_path,
                as_attachment=False,
                download_name=f"thumb_{photo.original_filename}"
            )
    
    except NotFound:
        return jsonify({
            'success': False,
            'error': 'Photo not found'
        }), 404
    
    except Exception as e:
        logger.error(f"Failed to get photo thumbnail: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/batch/process', methods=['POST'])
def batch_process_photos():
    """批量处理照片"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        photo_ids = data.get('photo_ids', [])
        
        if not photo_ids or not isinstance(photo_ids, list):
            return jsonify({
                'success': False,
                'error': 'Photo IDs are required'
            }), 400
        
        results = []
        successful_count = 0
        failed_count = 0
        
        for photo_id in photo_ids:
            try:
                success = photo_service.process_photo(photo_id)
                
                if success:
                    results.append({
                        'photo_id': photo_id,
                        'success': True
                    })
                    successful_count += 1
                else:
                    results.append({
                        'photo_id': photo_id,
                        'success': False,
                        'error': 'Processing failed'
                    })
                    failed_count += 1
                    
            except Exception as e:
                results.append({
                    'photo_id': photo_id,
                    'success': False,
                    'error': str(e)
                })
                failed_count += 1
        
        return jsonify({
            'success': successful_count > 0,
            'message': f'Processed {successful_count} photos successfully, {failed_count} failed',
            'data': {
                'total_photos': len(photo_ids),
                'successful_count': successful_count,
                'failed_count': failed_count,
                'results': results
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Batch processing failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/batch/delete', methods=['DELETE'])
def batch_delete_photos():
    """批量删除照片"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        photo_ids = data.get('photo_ids', [])
        
        if not photo_ids or not isinstance(photo_ids, list):
            return jsonify({
                'success': False,
                'error': 'Photo IDs are required'
            }), 400
        
        results = []
        successful_count = 0
        failed_count = 0
        
        for photo_id in photo_ids:
            try:
                success = photo_service.delete_photo(photo_id)
                
                if success:
                    results.append({
                        'photo_id': photo_id,
                        'success': True
                    })
                    successful_count += 1
                else:
                    results.append({
                        'photo_id': photo_id,
                        'success': False,
                        'error': 'Deletion failed'
                    })
                    failed_count += 1
                    
            except Exception as e:
                results.append({
                    'photo_id': photo_id,
                    'success': False,
                    'error': str(e)
                })
                failed_count += 1
        
        return jsonify({
            'success': successful_count > 0,
            'message': f'Deleted {successful_count} photos successfully, {failed_count} failed',
            'data': {
                'total_photos': len(photo_ids),
                'successful_count': successful_count,
                'failed_count': failed_count,
                'results': results
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Batch deletion failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/unprocessed', methods=['GET'])
def get_unprocessed_photos():
    """获取未处理的照片"""
    try:
        limit = min(request.args.get('limit', 100, type=int), 500)  # 限制最大数量
        
        with get_db_session() as session:
            photos = PhotoDAO.get_unprocessed_photos(session, limit)
            
            photo_list = []
            for photo in photos:
                photo_dict = {
                    'id': photo.id,
                    'filename': photo.filename,
                    'original_filename': photo.original_filename,
                    'upload_date': photo.upload_date.isoformat(),
                    'processing_status': photo.processing_status,
                    'file_size': photo.file_size
                }
                photo_list.append(photo_dict)
            
            return jsonify({
                'success': True,
                'data': {
                    'photos': photo_list,
                    'count': len(photo_list)
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get unprocessed photos: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/photos/statistics', methods=['GET'])
def get_photo_statistics():
    """获取照片统计信息"""
    try:
        stats = photo_service.get_statistics()
        
        return jsonify({
            'success': True,
            'data': stats
        }), 200
    
    except Exception as e:
        logger.error(f"Failed to get photo statistics: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500