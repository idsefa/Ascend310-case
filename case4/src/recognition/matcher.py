#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹匹配和识别算法模块

本模块实现掌纹特征匹配和身份识别功能，包括：
- 特征相似度计算
- 掌纹匹配算法
- 身份识别和验证
- 数据库管理

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import numpy as np
import cv2
from typing import List, Tuple, Dict, Optional, Union
from pathlib import Path
import pickle
import json
from loguru import logger
from sklearn.metrics.pairwise import cosine_similarity, euclidean_distances
from sklearn.neighbors import NearestNeighbors
import faiss
from datetime import datetime
import sqlite3
import threading


class FeatureDatabase:
    """
    特征数据库管理类
    
    用于存储和管理掌纹特征数据
    """
    
    def __init__(self, db_path: str = "palm_features.db"):
        """
        初始化特征数据库
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_database()
        
        logger.info(f"特征数据库初始化完成: {db_path}")
    
    def _init_database(self):
        """初始化数据库表结构"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 创建用户表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # 创建特征表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS features (
                    feature_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    feature_vector BLOB NOT NULL,
                    feature_type TEXT DEFAULT 'deep',
                    image_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            """)
            
            conn.commit()
    
    def add_user(self, user_id: str, name: str) -> bool:
        """
        添加用户
        
        Args:
            user_id: 用户ID
            name: 用户姓名
            
        Returns:
            是否添加成功
        """
        try:
            with self.lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT OR REPLACE INTO users (user_id, name, updated_at) VALUES (?, ?, ?)",
                        (user_id, name, datetime.now())
                    )
                    conn.commit()
            
            logger.info(f"用户添加成功: {user_id} - {name}")
            return True
            
        except Exception as e:
            logger.error(f"添加用户失败: {e}")
            return False
    
    def add_feature(self, user_id: str, feature_vector: np.ndarray, 
                   feature_type: str = 'deep', image_path: str = None) -> bool:
        """
        添加特征向量
        
        Args:
            user_id: 用户ID
            feature_vector: 特征向量
            feature_type: 特征类型
            image_path: 图像路径
            
        Returns:
            是否添加成功
        """
        try:
            with self.lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # 序列化特征向量
                    feature_blob = pickle.dumps(feature_vector)
                    
                    cursor.execute(
                        "INSERT INTO features (user_id, feature_vector, feature_type, image_path) VALUES (?, ?, ?, ?)",
                        (user_id, feature_blob, feature_type, image_path)
                    )
                    conn.commit()
            
            logger.info(f"特征添加成功: {user_id}, 类型: {feature_type}")
            return True
            
        except Exception as e:
            logger.error(f"添加特征失败: {e}")
            return False
    
    def get_user_features(self, user_id: str) -> List[np.ndarray]:
        """
        获取用户的所有特征向量
        
        Args:
            user_id: 用户ID
            
        Returns:
            特征向量列表
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT feature_vector FROM features WHERE user_id = ?",
                    (user_id,)
                )
                
                features = []
                for row in cursor.fetchall():
                    feature_vector = pickle.loads(row[0])
                    features.append(feature_vector)
                
                return features
                
        except Exception as e:
            logger.error(f"获取用户特征失败: {e}")
            return []
    
    def get_all_features(self) -> Dict[str, List[np.ndarray]]:
        """
        获取所有用户的特征向量
        
        Returns:
            用户ID到特征向量列表的映射
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT user_id, feature_vector FROM features"
                )
                
                features_dict = {}
                for row in cursor.fetchall():
                    user_id = row[0]
                    feature_vector = pickle.loads(row[1])
                    
                    if user_id not in features_dict:
                        features_dict[user_id] = []
                    features_dict[user_id].append(feature_vector)
                
                return features_dict
                
        except Exception as e:
            logger.error(f"获取所有特征失败: {e}")
            return {}
    
    def delete_user(self, user_id: str) -> bool:
        """
        删除用户及其所有特征
        
        Args:
            user_id: 用户ID
            
        Returns:
            是否删除成功
        """
        try:
            with self.lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # 删除特征
                    cursor.execute("DELETE FROM features WHERE user_id = ?", (user_id,))
                    
                    # 删除用户
                    cursor.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
                    
                    conn.commit()
            
            logger.info(f"用户删除成功: {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"删除用户失败: {e}")
            return False
    
    def get_user_count(self) -> int:
        """
        获取用户数量
        
        Returns:
            用户数量
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM users")
                return cursor.fetchone()[0]
                
        except Exception as e:
            logger.error(f"获取用户数量失败: {e}")
            return 0


class SimilarityCalculator:
    """
    相似度计算器
    
    提供多种特征相似度计算方法
    """
    
    @staticmethod
    def cosine_similarity(feature1: np.ndarray, feature2: np.ndarray) -> float:
        """
        计算余弦相似度
        
        Args:
            feature1: 特征向量1
            feature2: 特征向量2
            
        Returns:
            余弦相似度 (0-1)
        """
        # 确保特征向量是二维的
        if feature1.ndim == 1:
            feature1 = feature1.reshape(1, -1)
        if feature2.ndim == 1:
            feature2 = feature2.reshape(1, -1)
        
        similarity = cosine_similarity(feature1, feature2)[0, 0]
        return max(0.0, similarity)  # 确保非负
    
    @staticmethod
    def euclidean_distance(feature1: np.ndarray, feature2: np.ndarray) -> float:
        """
        计算欧几里得距离
        
        Args:
            feature1: 特征向量1
            feature2: 特征向量2
            
        Returns:
            欧几里得距离
        """
        return np.linalg.norm(feature1 - feature2)
    
    @staticmethod
    def manhattan_distance(feature1: np.ndarray, feature2: np.ndarray) -> float:
        """
        计算曼哈顿距离
        
        Args:
            feature1: 特征向量1
            feature2: 特征向量2
            
        Returns:
            曼哈顿距离
        """
        return np.sum(np.abs(feature1 - feature2))
    
    @staticmethod
    def normalized_correlation(feature1: np.ndarray, feature2: np.ndarray) -> float:
        """
        计算归一化相关系数
        
        Args:
            feature1: 特征向量1
            feature2: 特征向量2
            
        Returns:
            归一化相关系数
        """
        # 归一化
        f1_norm = (feature1 - np.mean(feature1)) / np.std(feature1)
        f2_norm = (feature2 - np.mean(feature2)) / np.std(feature2)
        
        # 计算相关系数
        correlation = np.corrcoef(f1_norm, f2_norm)[0, 1]
        return max(0.0, correlation)  # 确保非负


class PalmMatcher:
    """
    掌纹匹配器
    
    实现掌纹特征匹配和身份识别
    """
    
    def __init__(self, config: dict = None):
        """
        初始化掌纹匹配器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.recognition_config = self.config.get('recognition', {})
        
        # 匹配参数
        self.similarity_threshold = self.recognition_config.get('similarity_threshold', 0.7)
        self.distance_threshold = self.recognition_config.get('distance_threshold', 1.0)
        self.similarity_method = self.recognition_config.get('similarity_method', 'cosine')
        self.use_faiss = self.recognition_config.get('use_faiss', True)
        
        # 初始化数据库
        db_path = self.recognition_config.get('database_path', 'data/palm_features.db')
        self.database = FeatureDatabase(db_path)
        
        # 初始化相似度计算器
        self.similarity_calc = SimilarityCalculator()
        
        # FAISS索引
        self.faiss_index = None
        self.user_id_mapping = []
        
        logger.info(f"掌纹匹配器初始化完成，相似度阈值: {self.similarity_threshold}")
    
    def register_palm(self, user_id: str, name: str, features: List[np.ndarray], 
                     image_paths: List[str] = None) -> bool:
        """
        注册掌纹
        
        Args:
            user_id: 用户ID
            name: 用户姓名
            features: 特征向量列表
            image_paths: 图像路径列表
            
        Returns:
            是否注册成功
        """
        try:
            # 添加用户
            if not self.database.add_user(user_id, name):
                return False
            
            # 添加特征
            image_paths = image_paths or [None] * len(features)
            for i, feature in enumerate(features):
                image_path = image_paths[i] if i < len(image_paths) else None
                if not self.database.add_feature(user_id, feature, 'deep', image_path):
                    logger.warning(f"添加特征失败: {user_id}, 索引: {i}")
            
            # 重建索引
            self._rebuild_index()
            
            logger.info(f"掌纹注册成功: {user_id} - {name}, {len(features)} 个特征")
            return True
            
        except Exception as e:
            logger.error(f"掌纹注册失败: {e}")
            return False
    
    def identify_palm(self, query_feature: np.ndarray, top_k: int = 5) -> List[Tuple[str, float]]:
        """
        掌纹识别
        
        Args:
            query_feature: 查询特征向量
            top_k: 返回前k个匹配结果
            
        Returns:
            匹配结果列表 [(user_id, similarity), ...]
        """
        try:
            if self.use_faiss and self.faiss_index is not None:
                return self._identify_with_faiss(query_feature, top_k)
            else:
                return self._identify_with_brute_force(query_feature, top_k)
                
        except Exception as e:
            logger.error(f"掌纹识别失败: {e}")
            return []
    
    def verify_palm(self, user_id: str, query_feature: np.ndarray) -> Tuple[bool, float]:
        """
        掌纹验证
        
        Args:
            user_id: 用户ID
            query_feature: 查询特征向量
            
        Returns:
            (是否匹配, 最高相似度)
        """
        try:
            # 获取用户特征
            user_features = self.database.get_user_features(user_id)
            if not user_features:
                logger.warning(f"用户 {user_id} 没有注册特征")
                return False, 0.0
            
            # 计算与所有用户特征的相似度
            max_similarity = 0.0
            for feature in user_features:
                similarity = self._calculate_similarity(query_feature, feature)
                max_similarity = max(max_similarity, similarity)
            
            # 判断是否匹配
            is_match = max_similarity >= self.similarity_threshold
            
            logger.info(f"掌纹验证: {user_id}, 相似度: {max_similarity:.4f}, 匹配: {is_match}")
            return is_match, max_similarity
            
        except Exception as e:
            logger.error(f"掌纹验证失败: {e}")
            return False, 0.0
    
    def _identify_with_faiss(self, query_feature: np.ndarray, top_k: int) -> List[Tuple[str, float]]:
        """
        使用FAISS进行快速识别
        
        Args:
            query_feature: 查询特征向量
            top_k: 返回前k个结果
            
        Returns:
            匹配结果列表
        """
        if self.faiss_index is None:
            return self._identify_with_brute_force(query_feature, top_k)
        
        # 确保特征向量是二维的
        if query_feature.ndim == 1:
            query_feature = query_feature.reshape(1, -1)
        
        # 搜索最近邻
        distances, indices = self.faiss_index.search(query_feature.astype(np.float32), top_k)
        
        # 转换为相似度
        results = []
        for i, (distance, idx) in enumerate(zip(distances[0], indices[0])):
            if idx < len(self.user_id_mapping):
                user_id = self.user_id_mapping[idx]
                # 将距离转换为相似度（假设使用L2距离）
                similarity = 1.0 / (1.0 + distance)
                if similarity >= self.similarity_threshold:
                    results.append((user_id, similarity))
        
        return results
    
    def _identify_with_brute_force(self, query_feature: np.ndarray, top_k: int) -> List[Tuple[str, float]]:
        """
        使用暴力搜索进行识别
        
        Args:
            query_feature: 查询特征向量
            top_k: 返回前k个结果
            
        Returns:
            匹配结果列表
        """
        all_features = self.database.get_all_features()
        
        similarities = []
        for user_id, features in all_features.items():
            max_similarity = 0.0
            for feature in features:
                similarity = self._calculate_similarity(query_feature, feature)
                max_similarity = max(max_similarity, similarity)
            
            if max_similarity >= self.similarity_threshold:
                similarities.append((user_id, max_similarity))
        
        # 按相似度排序
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:top_k]
    
    def _calculate_similarity(self, feature1: np.ndarray, feature2: np.ndarray) -> float:
        """
        计算特征相似度
        
        Args:
            feature1: 特征向量1
            feature2: 特征向量2
            
        Returns:
            相似度
        """
        if self.similarity_method == 'cosine':
            return self.similarity_calc.cosine_similarity(feature1, feature2)
        elif self.similarity_method == 'euclidean':
            distance = self.similarity_calc.euclidean_distance(feature1, feature2)
            return 1.0 / (1.0 + distance)  # 转换为相似度
        elif self.similarity_method == 'manhattan':
            distance = self.similarity_calc.manhattan_distance(feature1, feature2)
            return 1.0 / (1.0 + distance)  # 转换为相似度
        elif self.similarity_method == 'correlation':
            return self.similarity_calc.normalized_correlation(feature1, feature2)
        else:
            return self.similarity_calc.cosine_similarity(feature1, feature2)
    
    def _rebuild_index(self):
        """
        重建FAISS索引
        """
        if not self.use_faiss:
            return
        
        try:
            all_features = self.database.get_all_features()
            if not all_features:
                return
            
            # 收集所有特征向量
            feature_vectors = []
            user_id_mapping = []
            
            for user_id, features in all_features.items():
                for feature in features:
                    feature_vectors.append(feature)
                    user_id_mapping.append(user_id)
            
            if not feature_vectors:
                return
            
            # 转换为numpy数组
            feature_matrix = np.vstack(feature_vectors).astype(np.float32)
            
            # 创建FAISS索引
            dimension = feature_matrix.shape[1]
            self.faiss_index = faiss.IndexFlatL2(dimension)
            self.faiss_index.add(feature_matrix)
            
            self.user_id_mapping = user_id_mapping
            
            logger.info(f"FAISS索引重建完成: {len(feature_vectors)} 个特征向量")
            
        except Exception as e:
            logger.error(f"重建FAISS索引失败: {e}")
            self.faiss_index = None
    
    def delete_user(self, user_id: str) -> bool:
        """
        删除用户
        
        Args:
            user_id: 用户ID
            
        Returns:
            是否删除成功
        """
        success = self.database.delete_user(user_id)
        if success:
            self._rebuild_index()
        return success
    
    def get_statistics(self) -> Dict[str, int]:
        """
        获取统计信息
        
        Returns:
            统计信息字典
        """
        user_count = self.database.get_user_count()
        all_features = self.database.get_all_features()
        feature_count = sum(len(features) for features in all_features.values())
        
        return {
            'user_count': user_count,
            'feature_count': feature_count,
            'avg_features_per_user': feature_count / max(1, user_count)
        }


def test_matcher():
    """测试掌纹匹配器"""
    print("测试掌纹匹配器...")
    
    # 创建配置
    config = {
        'recognition': {
            'similarity_threshold': 0.7,
            'similarity_method': 'cosine',
            'use_faiss': True,
            'database_path': 'test_palm_features.db'
        }
    }
    
    # 创建匹配器
    matcher = PalmMatcher(config)
    
    # 生成测试特征
    feature_dim = 512
    user1_features = [np.random.randn(feature_dim) for _ in range(3)]
    user2_features = [np.random.randn(feature_dim) for _ in range(2)]
    
    # 注册用户
    matcher.register_palm('user001', '张三', user1_features)
    matcher.register_palm('user002', '李四', user2_features)
    
    # 测试识别
    query_feature = user1_features[0] + np.random.randn(feature_dim) * 0.1
    results = matcher.identify_palm(query_feature, top_k=3)
    print(f"识别结果: {results}")
    
    # 测试验证
    is_match, similarity = matcher.verify_palm('user001', query_feature)
    print(f"验证结果: 匹配={is_match}, 相似度={similarity:.4f}")
    
    # 获取统计信息
    stats = matcher.get_statistics()
    print(f"统计信息: {stats}")
    
    print("测试完成")


if __name__ == "__main__":
    test_matcher()