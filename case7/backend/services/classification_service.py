# -*- coding: utf-8 -*-
"""
智能分类服务模块
实现自动分类、场景识别和内容分析功能
"""

import numpy as np
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from sklearn.cluster import DBSCAN, KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
import json

from ..models.database import DatabaseManager
from ..models.photo_dao import PhotoDAO, PhotoFeatureDAO, TagDAO, PersonDAO, SceneDAO
from ..models.photo_model import Photo, PhotoFeature, Tag, Person, Scene
from ..utils.config_loader import ConfigLoader
from .ai_service import AIService

class ClassificationService:
    """智能分类服务类"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.config_loader = ConfigLoader()
        self.db_manager = DatabaseManager()
        self.photo_dao = PhotoDAO()
        self.feature_dao = PhotoFeatureDAO()
        self.tag_dao = TagDAO()
        self.person_dao = PersonDAO()
        self.scene_dao = SceneDAO()
        self.ai_service = AIService()
        
        # 分类配置
        self.config = self.config_loader.get_config().get('classification', {})
        self.min_cluster_size = self.config.get('min_cluster_size', 3)
        self.similarity_threshold = self.config.get('similarity_threshold', 0.8)
        self.scene_confidence_threshold = self.config.get('scene_confidence_threshold', 0.7)
        
        # 预定义的场景类别
        self.scene_categories = {
            'indoor': ['室内', '房间', '客厅', '卧室', '厨房', '办公室'],
            'outdoor': ['户外', '公园', '街道', '海滩', '山脉', '森林'],
            'event': ['聚会', '婚礼', '生日', '会议', '演出', '运动'],
            'travel': ['旅行', '景点', '酒店', '机场', '车站', '博物馆'],
            'food': ['食物', '餐厅', '美食', '烹饪', '饮料', '甜点'],
            'people': ['人物', '肖像', '家庭', '朋友', '儿童', '老人'],
            'nature': ['自然', '动物', '植物', '花朵', '风景', '天空'],
            'vehicle': ['汽车', '自行车', '摩托车', '火车', '飞机', '船只']
        }
    
    def auto_classify_photos(self, photo_ids: List[int] = None) -> Dict[str, Any]:
        """自动分类照片
        
        Args:
            photo_ids: 要分类的照片ID列表，None表示所有照片
            
        Returns:
            分类结果字典
        """
        try:
            with self.db_manager.get_session() as session:
                # 获取照片
                if photo_ids:
                    photos = [self.photo_dao.get_by_id(session, pid) for pid in photo_ids]
                    photos = [p for p in photos if p]  # 过滤None
                else:
                    photos = self.photo_dao.get_all_photos(session)
                
                if not photos:
                    return {'classifications': {}, 'total_photos': 0}
                
                # 执行多种分类方法
                classifications = {
                    'by_content': self._classify_by_content(session, photos),
                    'by_scene': self._classify_by_scene(session, photos),
                    'by_time': self._classify_by_time(photos),
                    'by_location': self._classify_by_location(photos),
                    'by_people': self._classify_by_people(session, photos),
                    'by_quality': self._classify_by_quality(photos)
                }
                
                # 生成综合分类
                comprehensive_classification = self._generate_comprehensive_classification(
                    classifications
                )
                
                return {
                    'classifications': classifications,
                    'comprehensive': comprehensive_classification,
                    'total_photos': len(photos),
                    'classification_time': datetime.now().isoformat()
                }
                
        except Exception as e:
            self.logger.error(f"自动分类失败: {str(e)}")
            raise
    
    def classify_by_scene(self, photo_ids: List[int]) -> Dict[str, List[int]]:
        """基于场景分类照片
        
        Args:
            photo_ids: 照片ID列表
            
        Returns:
            场景分类结果
        """
        try:
            with self.db_manager.get_session() as session:
                photos = [self.photo_dao.get_by_id(session, pid) for pid in photo_ids]
                photos = [p for p in photos if p]
                
                return self._classify_by_scene(session, photos)
                
        except Exception as e:
            self.logger.error(f"场景分类失败: {str(e)}")
            return {}
    
    def classify_by_content_similarity(self, photo_ids: List[int], 
                                     n_clusters: int = None) -> Dict[str, List[int]]:
        """基于内容相似度分类照片
        
        Args:
            photo_ids: 照片ID列表
            n_clusters: 聚类数量，None表示自动确定
            
        Returns:
            内容相似度分类结果
        """
        try:
            with self.db_manager.get_session() as session:
                # 获取特征向量
                features_data = []
                valid_photo_ids = []
                
                for photo_id in photo_ids:
                    feature = self.feature_dao.get_by_photo_id(session, photo_id)
                    if feature:
                        feature_vector = json.loads(feature.feature_vector)
                        features_data.append(feature_vector)
                        valid_photo_ids.append(photo_id)
                
                if len(features_data) < 2:
                    return {}
                
                # 标准化特征
                scaler = StandardScaler()
                features_normalized = scaler.fit_transform(features_data)
                
                # 确定聚类数量
                if n_clusters is None:
                    n_clusters = min(10, max(2, len(features_data) // 5))
                
                # 执行聚类
                kmeans = KMeans(n_clusters=n_clusters, random_state=42)
                cluster_labels = kmeans.fit_predict(features_normalized)
                
                # 组织结果
                clusters = defaultdict(list)
                for photo_id, label in zip(valid_photo_ids, cluster_labels):
                    clusters[f"内容类别_{label + 1}"].append(photo_id)
                
                return dict(clusters)
                
        except Exception as e:
            self.logger.error(f"内容相似度分类失败: {str(e)}")
            return {}
    
    def detect_photo_events(self, photo_ids: List[int] = None) -> List[Dict[str, Any]]:
        """检测照片事件
        
        Args:
            photo_ids: 照片ID列表，None表示所有照片
            
        Returns:
            检测到的事件列表
        """
        try:
            with self.db_manager.get_session() as session:
                if photo_ids:
                    photos = [self.photo_dao.get_by_id(session, pid) for pid in photo_ids]
                    photos = [p for p in photos if p]
                else:
                    photos = self.photo_dao.get_all_photos(session)
                
                # 按时间排序
                photos_with_time = [p for p in photos if p.taken_at]
                photos_with_time.sort(key=lambda x: x.taken_at)
                
                events = []
                current_event = None
                
                for photo in photos_with_time:
                    if current_event is None:
                        current_event = {
                            'start_time': photo.taken_at,
                            'end_time': photo.taken_at,
                            'photos': [photo.id],
                            'location': (photo.latitude, photo.longitude) if photo.latitude else None
                        }
                    else:
                        # 检查是否属于同一事件（时间间隔小于2小时）
                        time_diff = photo.taken_at - current_event['end_time']
                        if time_diff <= timedelta(hours=2):
                            current_event['end_time'] = photo.taken_at
                            current_event['photos'].append(photo.id)
                        else:
                            # 完成当前事件
                            if len(current_event['photos']) >= self.min_cluster_size:
                                events.append(self._finalize_event(session, current_event))
                            
                            # 开始新事件
                            current_event = {
                                'start_time': photo.taken_at,
                                'end_time': photo.taken_at,
                                'photos': [photo.id],
                                'location': (photo.latitude, photo.longitude) if photo.latitude else None
                            }
                
                # 处理最后一个事件
                if current_event and len(current_event['photos']) >= self.min_cluster_size:
                    events.append(self._finalize_event(session, current_event))
                
                return events
                
        except Exception as e:
            self.logger.error(f"事件检测失败: {str(e)}")
            return []
    
    def suggest_tags(self, photo_id: int) -> List[Dict[str, Any]]:
        """为照片推荐标签
        
        Args:
            photo_id: 照片ID
            
        Returns:
            推荐标签列表
        """
        try:
            with self.db_manager.get_session() as session:
                photo = self.photo_dao.get_by_id(session, photo_id)
                if not photo:
                    return []
                
                suggestions = []
                
                # 基于场景分析推荐标签
                if photo.scenes:
                    for scene in photo.scenes:
                        if scene.confidence >= self.scene_confidence_threshold:
                            category = self._get_scene_category(scene.scene_type)
                            if category:
                                suggestions.append({
                                    'tag': category,
                                    'confidence': scene.confidence,
                                    'source': 'scene_analysis'
                                })
                
                # 基于检测到的物体推荐标签
                if photo.detected_objects:
                    for obj in photo.detected_objects:
                        if obj.confidence >= 0.7:
                            suggestions.append({
                                'tag': obj.object_type,
                                'confidence': obj.confidence,
                                'source': 'object_detection'
                            })
                
                # 基于人脸检测推荐标签
                if photo.faces:
                    face_count = len(photo.faces)
                    if face_count == 1:
                        suggestions.append({
                            'tag': '肖像',
                            'confidence': 0.9,
                            'source': 'face_detection'
                        })
                    elif face_count > 1:
                        suggestions.append({
                            'tag': '群体照',
                            'confidence': 0.9,
                            'source': 'face_detection'
                        })
                
                # 基于时间推荐标签
                if photo.taken_at:
                    hour = photo.taken_at.hour
                    if 6 <= hour < 12:
                        suggestions.append({
                            'tag': '上午',
                            'confidence': 0.8,
                            'source': 'time_analysis'
                        })
                    elif 12 <= hour < 18:
                        suggestions.append({
                            'tag': '下午',
                            'confidence': 0.8,
                            'source': 'time_analysis'
                        })
                    elif 18 <= hour < 24:
                        suggestions.append({
                            'tag': '晚上',
                            'confidence': 0.8,
                            'source': 'time_analysis'
                        })
                
                # 基于相似照片的标签推荐
                similar_photos = self._find_similar_photos(session, photo_id, limit=5)
                tag_counter = Counter()
                for similar_photo in similar_photos:
                    for tag in similar_photo.tags:
                        tag_counter[tag.name] += 1
                
                for tag_name, count in tag_counter.most_common(3):
                    suggestions.append({
                        'tag': tag_name,
                        'confidence': min(0.9, count / len(similar_photos)),
                        'source': 'similar_photos'
                    })
                
                # 去重并排序
                unique_suggestions = {}
                for suggestion in suggestions:
                    tag = suggestion['tag']
                    if tag not in unique_suggestions or suggestion['confidence'] > unique_suggestions[tag]['confidence']:
                        unique_suggestions[tag] = suggestion
                
                return sorted(unique_suggestions.values(), key=lambda x: x['confidence'], reverse=True)
                
        except Exception as e:
            self.logger.error(f"标签推荐失败: {str(e)}")
            return []
    
    def _classify_by_content(self, session, photos: List[Photo]) -> Dict[str, List[int]]:
        """基于内容分类"""
        # 获取所有照片的特征向量
        features_data = []
        photo_ids = []
        
        for photo in photos:
            feature = self.feature_dao.get_by_photo_id(session, photo.id)
            if feature:
                feature_vector = json.loads(feature.feature_vector)
                features_data.append(feature_vector)
                photo_ids.append(photo.id)
        
        if len(features_data) < 2:
            return {}
        
        # 使用DBSCAN进行聚类
        features_array = np.array(features_data)
        scaler = StandardScaler()
        features_normalized = scaler.fit_transform(features_array)
        
        dbscan = DBSCAN(eps=0.5, min_samples=self.min_cluster_size)
        cluster_labels = dbscan.fit_predict(features_normalized)
        
        # 组织结果
        clusters = defaultdict(list)
        for photo_id, label in zip(photo_ids, cluster_labels):
            if label == -1:
                clusters['未分类'].append(photo_id)
            else:
                clusters[f'内容组_{label + 1}'].append(photo_id)
        
        return dict(clusters)
    
    def _classify_by_scene(self, session, photos: List[Photo]) -> Dict[str, List[int]]:
        """基于场景分类"""
        scene_groups = defaultdict(list)
        
        for photo in photos:
            scenes = self.scene_dao.get_by_photo_id(session, photo.id)
            if scenes:
                # 取置信度最高的场景
                best_scene = max(scenes, key=lambda x: x.confidence)
                if best_scene.confidence >= self.scene_confidence_threshold:
                    category = self._get_scene_category(best_scene.scene_type)
                    scene_groups[category or '其他场景'].append(photo.id)
                else:
                    scene_groups['未识别场景'].append(photo.id)
            else:
                scene_groups['无场景信息'].append(photo.id)
        
        return dict(scene_groups)
    
    def _classify_by_time(self, photos: List[Photo]) -> Dict[str, List[int]]:
        """基于时间分类"""
        time_groups = defaultdict(list)
        
        for photo in photos:
            if photo.taken_at:
                year_month = photo.taken_at.strftime('%Y年%m月')
                time_groups[year_month].append(photo.id)
            else:
                time_groups['无时间信息'].append(photo.id)
        
        return dict(time_groups)
    
    def _classify_by_location(self, photos: List[Photo]) -> Dict[str, List[int]]:
        """基于位置分类"""
        location_groups = defaultdict(list)
        
        for photo in photos:
            if photo.latitude and photo.longitude:
                # 简化的位置聚类（基于经纬度范围）
                lat_group = int(photo.latitude * 100) / 100  # 精确到0.01度
                lng_group = int(photo.longitude * 100) / 100
                location_key = f'位置_{lat_group}_{lng_group}'
                location_groups[location_key].append(photo.id)
            else:
                location_groups['无位置信息'].append(photo.id)
        
        return dict(location_groups)
    
    def _classify_by_people(self, session, photos: List[Photo]) -> Dict[str, List[int]]:
        """基于人物分类"""
        people_groups = defaultdict(list)
        
        for photo in photos:
            faces = photo.faces
            if faces:
                # 按人数分组
                face_count = len(faces)
                if face_count == 1:
                    people_groups['单人照'].append(photo.id)
                elif face_count <= 3:
                    people_groups['小组照'].append(photo.id)
                else:
                    people_groups['群体照'].append(photo.id)
                
                # 按具体人物分组
                for face in faces:
                    if face.person and face.person.name:
                        people_groups[f'包含_{face.person.name}'].append(photo.id)
            else:
                people_groups['无人物'].append(photo.id)
        
        return dict(people_groups)
    
    def _classify_by_quality(self, photos: List[Photo]) -> Dict[str, List[int]]:
        """基于质量分类"""
        quality_groups = defaultdict(list)
        
        for photo in photos:
            if photo.width and photo.height:
                resolution = photo.width * photo.height
                if resolution >= 8000000:  # 8MP+
                    quality_groups['高分辨率'].append(photo.id)
                elif resolution >= 2000000:  # 2MP+
                    quality_groups['中等分辨率'].append(photo.id)
                else:
                    quality_groups['低分辨率'].append(photo.id)
            else:
                quality_groups['未知分辨率'].append(photo.id)
        
        return dict(quality_groups)
    
    def _generate_comprehensive_classification(self, classifications: Dict[str, Dict[str, List[int]]]) -> Dict[str, List[int]]:
        """生成综合分类"""
        # 这里可以实现更复杂的综合分类逻辑
        # 目前简单地合并所有分类结果
        comprehensive = {}
        
        for classification_type, groups in classifications.items():
            for group_name, photo_ids in groups.items():
                key = f"{classification_type}_{group_name}"
                comprehensive[key] = photo_ids
        
        return comprehensive
    
    def _get_scene_category(self, scene_type: str) -> Optional[str]:
        """获取场景类别"""
        scene_type_lower = scene_type.lower()
        
        for category, keywords in self.scene_categories.items():
            for keyword in keywords:
                if keyword in scene_type_lower:
                    return category
        
        return None
    
    def _finalize_event(self, session, event_data: Dict[str, Any]) -> Dict[str, Any]:
        """完善事件信息"""
        photos = [self.photo_dao.get_by_id(session, pid) for pid in event_data['photos']]
        photos = [p for p in photos if p]
        
        # 分析事件特征
        event_tags = Counter()
        event_people = set()
        
        for photo in photos:
            # 收集标签
            for tag in photo.tags:
                event_tags[tag.name] += 1
            
            # 收集人物
            for face in photo.faces:
                if face.person and face.person.name:
                    event_people.add(face.person.name)
        
        # 生成事件名称
        if event_tags:
            most_common_tag = event_tags.most_common(1)[0][0]
            event_name = f"{most_common_tag}活动"
        else:
            event_name = f"{event_data['start_time'].strftime('%Y年%m月%d日')}事件"
        
        return {
            'name': event_name,
            'start_time': event_data['start_time'].isoformat(),
            'end_time': event_data['end_time'].isoformat(),
            'duration': str(event_data['end_time'] - event_data['start_time']),
            'photo_count': len(event_data['photos']),
            'photos': event_data['photos'],
            'location': event_data['location'],
            'main_tags': [tag for tag, count in event_tags.most_common(3)],
            'people': list(event_people)
        }
    
    def _find_similar_photos(self, session, photo_id: int, limit: int = 5) -> List[Photo]:
        """查找相似照片"""
        # 获取参考照片的特征
        reference_feature = self.feature_dao.get_by_photo_id(session, photo_id)
        if not reference_feature:
            return []
        
        reference_vector = np.array(json.loads(reference_feature.feature_vector))
        
        # 获取所有其他照片的特征
        all_features = self.feature_dao.get_all_features(session)
        similarities = []
        
        for feature in all_features:
            if feature.photo_id == photo_id:
                continue
            
            feature_vector = np.array(json.loads(feature.feature_vector))
            similarity = np.dot(reference_vector, feature_vector) / (
                np.linalg.norm(reference_vector) * np.linalg.norm(feature_vector)
            )
            
            if similarity >= self.similarity_threshold:
                similarities.append((feature.photo_id, similarity))
        
        # 排序并获取最相似的照片
        similarities.sort(key=lambda x: x[1], reverse=True)
        similar_photo_ids = [pid for pid, _ in similarities[:limit]]
        
        return [self.photo_dao.get_by_id(session, pid) for pid in similar_photo_ids]