from flask import request, jsonify
import logging
from typing import Dict, Any, List, Optional

from . import api_bp
from ..services.photo_service import PhotoService
from ..models.database import get_db_session
from ..models.photo_dao import SearchHistoryDAO

logger = logging.getLogger(__name__)

# 初始化照片服务
photo_service = PhotoService()

@api_bp.route('/search', methods=['GET'])
def search_photos():
    """智能搜索照片"""
    try:
        # 获取查询参数
        query = request.args.get('q', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        # 搜索类型
        search_type = request.args.get('type', 'all')  # all, text, face, object, scene
        
        # 高级过滤器
        filters = {}
        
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
        
        # 位置过滤
        if request.args.get('location'):
            filters['location'] = request.args.get('location')
        
        # 人物过滤
        if request.args.get('person'):
            filters['person_name'] = request.args.get('person')
        
        # 物体过滤
        if request.args.get('object'):
            filters['object_class'] = request.args.get('object')
        
        # 场景过滤
        if request.args.get('scene'):
            filters['scene_type'] = request.args.get('scene')
        
        # 标签过滤
        if request.args.get('tags'):
            tags = request.args.get('tags').split(',')
            filters['tags'] = [tag.strip() for tag in tags if tag.strip()]
        
        # 相似度阈值
        similarity_threshold = request.args.get('similarity_threshold', 0.8, type=float)
        filters['similarity_threshold'] = max(0.0, min(1.0, similarity_threshold))
        
        # 排序方式
        sort_by = request.args.get('sort_by', 'relevance')  # relevance, date, name
        sort_order = request.args.get('sort_order', 'desc')  # asc, desc
        
        filters['order_by'] = 'upload_date' if sort_by == 'date' else 'filename' if sort_by == 'name' else 'relevance'
        filters['order_desc'] = sort_order == 'desc'
        
        # 执行搜索
        photos, total, search_id = photo_service.search_photos(
            query=query,
            filters=filters,
            page=page,
            per_page=per_page,
            search_type=search_type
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
                'search_info': {
                    'query': query,
                    'search_type': search_type,
                    'search_id': search_id,
                    'filters_applied': len([k for k, v in filters.items() if v and k not in ['order_by', 'order_desc', 'similarity_threshold']])
                }
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Search failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Search failed'
        }), 500

@api_bp.route('/search/suggestions', methods=['GET'])
def get_search_suggestions():
    """获取搜索建议"""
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
        
        suggestions = []
        
        with get_db_session() as session:
            # 从搜索历史中获取建议
            search_history = SearchHistoryDAO.get_popular_searches(session, limit=limit//2)
            
            for search in search_history:
                if query.lower() in search.query.lower():
                    suggestions.append({
                        'text': search.query,
                        'type': 'history',
                        'count': search.result_count
                    })
            
            # 从标签中获取建议
            from ..models.photo_dao import TagDAO
            tags = TagDAO.search_tags(session, query, limit=limit//2)
            
            for tag in tags:
                suggestions.append({
                    'text': tag.name,
                    'type': 'tag',
                    'count': tag.usage_count
                })
            
            # 从人物中获取建议
            from ..models.photo_dao import PersonDAO
            persons = PersonDAO.search_persons(session, query, limit=limit//4)
            
            for person in persons:
                if person.name:
                    suggestions.append({
                        'text': person.name,
                        'type': 'person',
                        'count': len(person.faces)
                    })
        
        # 去重并排序
        unique_suggestions = {}
        for suggestion in suggestions:
            key = suggestion['text'].lower()
            if key not in unique_suggestions or unique_suggestions[key]['count'] < suggestion['count']:
                unique_suggestions[key] = suggestion
        
        final_suggestions = sorted(
            unique_suggestions.values(),
            key=lambda x: x['count'],
            reverse=True
        )[:limit]
        
        return jsonify({
            'success': True,
            'data': {
                'suggestions': final_suggestions
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Failed to get search suggestions: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get suggestions'
        }), 500

@api_bp.route('/search/similar', methods=['POST'])
def search_similar_photos():
    """基于照片查找相似照片"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        photo_id = data.get('photo_id')
        if not photo_id:
            return jsonify({
                'success': False,
                'error': 'Photo ID is required'
            }), 400
        
        # 相似度阈值
        similarity_threshold = data.get('similarity_threshold', 0.8)
        similarity_threshold = max(0.0, min(1.0, similarity_threshold))
        
        # 结果数量限制
        limit = min(data.get('limit', 20), 100)
        
        # 搜索类型
        search_type = data.get('type', 'all')  # all, face, object, scene, color
        
        # 执行相似搜索
        similar_photos = photo_service.find_similar_photos(
            photo_id=photo_id,
            similarity_threshold=similarity_threshold,
            limit=limit,
            search_type=search_type
        )
        
        return jsonify({
            'success': True,
            'data': {
                'similar_photos': similar_photos,
                'count': len(similar_photos),
                'search_params': {
                    'photo_id': photo_id,
                    'similarity_threshold': similarity_threshold,
                    'search_type': search_type
                }
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Similar search failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Similar search failed'
        }), 500

@api_bp.route('/search/history', methods=['GET'])
def get_search_history():
    """获取搜索历史"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        with get_db_session() as session:
            history, total = SearchHistoryDAO.get_search_history(
                session, 
                page=page, 
                per_page=per_page
            )
            
            history_list = []
            for search in history:
                history_dict = {
                    'id': search.id,
                    'query': search.query,
                    'search_type': search.search_type,
                    'result_count': search.result_count,
                    'search_time': search.search_time.isoformat(),
                    'filters': search.filters
                }
                history_list.append(history_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'history': history_list,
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
        logger.error(f"Failed to get search history: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get search history'
        }), 500

@api_bp.route('/search/history/<history_id>', methods=['DELETE'])
def delete_search_history(history_id: str):
    """删除搜索历史记录"""
    try:
        with get_db_session() as session:
            success = SearchHistoryDAO.delete_search_history(session, history_id)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Search history deleted successfully'
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'error': 'Search history not found'
                }), 404
    
    except Exception as e:
        logger.error(f"Failed to delete search history: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to delete search history'
        }), 500

@api_bp.route('/search/history/clear', methods=['DELETE'])
def clear_search_history():
    """清空搜索历史"""
    try:
        with get_db_session() as session:
            count = SearchHistoryDAO.clear_search_history(session)
            
            return jsonify({
                'success': True,
                'message': f'Cleared {count} search history records'
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to clear search history: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to clear search history'
        }), 500

@api_bp.route('/search/popular', methods=['GET'])
def get_popular_searches():
    """获取热门搜索"""
    try:
        limit = min(request.args.get('limit', 10, type=int), 50)
        days = min(request.args.get('days', 30, type=int), 365)  # 限制在一年内
        
        with get_db_session() as session:
            popular_searches = SearchHistoryDAO.get_popular_searches(
                session, 
                limit=limit, 
                days=days
            )
            
            search_list = []
            for search in popular_searches:
                search_dict = {
                    'query': search.query,
                    'search_count': search.search_count,
                    'avg_result_count': search.avg_result_count,
                    'last_search_time': search.last_search_time.isoformat() if search.last_search_time else None
                }
                search_list.append(search_dict)
            
            return jsonify({
                'success': True,
                'data': {
                    'popular_searches': search_list,
                    'period_days': days
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get popular searches: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get popular searches'
        }), 500

@api_bp.route('/search/filters', methods=['GET'])
def get_search_filters():
    """获取可用的搜索过滤器选项"""
    try:
        with get_db_session() as session:
            from ..models.photo_dao import PhotoDAO, TagDAO, PersonDAO
            
            # 获取所有可用的标签
            tags = TagDAO.get_popular_tags(session, limit=50)
            tag_list = [{'name': tag.name, 'count': tag.usage_count} for tag in tags]
            
            # 获取所有人物
            persons = PersonDAO.get_all_persons(session, limit=50)
            person_list = [{'name': person.name, 'face_count': len(person.faces)} for person in persons if person.name]
            
            # 获取场景类型统计
            scene_stats = PhotoDAO.get_scene_statistics(session)
            
            # 获取物体类型统计
            object_stats = PhotoDAO.get_object_statistics(session)
            
            # 获取位置统计
            location_stats = PhotoDAO.get_location_statistics(session)
            
            # 获取相机信息统计
            camera_stats = PhotoDAO.get_camera_statistics(session)
            
            return jsonify({
                'success': True,
                'data': {
                    'tags': tag_list,
                    'persons': person_list,
                    'scenes': scene_stats,
                    'objects': object_stats,
                    'locations': location_stats,
                    'cameras': camera_stats
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get search filters: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get search filters'
        }), 500

@api_bp.route('/search/advanced', methods=['POST'])
def advanced_search():
    """高级搜索"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No search criteria provided'
            }), 400
        
        # 基本搜索参数
        query = data.get('query', '').strip()
        page = data.get('page', 1)
        per_page = min(data.get('per_page', 20), 100)
        
        # 高级过滤条件
        filters = {}
        
        # 日期范围
        if data.get('date_range'):
            date_range = data['date_range']
            if date_range.get('start'):
                try:
                    from datetime import datetime
                    filters['date_from'] = datetime.fromisoformat(date_range['start'])
                except ValueError:
                    pass
            
            if date_range.get('end'):
                try:
                    from datetime import datetime
                    filters['date_to'] = datetime.fromisoformat(date_range['end'])
                except ValueError:
                    pass
        
        # 文件大小范围
        if data.get('file_size_range'):
            size_range = data['file_size_range']
            if size_range.get('min'):
                filters['min_file_size'] = size_range['min']
            if size_range.get('max'):
                filters['max_file_size'] = size_range['max']
        
        # 图像尺寸范围
        if data.get('image_size_range'):
            img_range = data['image_size_range']
            if img_range.get('min_width'):
                filters['min_width'] = img_range['min_width']
            if img_range.get('max_width'):
                filters['max_width'] = img_range['max_width']
            if img_range.get('min_height'):
                filters['min_height'] = img_range['min_height']
            if img_range.get('max_height'):
                filters['max_height'] = img_range['max_height']
        
        # 多选过滤器
        if data.get('tags'):
            filters['tags'] = data['tags']
        
        if data.get('persons'):
            filters['persons'] = data['persons']
        
        if data.get('scenes'):
            filters['scenes'] = data['scenes']
        
        if data.get('objects'):
            filters['objects'] = data['objects']
        
        if data.get('locations'):
            filters['locations'] = data['locations']
        
        # 相机信息
        if data.get('camera_make'):
            filters['camera_make'] = data['camera_make']
        
        if data.get('camera_model'):
            filters['camera_model'] = data['camera_model']
        
        # 处理状态
        if data.get('processed') is not None:
            filters['processed'] = data['processed']
        
        # 排序设置
        sort_config = data.get('sort', {})
        filters['order_by'] = sort_config.get('field', 'upload_date')
        filters['order_desc'] = sort_config.get('direction', 'desc') == 'desc'
        
        # 执行搜索
        photos, total, search_id = photo_service.search_photos(
            query=query,
            filters=filters,
            page=page,
            per_page=per_page,
            search_type='advanced'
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
                'search_info': {
                    'query': query,
                    'search_type': 'advanced',
                    'search_id': search_id,
                    'filters_applied': len([k for k, v in filters.items() if v and k not in ['order_by', 'order_desc']])
                }
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Advanced search failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Advanced search failed'
        }), 500