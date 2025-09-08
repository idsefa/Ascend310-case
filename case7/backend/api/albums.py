from flask import request, jsonify
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from . import api_bp
from ..models.database import get_db_session
from ..models.photo_dao import AlbumDAO, PhotoDAO

logger = logging.getLogger(__name__)

@api_bp.route('/albums', methods=['GET'])
def get_albums():
    """获取相册列表"""
    try:
        # 获取查询参数
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        search_query = request.args.get('q', '').strip()
        
        # 排序参数
        order_by = request.args.get('order_by', 'created_date')  # name, created_date, updated_date, photo_count
        order_desc = request.args.get('order_desc', 'true').lower() == 'true'
        
        with get_db_session() as session:
            if search_query:
                albums = AlbumDAO.search_albums(session, search_query, limit=per_page * 10)
                total = len(albums)
                # 手动分页
                start_idx = (page - 1) * per_page
                end_idx = start_idx + per_page
                albums = albums[start_idx:end_idx]
            else:
                albums, total = AlbumDAO.get_albums_paginated(
                    session, 
                    page=page, 
                    per_page=per_page,
                    order_by=order_by,
                    order_desc=order_desc
                )
            
            album_list = []
            for album in albums:
                # 获取相册照片数量
                photo_count = AlbumDAO.get_album_photo_count(session, album.id)
                
                # 获取封面照片
                cover_photo = AlbumDAO.get_album_cover_photo(session, album.id)
                
                album_dict = {
                    'id': album.id,
                    'name': album.name,
                    'description': album.description,
                    'photo_count': photo_count,
                    'created_date': album.created_date.isoformat() if album.created_date else None,
                    'updated_date': album.updated_date.isoformat() if album.updated_date else None,
                    'is_auto_generated': album.is_auto_generated,
                    'auto_criteria': album.auto_criteria
                }
                
                # 添加封面照片信息
                if cover_photo:
                    album_dict['cover_photo'] = {
                        'id': cover_photo.id,
                        'filename': cover_photo.filename,
                        'thumbnail_path': cover_photo.thumbnail_path
                    }
                
                album_list.append(album_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'albums': album_list,
                    'pagination': {
                        'page': page,
                        'per_page': per_page,
                        'total': total,
                        'total_pages': total_pages,
                        'has_next': has_next,
                        'has_prev': has_prev
                    }
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get albums: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums', methods=['POST'])
def create_album():
    """创建新相册"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        name = data.get('name', '').strip()
        if not name:
            return jsonify({
                'success': False,
                'error': 'Album name is required'
            }), 400
        
        album_data = {
            'name': name,
            'description': data.get('description', ''),
            'is_auto_generated': data.get('is_auto_generated', False),
            'auto_criteria': data.get('auto_criteria')
        }
        
        with get_db_session() as session:
            # 检查相册名称是否已存在
            existing_album = AlbumDAO.get_album_by_name(session, name)
            if existing_album:
                return jsonify({
                    'success': False,
                    'error': 'Album name already exists'
                }), 400
            
            new_album = AlbumDAO.create_album(session, album_data)
            
            album_dict = {
                'id': new_album.id,
                'name': new_album.name,
                'description': new_album.description,
                'photo_count': 0,
                'created_date': new_album.created_date.isoformat(),
                'updated_date': new_album.updated_date.isoformat() if new_album.updated_date else None,
                'is_auto_generated': new_album.is_auto_generated,
                'auto_criteria': new_album.auto_criteria
            }
            
            return jsonify({
                'success': True,
                'message': 'Album created successfully',
                'data': album_dict
            }), 201
    
    except Exception as e:
        logger.error(f"Failed to create album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>', methods=['GET'])
def get_album_details(album_id: str):
    """获取相册详细信息"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        with get_db_session() as session:
            album = AlbumDAO.get_album_by_id(session, album_id)
            
            if not album:
                return jsonify({
                    'success': False,
                    'error': 'Album not found'
                }), 404
            
            # 获取相册中的照片
            photos, total = AlbumDAO.get_album_photos_paginated(
                session, 
                album_id, 
                page=page, 
                per_page=per_page
            )
            
            photo_list = []
            for photo in photos:
                photo_dict = {
                    'id': photo.id,
                    'filename': photo.filename,
                    'original_filename': photo.original_filename,
                    'thumbnail_path': photo.thumbnail_path,
                    'upload_date': photo.upload_date.isoformat(),
                    'taken_date': photo.taken_date.isoformat() if photo.taken_date else None,
                    'location_name': photo.location_name,
                    'file_size': photo.file_size,
                    'width': photo.width,
                    'height': photo.height
                }
                photo_list.append(photo_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            album_details = {
                'id': album.id,
                'name': album.name,
                'description': album.description,
                'photo_count': total,
                'created_date': album.created_date.isoformat() if album.created_date else None,
                'updated_date': album.updated_date.isoformat() if album.updated_date else None,
                'is_auto_generated': album.is_auto_generated,
                'auto_criteria': album.auto_criteria,
                'photos': photo_list,
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total': total,
                    'total_pages': total_pages,
                    'has_next': has_next,
                    'has_prev': has_prev
                }
            }
            
            return jsonify({
                'success': True,
                'data': album_details
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get album details: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>', methods=['PUT'])
def update_album(album_id: str):
    """更新相册信息"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        # 允许更新的字段
        allowed_fields = {'name', 'description', 'auto_criteria'}
        
        update_data = {}
        for field, value in data.items():
            if field in allowed_fields:
                update_data[field] = value
        
        if not update_data:
            return jsonify({
                'success': False,
                'error': 'No valid fields to update'
            }), 400
        
        with get_db_session() as session:
            # 如果更新名称，检查是否重复
            if 'name' in update_data:
                existing_album = AlbumDAO.get_album_by_name(session, update_data['name'])
                if existing_album and existing_album.id != album_id:
                    return jsonify({
                        'success': False,
                        'error': 'Album name already exists'
                    }), 400
            
            updated_album = AlbumDAO.update_album(session, album_id, update_data)
            
            if not updated_album:
                return jsonify({
                    'success': False,
                    'error': 'Album not found'
                }), 404
            
            # 获取照片数量
            photo_count = AlbumDAO.get_album_photo_count(session, album_id)
            
            album_dict = {
                'id': updated_album.id,
                'name': updated_album.name,
                'description': updated_album.description,
                'photo_count': photo_count,
                'created_date': updated_album.created_date.isoformat() if updated_album.created_date else None,
                'updated_date': updated_album.updated_date.isoformat() if updated_album.updated_date else None,
                'is_auto_generated': updated_album.is_auto_generated,
                'auto_criteria': updated_album.auto_criteria
            }
            
            return jsonify({
                'success': True,
                'message': 'Album updated successfully',
                'data': album_dict
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to update album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>', methods=['DELETE'])
def delete_album(album_id: str):
    """删除相册"""
    try:
        with get_db_session() as session:
            success = AlbumDAO.delete_album(session, album_id)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Album deleted successfully'
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'error': 'Album not found'
                }), 404
    
    except Exception as e:
        logger.error(f"Failed to delete album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>/photos', methods=['POST'])
def add_photos_to_album(album_id: str):
    """向相册添加照片"""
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
        
        with get_db_session() as session:
            # 检查相册是否存在
            album = AlbumDAO.get_album_by_id(session, album_id)
            if not album:
                return jsonify({
                    'success': False,
                    'error': 'Album not found'
                }), 404
            
            added_count = 0
            failed_additions = []
            
            for photo_id in photo_ids:
                try:
                    success = AlbumDAO.add_photo_to_album(session, album_id, photo_id)
                    if success:
                        added_count += 1
                    else:
                        failed_additions.append(photo_id)
                except Exception as e:
                    logger.error(f"Failed to add photo {photo_id} to album: {e}")
                    failed_additions.append(photo_id)
            
            return jsonify({
                'success': added_count > 0,
                'message': f'Added {added_count} photos to album successfully',
                'data': {
                    'added_count': added_count,
                    'failed_additions': failed_additions
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to add photos to album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>/photos', methods=['DELETE'])
def remove_photos_from_album(album_id: str):
    """从相册移除照片"""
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
        
        with get_db_session() as session:
            removed_count = 0
            failed_removals = []
            
            for photo_id in photo_ids:
                try:
                    success = AlbumDAO.remove_photo_from_album(session, album_id, photo_id)
                    if success:
                        removed_count += 1
                    else:
                        failed_removals.append(photo_id)
                except Exception as e:
                    logger.error(f"Failed to remove photo {photo_id} from album: {e}")
                    failed_removals.append(photo_id)
            
            return jsonify({
                'success': removed_count > 0,
                'message': f'Removed {removed_count} photos from album successfully',
                'data': {
                    'removed_count': removed_count,
                    'failed_removals': failed_removals
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to remove photos from album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>/auto_populate', methods=['POST'])
def auto_populate_album(album_id: str):
    """根据条件自动填充相册"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No criteria provided'
            }), 400
        
        criteria = data.get('criteria', {})
        
        if not criteria:
            return jsonify({
                'success': False,
                'error': 'Auto population criteria are required'
            }), 400
        
        with get_db_session() as session:
            # 检查相册是否存在
            album = AlbumDAO.get_album_by_id(session, album_id)
            if not album:
                return jsonify({
                    'success': False,
                    'error': 'Album not found'
                }), 404
            
            # 更新相册的自动条件
            AlbumDAO.update_album(session, album_id, {
                'auto_criteria': criteria,
                'is_auto_generated': True
            })
            
            # 执行自动填充
            added_count = AlbumDAO.auto_populate_album(session, album_id, criteria)
            
            return jsonify({
                'success': True,
                'message': f'Auto populated album with {added_count} photos',
                'data': {
                    'added_count': added_count,
                    'criteria': criteria
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to auto populate album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/<album_id>/refresh', methods=['POST'])
def refresh_auto_album(album_id: str):
    """刷新自动相册（重新应用条件）"""
    try:
        with get_db_session() as session:
            album = AlbumDAO.get_album_by_id(session, album_id)
            
            if not album:
                return jsonify({
                    'success': False,
                    'error': 'Album not found'
                }), 404
            
            if not album.is_auto_generated or not album.auto_criteria:
                return jsonify({
                    'success': False,
                    'error': 'Album is not auto-generated or has no criteria'
                }), 400
            
            # 清空相册
            AlbumDAO.clear_album(session, album_id)
            
            # 重新填充
            added_count = AlbumDAO.auto_populate_album(session, album_id, album.auto_criteria)
            
            return jsonify({
                'success': True,
                'message': f'Refreshed album with {added_count} photos',
                'data': {
                    'added_count': added_count
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to refresh auto album: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/auto_generate', methods=['POST'])
def auto_generate_albums():
    """自动生成相册（基于日期、地点、人物等）"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No generation criteria provided'
            }), 400
        
        generation_type = data.get('type', 'date')  # date, location, person, event
        criteria = data.get('criteria', {})
        
        with get_db_session() as session:
            generated_albums = []
            
            if generation_type == 'date':
                # 按日期生成相册（按月或按年）
                period = criteria.get('period', 'month')  # month, year
                albums = AlbumDAO.auto_generate_date_albums(session, period)
                generated_albums.extend(albums)
            
            elif generation_type == 'location':
                # 按地点生成相册
                albums = AlbumDAO.auto_generate_location_albums(session)
                generated_albums.extend(albums)
            
            elif generation_type == 'person':
                # 按人物生成相册
                min_photos = criteria.get('min_photos', 5)
                albums = AlbumDAO.auto_generate_person_albums(session, min_photos)
                generated_albums.extend(albums)
            
            elif generation_type == 'event':
                # 按事件生成相册（基于时间聚类和地点）
                time_threshold = criteria.get('time_threshold', 24)  # 小时
                min_photos = criteria.get('min_photos', 3)
                albums = AlbumDAO.auto_generate_event_albums(session, time_threshold, min_photos)
                generated_albums.extend(albums)
            
            album_list = []
            for album in generated_albums:
                photo_count = AlbumDAO.get_album_photo_count(session, album.id)
                album_dict = {
                    'id': album.id,
                    'name': album.name,
                    'description': album.description,
                    'photo_count': photo_count,
                    'created_date': album.created_date.isoformat(),
                    'is_auto_generated': album.is_auto_generated,
                    'auto_criteria': album.auto_criteria
                }
                album_list.append(album_dict)
            
            return jsonify({
                'success': True,
                'message': f'Generated {len(generated_albums)} albums',
                'data': {
                    'albums': album_list,
                    'generation_type': generation_type,
                    'count': len(generated_albums)
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to auto generate albums: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/albums/statistics', methods=['GET'])
def get_album_statistics():
    """获取相册统计信息"""
    try:
        with get_db_session() as session:
            stats = AlbumDAO.get_album_statistics(session)
            
            return jsonify({
                'success': True,
                'data': stats
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get album statistics: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500