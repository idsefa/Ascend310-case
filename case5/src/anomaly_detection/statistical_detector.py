#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统计方法异常检测器
实现基于统计学的异常检测算法
"""

import numpy as np
from typing import Dict, Any, Optional
from scipy import stats
from loguru import logger

from .anomaly_detector import (
    BaseAnomalyDetector, AnomalyDetectionConfig, AnomalyResult,
    AnomalyType, AnomalySeverity
)


class StatisticalDetector(BaseAnomalyDetector):
    """
    统计方法异常检测器
    使用Z-score、IQR、Grubbs测试等统计方法检测异常
    """
    
    def __init__(self, config: AnomalyDetectionConfig):
        """
        初始化统计检测器
        
        Args:
            config: 检测配置
        """
        super().__init__(config)
        
        # 统计参数
        self.mean = 0.0
        self.std = 0.0
        self.median = 0.0
        self.q1 = 0.0
        self.q3 = 0.0
        self.iqr = 0.0
        self.min_val = 0.0
        self.max_val = 0.0
        
        # 历史数据
        self.training_data = None
        self.sample_count = 0
        
        # 自适应参数
        self.adaptive_mean = 0.0
        self.adaptive_std = 0.0
        self.alpha = 0.1  # 指数移动平均参数
        
        logger.info("统计异常检测器初始化完成")
    
    def fit(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        训练统计检测器
        
        Args:
            data: 训练数据
            labels: 标签（统计方法不使用）
            
        Returns:
            bool: 训练是否成功
        """
        try:
            if len(data) < self.config.min_samples:
                logger.error(f"训练数据不足: {len(data)} < {self.config.min_samples}")
                return False
            
            # 计算基本统计量
            self.mean = np.mean(data)
            self.std = np.std(data, ddof=1)
            self.median = np.median(data)
            
            # 计算四分位数
            self.q1 = np.percentile(data, 25)
            self.q3 = np.percentile(data, 75)
            self.iqr = self.q3 - self.q1
            
            # 计算范围
            self.min_val = np.min(data)
            self.max_val = np.max(data)
            
            # 初始化自适应参数
            self.adaptive_mean = self.mean
            self.adaptive_std = self.std
            
            # 保存训练数据（用于某些统计测试）
            self.training_data = data.copy()
            self.sample_count = len(data)
            
            self.is_fitted = True
            
            logger.info(f"统计检测器训练完成: 均值={self.mean:.3f}, 标准差={self.std:.3f}")
            logger.info(f"四分位数: Q1={self.q1:.3f}, Q3={self.q3:.3f}, IQR={self.iqr:.3f}")
            
            return True
            
        except Exception as e:
            logger.error(f"统计检测器训练失败: {e}")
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
            
            # 处理单个值或数组
            if data.ndim == 0 or len(data) == 1:
                value = float(data) if data.ndim == 0 else float(data[0])
                return self._detect_single_value(value)
            else:
                return self._detect_sequence(data)
                
        except Exception as e:
            logger.error(f"统计检测失败: {e}")
            return self._create_default_result(False, 0.0, str(e))
    
    def _detect_single_value(self, value: float) -> AnomalyResult:
        """
        检测单个值的异常
        
        Args:
            value: 输入值
            
        Returns:
            AnomalyResult: 检测结果
        """
        # Z-score检测
        z_score = abs(value - self.adaptive_mean) / max(self.adaptive_std, 1e-8)
        z_anomaly = z_score > self.config.z_score_threshold
        
        # IQR检测
        iqr_lower = self.q1 - self.config.iqr_factor * self.iqr
        iqr_upper = self.q3 + self.config.iqr_factor * self.iqr
        iqr_anomaly = value < iqr_lower or value > iqr_upper
        
        # 阈值检测
        threshold_anomaly = False
        if self.config.upper_threshold is not None:
            threshold_anomaly = threshold_anomaly or value > self.config.upper_threshold
        if self.config.lower_threshold is not None:
            threshold_anomaly = threshold_anomaly or value < self.config.lower_threshold
        
        # 综合判断
        is_anomaly = z_anomaly or iqr_anomaly or threshold_anomaly
        
        # 计算异常分数
        anomaly_score = max(
            z_score / self.config.z_score_threshold,
            self._calculate_iqr_score(value),
            self._calculate_threshold_score(value)
        )
        
        # 确定异常类型
        anomaly_type = self._determine_anomaly_type(value, z_anomaly, iqr_anomaly, threshold_anomaly)
        
        # 确定严重程度
        severity = self._determine_severity(anomaly_score)
        
        # 计算置信度
        confidence = min(anomaly_score, 1.0) if is_anomaly else max(1.0 - anomaly_score, 0.0)
        
        # 生成解释
        explanation = self._generate_explanation(value, z_score, iqr_anomaly, threshold_anomaly)
        
        # 生成建议
        recommendations = self._generate_recommendations(value, anomaly_type, severity)
        
        # 更新自适应参数
        if self.config.adaptive_threshold and not is_anomaly:
            self._update_adaptive_parameters(value)
        
        return AnomalyResult(
            is_anomaly=is_anomaly,
            anomaly_score=anomaly_score,
            anomaly_type=anomaly_type,
            severity=severity,
            confidence=confidence,
            timestamp=0.0,  # 将在主检测器中设置
            sensor_type="",  # 将在主检测器中设置
            details={
                "value": value,
                "z_score": z_score,
                "iqr_bounds": [iqr_lower, iqr_upper],
                "statistical_params": {
                    "mean": self.adaptive_mean,
                    "std": self.adaptive_std,
                    "median": self.median,
                    "q1": self.q1,
                    "q3": self.q3,
                    "iqr": self.iqr
                }
            },
            explanation=explanation,
            recommendations=recommendations
        )
    
    def _detect_sequence(self, data: np.ndarray) -> AnomalyResult:
        """
        检测序列数据的异常
        
        Args:
            data: 输入序列
            
        Returns:
            AnomalyResult: 检测结果
        """
        # 对序列中的每个点进行检测
        anomaly_scores = []
        anomaly_flags = []
        
        for value in data:
            result = self._detect_single_value(value)
            anomaly_scores.append(result.anomaly_score)
            anomaly_flags.append(result.is_anomaly)
        
        # 序列级别的异常判断
        anomaly_ratio = sum(anomaly_flags) / len(anomaly_flags)
        max_score = max(anomaly_scores)
        avg_score = np.mean(anomaly_scores)
        
        # 判断是否为集体异常
        is_collective_anomaly = anomaly_ratio > 0.3  # 30%以上的点异常
        is_sequence_anomaly = max_score > 0.8 or is_collective_anomaly
        
        # 确定异常类型
        if is_collective_anomaly:
            anomaly_type = AnomalyType.COLLECTIVE_ANOMALY
        elif max_score > 0.8:
            anomaly_type = AnomalyType.POINT_ANOMALY
        else:
            anomaly_type = AnomalyType.UNKNOWN
        
        # 确定严重程度
        severity = self._determine_severity(max(max_score, anomaly_ratio))
        
        # 计算置信度
        confidence = max_score if is_sequence_anomaly else 1.0 - avg_score
        
        return AnomalyResult(
            is_anomaly=is_sequence_anomaly,
            anomaly_score=max_score,
            anomaly_type=anomaly_type,
            severity=severity,
            confidence=confidence,
            timestamp=0.0,
            sensor_type="",
            details={
                "sequence_length": len(data),
                "anomaly_ratio": anomaly_ratio,
                "max_score": max_score,
                "avg_score": avg_score,
                "anomaly_indices": [i for i, flag in enumerate(anomaly_flags) if flag],
                "scores": anomaly_scores
            },
            explanation=f"序列异常检测: {len(data)}个点中{sum(anomaly_flags)}个异常",
            recommendations=["检查数据采集过程", "验证传感器状态"]
        )
    
    def _calculate_iqr_score(self, value: float) -> float:
        """
        计算IQR异常分数
        
        Args:
            value: 输入值
            
        Returns:
            float: IQR分数
        """
        if self.iqr == 0:
            return 0.0
        
        iqr_lower = self.q1 - self.config.iqr_factor * self.iqr
        iqr_upper = self.q3 + self.config.iqr_factor * self.iqr
        
        if value < iqr_lower:
            return (iqr_lower - value) / (self.iqr * self.config.iqr_factor)
        elif value > iqr_upper:
            return (value - iqr_upper) / (self.iqr * self.config.iqr_factor)
        else:
            return 0.0
    
    def _calculate_threshold_score(self, value: float) -> float:
        """
        计算阈值异常分数
        
        Args:
            value: 输入值
            
        Returns:
            float: 阈值分数
        """
        score = 0.0
        
        if self.config.upper_threshold is not None and value > self.config.upper_threshold:
            range_val = self.max_val - self.config.upper_threshold
            if range_val > 0:
                score = max(score, (value - self.config.upper_threshold) / range_val)
            else:
                score = 1.0
        
        if self.config.lower_threshold is not None and value < self.config.lower_threshold:
            range_val = self.config.lower_threshold - self.min_val
            if range_val > 0:
                score = max(score, (self.config.lower_threshold - value) / range_val)
            else:
                score = 1.0
        
        return score
    
    def _determine_anomaly_type(self, value: float, z_anomaly: bool, 
                               iqr_anomaly: bool, threshold_anomaly: bool) -> AnomalyType:
        """
        确定异常类型
        
        Args:
            value: 输入值
            z_anomaly: Z-score异常
            iqr_anomaly: IQR异常
            threshold_anomaly: 阈值异常
            
        Returns:
            AnomalyType: 异常类型
        """
        if threshold_anomaly:
            return AnomalyType.POINT_ANOMALY
        elif z_anomaly and iqr_anomaly:
            return AnomalyType.POINT_ANOMALY
        elif z_anomaly:
            return AnomalyType.CONTEXTUAL_ANOMALY
        elif iqr_anomaly:
            return AnomalyType.POINT_ANOMALY
        else:
            return AnomalyType.UNKNOWN
    
    def _determine_severity(self, score: float) -> AnomalySeverity:
        """
        确定异常严重程度
        
        Args:
            score: 异常分数
            
        Returns:
            AnomalySeverity: 严重程度
        """
        if score >= 2.0:
            return AnomalySeverity.CRITICAL
        elif score >= 1.5:
            return AnomalySeverity.HIGH
        elif score >= 1.0:
            return AnomalySeverity.MEDIUM
        else:
            return AnomalySeverity.LOW
    
    def _generate_explanation(self, value: float, z_score: float, 
                            iqr_anomaly: bool, threshold_anomaly: bool) -> str:
        """
        生成异常解释
        
        Args:
            value: 输入值
            z_score: Z分数
            iqr_anomaly: IQR异常
            threshold_anomaly: 阈值异常
            
        Returns:
            str: 解释文本
        """
        explanations = []
        
        if z_score > self.config.z_score_threshold:
            explanations.append(f"Z-score ({z_score:.2f}) 超过阈值 ({self.config.z_score_threshold})")
        
        if iqr_anomaly:
            explanations.append("值超出IQR正常范围")
        
        if threshold_anomaly:
            explanations.append("值超出预设阈值范围")
        
        if not explanations:
            return f"值 {value:.3f} 在正常范围内"
        
        return f"值 {value:.3f} 异常: " + "; ".join(explanations)
    
    def _generate_recommendations(self, value: float, anomaly_type: AnomalyType, 
                                severity: AnomalySeverity) -> list:
        """
        生成处理建议
        
        Args:
            value: 输入值
            anomaly_type: 异常类型
            severity: 严重程度
            
        Returns:
            list: 建议列表
        """
        recommendations = []
        
        if severity == AnomalySeverity.CRITICAL:
            recommendations.extend([
                "立即检查传感器硬件状态",
                "验证环境条件是否正常",
                "考虑启动应急响应程序"
            ])
        elif severity == AnomalySeverity.HIGH:
            recommendations.extend([
                "检查传感器校准状态",
                "验证数据采集过程",
                "监控后续数据变化"
            ])
        elif severity == AnomalySeverity.MEDIUM:
            recommendations.extend([
                "持续监控数据趋势",
                "检查是否为正常波动"
            ])
        
        if anomaly_type == AnomalyType.COLLECTIVE_ANOMALY:
            recommendations.append("检查系统性问题")
        
        return recommendations
    
    def _update_adaptive_parameters(self, value: float):
        """
        更新自适应参数
        
        Args:
            value: 新值
        """
        # 指数移动平均更新
        self.adaptive_mean = (1 - self.alpha) * self.adaptive_mean + self.alpha * value
        
        # 更新标准差（简化版本）
        deviation = abs(value - self.adaptive_mean)
        self.adaptive_std = (1 - self.alpha) * self.adaptive_std + self.alpha * deviation
    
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
            if not self.is_fitted:
                return self.fit(data, labels)
            
            # 增量更新统计参数
            if self.config.adaptive_threshold:
                for value in data:
                    self._update_adaptive_parameters(value)
            
            # 更新训练数据（保持固定大小）
            if self.training_data is not None:
                combined_data = np.concatenate([self.training_data, data])
                if len(combined_data) > self.config.buffer_size:
                    excess = len(combined_data) - self.config.buffer_size
                    self.training_data = combined_data[excess:]
                else:
                    self.training_data = combined_data
                
                # 重新计算基本统计量
                self.mean = np.mean(self.training_data)
                self.std = np.std(self.training_data, ddof=1)
                self.median = np.median(self.training_data)
                self.q1 = np.percentile(self.training_data, 25)
                self.q3 = np.percentile(self.training_data, 75)
                self.iqr = self.q3 - self.q1
            
            return True
            
        except Exception as e:
            logger.error(f"更新统计检测器失败: {e}")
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
    
    def set_thresholds(self, upper: Optional[float] = None, lower: Optional[float] = None):
        """
        设置阈值
        
        Args:
            upper: 上阈值
            lower: 下阈值
        """
        if upper is not None:
            self.config.upper_threshold = upper
        if lower is not None:
            self.config.lower_threshold = lower
        
        logger.info(f"统计检测器阈值已更新: 上限={upper}, 下限={lower}")
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            Dict[str, Any]: 模型信息
        """
        return {
            "method": "statistical",
            "is_fitted": self.is_fitted,
            "parameters": {
                "mean": self.mean,
                "std": self.std,
                "median": self.median,
                "q1": self.q1,
                "q3": self.q3,
                "iqr": self.iqr,
                "adaptive_mean": self.adaptive_mean,
                "adaptive_std": self.adaptive_std
            },
            "config": {
                "z_score_threshold": self.config.z_score_threshold,
                "iqr_factor": self.config.iqr_factor,
                "adaptive_threshold": self.config.adaptive_threshold,
                "upper_threshold": self.config.upper_threshold,
                "lower_threshold": self.config.lower_threshold
            },
            "sample_count": self.sample_count
        }