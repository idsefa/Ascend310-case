# -*- coding: utf-8 -*-
"""
智能搜索服务模块
实现基于特征向量的相似度搜索、多维度查询和智能分类功能
"""

import numpy as np
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
import json

from ..models.database import DatabaseManager
from ..models.photo_dao import PhotoDAO, PhotoFeatureDAO, TagDAO, PersonDAO, SearchHistoryDAO
from ..models.photo_model import Photo, PhotoFeature, Tag, Person
from ..utils.config_loader import ConfigLoader

class SearchService:
    """智能搜索服务类"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.config_loader = ConfigLoader()
        self.db_manager = DatabaseManager()
        self.photo_dao = PhotoDAO()
        self.feature_dao = PhotoFeatureDAO()
        self.tag_dao = TagDAO()
        self.person_dao = PersonDAO()
        self.search_history_dao = SearchHistoryDAO()
        
        # 搜索配置
        self.config = self.config_loader.get_config().get('search', {})
        self.similarity_threshold = self.config.get('similarity_threshold', 0.7)
        self.max_results = self.config.get('max_results', 100)
        self.enable_clustering = self.config.get('enable_clustering', True)
        
    def intelligent_search(self, query: str, filters: Dict[str, Any] = None, 
                          user_id: str = None) -> Dict[str, Any]:
        """智能搜索照片
        
        Args:
            query: 搜索查询字符串
            filters: 搜索过滤条件
            user_id: 用户ID（用于记录搜索历史）
            
        Returns:
            搜索结果字典
        """
        try:
            with self.db_manager.get_session() as session:
                # 记录搜索历史
                if user_id:
                    self.search_history_dao.create_search_history(
                        session, user_id, query, filters
                    )
                
                # 解析查询
                parsed_query = self._parse_query(query)
                
                # 执行多维度搜索
                results = self._execute_multi_dimensional_search(
                    session, parsed_query, filters
                )
                
                # 计算相关性得分
                scored_results = self._calculate_relevance_scores(
                    results, parsed_query
                )
                
                # 排序和分页
                sorted_results = sorted(
                    scored_results, 
                    key=lambda x: x['relevance_score'], 
                    reverse=True
                )[:self.max_results]
                
                # 聚类分析（如果启用）
                clusters = None
                if self.enable_clustering and len(sorted_results) > 10:
                    clusters = self._cluster_results(sorted_results)
                
                return {
                    'query': query,
                    'total_results': len(sorted_results),
                    'results': sorted_results,
                    'clusters': clusters,
                    'search_time': datetime.now().isoformat(),
                    'filters_applied': filters or {}
                }
                
        except Exception as e:
            self.logger.error(f"智能搜索失败: {str(e)}")
            raise
    
    def similarity_search(self, photo_id: int, limit: int = 20) -> List[Dict[str, Any]]:
        """基于照片的相似度搜索
        
        Args:
            photo_id: 参考照片ID
            limit: 返回结果数量限制
            
        Returns:
            相似照片列表
        """
        try:
            with self.db_manager.get_session() as session:
                # 获取参考照片的特征向量
                reference_feature = self.feature_dao.get_by_photo_id(session, photo_id)
                if not reference_feature:
                    return []
                
                reference_vector = np.array(json.loads(reference_feature.feature_vector))
                
                # 获取所有照片的特征向量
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
                                'feature_type': feature.feature_type
                            })
                
                # 按相似度排序
                similarities.sort(key=lambda x: x['similarity_score'], reverse=True)
                return similarities[:limit]
                
        except Exception as e:
            self.logger.error(f"相似度搜索失败: {str(e)}")
            return []
    
    def advanced_search(self, criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """高级搜索
        
        Args:
            criteria: 搜索条件字典
            
        Returns:
            搜索结果列表
        """
        try:
            with self.db_manager.get_session() as session:
                query = session.query(Photo)
                
                # 应用各种搜索条件
                if 'date_range' in criteria:
                    start_date = criteria['date_range'].get('start')
                    end_date = criteria['date_range'].get('end')
                    if start_date:
                        query = query.filter(Photo.taken_at >= start_date)
                    if end_date:
                        query = query.filter(Photo.taken_at <= end_date)
                
                if 'location' in criteria:
                    location = criteria['location']
                    if 'latitude' in location and 'longitude' in location:
                        # 地理位置搜索（简化版本）
                        lat_range = location.get('radius', 0.01)  # 默认1km范围
                        query = query.filter(
                            Photo.latitude.between(
                                location['latitude'] - lat_range,
                                location['latitude'] + lat_range
                            ),
                            Photo.longitude.between(
                                location['longitude'] - lat_range,
                                location['longitude'] + lat_range
                            )
                        )
                
                if 'file_size' in criteria:
                    size_range = criteria['file_size']
                    if 'min' in size_range:
                        query = query.filter(Photo.file_size >= size_range['min'])
                    if 'max' in size_range:
                        query = query.filter(Photo.file_size <= size_range['max'])
                
                if 'dimensions' in criteria:
                    dims = criteria['dimensions']
                    if 'min_width' in dims:
                        query = query.filter(Photo.width >= dims['min_width'])
                    if 'min_height' in dims:
                        query = query.filter(Photo.height >= dims['min_height'])
                
                if 'tags' in criteria:
                    tag_names = criteria['tags']
                    if tag_names:
                        query = query.join(Photo.tags).filter(Tag.name.in_(tag_names))
                
                if 'persons' in criteria:
                    person_names = criteria['persons']
                    if person_names:
                        query = query.join(Photo.faces).join(Face.person).filter(
                            Person.name.in_(person_names)
                        )
                
                if 'camera_info' in criteria:
                    camera = criteria['camera_info']
                    if 'make' in camera:
                        query = query.filter(Photo.camera_make == camera['make'])
                    if 'model' in camera:
                        query = query.filter(Photo.camera_model == camera['model'])
                
                # 执行查询
                photos = query.limit(self.max_results).all()
                
                return [self._photo_to_dict(photo) for photo in photos]
                
        except Exception as e:
            self.logger.error(f"高级搜索失败: {str(e)}")
            return []
    
    def get_search_suggestions(self, partial_query: str, limit: int = 10) -> List[str]:
        """获取搜索建议
        
        Args:
            partial_query: 部分查询字符串
            limit: 建议数量限制
            
        Returns:
            搜索建议列表
        """
        try:
            suggestions = []
            
            with self.db_manager.get_session() as session:
                # 从标签中获取建议
                tags = self.tag_dao.search_tags(session, partial_query, limit//2)
                suggestions.extend([tag.name for tag in tags])
                
                # 从人物中获取建议
                persons = self.person_dao.search_persons(session, partial_query, limit//2)
                suggestions.extend([person.name for person in persons if person.name])
                
                # 从搜索历史中获取建议
                history = self.search_history_dao.get_popular_queries(
                    session, partial_query, limit//2
                )
                suggestions.extend([h.query for h in history])
            
            # 去重并限制数量
            unique_suggestions = list(set(suggestions))
            return unique_suggestions[:limit]
            
        except Exception as e:
            self.logger.error(f"获取搜索建议失败: {str(e)}")
            return []
    
    def classify_photos_by_content(self, photo_ids: List[int] = None) -> Dict[str, List[int]]:
        """基于内容对照片进行智能分类
        
        Args:
            photo_ids: 要分类的照片ID列表，None表示所有照片
            
        Returns:
            分类结果字典
        """
        try:
            with self.db_manager.get_session() as session:
                # 获取照片特征
                if photo_ids:
                    features = self.feature_dao.get_features_by_photo_ids(session, photo_ids)
                else:
                    features = self.feature_dao.get_all_features(session)
                
                if len(features) < 2:
                    return {}
                
                # 准备特征矩阵
                feature_matrix = []
                photo_id_list = []
                
                for feature in features:
                    feature_vector = json.loads(feature.feature_vector)
                    feature_matrix.append(feature_vector)
                    photo_id_list.append(feature.photo_id)
                
                feature_matrix = np.array(feature_matrix)
                
                # 使用K-means聚类
                n_clusters = min(10, len(features) // 5)  # 动态确定聚类数量
                if n_clusters < 2:
                    n_clusters = 2
                
                kmeans = KMeans(n_clusters=n_clusters, random_state=42)
                cluster_labels = kmeans.fit_predict(feature_matrix)
                
                # 组织分类结果
                classifications = {}
                for i, label in enumerate(cluster_labels):
                    cluster_name = f"类别_{label + 1}"
                    if cluster_name not in classifications:
                        classifications[cluster_name] = []
                    classifications[cluster_name].append(photo_id_list[i])
                
                # 为每个类别生成描述性名称
                classifications = self._generate_cluster_names(session, classifications)
                
                return classifications
                
        except Exception as e:
            self.logger.error(f"照片内容分类失败: {str(e)}")
            return {}
    
    def _parse_query(self, query: str) -> Dict[str, Any]:
        """解析搜索查询"""
        parsed = {
            'keywords': [],
            'tags': [],
            'persons': [],
            'date_filters': {},
            'location_filters': {}
        }
        
        # 简单的查询解析逻辑
        words = query.lower().split()
        
        for word in words:
            if word.startswith('#'):
                parsed['tags'].append(word[1:])
            elif word.startswith('@'):
                parsed['persons'].append(word[1:])
            else:
                parsed['keywords'].append(word)
        
        return parsed
    
    def _execute_multi_dimensional_search(self, session, parsed_query: Dict[str, Any], 
                                         filters: Dict[str, Any] = None) -> List[Photo]:
        """执行多维度搜索"""
        query = session.query(Photo)
        
        # 关键词搜索
        if parsed_query['keywords']:
            keywords = ' '.join(parsed_query['keywords'])
            query = query.filter(
                Photo.description.contains(keywords) |
                Photo.file_name.contains(keywords)
            )
        
        # 标签搜索
        if parsed_query['tags']:
            query = query.join(Photo.tags).filter(Tag.name.in_(parsed_query['tags']))
        
        # 人物搜索
        if parsed_query['persons']:
            query = query.join(Photo.faces).join(Face.person).filter(
                Person.name.in_(parsed_query['persons'])
            )
        
        # 应用额外过滤器
        if filters:
            if 'date_range' in filters:
                date_range = filters['date_range']
                if 'start' in date_range:
                    query = query.filter(Photo.taken_at >= date_range['start'])
                if 'end' in date_range:
                    query = query.filter(Photo.taken_at <= date_range['end'])
        
        return query.all()
    
    def _calculate_relevance_scores(self, photos: List[Photo], 
                                   parsed_query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """计算相关性得分"""
        scored_results = []
        
        for photo in photos:
            score = 0.0
            
            # 基于关键词匹配的得分
            if parsed_query['keywords']:
                for keyword in parsed_query['keywords']:
                    if keyword in (photo.description or '').lower():
                        score += 0.3
                    if keyword in photo.file_name.lower():
                        score += 0.2
            
            # 基于标签匹配的得分
            if parsed_query['tags']:
                photo_tag_names = [tag.name.lower() for tag in photo.tags]
                for tag in parsed_query['tags']:
                    if tag.lower() in photo_tag_names:
                        score += 0.4
            
            # 基于人物匹配的得分
            if parsed_query['persons']:
                photo_person_names = [face.person.name.lower() for face in photo.faces 
                                    if face.person and face.person.name]
                for person in parsed_query['persons']:
                    if person.lower() in photo_person_names:
                        score += 0.5
            
            # 基于照片质量的得分
            if photo.width and photo.height:
                resolution_score = min((photo.width * photo.height) / (1920 * 1080), 1.0) * 0.1
                score += resolution_score
            
            scored_results.append({
                'photo': self._photo_to_dict(photo),
                'relevance_score': score
            })
        
        return scored_results
    
    def _cluster_results(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """对搜索结果进行聚类分析"""
        try:
            # 提取特征用于聚类（这里简化为使用相关性得分和照片属性）
            features = []
            for result in results:
                photo = result['photo']
                feature = [
                    result['relevance_score'],
                    photo.get('width', 0) / 1000,  # 归一化
                    photo.get('height', 0) / 1000,
                    len(photo.get('tags', [])),
                    len(photo.get('faces', []))
                ]
                features.append(feature)
            
            if len(features) < 3:
                return None
            
            # 执行聚类
            n_clusters = min(5, len(features) // 3)
            kmeans = KMeans(n_clusters=n_clusters, random_state=42)
            cluster_labels = kmeans.fit_predict(features)
            
            # 组织聚类结果
            clusters = {}
            for i, label in enumerate(cluster_labels):
                cluster_name = f"cluster_{label}"
                if cluster_name not in clusters:
                    clusters[cluster_name] = []
                clusters[cluster_name].append(results[i])
            
            return clusters
            
        except Exception as e:
            self.logger.error(f"结果聚类失败: {str(e)}")
            return None
    
    def _generate_cluster_names(self, session, classifications: Dict[str, List[int]]) -> Dict[str, List[int]]:
        """为聚类生成描述性名称"""
        named_classifications = {}
        
        for cluster_name, photo_ids in classifications.items():
            # 分析这个聚类中照片的共同特征
            photos = [self.photo_dao.get_by_id(session, pid) for pid in photo_ids[:5]]  # 取前5张分析
            photos = [p for p in photos if p]  # 过滤None
            
            if not photos:
                named_classifications[cluster_name] = photo_ids
                continue
            
            # 分析共同标签
            common_tags = set()
            for photo in photos:
                if photo.tags:
                    photo_tag_names = {tag.name for tag in photo.tags}
                    if not common_tags:
                        common_tags = photo_tag_names
                    else:
                        common_tags &= photo_tag_names
            
            # 生成描述性名称
            if common_tags:
                new_name = f"{list(common_tags)[0]}类照片"
            else:
                # 基于拍摄时间分组
                dates = [p.taken_at for p in photos if p.taken_at]
                if dates:
                    avg_date = min(dates)
                    new_name = f"{avg_date.strftime('%Y年%m月')}的照片"
                else:
                    new_name = cluster_name
            
            named_classifications[new_name] = photo_ids
        
        return named_classifications
    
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