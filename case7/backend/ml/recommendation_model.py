import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import PCA, NMF
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.neural_network import MLPRegressor
import joblib
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict, Counter
import logging
from pathlib import Path
import os

logger = logging.getLogger(__name__)

class RecommendationModel:
    """
    个性化推荐机器学习模型
    包含协同过滤、内容推荐、深度学习等多种推荐算法
    """
    
    def __init__(self, model_dir: str = "models"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(exist_ok=True)
        
        # 模型组件
        self.user_item_matrix = None
        self.item_features_matrix = None
        self.user_features_matrix = None
        self.content_vectorizer = None
        self.scaler = StandardScaler()
        self.label_encoders = {}
        
        # 训练好的模型
        self.collaborative_model = None
        self.content_model = None
        self.hybrid_model = None
        self.clustering_model = None
        
        # 模型参数
        self.n_factors = 50
        self.n_clusters = 10
        self.similarity_threshold = 0.1
        
        # 加载已有模型
        self._load_models()
    
    def prepare_training_data(self, photos_data: List[Dict], interactions_data: List[Dict], 
                            users_data: List[Dict]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        准备训练数据
        """
        try:
            # 转换为DataFrame
            photos_df = pd.DataFrame(photos_data)
            interactions_df = pd.DataFrame(interactions_data)
            users_df = pd.DataFrame(users_data)
            
            # 构建用户-物品交互矩阵
            self.user_item_matrix = self._build_user_item_matrix(interactions_df)
            
            # 构建物品特征矩阵
            self.item_features_matrix = self._build_item_features_matrix(photos_df)
            
            # 构建用户特征矩阵
            self.user_features_matrix = self._build_user_features_matrix(users_df, interactions_df)
            
            logger.info(f"Training data prepared: {self.user_item_matrix.shape} user-item matrix, "
                       f"{self.item_features_matrix.shape} item features, "
                       f"{self.user_features_matrix.shape} user features")
            
            return self.user_item_matrix, self.item_features_matrix, self.user_features_matrix
            
        except Exception as e:
            logger.error(f"Error preparing training data: {str(e)}")
            raise
    
    def _build_user_item_matrix(self, interactions_df: pd.DataFrame) -> np.ndarray:
        """
        构建用户-物品交互矩阵
        """
        try:
            # 计算交互分数
            def calculate_interaction_score(row):
                score = 0
                if row.get('action') == 'view':
                    score += 1
                elif row.get('action') == 'like':
                    score += 3
                elif row.get('action') == 'favorite':
                    score += 5
                elif row.get('action') == 'share':
                    score += 4
                elif row.get('action') == 'download':
                    score += 6
                
                # 考虑时间衰减
                if 'timestamp' in row:
                    days_ago = (datetime.now() - pd.to_datetime(row['timestamp'])).days
                    time_decay = np.exp(-days_ago / 30)  # 30天衰减
                    score *= time_decay
                
                return score
            
            interactions_df['score'] = interactions_df.apply(calculate_interaction_score, axis=1)
            
            # 聚合用户-物品分数
            user_item_scores = interactions_df.groupby(['user_id', 'photo_id'])['score'].sum().reset_index()
            
            # 创建矩阵
            user_ids = sorted(user_item_scores['user_id'].unique())
            item_ids = sorted(user_item_scores['photo_id'].unique())
            
            self.user_id_map = {uid: idx for idx, uid in enumerate(user_ids)}
            self.item_id_map = {iid: idx for idx, iid in enumerate(item_ids)}
            self.reverse_user_map = {idx: uid for uid, idx in self.user_id_map.items()}
            self.reverse_item_map = {idx: iid for iid, idx in self.item_id_map.items()}
            
            matrix = np.zeros((len(user_ids), len(item_ids)))
            
            for _, row in user_item_scores.iterrows():
                user_idx = self.user_id_map[row['user_id']]
                item_idx = self.item_id_map[row['photo_id']]
                matrix[user_idx, item_idx] = row['score']
            
            return matrix
            
        except Exception as e:
            logger.error(f"Error building user-item matrix: {str(e)}")
            raise
    
    def _build_item_features_matrix(self, photos_df: pd.DataFrame) -> np.ndarray:
        """
        构建物品特征矩阵
        """
        try:
            features = []
            
            for _, photo in photos_df.iterrows():
                feature_vector = []
                
                # 基本特征
                feature_vector.extend([
                    photo.get('width', 0),
                    photo.get('height', 0),
                    photo.get('file_size', 0),
                    photo.get('quality_score', 0),
                ])
                
                # 时间特征
                if 'taken_at' in photo and photo['taken_at']:
                    taken_at = pd.to_datetime(photo['taken_at'])
                    feature_vector.extend([
                        taken_at.hour,
                        taken_at.day,
                        taken_at.month,
                        taken_at.weekday()
                    ])
                else:
                    feature_vector.extend([0, 0, 0, 0])
                
                # 设备特征
                camera_model = photo.get('camera_model', '')
                if camera_model:
                    # 简化相机型号编码
                    if 'iphone' in camera_model.lower():
                        feature_vector.append(1)
                    elif 'samsung' in camera_model.lower():
                        feature_vector.append(2)
                    elif 'canon' in camera_model.lower():
                        feature_vector.append(3)
                    elif 'nikon' in camera_model.lower():
                        feature_vector.append(4)
                    else:
                        feature_vector.append(0)
                else:
                    feature_vector.append(0)
                
                # GPS特征
                if photo.get('latitude') and photo.get('longitude'):
                    feature_vector.extend([
                        float(photo['latitude']),
                        float(photo['longitude'])
                    ])
                else:
                    feature_vector.extend([0.0, 0.0])
                
                # AI分析特征
                ai_analysis = photo.get('ai_analysis', {})
                if isinstance(ai_analysis, str):
                    try:
                        ai_analysis = json.loads(ai_analysis)
                    except:
                        ai_analysis = {}
                
                # 物体检测特征
                objects = ai_analysis.get('objects', [])
                object_counts = Counter([obj.get('label', '') for obj in objects])
                common_objects = ['person', 'car', 'dog', 'cat', 'tree', 'building', 'food']
                for obj in common_objects:
                    feature_vector.append(object_counts.get(obj, 0))
                
                # 场景特征
                scene = ai_analysis.get('scene', {})
                scene_confidence = scene.get('confidence', 0) if scene else 0
                feature_vector.append(scene_confidence)
                
                # 情感特征
                emotion = ai_analysis.get('emotion', {})
                emotion_score = emotion.get('positive_score', 0.5) if emotion else 0.5
                feature_vector.append(emotion_score)
                
                features.append(feature_vector)
            
            features_matrix = np.array(features)
            
            # 标准化特征
            features_matrix = self.scaler.fit_transform(features_matrix)
            
            return features_matrix
            
        except Exception as e:
            logger.error(f"Error building item features matrix: {str(e)}")
            raise
    
    def _build_user_features_matrix(self, users_df: pd.DataFrame, interactions_df: pd.DataFrame) -> np.ndarray:
        """
        构建用户特征矩阵
        """
        try:
            features = []
            
            for _, user in users_df.iterrows():
                feature_vector = []
                user_id = user['id']
                
                # 基本用户特征
                feature_vector.extend([
                    user.get('age', 25),
                    1 if user.get('gender') == 'male' else 0,
                ])
                
                # 用户行为特征
                user_interactions = interactions_df[interactions_df['user_id'] == user_id]
                
                if len(user_interactions) > 0:
                    # 活跃度特征
                    feature_vector.extend([
                        len(user_interactions),  # 总交互次数
                        len(user_interactions['photo_id'].unique()),  # 交互的照片数
                        user_interactions['action'].value_counts().get('like', 0),  # 点赞次数
                        user_interactions['action'].value_counts().get('favorite', 0),  # 收藏次数
                        user_interactions['action'].value_counts().get('share', 0),  # 分享次数
                    ])
                    
                    # 时间偏好特征
                    if 'timestamp' in user_interactions.columns:
                        timestamps = pd.to_datetime(user_interactions['timestamp'])
                        avg_hour = timestamps.dt.hour.mean()
                        weekend_ratio = (timestamps.dt.weekday >= 5).mean()
                        feature_vector.extend([avg_hour, weekend_ratio])
                    else:
                        feature_vector.extend([12, 0.3])  # 默认值
                else:
                    # 新用户默认特征
                    feature_vector.extend([0, 0, 0, 0, 0, 12, 0.3])
                
                # 偏好设置特征
                preferences = user.get('preferences', {})
                if isinstance(preferences, str):
                    try:
                        preferences = json.loads(preferences)
                    except:
                        preferences = {}
                
                feature_vector.extend([
                    1 if preferences.get('auto_tag', True) else 0,
                    1 if preferences.get('face_recognition', True) else 0,
                    1 if preferences.get('location_tracking', True) else 0,
                    preferences.get('quality_threshold', 0.5),
                ])
                
                features.append(feature_vector)
            
            features_matrix = np.array(features)
            
            # 标准化特征
            if hasattr(self, 'user_scaler'):
                features_matrix = self.user_scaler.transform(features_matrix)
            else:
                self.user_scaler = StandardScaler()
                features_matrix = self.user_scaler.fit_transform(features_matrix)
            
            return features_matrix
            
        except Exception as e:
            logger.error(f"Error building user features matrix: {str(e)}")
            raise
    
    def train_collaborative_filtering(self, n_factors: int = 50, learning_rate: float = 0.01, 
                                    regularization: float = 0.01, n_iterations: int = 100) -> Dict[str, Any]:
        """
        训练协同过滤模型
        """
        try:
            if self.user_item_matrix is None:
                raise ValueError("User-item matrix not prepared")
            
            # 使用矩阵分解 (NMF)
            self.collaborative_model = NMF(
                n_components=n_factors,
                init='random',
                random_state=42,
                max_iter=n_iterations,
                alpha=regularization
            )
            
            # 训练模型
            self.user_factors = self.collaborative_model.fit_transform(self.user_item_matrix)
            self.item_factors = self.collaborative_model.components_.T
            
            # 计算重构误差
            reconstructed = np.dot(self.user_factors, self.item_factors.T)
            mse = np.mean((self.user_item_matrix - reconstructed) ** 2)
            
            logger.info(f"Collaborative filtering model trained with MSE: {mse:.4f}")
            
            return {
                'model_type': 'collaborative_filtering',
                'n_factors': n_factors,
                'mse': mse,
                'user_factors_shape': self.user_factors.shape,
                'item_factors_shape': self.item_factors.shape
            }
            
        except Exception as e:
            logger.error(f"Error training collaborative filtering model: {str(e)}")
            raise
    
    def train_content_based(self, similarity_metric: str = 'cosine') -> Dict[str, Any]:
        """
        训练基于内容的推荐模型
        """
        try:
            if self.item_features_matrix is None:
                raise ValueError("Item features matrix not prepared")
            
            # 计算物品相似度矩阵
            if similarity_metric == 'cosine':
                self.item_similarity_matrix = cosine_similarity(self.item_features_matrix)
            else:
                # 可以添加其他相似度计算方法
                self.item_similarity_matrix = cosine_similarity(self.item_features_matrix)
            
            # 训练用户偏好模型
            if self.user_item_matrix is not None and self.user_features_matrix is not None:
                # 使用随机森林预测用户对物品的偏好
                X_train, y_train = self._prepare_content_training_data()
                
                self.content_model = RandomForestRegressor(
                    n_estimators=100,
                    random_state=42,
                    n_jobs=-1
                )
                
                self.content_model.fit(X_train, y_train)
                
                # 计算特征重要性
                feature_importance = self.content_model.feature_importances_
                
                logger.info(f"Content-based model trained with {len(X_train)} samples")
                
                return {
                    'model_type': 'content_based',
                    'similarity_metric': similarity_metric,
                    'n_items': self.item_similarity_matrix.shape[0],
                    'training_samples': len(X_train),
                    'feature_importance_mean': np.mean(feature_importance)
                }
            else:
                logger.info("Content-based similarity matrix computed")
                return {
                    'model_type': 'content_based',
                    'similarity_metric': similarity_metric,
                    'n_items': self.item_similarity_matrix.shape[0]
                }
            
        except Exception as e:
            logger.error(f"Error training content-based model: {str(e)}")
            raise
    
    def _prepare_content_training_data(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        准备基于内容的模型训练数据
        """
        X = []
        y = []
        
        for user_idx in range(self.user_item_matrix.shape[0]):
            user_features = self.user_features_matrix[user_idx]
            
            for item_idx in range(self.user_item_matrix.shape[1]):
                if self.user_item_matrix[user_idx, item_idx] > 0:  # 只使用有交互的数据
                    item_features = self.item_features_matrix[item_idx]
                    
                    # 组合用户和物品特征
                    combined_features = np.concatenate([user_features, item_features])
                    X.append(combined_features)
                    y.append(self.user_item_matrix[user_idx, item_idx])
        
        return np.array(X), np.array(y)
    
    def train_hybrid_model(self, alpha: float = 0.5) -> Dict[str, Any]:
        """
        训练混合推荐模型
        """
        try:
            if self.collaborative_model is None or self.content_model is None:
                raise ValueError("Both collaborative and content models must be trained first")
            
            # 混合模型使用神经网络
            X_train, y_train = self._prepare_hybrid_training_data()
            
            self.hybrid_model = MLPRegressor(
                hidden_layer_sizes=(128, 64, 32),
                activation='relu',
                solver='adam',
                alpha=0.001,
                batch_size='auto',
                learning_rate='constant',
                learning_rate_init=0.001,
                max_iter=500,
                random_state=42
            )
            
            # 分割训练和验证数据
            X_train_split, X_val_split, y_train_split, y_val_split = train_test_split(
                X_train, y_train, test_size=0.2, random_state=42
            )
            
            self.hybrid_model.fit(X_train_split, y_train_split)
            
            # 计算验证分数
            val_score = self.hybrid_model.score(X_val_split, y_val_split)
            
            logger.info(f"Hybrid model trained with validation R² score: {val_score:.4f}")
            
            return {
                'model_type': 'hybrid',
                'training_samples': len(X_train),
                'validation_score': val_score,
                'alpha': alpha
            }
            
        except Exception as e:
            logger.error(f"Error training hybrid model: {str(e)}")
            raise
    
    def _prepare_hybrid_training_data(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        准备混合模型训练数据
        """
        X = []
        y = []
        
        for user_idx in range(self.user_item_matrix.shape[0]):
            for item_idx in range(self.user_item_matrix.shape[1]):
                if self.user_item_matrix[user_idx, item_idx] > 0:
                    # 协同过滤预测
                    cf_score = np.dot(self.user_factors[user_idx], self.item_factors[item_idx])
                    
                    # 基于内容的预测
                    user_features = self.user_features_matrix[user_idx]
                    item_features = self.item_features_matrix[item_idx]
                    combined_features = np.concatenate([user_features, item_features])
                    content_score = self.content_model.predict([combined_features])[0]
                    
                    # 组合特征
                    hybrid_features = np.array([cf_score, content_score])
                    X.append(hybrid_features)
                    y.append(self.user_item_matrix[user_idx, item_idx])
        
        return np.array(X), np.array(y)
    
    def train_clustering_model(self, n_clusters: int = 10) -> Dict[str, Any]:
        """
        训练用户聚类模型
        """
        try:
            if self.user_features_matrix is None:
                raise ValueError("User features matrix not prepared")
            
            self.clustering_model = KMeans(
                n_clusters=n_clusters,
                random_state=42,
                n_init=10
            )
            
            self.user_clusters = self.clustering_model.fit_predict(self.user_features_matrix)
            
            # 计算聚类质量
            inertia = self.clustering_model.inertia_
            
            logger.info(f"User clustering model trained with {n_clusters} clusters, inertia: {inertia:.2f}")
            
            return {
                'model_type': 'clustering',
                'n_clusters': n_clusters,
                'inertia': inertia,
                'n_users': len(self.user_clusters)
            }
            
        except Exception as e:
            logger.error(f"Error training clustering model: {str(e)}")
            raise
    
    def get_recommendations(self, user_id: int, n_recommendations: int = 10, 
                          method: str = 'hybrid') -> List[Dict[str, Any]]:
        """
        获取推荐结果
        """
        try:
            if user_id not in self.user_id_map:
                return self._get_cold_start_recommendations(n_recommendations)
            
            user_idx = self.user_id_map[user_id]
            
            if method == 'collaborative' and self.collaborative_model is not None:
                scores = self._get_collaborative_scores(user_idx)
            elif method == 'content' and self.content_model is not None:
                scores = self._get_content_scores(user_idx)
            elif method == 'hybrid' and self.hybrid_model is not None:
                scores = self._get_hybrid_scores(user_idx)
            else:
                # 默认使用协同过滤
                scores = self._get_collaborative_scores(user_idx)
            
            # 过滤已交互的物品
            interacted_items = set(np.where(self.user_item_matrix[user_idx] > 0)[0])
            
            # 获取推荐
            recommendations = []
            for item_idx in np.argsort(scores)[::-1]:
                if item_idx not in interacted_items and len(recommendations) < n_recommendations:
                    item_id = self.reverse_item_map[item_idx]
                    recommendations.append({
                        'photo_id': item_id,
                        'score': float(scores[item_idx]),
                        'method': method
                    })
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error getting recommendations for user {user_id}: {str(e)}")
            return []
    
    def _get_collaborative_scores(self, user_idx: int) -> np.ndarray:
        """
        获取协同过滤分数
        """
        if self.collaborative_model is None:
            return np.zeros(self.user_item_matrix.shape[1])
        
        return np.dot(self.user_factors[user_idx], self.item_factors.T)
    
    def _get_content_scores(self, user_idx: int) -> np.ndarray:
        """
        获取基于内容的分数
        """
        if self.content_model is None:
            return np.zeros(self.user_item_matrix.shape[1])
        
        user_features = self.user_features_matrix[user_idx]
        scores = []
        
        for item_idx in range(self.item_features_matrix.shape[0]):
            item_features = self.item_features_matrix[item_idx]
            combined_features = np.concatenate([user_features, item_features])
            score = self.content_model.predict([combined_features])[0]
            scores.append(score)
        
        return np.array(scores)
    
    def _get_hybrid_scores(self, user_idx: int) -> np.ndarray:
        """
        获取混合模型分数
        """
        if self.hybrid_model is None:
            return np.zeros(self.user_item_matrix.shape[1])
        
        cf_scores = self._get_collaborative_scores(user_idx)
        content_scores = self._get_content_scores(user_idx)
        
        scores = []
        for i in range(len(cf_scores)):
            hybrid_features = np.array([cf_scores[i], content_scores[i]])
            score = self.hybrid_model.predict([hybrid_features])[0]
            scores.append(score)
        
        return np.array(scores)
    
    def _get_cold_start_recommendations(self, n_recommendations: int) -> List[Dict[str, Any]]:
        """
        为新用户提供冷启动推荐
        """
        try:
            # 基于流行度推荐
            if self.user_item_matrix is not None:
                popularity_scores = np.sum(self.user_item_matrix, axis=0)
                top_items = np.argsort(popularity_scores)[::-1][:n_recommendations]
                
                recommendations = []
                for item_idx in top_items:
                    item_id = self.reverse_item_map[item_idx]
                    recommendations.append({
                        'photo_id': item_id,
                        'score': float(popularity_scores[item_idx]),
                        'method': 'popularity'
                    })
                
                return recommendations
            
            return []
            
        except Exception as e:
            logger.error(f"Error getting cold start recommendations: {str(e)}")
            return []
    
    def get_similar_items(self, item_id: int, n_similar: int = 10) -> List[Dict[str, Any]]:
        """
        获取相似物品
        """
        try:
            if item_id not in self.item_id_map or self.item_similarity_matrix is None:
                return []
            
            item_idx = self.item_id_map[item_id]
            similarities = self.item_similarity_matrix[item_idx]
            
            # 获取最相似的物品（排除自己）
            similar_indices = np.argsort(similarities)[::-1][1:n_similar+1]
            
            similar_items = []
            for idx in similar_indices:
                similar_item_id = self.reverse_item_map[idx]
                similar_items.append({
                    'photo_id': similar_item_id,
                    'similarity': float(similarities[idx])
                })
            
            return similar_items
            
        except Exception as e:
            logger.error(f"Error getting similar items for {item_id}: {str(e)}")
            return []
    
    def save_models(self) -> bool:
        """
        保存训练好的模型
        """
        try:
            model_data = {
                'user_id_map': self.user_id_map,
                'item_id_map': self.item_id_map,
                'reverse_user_map': self.reverse_user_map,
                'reverse_item_map': self.reverse_item_map,
                'user_item_matrix': self.user_item_matrix,
                'item_features_matrix': self.item_features_matrix,
                'user_features_matrix': self.user_features_matrix,
                'item_similarity_matrix': getattr(self, 'item_similarity_matrix', None),
                'user_factors': getattr(self, 'user_factors', None),
                'item_factors': getattr(self, 'item_factors', None),
                'user_clusters': getattr(self, 'user_clusters', None)
            }
            
            # 保存数据
            joblib.dump(model_data, self.model_dir / 'recommendation_data.pkl')
            
            # 保存模型
            if self.collaborative_model:
                joblib.dump(self.collaborative_model, self.model_dir / 'collaborative_model.pkl')
            
            if self.content_model:
                joblib.dump(self.content_model, self.model_dir / 'content_model.pkl')
            
            if self.hybrid_model:
                joblib.dump(self.hybrid_model, self.model_dir / 'hybrid_model.pkl')
            
            if self.clustering_model:
                joblib.dump(self.clustering_model, self.model_dir / 'clustering_model.pkl')
            
            if self.scaler:
                joblib.dump(self.scaler, self.model_dir / 'scaler.pkl')
            
            if hasattr(self, 'user_scaler'):
                joblib.dump(self.user_scaler, self.model_dir / 'user_scaler.pkl')
            
            logger.info("Models saved successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error saving models: {str(e)}")
            return False
    
    def _load_models(self) -> bool:
        """
        加载已保存的模型
        """
        try:
            data_file = self.model_dir / 'recommendation_data.pkl'
            if data_file.exists():
                model_data = joblib.load(data_file)
                
                self.user_id_map = model_data.get('user_id_map', {})
                self.item_id_map = model_data.get('item_id_map', {})
                self.reverse_user_map = model_data.get('reverse_user_map', {})
                self.reverse_item_map = model_data.get('reverse_item_map', {})
                self.user_item_matrix = model_data.get('user_item_matrix')
                self.item_features_matrix = model_data.get('item_features_matrix')
                self.user_features_matrix = model_data.get('user_features_matrix')
                self.item_similarity_matrix = model_data.get('item_similarity_matrix')
                self.user_factors = model_data.get('user_factors')
                self.item_factors = model_data.get('item_factors')
                self.user_clusters = model_data.get('user_clusters')
            
            # 加载模型
            model_files = {
                'collaborative_model.pkl': 'collaborative_model',
                'content_model.pkl': 'content_model',
                'hybrid_model.pkl': 'hybrid_model',
                'clustering_model.pkl': 'clustering_model',
                'scaler.pkl': 'scaler',
                'user_scaler.pkl': 'user_scaler'
            }
            
            for filename, attr_name in model_files.items():
                file_path = self.model_dir / filename
                if file_path.exists():
                    setattr(self, attr_name, joblib.load(file_path))
            
            logger.info("Models loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading models: {str(e)}")
            return False
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        """
        info = {
            'models_trained': [],
            'data_shapes': {},
            'model_files': []
        }
        
        # 检查训练的模型
        if self.collaborative_model is not None:
            info['models_trained'].append('collaborative_filtering')
        
        if self.content_model is not None:
            info['models_trained'].append('content_based')
        
        if self.hybrid_model is not None:
            info['models_trained'].append('hybrid')
        
        if self.clustering_model is not None:
            info['models_trained'].append('clustering')
        
        # 数据形状
        if self.user_item_matrix is not None:
            info['data_shapes']['user_item_matrix'] = self.user_item_matrix.shape
        
        if self.item_features_matrix is not None:
            info['data_shapes']['item_features_matrix'] = self.item_features_matrix.shape
        
        if self.user_features_matrix is not None:
            info['data_shapes']['user_features_matrix'] = self.user_features_matrix.shape
        
        # 模型文件
        for file_path in self.model_dir.glob('*.pkl'):
            info['model_files'].append(file_path.name)
        
        return info

# 全局模型实例
recommendation_model = RecommendationModel()