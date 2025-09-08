#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
集成异常检测器
结合多种检测方法提高检测准确性和鲁棒性
"""

import numpy as np
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from loguru import logger

from .anomaly_detector import (
    BaseAnomalyDetector, AnomalyDetectionConfig, AnomalyResult,
    AnomalyType, AnomalySeverity, DetectionMethod
)
from .statistical_detector import StatisticalDetector
from .threshold_detector import ThresholdDetector

try:
    from .ml_detector import MLDetector
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    logger.warning("机器学习检测器不可用")


@dataclass
class DetectorWeight:
    """检测器权重配置"""
    method: DetectionMethod
    weight: float
    enabled: bool = True


class EnsembleDetector(BaseAnomalyDetector):
    """
    集成异常检测器
    结合多种检测方法，通过投票或加权平均提高检测性能
    """
    
    def __init__(self, config: AnomalyDetectionConfig):
        """
        初始化集成检测器
        
        Args:
            config: 检测配置
        """
        super().__init__(config)
        
        # 子检测器
        self.detectors = {}
        self.detector_weights = []
        
        # 集成参数
        self.voting_strategy = "weighted"  # "majority", "weighted", "adaptive"
        self.confidence_threshold = 0.6
        self.min_detectors = 2
        
        # 性能统计
        self.detector_performance = {}
        self.ensemble_history = []
        
        # 初始化子检测器
        self._initialize_detectors()
        
        logger.info(f"集成异常检测器初始化完成，包含 {len(self.detectors)} 个子检测器")
    
    def _initialize_detectors(self):
        """
        初始化子检测器
        """
        try:
            # 默认检测器权重配置
            default_weights = [
                DetectorWeight(DetectionMethod.STATISTICAL, 0.3, True),
                DetectorWeight(DetectionMethod.THRESHOLD, 0.2, True),
            ]
            
            # 如果机器学习可用，添加ML检测器
            if ML_AVAILABLE:
                default_weights.extend([
                    DetectorWeight(DetectionMethod.ISOLATION_FOREST, 0.3, True),
                    DetectorWeight(DetectionMethod.ONE_CLASS_SVM, 0.2, True)
                ])
            
            self.detector_weights = default_weights
            
            # 创建子检测器
            for weight_config in self.detector_weights:
                if not weight_config.enabled:
                    continue
                
                try:
                    # 为每个检测器创建独立的配置
                    detector_config = self._create_detector_config(weight_config.method)
                    
                    if weight_config.method == DetectionMethod.STATISTICAL:
                        detector = StatisticalDetector(detector_config)
                    elif weight_config.method == DetectionMethod.THRESHOLD:
                        detector = ThresholdDetector(detector_config)
                    elif ML_AVAILABLE and weight_config.method in [
                        DetectionMethod.ISOLATION_FOREST, 
                        DetectionMethod.ONE_CLASS_SVM,
                        DetectionMethod.LOF
                    ]:
                        detector = MLDetector(detector_config)
                    else:
                        logger.warning(f"跳过不支持的检测器: {weight_config.method.value}")
                        continue
                    
                    self.detectors[weight_config.method] = detector
                    self.detector_performance[weight_config.method] = {
                        "accuracy": 0.8,  # 初始准确率
                        "precision": 0.8,
                        "recall": 0.8,
                        "f1_score": 0.8,
                        "detection_count": 0,
                        "correct_count": 0
                    }
                    
                    logger.debug(f"初始化检测器: {weight_config.method.value}")
                    
                except Exception as e:
                    logger.error(f"初始化检测器 {weight_config.method.value} 失败: {e}")
            
            if len(self.detectors) < self.min_detectors:
                raise ValueError(f"可用检测器数量不足: {len(self.detectors)} < {self.min_detectors}")
            
        except Exception as e:
            logger.error(f"初始化子检测器失败: {e}")
            raise
    
    def _create_detector_config(self, method: DetectionMethod) -> AnomalyDetectionConfig:
        """
        为特定检测器创建配置
        
        Args:
            method: 检测方法
            
        Returns:
            AnomalyDetectionConfig: 检测器配置
        """
        # 复制基础配置
        config = AnomalyDetectionConfig(
            method=method,
            sensitivity=self.config.sensitivity,
            window_size=self.config.window_size,
            min_samples=self.config.min_samples,
            contamination=self.config.contamination,
            upper_threshold=self.config.upper_threshold,
            lower_threshold=self.config.lower_threshold,
            adaptive_threshold=self.config.adaptive_threshold,
            z_score_threshold=self.config.z_score_threshold,
            iqr_factor=self.config.iqr_factor,
            real_time=self.config.real_time,
            buffer_size=self.config.buffer_size,
            update_frequency=self.config.update_frequency
        )
        
        # 根据方法调整特定参数
        if method == DetectionMethod.STATISTICAL:
            config.z_score_threshold = 2.5  # 稍微宽松
        elif method == DetectionMethod.THRESHOLD:
            config.adaptive_threshold = True
        elif method == DetectionMethod.ISOLATION_FOREST:
            config.contamination = min(0.1, self.config.contamination)
        elif method == DetectionMethod.ONE_CLASS_SVM:
            config.contamination = min(0.05, self.config.contamination)
        
        return config
    
    def fit(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        训练集成检测器
        
        Args:
            data: 训练数据
            labels: 标签（用于性能评估）
            
        Returns:
            bool: 训练是否成功
        """
        try:
            if len(data) < self.config.min_samples:
                logger.error(f"训练数据不足: {len(data)} < {self.config.min_samples}")
                return False
            
            logger.info(f"开始训练集成检测器，数据形状: {data.shape}")
            
            # 训练所有子检测器
            successful_detectors = 0
            failed_detectors = []
            
            for method, detector in self.detectors.items():
                try:
                    logger.debug(f"训练检测器: {method.value}")
                    success = detector.fit(data, labels)
                    
                    if success:
                        successful_detectors += 1
                        logger.debug(f"检测器 {method.value} 训练成功")
                    else:
                        failed_detectors.append(method.value)
                        logger.warning(f"检测器 {method.value} 训练失败")
                        
                except Exception as e:
                    failed_detectors.append(method.value)
                    logger.error(f"训练检测器 {method.value} 时出错: {e}")
            
            # 检查是否有足够的成功检测器
            if successful_detectors < self.min_detectors:
                logger.error(f"成功训练的检测器不足: {successful_detectors} < {self.min_detectors}")
                return False
            
            # 移除失败的检测器
            for method_name in failed_detectors:
                method = DetectionMethod(method_name)
                if method in self.detectors:
                    del self.detectors[method]
                    logger.info(f"移除失败的检测器: {method_name}")
            
            # 重新归一化权重
            self._normalize_weights()
            
            # 如果有标签，评估初始性能
            if labels is not None:
                self._evaluate_initial_performance(data, labels)
            
            self.is_fitted = True
            
            logger.info(f"集成检测器训练完成，成功训练 {successful_detectors} 个检测器")
            return True
            
        except Exception as e:
            logger.error(f"集成检测器训练失败: {e}")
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
            
            # 收集所有检测器的结果
            detector_results = {}
            valid_results = []
            
            for method, detector in self.detectors.items():
                try:
                    result = detector.detect(data)
                    detector_results[method] = result
                    valid_results.append((method, result))
                    
                except Exception as e:
                    logger.warning(f"检测器 {method.value} 检测失败: {e}")
            
            if not valid_results:
                return self._create_default_result(False, 0.0, "所有检测器都失败")
            
            # 集成决策
            ensemble_result = self._ensemble_decision(valid_results)
            
            # 记录集成历史
            self._record_ensemble_history(detector_results, ensemble_result)
            
            return ensemble_result
            
        except Exception as e:
            logger.error(f"集成检测失败: {e}")
            return self._create_default_result(False, 0.0, str(e))
    
    def _ensemble_decision(self, results: List[Tuple[DetectionMethod, AnomalyResult]]) -> AnomalyResult:
        """
        集成决策
        
        Args:
            results: 检测器结果列表
            
        Returns:
            AnomalyResult: 集成结果
        """
        if self.voting_strategy == "majority":
            return self._majority_voting(results)
        elif self.voting_strategy == "weighted":
            return self._weighted_voting(results)
        elif self.voting_strategy == "adaptive":
            return self._adaptive_voting(results)
        else:
            return self._weighted_voting(results)  # 默认使用加权投票
    
    def _majority_voting(self, results: List[Tuple[DetectionMethod, AnomalyResult]]) -> AnomalyResult:
        """
        多数投票
        
        Args:
            results: 检测器结果列表
            
        Returns:
            AnomalyResult: 投票结果
        """
        anomaly_votes = sum(1 for _, result in results if result.is_anomaly)
        total_votes = len(results)
        
        is_anomaly = anomaly_votes > total_votes / 2
        
        # 计算平均分数
        avg_score = np.mean([result.anomaly_score for _, result in results])
        
        # 确定主要异常类型
        anomaly_types = [result.anomaly_type for _, result in results if result.is_anomaly]
        if anomaly_types:
            # 选择最常见的异常类型
            type_counts = {}
            for atype in anomaly_types:
                type_counts[atype] = type_counts.get(atype, 0) + 1
            main_type = max(type_counts.keys(), key=lambda x: type_counts[x])
        else:
            main_type = AnomalyType.UNKNOWN
        
        # 确定严重程度
        severity = self._determine_ensemble_severity(avg_score, anomaly_votes / total_votes)
        
        # 计算置信度
        confidence = abs(anomaly_votes - total_votes / 2) / (total_votes / 2)
        
        return self._create_ensemble_result(
            is_anomaly, avg_score, main_type, severity, confidence, results, "majority_voting"
        )
    
    def _weighted_voting(self, results: List[Tuple[DetectionMethod, AnomalyResult]]) -> AnomalyResult:
        """
        加权投票
        
        Args:
            results: 检测器结果列表
            
        Returns:
            AnomalyResult: 加权结果
        """
        total_weight = 0.0
        weighted_score = 0.0
        weighted_anomaly_score = 0.0
        anomaly_type_weights = {}
        
        for method, result in results:
            # 获取检测器权重
            weight = self._get_detector_weight(method)
            
            # 加权异常判断
            if result.is_anomaly:
                weighted_anomaly_score += weight
            
            # 加权分数
            weighted_score += weight * result.anomaly_score
            total_weight += weight
            
            # 异常类型权重
            if result.is_anomaly:
                if result.anomaly_type not in anomaly_type_weights:
                    anomaly_type_weights[result.anomaly_type] = 0.0
                anomaly_type_weights[result.anomaly_type] += weight
        
        # 归一化
        if total_weight > 0:
            weighted_score /= total_weight
            weighted_anomaly_score /= total_weight
        
        # 异常判断
        is_anomaly = weighted_anomaly_score > 0.5
        
        # 主要异常类型
        if anomaly_type_weights:
            main_type = max(anomaly_type_weights.keys(), key=lambda x: anomaly_type_weights[x])
        else:
            main_type = AnomalyType.UNKNOWN
        
        # 严重程度
        severity = self._determine_ensemble_severity(weighted_score, weighted_anomaly_score)
        
        # 置信度
        confidence = abs(weighted_anomaly_score - 0.5) * 2
        
        return self._create_ensemble_result(
            is_anomaly, weighted_score, main_type, severity, confidence, results, "weighted_voting"
        )
    
    def _adaptive_voting(self, results: List[Tuple[DetectionMethod, AnomalyResult]]) -> AnomalyResult:
        """
        自适应投票（基于历史性能）
        
        Args:
            results: 检测器结果列表
            
        Returns:
            AnomalyResult: 自适应结果
        """
        total_weight = 0.0
        weighted_score = 0.0
        weighted_anomaly_score = 0.0
        
        for method, result in results:
            # 基于性能的动态权重
            performance = self.detector_performance.get(method, {})
            accuracy = performance.get("accuracy", 0.5)
            f1_score = performance.get("f1_score", 0.5)
            
            # 综合权重：基础权重 * 性能权重
            base_weight = self._get_detector_weight(method)
            performance_weight = (accuracy + f1_score) / 2
            adaptive_weight = base_weight * performance_weight
            
            # 加权计算
            if result.is_anomaly:
                weighted_anomaly_score += adaptive_weight
            
            weighted_score += adaptive_weight * result.anomaly_score
            total_weight += adaptive_weight
        
        # 归一化
        if total_weight > 0:
            weighted_score /= total_weight
            weighted_anomaly_score /= total_weight
        
        # 异常判断
        is_anomaly = weighted_anomaly_score > 0.5
        
        # 其他属性计算与加权投票相同
        return self._weighted_voting(results)  # 简化实现
    
    def _get_detector_weight(self, method: DetectionMethod) -> float:
        """
        获取检测器权重
        
        Args:
            method: 检测方法
            
        Returns:
            float: 权重值
        """
        for weight_config in self.detector_weights:
            if weight_config.method == method and weight_config.enabled:
                return weight_config.weight
        return 0.1  # 默认权重
    
    def _determine_ensemble_severity(self, score: float, anomaly_ratio: float) -> AnomalySeverity:
        """
        确定集成严重程度
        
        Args:
            score: 异常分数
            anomaly_ratio: 异常比例
            
        Returns:
            AnomalySeverity: 严重程度
        """
        # 综合考虑分数和检测器一致性
        combined_score = score * (1 + anomaly_ratio)
        
        if combined_score >= 2.5:
            return AnomalySeverity.CRITICAL
        elif combined_score >= 2.0:
            return AnomalySeverity.HIGH
        elif combined_score >= 1.0:
            return AnomalySeverity.MEDIUM
        else:
            return AnomalySeverity.LOW
    
    def _create_ensemble_result(self, is_anomaly: bool, score: float, anomaly_type: AnomalyType,
                              severity: AnomalySeverity, confidence: float,
                              results: List[Tuple[DetectionMethod, AnomalyResult]],
                              strategy: str) -> AnomalyResult:
        """
        创建集成结果
        
        Args:
            is_anomaly: 是否异常
            score: 异常分数
            anomaly_type: 异常类型
            severity: 严重程度
            confidence: 置信度
            results: 检测器结果
            strategy: 集成策略
            
        Returns:
            AnomalyResult: 集成结果
        """
        # 收集详细信息
        detector_details = {}
        for method, result in results:
            detector_details[method.value] = {
                "is_anomaly": result.is_anomaly,
                "anomaly_score": result.anomaly_score,
                "anomaly_type": result.anomaly_type.value,
                "severity": result.severity.value,
                "confidence": result.confidence
            }
        
        # 生成解释
        anomaly_count = sum(1 for _, result in results if result.is_anomaly)
        explanation = f"集成检测({strategy}): {len(results)}个检测器中{anomaly_count}个检测到异常"
        
        # 生成建议
        recommendations = self._generate_ensemble_recommendations(results, severity)
        
        return AnomalyResult(
            is_anomaly=is_anomaly,
            anomaly_score=score,
            anomaly_type=anomaly_type,
            severity=severity,
            confidence=confidence,
            timestamp=0.0,  # 将在主检测器中设置
            sensor_type="",  # 将在主检测器中设置
            details={
                "ensemble_strategy": strategy,
                "detector_count": len(results),
                "anomaly_detector_count": anomaly_count,
                "detector_results": detector_details,
                "weights": {method.value: self._get_detector_weight(method) 
                           for method, _ in results}
            },
            explanation=explanation,
            recommendations=recommendations
        )
    
    def _generate_ensemble_recommendations(self, results: List[Tuple[DetectionMethod, AnomalyResult]],
                                         severity: AnomalySeverity) -> List[str]:
        """
        生成集成建议
        
        Args:
            results: 检测器结果
            severity: 严重程度
            
        Returns:
            List[str]: 建议列表
        """
        recommendations = []
        
        # 基于严重程度的基本建议
        if severity == AnomalySeverity.CRITICAL:
            recommendations.extend([
                "多个检测器确认严重异常，立即采取行动",
                "检查所有相关系统和传感器",
                "启动应急响应程序"
            ])
        elif severity == AnomalySeverity.HIGH:
            recommendations.extend([
                "多数检测器检测到异常，需要关注",
                "验证数据源和环境条件",
                "监控后续发展"
            ])
        
        # 基于检测器一致性的建议
        anomaly_count = sum(1 for _, result in results if result.is_anomaly)
        total_count = len(results)
        
        if anomaly_count == total_count:
            recommendations.append("所有检测器一致检测到异常，可信度极高")
        elif anomaly_count > total_count * 0.7:
            recommendations.append("大多数检测器检测到异常，建议深入调查")
        elif anomaly_count < total_count * 0.3:
            recommendations.append("少数检测器检测到异常，可能为误报或边缘情况")
        
        return recommendations
    
    def _normalize_weights(self):
        """
        归一化检测器权重
        """
        try:
            # 只考虑可用的检测器
            available_weights = [w for w in self.detector_weights 
                               if w.method in self.detectors and w.enabled]
            
            total_weight = sum(w.weight for w in available_weights)
            
            if total_weight > 0:
                for weight_config in available_weights:
                    weight_config.weight /= total_weight
            
            logger.debug("检测器权重已归一化")
            
        except Exception as e:
            logger.error(f"归一化权重失败: {e}")
    
    def _evaluate_initial_performance(self, data: np.ndarray, labels: np.ndarray):
        """
        评估初始性能
        
        Args:
            data: 测试数据
            labels: 真实标签
        """
        try:
            for method, detector in self.detectors.items():
                # 简化的性能评估
                correct_count = 0
                total_count = min(len(data), len(labels))
                
                for i in range(total_count):
                    try:
                        result = detector.detect(data[i:i+1])
                        predicted = 1 if result.is_anomaly else 0
                        actual = int(labels[i])
                        
                        if predicted == actual:
                            correct_count += 1
                    except:
                        continue
                
                accuracy = correct_count / total_count if total_count > 0 else 0.5
                
                self.detector_performance[method].update({
                    "accuracy": accuracy,
                    "detection_count": total_count,
                    "correct_count": correct_count
                })
                
                logger.debug(f"检测器 {method.value} 初始准确率: {accuracy:.3f}")
                
        except Exception as e:
            logger.error(f"评估初始性能失败: {e}")
    
    def _record_ensemble_history(self, detector_results: Dict[DetectionMethod, AnomalyResult],
                               ensemble_result: AnomalyResult):
        """
        记录集成历史
        
        Args:
            detector_results: 检测器结果
            ensemble_result: 集成结果
        """
        try:
            history_entry = {
                "timestamp": ensemble_result.timestamp,
                "ensemble_result": {
                    "is_anomaly": ensemble_result.is_anomaly,
                    "anomaly_score": ensemble_result.anomaly_score,
                    "confidence": ensemble_result.confidence
                },
                "detector_results": {
                    method.value: {
                        "is_anomaly": result.is_anomaly,
                        "anomaly_score": result.anomaly_score
                    } for method, result in detector_results.items()
                }
            }
            
            self.ensemble_history.append(history_entry)
            
            # 保持历史记录大小
            if len(self.ensemble_history) > 1000:
                self.ensemble_history = self.ensemble_history[-1000:]
                
        except Exception as e:
            logger.error(f"记录集成历史失败: {e}")
    
    def update(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        更新检测器
        
        Args:
            data: 新数据
            labels: 标签
            
        Returns:
            bool: 更新是否成功
        """
        try:
            if not self.is_fitted:
                return self.fit(data, labels)
            
            # 更新所有子检测器
            success_count = 0
            
            for method, detector in self.detectors.items():
                try:
                    if detector.update(data, labels):
                        success_count += 1
                except Exception as e:
                    logger.warning(f"更新检测器 {method.value} 失败: {e}")
            
            # 如果有标签，更新性能统计
            if labels is not None:
                self._update_performance_stats(data, labels)
            
            return success_count > 0
            
        except Exception as e:
            logger.error(f"更新集成检测器失败: {e}")
            return False
    
    def _update_performance_stats(self, data: np.ndarray, labels: np.ndarray):
        """
        更新性能统计
        
        Args:
            data: 数据
            labels: 标签
        """
        try:
            # 简化的性能更新
            for method, detector in self.detectors.items():
                performance = self.detector_performance[method]
                
                # 增量更新准确率
                correct_new = 0
                total_new = min(len(data), len(labels))
                
                for i in range(total_new):
                    try:
                        result = detector.detect(data[i:i+1])
                        predicted = 1 if result.is_anomaly else 0
                        actual = int(labels[i])
                        
                        if predicted == actual:
                            correct_new += 1
                    except:
                        continue
                
                # 更新统计
                old_total = performance["detection_count"]
                old_correct = performance["correct_count"]
                
                new_total = old_total + total_new
                new_correct = old_correct + correct_new
                
                performance["detection_count"] = new_total
                performance["correct_count"] = new_correct
                performance["accuracy"] = new_correct / new_total if new_total > 0 else 0.5
                
        except Exception as e:
            logger.error(f"更新性能统计失败: {e}")
    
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
        detector_info = {}
        for method, detector in self.detectors.items():
            try:
                detector_info[method.value] = detector.get_model_info()
            except Exception as e:
                detector_info[method.value] = {"error": str(e)}
        
        return {
            "method": "ensemble",
            "is_fitted": self.is_fitted,
            "voting_strategy": self.voting_strategy,
            "detector_count": len(self.detectors),
            "detectors": detector_info,
            "weights": {w.method.value: w.weight for w in self.detector_weights if w.enabled},
            "performance": self.detector_performance,
            "history_size": len(self.ensemble_history)
        }
    
    def set_voting_strategy(self, strategy: str):
        """
        设置投票策略
        
        Args:
            strategy: 投票策略 ("majority", "weighted", "adaptive")
        """
        if strategy in ["majority", "weighted", "adaptive"]:
            self.voting_strategy = strategy
            logger.info(f"投票策略已设置为: {strategy}")
        else:
            logger.warning(f"无效的投票策略: {strategy}")
    
    def set_detector_weight(self, method: DetectionMethod, weight: float):
        """
        设置检测器权重
        
        Args:
            method: 检测方法
            weight: 权重值
        """
        for weight_config in self.detector_weights:
            if weight_config.method == method:
                weight_config.weight = weight
                self._normalize_weights()
                logger.info(f"检测器 {method.value} 权重已设置为: {weight}")
                return
        
        logger.warning(f"未找到检测器: {method.value}")
    
    def get_ensemble_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        获取集成历史
        
        Args:
            limit: 返回的最大数量
            
        Returns:
            List[Dict[str, Any]]: 集成历史
        """
        return self.ensemble_history[-limit:] if self.ensemble_history else []