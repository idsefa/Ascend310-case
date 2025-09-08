# -*- coding: utf-8 -*-
"""
推荐服务模块
实现个性化推荐和智能相册生成功能
"""

import numpy as np
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import KMeans
import json
import random

from ..models.database import DatabaseManager
from ..models.photo_dao import PhotoDAO, PhotoFeatureDAO, TagDAO, PersonDAO, AlbumDAO, SearchHistoryDAO
from ..models.photo_model import Photo, PhotoFeature, Tag, Person, Album
from ..utils.config_loader import ConfigLoader
from .classification_service import ClassificationService

class RecommendationService:
    """推荐服务类"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.config_loader = ConfigLoader()
        self.db_manager = DatabaseManager()
        self.photo_dao = PhotoDAO()
        self.feature_dao = PhotoFeatureDAO()
        self.tag_dao = TagDAO()
        self.person_dao = PersonDAO()
        self.album_dao = AlbumDAO()
        self.search_history_dao = SearchHistoryDAO()
        self.classification_service = ClassificationService()
        
        # 推荐配置
        self.config = self.config_loader.get_config().get('recommendation', {})
        self.similarity_threshold = self.config.get('similarity_threshold', 0.7)
        self.max_recommendations = self.config.get('max_recommendations', 20)
        self.diversity_factor = self.config.get('diversity_factor', 0.3)
        
    def get_personalized_recommendations(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """获取个性化推荐
        
        Args:
            user_id: 用户ID
            limit: 推荐数量限制
            
        Returns:
            推荐照片列表
        """
        try:
            with self.db_manager.get_session() as session:
                # 分析用户偏好
                user_preferences = self._analyze_user_preferences(session, user_id)
                
                # 获取候选照片
                candidate_photos = self._get_candidate_photos(session, user_id)
                
                # 计算推荐得分
                scored_photos = self._calculate_recommendation_scores(
                    session, candidate_photos, user_preferences
                )
                
                # 应用多样性过滤
                diverse_recommendations = self._apply_diversity_filter(
                    scored_photos, limit
                )
                
                return diverse_recommendations
                
        except Exception as e:
            self.logger.error(f"个性化推荐失败: {str(e)}")
            return []
    
    def generate_smart_albums(self, user_id: str = None) -> List[Dict[str, Any]]:
        """生成智能相册
        
        Args:
            user_id: 用户ID，None表示为所有用户生成
            
        Returns:
            智能相册列表
        """
        try:
            with self.db_manager.get_session() as session:
                albums = []
                
                # 基于时间的相册
                time_albums = self._generate_time_based_albums(session)
                albums.extend(time_albums)
                
                # 基于人物的相册
                people_albums = self._generate_people_based_albums(session)
                albums.extend(people_albums)
                
                # 基于事件的相册
                event_albums = self._generate_event_based_albums(session)
                albums.extend(event_albums)
                
                # 基于地点的相册
                location_albums = self._generate_location_based_albums(session)
                albums.extend(location_albums)
                
                # 基于主题的相册
                theme_albums = self._generate_theme_based_albums(session)
                albums.extend(theme_albums)
                
                # 精选相册
                featured_albums = self._generate_featured_albums(session)
                albums.extend(featured_albums)
                
                return albums
                
        except Exception as e:
            self.logger.error(f"智能相册生成失败: {str(e)}")
            return []
    
    def suggest_similar_photos(self, photo_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        """推荐相似照片
        
        Args:
            photo_id: 参考照片ID
            limit: 推荐数量限制
            
        Returns:
            相似照片列表
        """
        try:
            with self.db_manager.get_session() as session:
                # 获取参考照片特征
                reference_feature = self.feature_dao.get_by_photo_id(session, photo_id)
                if not reference_feature:
                    return []
                
                reference_vector = np.array(json.loads(reference_feature.feature_vector))
                
                # 获取所有照片特征
                all_features = self.feature_dao.get_all_features(session)
                similarities = []
                
                for feature in all_features:
                    if feature.photo_id == photo_id:
                        continue
                    
                    feature_vector = np.array(json.loads(feature.feature_vector))
                    similarity = cosine_similarity(
                        reference_vector.reshape(1, -1),
                        feature_vector.reshape(1, -1)
                    )[0][0]
                    
                    if similarity >= self.similarity_threshold:
                        photo = self.photo_dao.get_by_id(session, feature.photo_id)
                        if photo:
                            similarities.append({
                                'photo': self._photo_to_dict(photo),
                                'similarity_score': float(similarity),
                                'reason': '视觉相似'
                            })
                
                # 排序并返回
                similarities.sort(key=lambda x: x['similarity_score'], reverse=True)
                return similarities[:limit]
                
        except Exception as e:
            self.logger.error(f"相似照片推荐失败: {str(e)}")
            return []
    
    def recommend_tags(self, photo_id: int) -> List[Dict[str, Any]]:
        """推荐标签
        
        Args:
            photo_id: 照片ID
            
        Returns:
            推荐标签列表
        """
        try:
            # 使用分类服务的标签推荐功能
            return self.classification_service.suggest_tags(photo_id)
            
        except Exception as e:
            self.logger.error(f"标签推荐失败: {str(e)}")
            return []
    
    def get_trending_content(self, days: int = 7) -> Dict[str, Any]:
        """获取趋势内容
        
        Args:
            days: 统计天数
            
        Returns:
            趋势内容字典
        """
        try:
            with self.db_manager.get_session() as session:
                end_date = datetime.now()
                start_date = end_date - timedelta(days=days)
                
                # 获取热门搜索
                popular_searches = self.search_history_dao.get_popular_queries(
                    session, '', limit=10
                )
                
                # 获取热门标签
                popular_tags = self.tag_dao.get_popular_tags(session, limit=10)
                
                # 获取最近上传的照片
                recent_photos = self.photo_dao.get_photos_by_date_range(
                    session, start_date, end_date, limit=20
                )
                
                # 获取最活跃的人物
                active_people = self._get_active_people(session, start_date, end_date)
                
                return {
                    'popular_searches': [{
                        'query': search.query,
                        'count': search.search_count
                    } for search in popular_searches],
                    'popular_tags': [{
                        'name': tag.name,
                        'count': tag.usage_count
                    } for tag in popular_tags],
                    'recent_photos': [self._photo_to_dict(photo) for photo in recent_photos],
                    'active_people': active_people,
                    'period': {
                        'start': start_date.isoformat(),
                        'end': end_date.isoformat(),
                        'days': days
                    }
                }
                
        except Exception as e:
            self.logger.error(f"获取趋势内容失败: {str(e)}")
            return {}
    
    def _analyze_user_preferences(self, session, user_id: str) -> Dict[str, Any]:
        """分析用户偏好"""
        preferences = {
            'favorite_tags': [],
            'favorite_people': [],
            'preferred_time_periods': [],
            'search_patterns': [],
            'interaction_history': []
        }
        
        try:
            # 分析搜索历史
            search_history = self.search_history_dao.get_user_search_history(
                session, user_id, limit=100
            )
            
            # 提取搜索模式
            search_terms = []
            for search in search_history:
                if search.query:
                    search_terms.extend(search.query.lower().split())
            
            search_counter = Counter(search_terms)
            preferences['search_patterns'] = [
                {'term': term, 'frequency': freq} 
                for term, freq in search_counter.most_common(10)
            ]
            
            # 分析标签偏好（基于搜索和查看历史）
            # 这里可以根据实际的用户行为数据进行分析
            
            return preferences
            
        except Exception as e:
            self.logger.error(f"用户偏好分析失败: {str(e)}")
            return preferences
    
    def _get_candidate_photos(self, session, user_id: str) -> List[Photo]:
        """获取候选推荐照片"""
        # 获取最近的照片作为候选
        recent_photos = self.photo_dao.get_recent_photos(session, limit=1000)
        
        # 可以根据用户历史行为过滤已经查看过的照片
        # 这里简化处理，返回所有最近照片
        return recent_photos
    
    def _calculate_recommendation_scores(self, session, photos: List[Photo], 
                                       preferences: Dict[str, Any]) -> List[Dict[str, Any]]:
        """计算推荐得分"""
        scored_photos = []
        
        for photo in photos:
            score = 0.0
            reasons = []
            
            # 基于标签匹配的得分
            if preferences['search_patterns']:
                photo_tags = [tag.name.lower() for tag in photo.tags]
                for pattern in preferences['search_patterns']:
                    if pattern['term'] in photo_tags:
                        score += pattern['frequency'] * 0.1
                        reasons.append(f"匹配搜索偏好: {pattern['term']}")
            
            # 基于照片质量的得分
            if photo.width and photo.height:
                resolution_score = min((photo.width * photo.height) / (1920 * 1080), 1.0)
                score += resolution_score * 0.2
                if resolution_score > 0.8:
                    reasons.append("高质量照片")
            
            # 基于人脸数量的得分
            if photo.faces:
                face_count = len(photo.faces)
                if 1 <= face_count <= 3:
                    score += 0.3
                    reasons.append("包含人物")
            
            # 基于拍摄时间的得分（最近的照片得分更高）
            if photo.taken_at:
                days_ago = (datetime.now() - photo.taken_at).days
                time_score = max(0, 1 - days_ago / 365)  # 一年内的照片
                score += time_score * 0.2
            
            # 随机因子，增加推荐多样性
            score += random.random() * 0.1
            
            scored_photos.append({
                'photo': self._photo_to_dict(photo),
                'score': score,
                'reasons': reasons
            })
        
        return scored_photos
    
    def _apply_diversity_filter(self, scored_photos: List[Dict[str, Any]], 
                               limit: int) -> List[Dict[str, Any]]:
        """应用多样性过滤"""
        if not scored_photos:
            return []
        
        # 按得分排序
        scored_photos.sort(key=lambda x: x['score'], reverse=True)
        
        # 应用多样性选择
        selected = []
        used_features = set()
        
        for item in scored_photos:
            if len(selected) >= limit:
                break
            
            photo = item['photo']
            
            # 创建照片特征签名
            feature_signature = (
                tuple(sorted([tag['name'] for tag in photo.get('tags', [])])),
                len(photo.get('faces', [])),
                photo.get('taken_at', '')[:7] if photo.get('taken_at') else ''  # 年月
            )
            
            # 检查多样性
            if feature_signature not in used_features or len(selected) < limit * self.diversity_factor:
                selected.append(item)
                used_features.add(feature_signature)
        
        return selected
    
    def _generate_time_based_albums(self, session) -> List[Dict[str, Any]]:
        """生成基于时间的相册"""
        albums = []
        
        # 按年份分组
        photos_by_year = defaultdict(list)
        all_photos = self.photo_dao.get_all_photos(session)
        
        for photo in all_photos:
            if photo.taken_at:
                year = photo.taken_at.year
                photos_by_year[year].append(photo)
        
        for year, photos in photos_by_year.items():
            if len(photos) >= 10:  # 至少10张照片才创建相册
                albums.append({
                    'name': f'{year}年回忆',
                    'description': f'{year}年的珍贵回忆',
                    'type': 'time_based',
                    'photos': [self._photo_to_dict(photo) for photo in photos[:50]],
                    'photo_count': len(photos),
                    'cover_photo': self._photo_to_dict(photos[0]),
                    'created_at': datetime.now().isoformat()
                })
        
        return albums
    
    def _generate_people_based_albums(self, session) -> List[Dict[str, Any]]:
        """生成基于人物的相册"""
        albums = []
        
        # 获取所有人物
        persons = self.person_dao.get_all_persons(session)
        
        for person in persons:
            if not person.name:
                continue
            
            # 获取包含该人物的照片
            person_photos = self.photo_dao.get_photos_by_person(session, person.id)
            
            if len(person_photos) >= 5:  # 至少5张照片
                albums.append({
                    'name': f'{person.name}的照片',
                    'description': f'包含{person.name}的所有照片',
                    'type': 'people_based',
                    'photos': [self._photo_to_dict(photo) for photo in person_photos[:30]],
                    'photo_count': len(person_photos),
                    'cover_photo': self._photo_to_dict(person_photos[0]),
                    'person_id': person.id,
                    'created_at': datetime.now().isoformat()
                })
        
        return albums
    
    def _generate_event_based_albums(self, session) -> List[Dict[str, Any]]:
        """生成基于事件的相册"""
        albums = []
        
        # 使用分类服务检测事件
        events = self.classification_service.detect_photo_events()
        
        for event in events:
            if event['photo_count'] >= 5:
                photos = [self.photo_dao.get_by_id(session, pid) for pid in event['photos']]
                photos = [p for p in photos if p]
                
                albums.append({
                    'name': event['name'],
                    'description': f"{event['start_time'][:10]} 的活动记录",
                    'type': 'event_based',
                    'photos': [self._photo_to_dict(photo) for photo in photos],
                    'photo_count': len(photos),
                    'cover_photo': self._photo_to_dict(photos[0]) if photos else None,
                    'event_info': event,
                    'created_at': datetime.now().isoformat()
                })
        
        return albums
    
    def _generate_location_based_albums(self, session) -> List[Dict[str, Any]]:
        """生成基于地点的相册"""
        albums = []
        
        # 获取有位置信息的照片
        photos_with_location = self.photo_dao.get_photos_with_location(session)
        
        # 简单的地理聚类
        location_groups = defaultdict(list)
        for photo in photos_with_location:
            # 简化的位置分组（精确到0.01度）
            lat_group = round(photo.latitude, 2)
            lng_group = round(photo.longitude, 2)
            location_key = f"{lat_group},{lng_group}"
            location_groups[location_key].append(photo)
        
        for location_key, photos in location_groups.items():
            if len(photos) >= 3:
                albums.append({
                    'name': f'地点 {location_key}',
                    'description': f'在 {location_key} 拍摄的照片',
                    'type': 'location_based',
                    'photos': [self._photo_to_dict(photo) for photo in photos],
                    'photo_count': len(photos),
                    'cover_photo': self._photo_to_dict(photos[0]),
                    'location': location_key,
                    'created_at': datetime.now().isoformat()
                })
        
        return albums
    
    def _generate_theme_based_albums(self, session) -> List[Dict[str, Any]]:
        """生成基于主题的相册"""
        albums = []
        
        # 基于标签创建主题相册
        popular_tags = self.tag_dao.get_popular_tags(session, limit=20)
        
        for tag in popular_tags:
            tag_photos = self.photo_dao.get_photos_by_tag(session, tag.id)
            
            if len(tag_photos) >= 8:
                albums.append({
                    'name': f'{tag.name}主题',
                    'description': f'关于{tag.name}的照片集合',
                    'type': 'theme_based',
                    'photos': [self._photo_to_dict(photo) for photo in tag_photos[:40]],
                    'photo_count': len(tag_photos),
                    'cover_photo': self._photo_to_dict(tag_photos[0]),
                    'tag_id': tag.id,
                    'created_at': datetime.now().isoformat()
                })
        
        return albums
    
    def _generate_featured_albums(self, session) -> List[Dict[str, Any]]:
        """生成精选相册"""
        albums = []
        
        # 高质量照片精选
        high_quality_photos = self.photo_dao.get_high_quality_photos(session, limit=30)
        if high_quality_photos:
            albums.append({
                'name': '精选高质量照片',
                'description': '系统自动筛选的高质量照片',
                'type': 'featured',
                'photos': [self._photo_to_dict(photo) for photo in high_quality_photos],
                'photo_count': len(high_quality_photos),
                'cover_photo': self._photo_to_dict(high_quality_photos[0]),
                'created_at': datetime.now().isoformat()
            })
        
        # 最近一周的精选
        recent_date = datetime.now() - timedelta(days=7)
        recent_photos = self.photo_dao.get_photos_by_date_range(
            session, recent_date, datetime.now(), limit=20
        )
        if recent_photos:
            albums.append({
                'name': '本周精选',
                'description': '本周最新上传的照片',
                'type': 'featured',
                'photos': [self._photo_to_dict(photo) for photo in recent_photos],
                'photo_count': len(recent_photos),
                'cover_photo': self._photo_to_dict(recent_photos[0]),
                'created_at': datetime.now().isoformat()
            })
        
        return albums
    
    def _get_active_people(self, session, start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
        """获取活跃人物"""
        # 获取时间范围内的照片
        photos = self.photo_dao.get_photos_by_date_range(session, start_date, end_date)
        
        # 统计人物出现次数
        person_counter = Counter()
        for photo in photos:
            for face in photo.faces:
                if face.person and face.person.name:
                    person_counter[face.person.name] += 1
        
        return [{
            'name': name,
            'photo_count': count
        } for name, count in person_counter.most_common(10)]
    
    def _photo_to_dict(self, photo: Photo) -> Dict[str, Any]:
        """将Photo对象转换为字典"""
        return {
            'id': photo.id,
            'file_name': photo.file_name,
            'file_path': photo.file_path,
            'file_size': photo.file_size,
            'width': photo.width,
            'height': photo.height,
            'taken_at': photo.taken_at.isoformat() if photo.taken_at else None,
            'created_at': photo.created_at.isoformat() if photo.created_at else None,
            'description': photo.description,
            'latitude': photo.latitude,
            'longitude': photo.longitude,
            'camera_make': photo.camera_make,
            'camera_model': photo.camera_model,
            'tags': [{'id': tag.id, 'name': tag.name} for tag in photo.tags] if photo.tags else [],
            'faces': [{
                'id': face.id,
                'person_id': face.person_id,
                'person_name': face.person.name if face.person else None,
                'confidence': face.confidence
            } for face in photo.faces] if photo.faces else []
        }