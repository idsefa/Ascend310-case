#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
异常检测器主类
定义异常检测的核心接口和数据结构
"""

import time
import numpy as np
from typing import Dict, Any, List, Optional, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger
from abc import ABC, abstractmethod


class AnomalyType(Enum):
    """异常类型"""
    POINT_ANOMALY = "point_anomaly"          # 点异常
    CONTEXTUAL_ANOMALY = "contextual_anomaly"  # 上下文异常
    COLLECTIVE_ANOMALY = "collective_anomaly"  # 集体异常
    TREND_ANOMALY = "trend_anomaly"          # 趋势异常
    SEASONAL_ANOMALY = "seasonal_anomaly"    # 季节性异常
    UNKNOWN = "unknown"                      # 未知类型


class DetectionMethod(Enum):
    """检测方法"""
    STATISTICAL = "statistical"    # 统计方法
    THRESHOLD = "threshold"        # 阈值方法
    ISOLATION_FOREST = "isolation_forest"  # 孤立森林
    ONE_CLASS_SVM = "one_class_svm"        # 单类SVM
    LOF = "lof"                    # 局部异常因子
    AUTOENCODER = "autoencoder"    # 自编码器
    LSTM = "lstm"                  # LSTM
    ENSEMBLE = "ensemble"          # 集成方法
    CUSTOM = "custom"              # 自定义方法


class AnomalySeverity(Enum):
    """异常严重程度"""
    LOW = "low"          # 低
    MEDIUM = "medium"    # 中
    HIGH = "high"        # 高
    CRITICAL = "critical"  # 严重


@dataclass
class AnomalyDetectionConfig:
    """异常检测配置"""
    method: DetectionMethod = DetectionMethod.STATISTICAL
    sensitivity: float = 0.95  # 敏感度 (0-1)
    window_size: int = 100     # 窗口大小
    min_samples: int = 10      # 最小样本数
    contamination: float = 0.1  # 污染率（异常比例）
    
    # 阈值配置
    upper_threshold: Optional[float] = None
    lower_threshold: Optional[float] = None
    adaptive_threshold: bool = True
    
    # 统计方法配置
    z_score_threshold: float = 3.0
    iqr_factor: float = 1.5
    
    # 机器学习配置
    n_estimators: int = 100
    max_samples: Union[int, float] = "auto"
    random_state: int = 42
    
    # 深度学习配置
    sequence_length: int = 50
    encoding_dim: int = 32
    epochs: int = 100
    batch_size: int = 32
    
    # 实时检测配置
    real_time: bool = True
    buffer_size: int = 1000
    update_frequency: int = 10  # 模型更新频率
    
    # 预警配置
    enable_alerts: bool = True
    alert_threshold: float = 0.8
    cooldown_period: float = 60.0  # 冷却期（秒）


@dataclass
class AnomalyResult:
    """异常检测结果"""
    is_anomaly: bool
    anomaly_score: float
    anomaly_type: AnomalyType
    severity: AnomalySeverity
    confidence: float
    timestamp: float
    sensor_type: str
    
    # 详细信息
    details: Dict[str, Any] = field(default_factory=dict)
    explanation: str = ""
    recommendations: List[str] = field(default_factory=list)
    
    # 上下文信息
    context: Dict[str, Any] = field(default_factory=dict)
    historical_comparison: Optional[Dict[str, Any]] = None


class BaseAnomalyDetector(ABC):
    """
    异常检测器基类
    """
    
    def __init__(self, config: AnomalyDetectionConfig):
        self.config = config
        self.is_fitted = False
        self.model = None
        self.statistics = {
            "total_detections": 0,
            "anomalies_detected": 0,
            "false_positives": 0,
            "false_negatives": 0,
            "last_detection_time": 0.0,
            "average_score": 0.0
        }
    
    @abstractmethod
    def fit(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        训练检测器
        
        Args:
            data: 训练数据
            labels: 可选的标签（用于监督学习）
            
        Returns:
            bool: 训练是否成功
        """
        pass
    
    @abstractmethod
    def detect(self, data: np.ndarray) -> AnomalyResult:
        """
        检测异常
        
        Args:
            data: 输入数据
            
        Returns:
            AnomalyResult: 检测结果
        """
        pass
    
    @abstractmethod
    def update(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        更新检测器
        
        Args:
            data: 新数据
            labels: 可选的标签
            
        Returns:
            bool: 更新是否成功
        """
        pass
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            **self.statistics,
            "is_fitted": self.is_fitted,
            "config": self.config.__dict__
        }


class AnomalyDetector:
    """
    异常检测器主类
    协调各种检测方法，提供统一的检测接口
    """
    
    def __init__(self, config: AnomalyDetectionConfig):
        """
        初始化异常检测器
        
        Args:
            config: 检测配置
        """
        self.config = config
        self.detector = None
        self.data_buffer = []
        self.last_update_time = 0.0
        self.alert_history = []
        
        # 统计信息
        self.statistics = {
            "total_detections": 0,
            "anomalies_detected": 0,
            "total_alerts": 0,
            "last_detection_time": 0.0,
            "detection_rate": 0.0,
            "average_processing_time": 0.0
        }
        
        # 初始化具体检测器
        self._initialize_detector()
        
        logger.info(f"异常检测器初始化完成，方法: {config.method.value}")
    
    def _initialize_detector(self):
        """
        初始化具体的检测器
        """
        try:
            if self.config.method == DetectionMethod.STATISTICAL:
                from .statistical_detector import StatisticalDetector
                self.detector = StatisticalDetector(self.config)
            
            elif self.config.method == DetectionMethod.THRESHOLD:
                from .threshold_detector import ThresholdDetector
                self.detector = ThresholdDetector(self.config)
            
            elif self.config.method in [DetectionMethod.ISOLATION_FOREST, 
                                       DetectionMethod.ONE_CLASS_SVM, 
                                       DetectionMethod.LOF]:
                from .ml_detector import MLDetector
                self.detector = MLDetector(self.config)
            
            elif self.config.method == DetectionMethod.ENSEMBLE:
                from .ensemble_detector import EnsembleDetector
                self.detector = EnsembleDetector(self.config)
            
            else:
                logger.warning(f"未支持的检测方法: {self.config.method.value}，使用统计方法")
                from .statistical_detector import StatisticalDetector
                self.detector = StatisticalDetector(self.config)
                
        except ImportError as e:
            logger.error(f"导入检测器失败: {e}，使用基础统计方法")
            from .statistical_detector import StatisticalDetector
            self.detector = StatisticalDetector(self.config)
    
    def fit(self, data: np.ndarray, sensor_type: str = "unknown", 
           labels: Optional[np.ndarray] = None) -> bool:
        """
        训练检测器
        
        Args:
            data: 训练数据
            sensor_type: 传感器类型
            labels: 可选的标签
            
        Returns:
            bool: 训练是否成功
        """
        try:
            logger.info(f"开始训练异常检测器，数据形状: {data.shape}")
            
            # 数据预处理
            processed_data = self._preprocess_data(data)
            if processed_data is None:
                logger.error("数据预处理失败")
                return False
            
            # 训练检测器
            success = self.detector.fit(processed_data, labels)
            
            if success:
                logger.info("异常检测器训练成功")
            else:
                logger.error("异常检测器训练失败")
            
            return success
            
        except Exception as e:
            logger.error(f"训练异常检测器失败: {e}")
            return False
    
    def detect(self, data: np.ndarray, sensor_type: str = "unknown", 
              timestamp: Optional[float] = None) -> AnomalyResult:
        """
        检测异常
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            timestamp: 时间戳
            
        Returns:
            AnomalyResult: 检测结果
        """
        start_time = time.time()
        
        try:
            if timestamp is None:
                timestamp = time.time()
            
            # 数据预处理
            processed_data = self._preprocess_data(data)
            if processed_data is None:
                return self._create_error_result(sensor_type, timestamp, "数据预处理失败")
            
            # 检查检测器是否已训练
            if not self.detector.is_fitted:
                # 如果是实时模式且有足够的缓冲数据，尝试自动训练
                if self.config.real_time and len(self.data_buffer) >= self.config.min_samples:
                    buffer_data = np.array(self.data_buffer)
                    self.detector.fit(buffer_data)
                else:
                    return self._create_error_result(sensor_type, timestamp, "检测器未训练")
            
            # 执行检测
            result = self.detector.detect(processed_data)
            
            # 设置基本信息
            result.timestamp = timestamp
            result.sensor_type = sensor_type
            
            # 更新缓冲区
            if self.config.real_time:
                self._update_buffer(processed_data)
            
            # 处理预警
            if self.config.enable_alerts and result.is_anomaly:
                self._handle_alert(result)
            
            # 更新统计信息
            self._update_statistics(result, time.time() - start_time)
            
            return result
            
        except Exception as e:
            logger.error(f"异常检测失败: {e}")
            return self._create_error_result(sensor_type, timestamp or time.time(), str(e))
    
    def update(self, data: np.ndarray, labels: Optional[np.ndarray] = None) -> bool:
        """
        更新检测器
        
        Args:
            data: 新数据
            labels: 可选的标签
            
        Returns:
            bool: 更新是否成功
        """
        try:
            current_time = time.time()
            
            # 检查是否需要更新
            if (current_time - self.last_update_time) < self.config.update_frequency:
                return True
            
            # 数据预处理
            processed_data = self._preprocess_data(data)
            if processed_data is None:
                return False
            
            # 更新检测器
            success = self.detector.update(processed_data, labels)
            
            if success:
                self.last_update_time = current_time
                logger.debug("异常检测器更新成功")
            
            return success
            
        except Exception as e:
            logger.error(f"更新异常检测器失败: {e}")
            return False
    
    def _preprocess_data(self, data: np.ndarray) -> Optional[np.ndarray]:
        """
        数据预处理
        
        Args:
            data: 输入数据
            
        Returns:
            Optional[np.ndarray]: 预处理后的数据
        """
        try:
            # 确保数据是numpy数组
            if not isinstance(data, np.ndarray):
                data = np.array(data)
            
            # 处理空数据
            if data.size == 0:
                return None
            
            # 展平多维数据
            if data.ndim > 1:
                data = data.flatten()
            
            # 移除NaN和无穷值
            data = data[np.isfinite(data)]
            
            if len(data) == 0:
                return None
            
            # 确保最小长度
            if len(data) < self.config.min_samples:
                logger.warning(f"数据长度不足: {len(data)} < {self.config.min_samples}")
                return None
            
            return data.astype(np.float32)
            
        except Exception as e:
            logger.error(f"数据预处理失败: {e}")
            return None
    
    def _update_buffer(self, data: np.ndarray):
        """
        更新数据缓冲区
        
        Args:
            data: 新数据
        """
        try:
            # 添加新数据
            if data.ndim == 0:
                self.data_buffer.append(float(data))
            else:
                self.data_buffer.extend(data.tolist())
            
            # 保持缓冲区大小
            if len(self.data_buffer) > self.config.buffer_size:
                excess = len(self.data_buffer) - self.config.buffer_size
                self.data_buffer = self.data_buffer[excess:]
                
        except Exception as e:
            logger.error(f"更新缓冲区失败: {e}")
    
    def _handle_alert(self, result: AnomalyResult):
        """
        处理异常预警
        
        Args:
            result: 检测结果
        """
        try:
            current_time = time.time()
            
            # 检查冷却期
            if self.alert_history:
                last_alert_time = self.alert_history[-1].get("timestamp", 0)
                if (current_time - last_alert_time) < self.config.cooldown_period:
                    return
            
            # 检查预警阈值
            if result.anomaly_score >= self.config.alert_threshold:
                alert_info = {
                    "timestamp": current_time,
                    "sensor_type": result.sensor_type,
                    "anomaly_score": result.anomaly_score,
                    "severity": result.severity.value,
                    "type": result.anomaly_type.value
                }
                
                self.alert_history.append(alert_info)
                self.statistics["total_alerts"] += 1
                
                # 保持预警历史大小
                if len(self.alert_history) > 100:
                    self.alert_history = self.alert_history[-100:]
                
                logger.warning(f"异常预警: {result.sensor_type}, 分数: {result.anomaly_score:.3f}")
                
        except Exception as e:
            logger.error(f"处理预警失败: {e}")
    
    def _update_statistics(self, result: AnomalyResult, processing_time: float):
        """
        更新统计信息
        
        Args:
            result: 检测结果
            processing_time: 处理时间
        """
        try:
            self.statistics["total_detections"] += 1
            self.statistics["last_detection_time"] = result.timestamp
            
            if result.is_anomaly:
                self.statistics["anomalies_detected"] += 1
            
            # 更新检测率
            total = self.statistics["total_detections"]
            anomalies = self.statistics["anomalies_detected"]
            self.statistics["detection_rate"] = anomalies / total if total > 0 else 0
            
            # 更新平均处理时间
            current_avg = self.statistics["average_processing_time"]
            self.statistics["average_processing_time"] = (
                (current_avg * (total - 1) + processing_time) / total
            )
            
        except Exception as e:
            logger.error(f"更新统计信息失败: {e}")
    
    def _create_error_result(self, sensor_type: str, timestamp: float, error_msg: str) -> AnomalyResult:
        """
        创建错误结果
        
        Args:
            sensor_type: 传感器类型
            timestamp: 时间戳
            error_msg: 错误信息
            
        Returns:
            AnomalyResult: 错误结果
        """
        return AnomalyResult(
            is_anomaly=False,
            anomaly_score=0.0,
            anomaly_type=AnomalyType.UNKNOWN,
            severity=AnomalySeverity.LOW,
            confidence=0.0,
            timestamp=timestamp,
            sensor_type=sensor_type,
            details={"error": error_msg},
            explanation=f"检测失败: {error_msg}"
        )
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        detector_stats = self.detector.get_statistics() if self.detector else {}
        
        return {
            **self.statistics,
            "detector_stats": detector_stats,
            "buffer_size": len(self.data_buffer),
            "alert_count": len(self.alert_history),
            "config": {
                "method": self.config.method.value,
                "sensitivity": self.config.sensitivity,
                "real_time": self.config.real_time,
                "enable_alerts": self.config.enable_alerts
            }
        }
    
    def get_alert_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        获取预警历史
        
        Args:
            limit: 返回的最大数量
            
        Returns:
            List[Dict[str, Any]]: 预警历史
        """
        return self.alert_history[-limit:] if self.alert_history else []
    
    def clear_history(self):
        """
        清空历史记录
        """
        self.alert_history.clear()
        self.data_buffer.clear()
        logger.info("异常检测历史记录已清空")
    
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
        
        # 如果使用阈值检测器，更新阈值
        if hasattr(self.detector, 'set_thresholds'):
            self.detector.set_thresholds(upper, lower)
        
        logger.info(f"阈值已更新: 上限={upper}, 下限={lower}")
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            Dict[str, Any]: 模型信息
        """
        if hasattr(self.detector, 'get_model_info'):
            return self.detector.get_model_info()
        else:
            return {
                "method": self.config.method.value,
                "is_fitted": self.detector.is_fitted if self.detector else False,
                "config": self.config.__dict__
            }