from flask import request, jsonify
import logging
from typing import Dict, Any, List, Optional

from . import api_bp
from ..models.database import get_db_session
from ..models.photo_dao import TagDAO, PhotoDAO

logger = logging.getLogger(__name__)

@api_bp.route('/tags', methods=['GET'])
def get_tags():
    """获取标签列表"""
    try:
        # 获取查询参数
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 200)
        search_query = request.args.get('q', '').strip()
        
        # 排序参数
        order_by = request.args.get('order_by', 'usage_count')  # name, usage_count, created_date
        order_desc = request.args.get('order_desc', 'true').lower() == 'true'
        
        # 过滤参数
        min_usage = request.args.get('min_usage', 0, type=int)
        tag_type = request.args.get('type', '')  # auto, manual, all
        
        with get_db_session() as session:
            if search_query:
                tags = TagDAO.search_tags(session, search_query, limit=per_page * 10)
                # 应用过滤器
                if min_usage > 0:
                    tags = [tag for tag in tags if tag.usage_count >= min_usage]
                if tag_type and tag_type != 'all':
                    is_auto = tag_type == 'auto'
                    tags = [tag for tag in tags if tag.is_auto_generated == is_auto]
                
                total = len(tags)
                # 手动分页
                start_idx = (page - 1) * per_page
                end_idx = start_idx + per_page
                tags = tags[start_idx:end_idx]
            else:
                tags, total = TagDAO.get_tags_paginated(
                    session, 
                    page=page, 
                    per_page=per_page,
                    order_by=order_by,
                    order_desc=order_desc,
                    min_usage=min_usage,
                    tag_type=tag_type
                )
            
            tag_list = []
            for tag in tags:
                tag_dict = {
                    'id': tag.id,
                    'name': tag.name,
                    'usage_count': tag.usage_count,
                    'is_auto_generated': tag.is_auto_generated,
                    'created_date': tag.created_date.isoformat() if tag.created_date else None,
                    'color': tag.color,
                    'description': tag.description
                }
                tag_list.append(tag_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'tags': tag_list,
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
        logger.error(f"Failed to get tags: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags', methods=['POST'])
def create_tag():
    """创建新标签"""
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
                'error': 'Tag name is required'
            }), 400
        
        tag_data = {
            'name': name,
            'description': data.get('description', ''),
            'color': data.get('color', '#007bff'),
            'is_auto_generated': False  # 手动创建的标签
        }
        
        with get_db_session() as session:
            # 检查标签名称是否已存在
            existing_tag = TagDAO.get_tag_by_name(session, name)
            if existing_tag:
                return jsonify({
                    'success': False,
                    'error': 'Tag name already exists'
                }), 400
            
            new_tag = TagDAO.create_tag(session, tag_data)
            
            tag_dict = {
                'id': new_tag.id,
                'name': new_tag.name,
                'description': new_tag.description,
                'color': new_tag.color,
                'usage_count': 0,
                'is_auto_generated': new_tag.is_auto_generated,
                'created_date': new_tag.created_date.isoformat()
            }
            
            return jsonify({
                'success': True,
                'message': 'Tag created successfully',
                'data': tag_dict
            }), 201
    
    except Exception as e:
        logger.error(f"Failed to create tag: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/<tag_id>', methods=['GET'])
def get_tag_details(tag_id: str):
    """获取标签详细信息"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        with get_db_session() as session:
            tag = TagDAO.get_tag_by_id(session, tag_id)
            
            if not tag:
                return jsonify({
                    'success': False,
                    'error': 'Tag not found'
                }), 404
            
            # 获取使用该标签的照片
            photos, total = TagDAO.get_tag_photos_paginated(
                session, 
                tag_id, 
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
            
            tag_details = {
                'id': tag.id,
                'name': tag.name,
                'description': tag.description,
                'color': tag.color,
                'usage_count': tag.usage_count,
                'is_auto_generated': tag.is_auto_generated,
                'created_date': tag.created_date.isoformat() if tag.created_date else None,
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
                'data': tag_details
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get tag details: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/<tag_id>', methods=['PUT'])
def update_tag(tag_id: str):
    """更新标签信息"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        # 允许更新的字段
        allowed_fields = {'name', 'description', 'color'}
        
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
                existing_tag = TagDAO.get_tag_by_name(session, update_data['name'])
                if existing_tag and existing_tag.id != tag_id:
                    return jsonify({
                        'success': False,
                        'error': 'Tag name already exists'
                    }), 400
            
            updated_tag = TagDAO.update_tag(session, tag_id, update_data)
            
            if not updated_tag:
                return jsonify({
                    'success': False,
                    'error': 'Tag not found'
                }), 404
            
            tag_dict = {
                'id': updated_tag.id,
                'name': updated_tag.name,
                'description': updated_tag.description,
                'color': updated_tag.color,
                'usage_count': updated_tag.usage_count,
                'is_auto_generated': updated_tag.is_auto_generated,
                'created_date': updated_tag.created_date.isoformat() if updated_tag.created_date else None
            }
            
            return jsonify({
                'success': True,
                'message': 'Tag updated successfully',
                'data': tag_dict
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to update tag: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/<tag_id>', methods=['DELETE'])
def delete_tag(tag_id: str):
    """删除标签"""
    try:
        with get_db_session() as session:
            success = TagDAO.delete_tag(session, tag_id)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Tag deleted successfully'
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'error': 'Tag not found'
                }), 404
    
    except Exception as e:
        logger.error(f"Failed to delete tag: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/<tag_id>/photos', methods=['POST'])
def add_tag_to_photos(tag_id: str):
    """为照片添加标签"""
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
            # 检查标签是否存在
            tag = TagDAO.get_tag_by_id(session, tag_id)
            if not tag:
                return jsonify({
                    'success': False,
                    'error': 'Tag not found'
                }), 404
            
            added_count = 0
            failed_additions = []
            
            for photo_id in photo_ids:
                try:
                    success = TagDAO.add_tag_to_photo(session, tag_id, photo_id)
                    if success:
                        added_count += 1
                    else:
                        failed_additions.append(photo_id)
                except Exception as e:
                    logger.error(f"Failed to add tag to photo {photo_id}: {e}")
                    failed_additions.append(photo_id)
            
            # 更新标签使用计数
            if added_count > 0:
                TagDAO.update_usage_count(session, tag_id)
            
            return jsonify({
                'success': added_count > 0,
                'message': f'Added tag to {added_count} photos successfully',
                'data': {
                    'added_count': added_count,
                    'failed_additions': failed_additions
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to add tag to photos: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/<tag_id>/photos', methods=['DELETE'])
def remove_tag_from_photos(tag_id: str):
    """从照片移除标签"""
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
                    success = TagDAO.remove_tag_from_photo(session, tag_id, photo_id)
                    if success:
                        removed_count += 1
                    else:
                        failed_removals.append(photo_id)
                except Exception as e:
                    logger.error(f"Failed to remove tag from photo {photo_id}: {e}")
                    failed_removals.append(photo_id)
            
            # 更新标签使用计数
            if removed_count > 0:
                TagDAO.update_usage_count(session, tag_id)
            
            return jsonify({
                'success': removed_count > 0,
                'message': f'Removed tag from {removed_count} photos successfully',
                'data': {
                    'removed_count': removed_count,
                    'failed_removals': failed_removals
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to remove tag from photos: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/popular', methods=['GET'])
def get_popular_tags():
    """获取热门标签"""
    try:
        limit = min(request.args.get('limit', 20, type=int), 100)
        tag_type = request.args.get('type', 'all')  # auto, manual, all
        
        with get_db_session() as session:
            tags = TagDAO.get_popular_tags(session, limit=limit, tag_type=tag_type)
            
            tag_list = []
            for tag in tags:
                tag_dict = {
                    'id': tag.id,
                    'name': tag.name,
                    'usage_count': tag.usage_count,
                    'color': tag.color,
                    'is_auto_generated': tag.is_auto_generated
                }
                tag_list.append(tag_dict)
            
            return jsonify({
                'success': True,
                'data': {
                    'tags': tag_list,
                    'count': len(tag_list)
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get popular tags: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/suggestions', methods=['GET'])
def get_tag_suggestions():
    """获取标签建议"""
    try:
        query = request.args.get('q', '').strip()
        limit = min(request.args.get('limit', 10, type=int), 20)
        
        if not query or len(query) < 2:
            return jsonify({
                'success': True,
                'data': {
                    'suggestions': []
                }
            }), 200
        
        with get_db_session() as session:
            suggestions = TagDAO.get_tag_suggestions(session, query, limit=limit)
            
            suggestion_list = []
            for tag in suggestions:
                suggestion_dict = {
                    'id': tag.id,
                    'name': tag.name,
                    'usage_count': tag.usage_count,
                    'color': tag.color,
                    'is_auto_generated': tag.is_auto_generated
                }
                suggestion_list.append(suggestion_dict)
            
            return jsonify({
                'success': True,
                'data': {
                    'suggestions': suggestion_list
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get tag suggestions: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/merge', methods=['POST'])
def merge_tags():
    """合并标签"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        target_tag_id = data.get('target_tag_id')
        source_tag_ids = data.get('source_tag_ids', [])
        
        if not target_tag_id:
            return jsonify({
                'success': False,
                'error': 'Target tag ID is required'
            }), 400
        
        if not source_tag_ids or not isinstance(source_tag_ids, list):
            return jsonify({
                'success': False,
                'error': 'Source tag IDs are required'
            }), 400
        
        with get_db_session() as session:
            # 检查目标标签是否存在
            target_tag = TagDAO.get_tag_by_id(session, target_tag_id)
            if not target_tag:
                return jsonify({
                    'success': False,
                    'error': 'Target tag not found'
                }), 404
            
            merged_count = 0
            failed_merges = []
            
            for source_tag_id in source_tag_ids:
                try:
                    success = TagDAO.merge_tags(session, target_tag_id, source_tag_id)
                    if success:
                        merged_count += 1
                    else:
                        failed_merges.append(source_tag_id)
                except Exception as e:
                    logger.error(f"Failed to merge tag {source_tag_id}: {e}")
                    failed_merges.append(source_tag_id)
            
            # 更新目标标签使用计数
            if merged_count > 0:
                TagDAO.update_usage_count(session, target_tag_id)
            
            return jsonify({
                'success': merged_count > 0,
                'message': f'Merged {merged_count} tags successfully',
                'data': {
                    'merged_count': merged_count,
                    'failed_merges': failed_merges
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to merge tags: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/cleanup', methods=['POST'])
def cleanup_unused_tags():
    """清理未使用的标签"""
    try:
        data = request.get_json() or {}
        
        # 只删除自动生成的未使用标签，保护手动创建的标签
        auto_only = data.get('auto_only', True)
        
        with get_db_session() as session:
            deleted_count = TagDAO.cleanup_unused_tags(session, auto_only=auto_only)
            
            return jsonify({
                'success': True,
                'message': f'Cleaned up {deleted_count} unused tags',
                'data': {
                    'deleted_count': deleted_count
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to cleanup unused tags: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/tags/statistics', methods=['GET'])
def get_tag_statistics():
    """获取标签统计信息"""
    try:
        with get_db_session() as session:
            stats = TagDAO.get_tag_statistics(session)
            
            return jsonify({
                'success': True,
                'data': stats
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get tag statistics: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500