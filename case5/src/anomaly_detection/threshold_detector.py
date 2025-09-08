#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
阈值异常检测器
实现基于预设阈值的异常检测方法
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple
from loguru import logger

from .anomaly_detector import (
    BaseAnomalyDetector, AnomalyDetectionConfig, AnomalyResult,
    AnomalyType, AnomalySeverity
)


class ThresholdDetector(BaseAnomalyDetector):
    """
    阈值异常检测器
    基于固定或自适应阈值进行异常检测
    """
    
    def __init__(self, config: AnomalyDetectionConfig):
        """
        初始化阈值检测器
        
        Args:
            config: 检测配置
        """
        super().__init__(config)
        
        # 阈值参数
        self.upper_threshold = config.upper_threshold
        self.lower_threshold = config.lower_threshold
        
        # 自适应阈值参数
        self.adaptive_upper = None
        self.adaptive_lower = None
        self.data_history = []
        
        # 统计信息
        self.data_mean = 0.0
        self.data_std = 0.0
        self.data_min = float('inf')
        self.data_max = float('-inf')
        
        # 阈值更新参数
        self.update_count = 0
        self.adaptation_rate = 0.1
        
        logger.info("阈值异常检测器初始化完成")
    
    def fit(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        训练阈值检测器
        
        Args:
            data: 训练数据
            labels: 标签（不使用）
            
        Returns:
            bool: 训练是否成功
        """
        try:
            if len(data) < self.config.min_samples:
                logger.error(f"训练数据不足: {len(data)} < {self.config.min_samples}")
                return False
            
            # 计算基本统计量
            self.data_mean = np.mean(data)
            self.data_std = np.std(data, ddof=1)
            self.data_min = np.min(data)
            self.data_max = np.max(data)
            
            # 保存历史数据
            self.data_history = data.tolist()
            if len(self.data_history) > self.config.buffer_size:
                self.data_history = self.data_history[-self.config.buffer_size:]
            
            # 设置自适应阈值
            if self.config.adaptive_threshold:
                self._calculate_adaptive_thresholds(data)
            
            # 如果没有预设阈值，基于数据自动设置
            if self.upper_threshold is None or self.lower_threshold is None:
                self._auto_set_thresholds(data)
            
            self.is_fitted = True
            
            logger.info(f"阈值检测器训练完成")
            logger.info(f"数据统计: 均值={self.data_mean:.3f}, 标准差={self.data_std:.3f}")
            logger.info(f"阈值设置: 上限={self.upper_threshold}, 下限={self.lower_threshold}")
            
            if self.config.adaptive_threshold:
                logger.info(f"自适应阈值: 上限={self.adaptive_upper:.3f}, 下限={self.adaptive_lower:.3f}")
            
            return True
            
        except Exception as e:
            logger.error(f"阈值检测器训练失败: {e}")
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
            logger.error(f"阈值检测失败: {e}")
            return self._create_default_result(False, 0.0, str(e))
    
    def _detect_single_value(self, value: float) -> AnomalyResult:
        """
        检测单个值的异常
        
        Args:
            value: 输入值
            
        Returns:
            AnomalyResult: 检测结果
        """
        # 获取当前阈值
        upper_thresh, lower_thresh = self._get_current_thresholds()
        
        # 检测异常
        upper_violation = value > upper_thresh if upper_thresh is not None else False
        lower_violation = value < lower_thresh if lower_thresh is not None else False
        is_anomaly = upper_violation or lower_violation
        
        # 计算异常分数
        anomaly_score = self._calculate_anomaly_score(value, upper_thresh, lower_thresh)
        
        # 确定异常类型
        anomaly_type = self._determine_anomaly_type(value, upper_violation, lower_violation)
        
        # 确定严重程度
        severity = self._determine_severity(anomaly_score, value, upper_thresh, lower_thresh)
        
        # 计算置信度
        confidence = min(anomaly_score, 1.0) if is_anomaly else max(1.0 - anomaly_score * 0.5, 0.5)
        
        # 生成解释
        explanation = self._generate_explanation(value, upper_thresh, lower_thresh, 
                                               upper_violation, lower_violation)
        
        # 生成建议
        recommendations = self._generate_recommendations(value, anomaly_type, severity)
        
        # 更新历史数据和自适应阈值
        self._update_history(value, is_anomaly)
        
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
                "upper_threshold": upper_thresh,
                "lower_threshold": lower_thresh,
                "upper_violation": upper_violation,
                "lower_violation": lower_violation,
                "adaptive_thresholds": {
                    "upper": self.adaptive_upper,
                    "lower": self.adaptive_lower
                } if self.config.adaptive_threshold else None,
                "data_stats": {
                    "mean": self.data_mean,
                    "std": self.data_std,
                    "min": self.data_min,
                    "max": self.data_max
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
        violation_details = []
        
        for value in data:
            result = self._detect_single_value(value)
            anomaly_scores.append(result.anomaly_score)
            anomaly_flags.append(result.is_anomaly)
            violation_details.append({
                "value": value,
                "upper_violation": result.details.get("upper_violation", False),
                "lower_violation": result.details.get("lower_violation", False)
            })
        
        # 序列级别的异常判断
        anomaly_count = sum(anomaly_flags)
        anomaly_ratio = anomaly_count / len(anomaly_flags)
        max_score = max(anomaly_scores) if anomaly_scores else 0.0
        avg_score = np.mean(anomaly_scores) if anomaly_scores else 0.0
        
        # 判断序列异常类型
        is_collective_anomaly = anomaly_ratio > 0.2  # 20%以上的点异常
        is_sequence_anomaly = max_score > 0.7 or is_collective_anomaly
        
        # 确定异常类型
        if is_collective_anomaly:
            anomaly_type = AnomalyType.COLLECTIVE_ANOMALY
        elif max_score > 0.7:
            anomaly_type = AnomalyType.POINT_ANOMALY
        else:
            anomaly_type = AnomalyType.UNKNOWN
        
        # 确定严重程度
        severity = self._determine_severity(max(max_score, anomaly_ratio * 2), 
                                          np.mean(data), 
                                          self._get_current_thresholds()[0], 
                                          self._get_current_thresholds()[1])
        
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
                "anomaly_count": anomaly_count,
                "anomaly_ratio": anomaly_ratio,
                "max_score": max_score,
                "avg_score": avg_score,
                "anomaly_indices": [i for i, flag in enumerate(anomaly_flags) if flag],
                "violation_details": violation_details,
                "sequence_stats": {
                    "mean": np.mean(data),
                    "std": np.std(data),
                    "min": np.min(data),
                    "max": np.max(data)
                }
            },
            explanation=f"序列阈值检测: {len(data)}个点中{anomaly_count}个超出阈值",
            recommendations=self._generate_sequence_recommendations(anomaly_ratio, anomaly_type)
        )
    
    def _get_current_thresholds(self) -> Tuple[Optional[float], Optional[float]]:
        """
        获取当前使用的阈值
        
        Returns:
            Tuple[Optional[float], Optional[float]]: (上阈值, 下阈值)
        """
        if self.config.adaptive_threshold and self.adaptive_upper is not None:
            return self.adaptive_upper, self.adaptive_lower
        else:
            return self.upper_threshold, self.lower_threshold
    
    def _calculate_anomaly_score(self, value: float, upper_thresh: Optional[float], 
                               lower_thresh: Optional[float]) -> float:
        """
        计算异常分数
        
        Args:
            value: 输入值
            upper_thresh: 上阈值
            lower_thresh: 下阈值
            
        Returns:
            float: 异常分数
        """
        score = 0.0
        
        # 上阈值违反
        if upper_thresh is not None and value > upper_thresh:
            if self.data_max > upper_thresh:
                score = max(score, (value - upper_thresh) / (self.data_max - upper_thresh))
            else:
                score = max(score, min((value - upper_thresh) / max(upper_thresh * 0.1, 1.0), 2.0))
        
        # 下阈值违反
        if lower_thresh is not None and value < lower_thresh:
            if self.data_min < lower_thresh:
                score = max(score, (lower_thresh - value) / (lower_thresh - self.data_min))
            else:
                score = max(score, min((lower_thresh - value) / max(abs(lower_thresh) * 0.1, 1.0), 2.0))
        
        # 如果没有违反阈值，计算接近程度
        if score == 0.0:
            proximity_score = 0.0
            
            if upper_thresh is not None:
                distance_to_upper = upper_thresh - value
                if distance_to_upper > 0:
                    range_upper = upper_thresh - self.data_mean
                    if range_upper > 0:
                        proximity_score = max(proximity_score, 1.0 - distance_to_upper / range_upper)
            
            if lower_thresh is not None:
                distance_to_lower = value - lower_thresh
                if distance_to_lower > 0:
                    range_lower = self.data_mean - lower_thresh
                    if range_lower > 0:
                        proximity_score = max(proximity_score, 1.0 - distance_to_lower / range_lower)
            
            score = max(0.0, min(proximity_score * 0.5, 0.5))  # 最大0.5分
        
        return min(score, 3.0)  # 限制最大分数
    
    def _determine_anomaly_type(self, value: float, upper_violation: bool, 
                              lower_violation: bool) -> AnomalyType:
        """
        确定异常类型
        
        Args:
            value: 输入值
            upper_violation: 上阈值违反
            lower_violation: 下阈值违反
            
        Returns:
            AnomalyType: 异常类型
        """
        if upper_violation or lower_violation:
            return AnomalyType.POINT_ANOMALY
        else:
            return AnomalyType.UNKNOWN
    
    def _determine_severity(self, score: float, value: float, 
                          upper_thresh: Optional[float], lower_thresh: Optional[float]) -> AnomalySeverity:
        """
        确定异常严重程度
        
        Args:
            score: 异常分数
            value: 输入值
            upper_thresh: 上阈值
            lower_thresh: 下阈值
            
        Returns:
            AnomalySeverity: 严重程度
        """
        # 基于分数的基本分级
        if score >= 2.0:
            base_severity = AnomalySeverity.CRITICAL
        elif score >= 1.5:
            base_severity = AnomalySeverity.HIGH
        elif score >= 1.0:
            base_severity = AnomalySeverity.MEDIUM
        else:
            base_severity = AnomalySeverity.LOW
        
        # 基于违反程度的调整
        if upper_thresh is not None and value > upper_thresh:
            violation_ratio = (value - upper_thresh) / max(upper_thresh, 1.0)
            if violation_ratio > 0.5:  # 超出50%以上
                if base_severity == AnomalySeverity.HIGH:
                    base_severity = AnomalySeverity.CRITICAL
                elif base_severity == AnomalySeverity.MEDIUM:
                    base_severity = AnomalySeverity.HIGH
        
        if lower_thresh is not None and value < lower_thresh:
            violation_ratio = (lower_thresh - value) / max(abs(lower_thresh), 1.0)
            if violation_ratio > 0.5:
                if base_severity == AnomalySeverity.HIGH:
                    base_severity = AnomalySeverity.CRITICAL
                elif base_severity == AnomalySeverity.MEDIUM:
                    base_severity = AnomalySeverity.HIGH
        
        return base_severity
    
    def _generate_explanation(self, value: float, upper_thresh: Optional[float], 
                            lower_thresh: Optional[float], upper_violation: bool, 
                            lower_violation: bool) -> str:
        """
        生成异常解释
        
        Args:
            value: 输入值
            upper_thresh: 上阈值
            lower_thresh: 下阈值
            upper_violation: 上阈值违反
            lower_violation: 下阈值违反
            
        Returns:
            str: 解释文本
        """
        if upper_violation and lower_violation:
            return f"值 {value:.3f} 同时超出上阈值 {upper_thresh:.3f} 和下阈值 {lower_thresh:.3f}"
        elif upper_violation:
            return f"值 {value:.3f} 超出上阈值 {upper_thresh:.3f}"
        elif lower_violation:
            return f"值 {value:.3f} 低于下阈值 {lower_thresh:.3f}"
        else:
            thresh_info = []
            if upper_thresh is not None:
                thresh_info.append(f"上限 {upper_thresh:.3f}")
            if lower_thresh is not None:
                thresh_info.append(f"下限 {lower_thresh:.3f}")
            
            if thresh_info:
                return f"值 {value:.3f} 在阈值范围内 ({', '.join(thresh_info)})"
            else:
                return f"值 {value:.3f} 正常（无阈值限制）"
    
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
                "立即检查传感器和设备状态",
                "验证阈值设置是否合理",
                "考虑启动应急响应程序",
                "检查环境条件是否异常"
            ])
        elif severity == AnomalySeverity.HIGH:
            recommendations.extend([
                "检查传感器校准状态",
                "验证阈值设置",
                "监控后续数据变化",
                "检查设备运行状态"
            ])
        elif severity == AnomalySeverity.MEDIUM:
            recommendations.extend([
                "持续监控数据趋势",
                "检查是否需要调整阈值",
                "验证数据采集过程"
            ])
        else:
            recommendations.extend([
                "继续正常监控",
                "定期检查阈值合理性"
            ])
        
        # 基于阈值类型的特定建议
        if self.config.adaptive_threshold:
            recommendations.append("考虑调整自适应阈值参数")
        else:
            recommendations.append("考虑启用自适应阈值功能")
        
        return recommendations
    
    def _generate_sequence_recommendations(self, anomaly_ratio: float, 
                                         anomaly_type: AnomalyType) -> list:
        """
        生成序列检测建议
        
        Args:
            anomaly_ratio: 异常比例
            anomaly_type: 异常类型
            
        Returns:
            list: 建议列表
        """
        recommendations = []
        
        if anomaly_ratio > 0.5:
            recommendations.extend([
                "检查系统性问题",
                "验证传感器硬件状态",
                "检查数据采集系统",
                "考虑重新校准设备"
            ])
        elif anomaly_ratio > 0.2:
            recommendations.extend([
                "监控数据质量",
                "检查间歇性问题",
                "验证环境稳定性"
            ])
        else:
            recommendations.extend([
                "继续监控个别异常点",
                "检查偶发性问题"
            ])
        
        if anomaly_type == AnomalyType.COLLECTIVE_ANOMALY:
            recommendations.append("分析集体异常的根本原因")
        
        return recommendations
    
    def _calculate_adaptive_thresholds(self, data: np.ndarray):
        """
        计算自适应阈值
        
        Args:
            data: 输入数据
        """
        try:
            # 基于统计量计算自适应阈值
            mean = np.mean(data)
            std = np.std(data, ddof=1)
            
            # 使用3-sigma规则
            sigma_factor = 3.0 * (1.0 - self.config.sensitivity + 0.5)  # 根据敏感度调整
            
            self.adaptive_upper = mean + sigma_factor * std
            self.adaptive_lower = mean - sigma_factor * std
            
            # 如果有预设阈值，进行融合
            if self.upper_threshold is not None:
                self.adaptive_upper = min(self.adaptive_upper, self.upper_threshold)
            
            if self.lower_threshold is not None:
                self.adaptive_lower = max(self.adaptive_lower, self.lower_threshold)
            
            logger.debug(f"自适应阈值计算完成: 上限={self.adaptive_upper:.3f}, 下限={self.adaptive_lower:.3f}")
            
        except Exception as e:
            logger.error(f"计算自适应阈值失败: {e}")
            self.adaptive_upper = self.upper_threshold
            self.adaptive_lower = self.lower_threshold
    
    def _auto_set_thresholds(self, data: np.ndarray):
        """
        自动设置阈值
        
        Args:
            data: 输入数据
        """
        try:
            # 基于数据分布自动设置阈值
            q1 = np.percentile(data, 25)
            q3 = np.percentile(data, 75)
            iqr = q3 - q1
            
            # 使用IQR方法
            if self.upper_threshold is None:
                self.upper_threshold = q3 + 1.5 * iqr
            
            if self.lower_threshold is None:
                self.lower_threshold = q1 - 1.5 * iqr
            
            logger.info(f"自动设置阈值: 上限={self.upper_threshold:.3f}, 下限={self.lower_threshold:.3f}")
            
        except Exception as e:
            logger.error(f"自动设置阈值失败: {e}")
    
    def _update_history(self, value: float, is_anomaly: bool):
        """
        更新历史数据
        
        Args:
            value: 新值
            is_anomaly: 是否异常
        """
        try:
            # 只保存正常值用于自适应阈值更新
            if not is_anomaly or not self.config.adaptive_threshold:
                self.data_history.append(value)
                
                # 保持历史数据大小
                if len(self.data_history) > self.config.buffer_size:
                    self.data_history = self.data_history[-self.config.buffer_size:]
                
                # 更新统计量
                self.update_count += 1
                if self.update_count % self.config.update_frequency == 0:
                    self._update_adaptive_thresholds()
            
        except Exception as e:
            logger.error(f"更新历史数据失败: {e}")
    
    def _update_adaptive_thresholds(self):
        """
        更新自适应阈值
        """
        try:
            if len(self.data_history) < self.config.min_samples:
                return
            
            # 重新计算自适应阈值
            recent_data = np.array(self.data_history[-self.config.window_size:])
            self._calculate_adaptive_thresholds(recent_data)
            
            # 更新数据统计量
            self.data_mean = np.mean(recent_data)
            self.data_std = np.std(recent_data, ddof=1)
            self.data_min = min(self.data_min, np.min(recent_data))
            self.data_max = max(self.data_max, np.max(recent_data))
            
        except Exception as e:
            logger.error(f"更新自适应阈值失败: {e}")
    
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
            
            # 更新历史数据
            for value in data:
                self.data_history.append(value)
            
            # 保持历史数据大小
            if len(self.data_history) > self.config.buffer_size:
                excess = len(self.data_history) - self.config.buffer_size
                self.data_history = self.data_history[excess:]
            
            # 更新自适应阈值
            if self.config.adaptive_threshold:
                self._update_adaptive_thresholds()
            
            return True
            
        except Exception as e:
            logger.error(f"更新阈值检测器失败: {e}")
            return False
    
    def set_thresholds(self, upper: Optional[float] = None, lower: Optional[float] = None):
        """
        设置阈值
        
        Args:
            upper: 上阈值
            lower: 下阈值
        """
        if upper is not None:
            self.upper_threshold = upper
            self.config.upper_threshold = upper
        
        if lower is not None:
            self.lower_threshold = lower
            self.config.lower_threshold = lower
        
        logger.info(f"阈值检测器阈值已更新: 上限={upper}, 下限={lower}")
    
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
            "method": "threshold",
            "is_fitted": self.is_fitted,
            "thresholds": {
                "upper_threshold": self.upper_threshold,
                "lower_threshold": self.lower_threshold,
                "adaptive_upper": self.adaptive_upper,
                "adaptive_lower": self.adaptive_lower
            },
            "data_stats": {
                "mean": self.data_mean,
                "std": self.data_std,
                "min": self.data_min,
                "max": self.data_max
            },
            "config": {
                "adaptive_threshold": self.config.adaptive_threshold,
                "sensitivity": self.config.sensitivity,
                "window_size": self.config.window_size,
                "update_frequency": self.config.update_frequency
            },
            "history_size": len(self.data_history),
            "update_count": self.update_count
        }