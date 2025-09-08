from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.recommendation_service import RecommendationService
from utils.response import success_response, error_response
from utils.validation import validate_request
from utils.pagination import paginate_query
import logging

logger = logging.getLogger(__name__)
recommendation_bp = Blueprint('recommendation', __name__, url_prefix='/api/recommendations')
recommendation_service = RecommendationService()

@recommendation_bp.route('/personalized', methods=['GET'])
@jwt_required()
def get_personalized_recommendations():
    """
    获取个性化推荐
    """
    try:
        user_id = get_jwt_identity()
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        recommendation_type = request.args.get('type', 'mixed')  # 'photos', 'albums', 'tags', 'mixed'
        
        # 验证参数
        if recommendation_type not in ['photos', 'albums', 'tags', 'mixed']:
            return error_response('Invalid recommendation type', 400)
        
        # 获取推荐结果
        recommendations = recommendation_service.get_personalized_recommendations(
            user_id=user_id,
            recommendation_type=recommendation_type,
            page=page,
            limit=limit
        )
        
        return success_response(recommendations)
        
    except Exception as e:
        logger.error(f"Error getting personalized recommendations: {str(e)}")
        return error_response('Failed to get recommendations', 500)

@recommendation_bp.route('/similar-photos/<int:photo_id>', methods=['GET'])
@jwt_required()
def get_similar_photos(photo_id):
    """
    获取相似照片推荐
    """
    try:
        user_id = get_jwt_identity()
        limit = request.args.get('limit', 10, type=int)
        threshold = request.args.get('threshold', 0.7, type=float)
        
        # 验证参数
        if threshold < 0.1 or threshold > 1.0:
            return error_response('Threshold must be between 0.1 and 1.0', 400)
        
        # 获取相似照片
        similar_photos = recommendation_service.get_similar_photos(
            photo_id=photo_id,
            user_id=user_id,
            limit=limit,
            threshold=threshold
        )
        
        return success_response(similar_photos)
        
    except Exception as e:
        logger.error(f"Error getting similar photos: {str(e)}")
        return error_response('Failed to get similar photos', 500)

@recommendation_bp.route('/trending', methods=['GET'])
@jwt_required()
def get_trending_content():
    """
    获取趋势内容
    """
    try:
        user_id = get_jwt_identity()
        content_type = request.args.get('type', 'photos')  # 'photos', 'tags', 'albums'
        time_range = request.args.get('time_range', 'week')  # 'day', 'week', 'month', 'year'
        limit = request.args.get('limit', 20, type=int)
        
        # 验证参数
        if content_type not in ['photos', 'tags', 'albums']:
            return error_response('Invalid content type', 400)
        
        if time_range not in ['day', 'week', 'month', 'year']:
            return error_response('Invalid time range', 400)
        
        # 获取趋势内容
        trending_content = recommendation_service.get_trending_content(
            user_id=user_id,
            content_type=content_type,
            time_range=time_range,
            limit=limit
        )
        
        return success_response(trending_content)
        
    except Exception as e:
        logger.error(f"Error getting trending content: {str(e)}")
        return error_response('Failed to get trending content', 500)

@recommendation_bp.route('/smart-albums', methods=['GET'])
@jwt_required()
def get_smart_album_suggestions():
    """
    获取智能相册建议
    """
    try:
        user_id = get_jwt_identity()
        limit = request.args.get('limit', 10, type=int)
        min_photos = request.args.get('min_photos', 5, type=int)
        
        # 获取智能相册建议
        album_suggestions = recommendation_service.generate_smart_album_suggestions(
            user_id=user_id,
            limit=limit,
            min_photos=min_photos
        )
        
        return success_response(album_suggestions)
        
    except Exception as e:
        logger.error(f"Error getting smart album suggestions: {str(e)}")
        return error_response('Failed to get smart album suggestions', 500)

@recommendation_bp.route('/smart-albums', methods=['POST'])
@jwt_required()
def create_smart_album():
    """
    创建智能相册
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        # 验证请求数据
        required_fields = ['name', 'criteria']
        if not validate_request(data, required_fields):
            return error_response('Missing required fields', 400)
        
        # 创建智能相册
        album = recommendation_service.create_smart_album(
            user_id=user_id,
            name=data['name'],
            description=data.get('description', ''),
            criteria=data['criteria'],
            auto_update=data.get('auto_update', True)
        )
        
        return success_response(album, 201)
        
    except Exception as e:
        logger.error(f"Error creating smart album: {str(e)}")
        return error_response('Failed to create smart album', 500)

@recommendation_bp.route('/smart-albums/<int:album_id>/update', methods=['POST'])
@jwt_required()
def update_smart_album(album_id):
    """
    更新智能相册内容
    """
    try:
        user_id = get_jwt_identity()
        
        # 更新智能相册
        result = recommendation_service.update_smart_album_content(
            album_id=album_id,
            user_id=user_id
        )
        
        return success_response(result)
        
    except Exception as e:
        logger.error(f"Error updating smart album: {str(e)}")
        return error_response('Failed to update smart album', 500)

@recommendation_bp.route('/tags', methods=['GET'])
@jwt_required()
def get_tag_recommendations():
    """
    获取标签推荐
    """
    try:
        user_id = get_jwt_identity()
        photo_id = request.args.get('photo_id', type=int)
        limit = request.args.get('limit', 10, type=int)
        
        if not photo_id:
            return error_response('Photo ID is required', 400)
        
        # 获取标签推荐
        tag_recommendations = recommendation_service.recommend_tags(
            photo_id=photo_id,
            user_id=user_id,
            limit=limit
        )
        
        return success_response(tag_recommendations)
        
    except Exception as e:
        logger.error(f"Error getting tag recommendations: {str(e)}")
        return error_response('Failed to get tag recommendations', 500)

@recommendation_bp.route('/discovery', methods=['GET'])
@jwt_required()
def get_discovery_content():
    """
    获取发现页面内容
    """
    try:
        user_id = get_jwt_identity()
        
        # 获取发现内容
        discovery_content = recommendation_service.get_discovery_content(
            user_id=user_id
        )
        
        return success_response(discovery_content)
        
    except Exception as e:
        logger.error(f"Error getting discovery content: {str(e)}")
        return error_response('Failed to get discovery content', 500)

@recommendation_bp.route('/memories', methods=['GET'])
@jwt_required()
def get_memory_suggestions():
    """
    获取回忆建议（基于历史照片）
    """
    try:
        user_id = get_jwt_identity()
        date = request.args.get('date')  # YYYY-MM-DD format
        years_back = request.args.get('years_back', 5, type=int)
        limit = request.args.get('limit', 20, type=int)
        
        # 获取回忆建议
        memories = recommendation_service.get_memory_suggestions(
            user_id=user_id,
            target_date=date,
            years_back=years_back,
            limit=limit
        )
        
        return success_response(memories)
        
    except Exception as e:
        logger.error(f"Error getting memory suggestions: {str(e)}")
        return error_response('Failed to get memory suggestions', 500)

@recommendation_bp.route('/feedback', methods=['POST'])
@jwt_required()
def submit_recommendation_feedback():
    """
    提交推荐反馈
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        # 验证请求数据
        required_fields = ['recommendation_id', 'feedback_type', 'rating']
        if not validate_request(data, required_fields):
            return error_response('Missing required fields', 400)
        
        # 验证反馈类型和评分
        if data['feedback_type'] not in ['like', 'dislike', 'not_relevant', 'helpful']:
            return error_response('Invalid feedback type', 400)
        
        if not isinstance(data['rating'], int) or data['rating'] < 1 or data['rating'] > 5:
            return error_response('Rating must be an integer between 1 and 5', 400)
        
        # 提交反馈
        result = recommendation_service.submit_feedback(
            user_id=user_id,
            recommendation_id=data['recommendation_id'],
            feedback_type=data['feedback_type'],
            rating=data['rating'],
            comment=data.get('comment', '')
        )
        
        return success_response(result)
        
    except Exception as e:
        logger.error(f"Error submitting recommendation feedback: {str(e)}")
        return error_response('Failed to submit feedback', 500)

@recommendation_bp.route('/preferences', methods=['GET'])
@jwt_required()
def get_user_preferences():
    """
    获取用户推荐偏好
    """
    try:
        user_id = get_jwt_identity()
        
        # 获取用户偏好
        preferences = recommendation_service.get_user_preferences(user_id)
        
        return success_response(preferences)
        
    except Exception as e:
        logger.error(f"Error getting user preferences: {str(e)}")
        return error_response('Failed to get user preferences', 500)

@recommendation_bp.route('/preferences', methods=['PUT'])
@jwt_required()
def update_user_preferences():
    """
    更新用户推荐偏好
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        # 更新用户偏好
        result = recommendation_service.update_user_preferences(
            user_id=user_id,
            preferences=data
        )
        
        return success_response(result)
        
    except Exception as e:
        logger.error(f"Error updating user preferences: {str(e)}")
        return error_response('Failed to update user preferences', 500)

@recommendation_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_recommendation_stats():
    """
    获取推荐统计信息
    """
    try:
        user_id = get_jwt_identity()
        time_range = request.args.get('time_range', 'month')  # 'day', 'week', 'month', 'year'
        
        # 获取推荐统计
        stats = recommendation_service.get_recommendation_stats(
            user_id=user_id,
            time_range=time_range
        )
        
        return success_response(stats)
        
    except Exception as e:
        logger.error(f"Error getting recommendation stats: {str(e)}")
        return error_response('Failed to get recommendation stats', 500)

@recommendation_bp.route('/export', methods=['POST'])
@jwt_required()
def export_recommendations():
    """
    导出推荐数据
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        export_format = data.get('format', 'json')  # 'json', 'csv', 'xlsx'
        recommendation_types = data.get('types', ['photos', 'albums', 'tags'])
        date_range = data.get('date_range', {})
        
        # 验证导出格式
        if export_format not in ['json', 'csv', 'xlsx']:
            return error_response('Invalid export format', 400)
        
        # 导出推荐数据
        export_result = recommendation_service.export_recommendations(
            user_id=user_id,
            export_format=export_format,
            recommendation_types=recommendation_types,
            date_range=date_range
        )
        
        return success_response(export_result)
        
    except Exception as e:
        logger.error(f"Error exporting recommendations: {str(e)}")
        return error_response('Failed to export recommendations', 500)

# 错误处理
@recommendation_bp.errorhandler(404)
def not_found(error):
    return error_response('Recommendation endpoint not found', 404)

@recommendation_bp.errorhandler(405)
def method_not_allowed(error):
    return error_response('Method not allowed', 405)

@recommendation_bp.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error in recommendation routes: {str(error)}")
    return error_response('Internal server error', 500)