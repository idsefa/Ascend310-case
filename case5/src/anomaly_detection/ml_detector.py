#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
机器学习异常检测器
实现基于孤立森林、单类SVM、LOF等机器学习算法的异常检测
"""

import numpy as np
from typing import Dict, Any, Optional, Union
from loguru import logger

try:
    from sklearn.ensemble import IsolationForest
    from sklearn.svm import OneClassSVM
    from sklearn.neighbors import LocalOutlierFactor
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA
    SKLEARN_AVAILABLE = True
except ImportError:
    logger.warning("scikit-learn未安装，机器学习检测器功能受限")
    SKLEARN_AVAILABLE = False

from .anomaly_detector import (
    BaseAnomalyDetector, AnomalyDetectionConfig, AnomalyResult,
    AnomalyType, AnomalySeverity, DetectionMethod
)


class MLDetector(BaseAnomalyDetector):
    """
    机器学习异常检测器
    支持多种机器学习算法进行异常检测
    """
    
    def __init__(self, config: AnomalyDetectionConfig):
        """
        初始化机器学习检测器
        
        Args:
            config: 检测配置
        """
        super().__init__(config)
        
        if not SKLEARN_AVAILABLE:
            raise ImportError("需要安装scikit-learn才能使用机器学习检测器")
        
        # 模型和预处理器
        self.model = None
        self.scaler = StandardScaler()
        self.pca = None
        
        # 训练数据统计
        self.training_scores = None
        self.score_threshold = 0.0
        self.feature_dim = None
        
        # 初始化模型
        self._initialize_model()
        
        logger.info(f"机器学习异常检测器初始化完成，方法: {config.method.value}")
    
    def _initialize_model(self):
        """
        初始化机器学习模型
        """
        try:
            if self.config.method == DetectionMethod.ISOLATION_FOREST:
                self.model = IsolationForest(
                    n_estimators=self.config.n_estimators,
                    max_samples=self.config.max_samples,
                    contamination=self.config.contamination,
                    random_state=self.config.random_state,
                    n_jobs=-1
                )
            
            elif self.config.method == DetectionMethod.ONE_CLASS_SVM:
                self.model = OneClassSVM(
                    nu=self.config.contamination,
                    kernel='rbf',
                    gamma='scale'
                )
            
            elif self.config.method == DetectionMethod.LOF:
                # LOF需要在预测时指定，这里先设置参数
                self.lof_params = {
                    'n_neighbors': min(20, max(5, int(self.config.min_samples * 0.1))),
                    'contamination': self.config.contamination,
                    'novelty': True  # 用于新数据检测
                }
            
            else:
                logger.warning(f"不支持的方法 {self.config.method.value}，使用孤立森林")
                self.config.method = DetectionMethod.ISOLATION_FOREST
                self._initialize_model()
                
        except Exception as e:
            logger.error(f"初始化机器学习模型失败: {e}")
            raise
    
    def fit(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        训练机器学习检测器
        
        Args:
            data: 训练数据
            labels: 标签（无监督学习不使用）
            
        Returns:
            bool: 训练是否成功
        """
        try:
            if len(data) < self.config.min_samples:
                logger.error(f"训练数据不足: {len(data)} < {self.config.min_samples}")
                return False
            
            # 数据预处理
            processed_data = self._preprocess_training_data(data)
            if processed_data is None:
                return False
            
            # 训练模型
            if self.config.method == DetectionMethod.LOF:
                # LOF需要特殊处理
                self.model = LocalOutlierFactor(**self.lof_params)
                self.model.fit(processed_data)
            else:
                self.model.fit(processed_data)
            
            # 计算训练数据的异常分数
            self._calculate_training_scores(processed_data)
            
            self.is_fitted = True
            
            logger.info(f"机器学习检测器训练完成，数据形状: {processed_data.shape}")
            logger.info(f"异常分数阈值: {self.score_threshold:.3f}")
            
            return True
            
        except Exception as e:
            logger.error(f"机器学习检测器训练失败: {e}")
            return False
    
    def detect(self, data: np.ndarray) -> AnomalyResult:
        """
        检测异常
        
        Args:
            data: 输入数据
            
        Returns:
            AnomalyResult: 检测结果
        """
        try:
            if not self.is_fitted:
                raise ValueError("检测器未训练")
            
            # 数据预处理
            processed_data = self._preprocess_detection_data(data)
            if processed_data is None:
                return self._create_default_result(False, 0.0, "数据预处理失败")
            
            # 执行检测
            if processed_data.ndim == 1:
                processed_data = processed_data.reshape(1, -1)
            
            # 获取异常分数
            if self.config.method == DetectionMethod.LOF:
                # LOF使用负的局部异常因子
                scores = -self.model.decision_function(processed_data)
                predictions = self.model.predict(processed_data)
                is_anomaly = predictions[0] == -1
            else:
                # 孤立森林和单类SVM
                scores = self.model.decision_function(processed_data)
                predictions = self.model.predict(processed_data)
                
                if self.config.method == DetectionMethod.ISOLATION_FOREST:
                    # 孤立森林：分数越低越异常
                    is_anomaly = predictions[0] == -1
                    anomaly_score = max(0, (self.score_threshold - scores[0]) / 
                                      max(abs(self.score_threshold), 0.1))
                else:
                    # 单类SVM：分数越低越异常
                    is_anomaly = predictions[0] == -1
                    anomaly_score = max(0, -scores[0] / max(abs(self.score_threshold), 0.1))
            
            # 处理LOF分数
            if self.config.method == DetectionMethod.LOF:
                anomaly_score = max(0, (scores[0] - 1.0) / max(self.score_threshold - 1.0, 0.1))
            
            # 限制分数范围
            anomaly_score = min(anomaly_score, 3.0)
            
            # 确定异常类型和严重程度
            anomaly_type = self._determine_anomaly_type(anomaly_score, is_anomaly)
            severity = self._determine_severity(anomaly_score)
            
            # 计算置信度
            confidence = min(anomaly_score, 1.0) if is_anomaly else max(1.0 - anomaly_score * 0.5, 0.5)
            
            # 生成解释和建议
            explanation = self._generate_explanation(scores[0], is_anomaly, anomaly_score)
            recommendations = self._generate_recommendations(anomaly_type, severity)
            
            return AnomalyResult(
                is_anomaly=is_anomaly,
                anomaly_score=anomaly_score,
                anomaly_type=anomaly_type,
                severity=severity,
                confidence=confidence,
                timestamp=0.0,  # 将在主检测器中设置
                sensor_type="",  # 将在主检测器中设置
                details={
                    "raw_score": float(scores[0]),
                    "prediction": int(predictions[0]),
                    "method": self.config.method.value,
                    "feature_dim": self.feature_dim,
                    "score_threshold": self.score_threshold,
                    "model_params": self._get_model_params()
                },
                explanation=explanation,
                recommendations=recommendations
            )
            
        except Exception as e:
            logger.error(f"机器学习检测失败: {e}")
            return self._create_default_result(False, 0.0, str(e))
    
    def _preprocess_training_data(self, data: np.ndarray) -> Optional[np.ndarray]:
        """
        预处理训练数据
        
        Args:
            data: 原始数据
            
        Returns:
            Optional[np.ndarray]: 预处理后的数据
        """
        try:
            # 确保数据是2D
            if data.ndim == 1:
                # 创建滑动窗口特征
                features = self._create_window_features(data)
            else:
                features = data
            
            # 标准化
            features_scaled = self.scaler.fit_transform(features)
            
            # 降维（如果特征维度过高）
            if features_scaled.shape[1] > 50:
                self.pca = PCA(n_components=min(50, features_scaled.shape[0] - 1))
                features_scaled = self.pca.fit_transform(features_scaled)
                logger.info(f"使用PCA降维到 {features_scaled.shape[1]} 维")
            
            self.feature_dim = features_scaled.shape[1]
            
            logger.debug(f"训练数据预处理完成，形状: {features_scaled.shape}")
            return features_scaled
            
        except Exception as e:
            logger.error(f"训练数据预处理失败: {e}")
            return None
    
    def _preprocess_detection_data(self, data: np.ndarray) -> Optional[np.ndarray]:
        """
        预处理检测数据
        
        Args:
            data: 原始数据
            
        Returns:
            Optional[np.ndarray]: 预处理后的数据
        """
        try:
            # 确保数据是2D
            if data.ndim == 1:
                if len(data) == 1:
                    # 单个值，需要创建特征向量
                    features = np.array([[data[0]] * self.feature_dim])
                else:
                    # 创建滑动窗口特征
                    features = self._create_window_features(data)
                    if len(features) == 0:
                        # 如果数据不足以创建窗口，使用最后一个值
                        features = np.array([[data[-1]] * self.feature_dim])
                    else:
                        features = features[-1:] # 只取最后一个窗口
            else:
                features = data
            
            # 标准化
            features_scaled = self.scaler.transform(features)
            
            # 降维（如果训练时使用了PCA）
            if self.pca is not None:
                features_scaled = self.pca.transform(features_scaled)
            
            return features_scaled
            
        except Exception as e:
            logger.error(f"检测数据预处理失败: {e}")
            return None
    
    def _create_window_features(self, data: np.ndarray) -> np.ndarray:
        """
        创建滑动窗口特征
        
        Args:
            data: 一维时间序列数据
            
        Returns:
            np.ndarray: 窗口特征矩阵
        """
        try:
            window_size = min(self.config.window_size, len(data))
            if window_size < 3:
                window_size = min(3, len(data))
            
            features = []
            
            for i in range(window_size, len(data) + 1):
                window = data[i-window_size:i]
                
                # 基本统计特征
                feature_vector = [
                    np.mean(window),
                    np.std(window),
                    np.min(window),
                    np.max(window),
                    np.median(window)
                ]
                
                # 趋势特征
                if len(window) > 1:
                    trend = np.polyfit(range(len(window)), window, 1)[0]
                    feature_vector.append(trend)
                else:
                    feature_vector.append(0.0)
                
                # 变化率特征
                if len(window) > 1:
                    changes = np.diff(window)
                    feature_vector.extend([
                        np.mean(changes),
                        np.std(changes),
                        np.sum(changes > 0) / len(changes)  # 上升比例
                    ])
                else:
                    feature_vector.extend([0.0, 0.0, 0.0])
                
                # 分位数特征
                feature_vector.extend([
                    np.percentile(window, 25),
                    np.percentile(window, 75)
                ])
                
                features.append(feature_vector)
            
            return np.array(features) if features else np.array([]).reshape(0, 11)
            
        except Exception as e:
            logger.error(f"创建窗口特征失败: {e}")
            return np.array([]).reshape(0, 11)
    
    def _calculate_training_scores(self, data: np.ndarray):
        """
        计算训练数据的异常分数
        
        Args:
            data: 训练数据
        """
        try:
            if self.config.method == DetectionMethod.LOF:
                # LOF在训练时计算负的局部异常因子
                self.training_scores = -self.model.negative_outlier_factor_
                self.score_threshold = np.percentile(self.training_scores, 
                                                   (1 - self.config.contamination) * 100)
            else:
                # 孤立森林和单类SVM
                scores = self.model.decision_function(data)
                self.training_scores = scores
                
                if self.config.method == DetectionMethod.ISOLATION_FOREST:
                    # 孤立森林：较低的分数表示异常
                    self.score_threshold = np.percentile(scores, self.config.contamination * 100)
                else:
                    # 单类SVM：负分数表示异常
                    self.score_threshold = 0.0
            
            logger.debug(f"训练分数统计: 均值={np.mean(self.training_scores):.3f}, "
                        f"标准差={np.std(self.training_scores):.3f}")
            
        except Exception as e:
            logger.error(f"计算训练分数失败: {e}")
            self.training_scores = np.array([])
            self.score_threshold = 0.0
    
    def _determine_anomaly_type(self, score: float, is_anomaly: bool) -> AnomalyType:
        """
        确定异常类型
        
        Args:
            score: 异常分数
            is_anomaly: 是否异常
            
        Returns:
            AnomalyType: 异常类型
        """
        if not is_anomaly:
            return AnomalyType.UNKNOWN
        
        # 基于分数确定类型
        if score > 2.0:
            return AnomalyType.POINT_ANOMALY
        elif score > 1.0:
            return AnomalyType.CONTEXTUAL_ANOMALY
        else:
            return AnomalyType.POINT_ANOMALY
    
    def _determine_severity(self, score: float) -> AnomalySeverity:
        """
        确定异常严重程度
        
        Args:
            score: 异常分数
            
        Returns:
            AnomalySeverity: 严重程度
        """
        if score >= 2.5:
            return AnomalySeverity.CRITICAL
        elif score >= 2.0:
            return AnomalySeverity.HIGH
        elif score >= 1.0:
            return AnomalySeverity.MEDIUM
        else:
            return AnomalySeverity.LOW
    
    def _generate_explanation(self, raw_score: float, is_anomaly: bool, 
                            anomaly_score: float) -> str:
        """
        生成异常解释
        
        Args:
            raw_score: 原始分数
            is_anomaly: 是否异常
            anomaly_score: 异常分数
            
        Returns:
            str: 解释文本
        """
        method_name = {
            DetectionMethod.ISOLATION_FOREST: "孤立森林",
            DetectionMethod.ONE_CLASS_SVM: "单类SVM",
            DetectionMethod.LOF: "局部异常因子"
        }.get(self.config.method, "机器学习")
        
        if is_anomaly:
            return f"{method_name}检测到异常，原始分数: {raw_score:.3f}, 异常分数: {anomaly_score:.3f}"
        else:
            return f"{method_name}检测正常，原始分数: {raw_score:.3f}"
    
    def _generate_recommendations(self, anomaly_type: AnomalyType, 
                                severity: AnomalySeverity) -> list:
        """
        生成处理建议
        
        Args:
            anomaly_type: 异常类型
            severity: 严重程度
            
        Returns:
            list: 建议列表
        """
        recommendations = []
        
        if severity == AnomalySeverity.CRITICAL:
            recommendations.extend([
                "立即检查数据源和传感器状态",
                "验证检测模型的准确性",
                "考虑启动应急响应程序"
            ])
        elif severity == AnomalySeverity.HIGH:
            recommendations.extend([
                "检查数据采集过程",
                "验证环境条件变化",
                "监控后续数据趋势"
            ])
        elif severity == AnomalySeverity.MEDIUM:
            recommendations.extend([
                "持续监控数据模式",
                "检查是否为正常变化",
                "考虑调整检测敏感度"
            ])
        
        # 基于检测方法的特定建议
        if self.config.method == DetectionMethod.ISOLATION_FOREST:
            recommendations.append("考虑增加训练数据以提高孤立森林准确性")
        elif self.config.method == DetectionMethod.LOF:
            recommendations.append("检查局部数据密度变化")
        elif self.config.method == DetectionMethod.ONE_CLASS_SVM:
            recommendations.append("考虑调整SVM核函数参数")
        
        return recommendations
    
    def _get_model_params(self) -> Dict[str, Any]:
        """
        获取模型参数
        
        Returns:
            Dict[str, Any]: 模型参数
        """
        if self.model is None:
            return {}
        
        try:
            if self.config.method == DetectionMethod.ISOLATION_FOREST:
                return {
                    "n_estimators": self.model.n_estimators,
                    "max_samples": self.model.max_samples,
                    "contamination": self.model.contamination
                }
            elif self.config.method == DetectionMethod.ONE_CLASS_SVM:
                return {
                    "nu": self.model.nu,
                    "kernel": self.model.kernel,
                    "gamma": self.model.gamma
                }
            elif self.config.method == DetectionMethod.LOF:
                return self.lof_params
            else:
                return {}
        except Exception as e:
            logger.error(f"获取模型参数失败: {e}")
            return {}
    
    def update(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        更新检测器
        
        Args:
            data: 新数据
            labels: 标签（不使用）
            
        Returns:
            bool: 更新是否成功
        """
        try:
            # 机器学习模型通常需要重新训练
            # 这里实现简单的增量更新策略
            
            if not self.is_fitted:
                return self.fit(data, labels)
            
            # 对于某些模型，可以考虑重新训练
            # 这里暂时返回True，表示更新成功但不做实际操作
            logger.debug("机器学习检测器更新（当前实现为占位符）")
            return True
            
        except Exception as e:
            logger.error(f"更新机器学习检测器失败: {e}")
            return False
    
    def _create_default_result(self, is_anomaly: bool, score: float, error_msg: str) -> AnomalyResult:
        """
        创建默认结果
        
        Args:
            is_anomaly: 是否异常
            score: 异常分数
            error_msg: 错误信息
            
        Returns:
            AnomalyResult: 默认结果
        """
        return AnomalyResult(
            is_anomaly=is_anomaly,
            anomaly_score=score,
            anomaly_type=AnomalyType.UNKNOWN,
            severity=AnomalySeverity.LOW,
            confidence=0.0,
            timestamp=0.0,
            sensor_type="",
            details={"error": error_msg},
            explanation=error_msg
        )
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            Dict[str, Any]: 模型信息
        """
        return {
            "method": self.config.method.value,
            "is_fitted": self.is_fitted,
            "feature_dim": self.feature_dim,
            "score_threshold": self.score_threshold,
            "model_params": self._get_model_params(),
            "training_stats": {
                "training_scores_mean": float(np.mean(self.training_scores)) if self.training_scores is not None else None,
                "training_scores_std": float(np.std(self.training_scores)) if self.training_scores is not None else None,
                "n_training_samples": len(self.training_scores) if self.training_scores is not None else 0
            },
            "preprocessing": {
                "use_scaler": True,
                "use_pca": self.pca is not None,
                "pca_components": self.pca.n_components_ if self.pca is not None else None
            }
        }