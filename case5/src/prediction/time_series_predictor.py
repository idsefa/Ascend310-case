#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
时间序列预测器
专门处理时间序列数据的预测，支持ARIMA、季节性分解等方法
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass
from enum import Enum
import time
from loguru import logger

try:
    from scipy import stats
    from scipy.optimize import minimize
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    logger.warning("科学计算库不可用，将使用基础实现")

from .trend_predictor import PredictionPoint, TrendAnalysis, TrendType


class SeasonalityType(Enum):
    """季节性类型"""
    ADDITIVE = "additive"      # 加法季节性
    MULTIPLICATIVE = "multiplicative"  # 乘法季节性
    NONE = "none"             # 无季节性
    AUTO = "auto"             # 自动检测


class TrendComponent(Enum):
    """趋势分量类型"""
    LINEAR = "linear"         # 线性趋势
    EXPONENTIAL = "exponential"  # 指数趋势
    POLYNOMIAL = "polynomial"  # 多项式趋势
    NONE = "none"            # 无趋势
    AUTO = "auto"            # 自动检测


@dataclass
class TimeSeriesConfig:
    """时间序列配置"""
    # 基础参数
    prediction_horizon: int = 24
    confidence_level: float = 0.95
    
    # 季节性参数
    seasonality_type: SeasonalityType = SeasonalityType.AUTO
    seasonal_periods: Optional[List[int]] = None  # 多个季节性周期
    detect_multiple_seasonality: bool = True
    
    # 趋势参数
    trend_component: TrendComponent = TrendComponent.AUTO
    detrend_method: str = "linear"  # "linear", "polynomial", "moving_average"
    
    # ARIMA参数
    max_p: int = 5  # AR项最大阶数
    max_d: int = 2  # 差分最大阶数
    max_q: int = 5  # MA项最大阶数
    auto_arima: bool = True
    
    # 平滑参数
    alpha: float = 0.3  # 水平平滑参数
    beta: float = 0.1   # 趋势平滑参数
    gamma: float = 0.1  # 季节性平滑参数
    
    # 数据处理
    handle_missing: str = "interpolate"  # "drop", "interpolate", "forward_fill"
    outlier_detection: bool = True
    outlier_method: str = "iqr"  # "iqr", "zscore", "isolation_forest"
    
    # 验证参数
    validation_split: float = 0.2
    cross_validation: bool = False
    cv_folds: int = 5
    
    # 其他参数
    min_data_points: int = 20
    max_iterations: int = 1000
    tolerance: float = 1e-6


@dataclass
class TimeSeriesData:
    """时间序列数据"""
    timestamps: np.ndarray
    values: np.ndarray
    frequency: Optional[str] = None  # 'D', 'H', 'M', etc.
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class SeasonalPattern:
    """季节性模式"""
    period: int
    strength: float
    pattern: np.ndarray
    type: SeasonalityType
    significance: float


@dataclass
class DecompositionResult:
    """分解结果"""
    trend: np.ndarray
    seasonal: np.ndarray
    residual: np.ndarray
    seasonal_patterns: List[SeasonalPattern]
    seasonality_type: SeasonalityType


class TimeSeriesPredictor:
    """
    时间序列预测器
    专门处理时间序列数据的预测任务
    """
    
    def __init__(self, config: TimeSeriesConfig):
        """
        初始化时间序列预测器
        
        Args:
            config: 时间序列配置
        """
        self.config = config
        self.is_fitted = False
        
        # 数据
        self.ts_data = None
        self.processed_data = None
        
        # 模型组件
        self.decomposition = None
        self.arima_params = None
        self.exponential_smoothing_params = None
        
        # 分析结果
        self.trend_analysis = None
        self.seasonal_patterns = []
        self.stationarity_tests = {}
        
        # 性能指标
        self.validation_metrics = {}
        self.prediction_intervals = []
        
        logger.info(f"时间序列预测器初始化完成")
    
    def fit(self, data: Union[TimeSeriesData, np.ndarray, pd.DataFrame]) -> bool:
        """
        训练时间序列模型
        
        Args:
            data: 时间序列数据
            
        Returns:
            bool: 训练是否成功
        """
        try:
            # 数据预处理
            self.ts_data = self._prepare_time_series_data(data)
            
            if len(self.ts_data.values) < self.config.min_data_points:
                logger.error(f"数据点不足: {len(self.ts_data.values)} < {self.config.min_data_points}")
                return False
            
            logger.info(f"开始训练时间序列模型，数据点数: {len(self.ts_data.values)}")
            
            # 数据清洗和预处理
            self.processed_data = self._preprocess_data()
            
            # 平稳性检验
            self._test_stationarity()
            
            # 时间序列分解
            self.decomposition = self._decompose_time_series()
            
            # 季节性分析
            self._analyze_seasonality()
            
            # 趋势分析
            self.trend_analysis = self._analyze_trend()
            
            # 模型拟合
            success = self._fit_models()
            
            if success:
                # 模型验证
                self._validate_models()
                self.is_fitted = True
                logger.info("时间序列模型训练成功")
            else:
                logger.error("时间序列模型训练失败")
            
            return success
            
        except Exception as e:
            logger.error(f"训练时间序列模型失败: {e}")
            return False
    
    def predict(self, horizon: Optional[int] = None, 
                return_intervals: bool = True) -> Dict[str, Any]:
        """
        进行时间序列预测
        
        Args:
            horizon: 预测时间范围
            return_intervals: 是否返回置信区间
            
        Returns:
            Dict[str, Any]: 预测结果
        """
        try:
            if not self.is_fitted:
                raise ValueError("模型未训练")
            
            horizon = horizon or self.config.prediction_horizon
            
            logger.info(f"开始时间序列预测，时间范围: {horizon}")
            
            # 生成未来时间戳
            future_timestamps = self._generate_future_timestamps(horizon)
            
            # 执行预测
            predictions = self._generate_time_series_predictions(future_timestamps, return_intervals)
            
            # 后处理预测结果
            processed_predictions = self._postprocess_predictions(predictions)
            
            # 计算预测指标
            prediction_metrics = self._calculate_prediction_metrics(processed_predictions)
            
            # 构建结果
            result = {
                "predictions": processed_predictions,
                "trend_analysis": self.trend_analysis,
                "seasonal_patterns": self.seasonal_patterns,
                "decomposition": self.decomposition,
                "metrics": prediction_metrics,
                "confidence_level": self.config.confidence_level,
                "prediction_horizon": horizon,
                "timestamp": time.time(),
                "model_info": self._get_model_info()
            }
            
            logger.info(f"时间序列预测完成，生成 {len(processed_predictions)} 个预测点")
            return result
            
        except Exception as e:
            logger.error(f"时间序列预测失败: {e}")
            return {"error": str(e), "predictions": []}
    
    def _prepare_time_series_data(self, data: Union[TimeSeriesData, np.ndarray, pd.DataFrame]) -> TimeSeriesData:
        """
        准备时间序列数据
        
        Args:
            data: 输入数据
            
        Returns:
            TimeSeriesData: 时间序列数据
        """
        if isinstance(data, TimeSeriesData):
            return data
        
        if isinstance(data, pd.DataFrame):
            if len(data.columns) >= 2:
                timestamps = pd.to_datetime(data.iloc[:, 0]).astype(np.int64) // 10**9
                values = data.iloc[:, 1].astype(float)
                
                # 尝试推断频率
                frequency = self._infer_frequency(timestamps)
            else:
                timestamps = np.arange(len(data))
                values = data.iloc[:, 0].astype(float)
                frequency = None
        
        elif isinstance(data, np.ndarray):
            if data.ndim == 2 and data.shape[1] >= 2:
                timestamps = data[:, 0]
                values = data[:, 1]
            else:
                timestamps = np.arange(len(data))
                values = data.flatten()
            frequency = None
        
        else:
            raise ValueError(f"不支持的数据类型: {type(data)}")
        
        return TimeSeriesData(
            timestamps=timestamps.astype(float),
            values=values.astype(float),
            frequency=frequency
        )
    
    def _infer_frequency(self, timestamps: np.ndarray) -> Optional[str]:
        """
        推断时间序列频率
        
        Args:
            timestamps: 时间戳数组
            
        Returns:
            Optional[str]: 频率字符串
        """
        try:
            if len(timestamps) < 2:
                return None
            
            # 计算时间间隔
            intervals = np.diff(timestamps)
            median_interval = np.median(intervals)
            
            # 常见的时间间隔（秒）
            frequency_map = {
                60: 'T',        # 分钟
                3600: 'H',      # 小时
                86400: 'D',     # 天
                604800: 'W',    # 周
                2592000: 'M',   # 月（近似）
                31536000: 'Y'   # 年（近似）
            }
            
            # 找到最接近的频率
            best_freq = None
            min_diff = float('inf')
            
            for interval, freq in frequency_map.items():
                diff = abs(median_interval - interval)
                if diff < min_diff:
                    min_diff = diff
                    best_freq = freq
            
            # 如果差异太大，返回None
            if min_diff > median_interval * 0.1:
                return None
            
            return best_freq
            
        except Exception:
            return None
    
    def _preprocess_data(self) -> TimeSeriesData:
        """
        数据预处理
        
        Returns:
            TimeSeriesData: 预处理后的数据
        """
        try:
            timestamps = self.ts_data.timestamps.copy()
            values = self.ts_data.values.copy()
            
            # 处理缺失值
            if self.config.handle_missing == "drop":
                mask = ~(np.isnan(values) | np.isinf(values))
                timestamps = timestamps[mask]
                values = values[mask]
            elif self.config.handle_missing == "interpolate":
                values = self._interpolate_missing_values(values)
            elif self.config.handle_missing == "forward_fill":
                values = self._forward_fill_missing_values(values)
            
            # 异常值检测和处理
            if self.config.outlier_detection:
                values = self._handle_outliers(values)
            
            # 排序
            sort_indices = np.argsort(timestamps)
            timestamps = timestamps[sort_indices]
            values = values[sort_indices]
            
            logger.debug(f"数据预处理完成，剩余数据点: {len(values)}")
            
            return TimeSeriesData(
                timestamps=timestamps,
                values=values,
                frequency=self.ts_data.frequency
            )
            
        except Exception as e:
            logger.error(f"数据预处理失败: {e}")
            return self.ts_data
    
    def _interpolate_missing_values(self, values: np.ndarray) -> np.ndarray:
        """
        插值填充缺失值
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 填充后的数组
        """
        try:
            # 找到非缺失值的索引
            valid_mask = ~(np.isnan(values) | np.isinf(values))
            valid_indices = np.where(valid_mask)[0]
            
            if len(valid_indices) < 2:
                # 如果有效值太少，用均值填充
                mean_value = np.nanmean(values[valid_mask]) if np.any(valid_mask) else 0.0
                values[~valid_mask] = mean_value
                return values
            
            # 线性插值
            for i in range(len(values)):
                if not valid_mask[i]:
                    # 找到前后的有效值
                    prev_idx = valid_indices[valid_indices < i]
                    next_idx = valid_indices[valid_indices > i]
                    
                    if len(prev_idx) > 0 and len(next_idx) > 0:
                        # 线性插值
                        prev_i = prev_idx[-1]
                        next_i = next_idx[0]
                        
                        weight = (i - prev_i) / (next_i - prev_i)
                        values[i] = values[prev_i] * (1 - weight) + values[next_i] * weight
                    
                    elif len(prev_idx) > 0:
                        # 向前填充
                        values[i] = values[prev_idx[-1]]
                    
                    elif len(next_idx) > 0:
                        # 向后填充
                        values[i] = values[next_idx[0]]
            
            return values
            
        except Exception as e:
            logger.warning(f"插值填充失败: {e}")
            return values
    
    def _forward_fill_missing_values(self, values: np.ndarray) -> np.ndarray:
        """
        前向填充缺失值
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 填充后的数组
        """
        try:
            last_valid = None
            
            for i in range(len(values)):
                if not (np.isnan(values[i]) or np.isinf(values[i])):
                    last_valid = values[i]
                elif last_valid is not None:
                    values[i] = last_valid
            
            # 如果开头有缺失值，用第一个有效值填充
            valid_mask = ~(np.isnan(values) | np.isinf(values))
            if np.any(valid_mask):
                first_valid = values[valid_mask][0]
                values[~valid_mask] = first_valid
            
            return values
            
        except Exception as e:
            logger.warning(f"前向填充失败: {e}")
            return values
    
    def _handle_outliers(self, values: np.ndarray) -> np.ndarray:
        """
        处理异常值
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 处理后的数组
        """
        try:
            if self.config.outlier_method == "iqr":
                return self._handle_outliers_iqr(values)
            elif self.config.outlier_method == "zscore":
                return self._handle_outliers_zscore(values)
            else:
                return values
                
        except Exception as e:
            logger.warning(f"异常值处理失败: {e}")
            return values
    
    def _handle_outliers_iqr(self, values: np.ndarray) -> np.ndarray:
        """
        使用IQR方法处理异常值
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 处理后的数组
        """
        try:
            q1 = np.percentile(values, 25)
            q3 = np.percentile(values, 75)
            iqr = q3 - q1
            
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr
            
            # 将异常值替换为边界值
            values = np.clip(values, lower_bound, upper_bound)
            
            return values
            
        except Exception:
            return values
    
    def _handle_outliers_zscore(self, values: np.ndarray) -> np.ndarray:
        """
        使用Z-score方法处理异常值
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 处理后的数组
        """
        try:
            if SCIPY_AVAILABLE:
                z_scores = np.abs(stats.zscore(values))
            else:
                mean_val = np.mean(values)
                std_val = np.std(values)
                z_scores = np.abs((values - mean_val) / std_val) if std_val > 0 else np.zeros_like(values)
            
            # 异常值阈值
            threshold = 3.0
            outlier_mask = z_scores > threshold
            
            # 用中位数替换异常值
            median_val = np.median(values)
            values[outlier_mask] = median_val
            
            return values
            
        except Exception:
            return values
    
    def _test_stationarity(self):
        """
        平稳性检验
        """
        try:
            values = self.processed_data.values
            
            # ADF检验（简化版）
            adf_result = self._simple_adf_test(values)
            
            # KPSS检验（简化版）
            kpss_result = self._simple_kpss_test(values)
            
            self.stationarity_tests = {
                "adf": adf_result,
                "kpss": kpss_result,
                "is_stationary": adf_result["is_stationary"] and kpss_result["is_stationary"]
            }
            
            logger.debug(f"平稳性检验完成: {self.stationarity_tests['is_stationary']}")
            
        except Exception as e:
            logger.warning(f"平稳性检验失败: {e}")
            self.stationarity_tests = {"is_stationary": True}  # 默认假设平稳
    
    def _simple_adf_test(self, values: np.ndarray) -> Dict[str, Any]:
        """
        简化的ADF检验
        
        Args:
            values: 数值数组
            
        Returns:
            Dict[str, Any]: 检验结果
        """
        try:
            # 简化的平稳性检验：检查一阶差分的方差是否显著小于原序列
            if len(values) < 10:
                return {"is_stationary": True, "p_value": 0.01}
            
            # 计算一阶差分
            diff_values = np.diff(values)
            
            # 比较方差
            var_original = np.var(values)
            var_diff = np.var(diff_values)
            
            # 如果差分后方差显著减小，可能非平稳
            variance_ratio = var_diff / var_original if var_original > 0 else 1.0
            
            # 简单的判断规则
            is_stationary = variance_ratio > 0.5
            p_value = 1 - variance_ratio if variance_ratio < 1 else 0.01
            
            return {
                "is_stationary": is_stationary,
                "p_value": p_value,
                "variance_ratio": variance_ratio
            }
            
        except Exception:
            return {"is_stationary": True, "p_value": 0.01}
    
    def _simple_kpss_test(self, values: np.ndarray) -> Dict[str, Any]:
        """
        简化的KPSS检验
        
        Args:
            values: 数值数组
            
        Returns:
            Dict[str, Any]: 检验结果
        """
        try:
            # 简化的趋势平稳性检验
            if len(values) < 10:
                return {"is_stationary": True, "p_value": 0.1}
            
            # 线性去趋势
            x = np.arange(len(values))
            if SCIPY_AVAILABLE:
                slope, intercept, r_value, p_value, std_err = stats.linregress(x, values)
            else:
                slope = np.sum((x - np.mean(x)) * (values - np.mean(values))) / np.sum((x - np.mean(x))**2)
                intercept = np.mean(values) - slope * np.mean(x)
            
            detrended = values - (slope * x + intercept)
            
            # 检查去趋势后的平稳性
            # 简单方法：检查局部方差的稳定性
            n_segments = min(5, len(detrended) // 4)
            if n_segments < 2:
                return {"is_stationary": True, "p_value": 0.1}
            
            segment_size = len(detrended) // n_segments
            segment_vars = []
            
            for i in range(n_segments):
                start = i * segment_size
                end = start + segment_size
                segment = detrended[start:end]
                if len(segment) > 1:
                    segment_vars.append(np.var(segment))
            
            if len(segment_vars) < 2:
                return {"is_stationary": True, "p_value": 0.1}
            
            # 方差的变异系数
            cv_variance = np.std(segment_vars) / np.mean(segment_vars) if np.mean(segment_vars) > 0 else 0
            
            # 如果方差变异系数小，认为是平稳的
            is_stationary = cv_variance < 0.5
            p_value = cv_variance
            
            return {
                "is_stationary": is_stationary,
                "p_value": p_value,
                "cv_variance": cv_variance
            }
            
        except Exception:
            return {"is_stationary": True, "p_value": 0.1}
    
    def _decompose_time_series(self) -> Optional[DecompositionResult]:
        """
        时间序列分解
        
        Returns:
            Optional[DecompositionResult]: 分解结果
        """
        try:
            values = self.processed_data.values
            
            if len(values) < 20:
                logger.warning("数据太少，跳过时间序列分解")
                return None
            
            # 检测季节性类型
            seasonality_type = self._detect_seasonality_type()
            
            # 提取趋势
            trend = self._extract_trend_component(values)
            
            # 提取季节性
            seasonal, seasonal_patterns = self._extract_seasonal_component(values, trend, seasonality_type)
            
            # 计算残差
            if seasonality_type == SeasonalityType.ADDITIVE:
                residual = values - trend - seasonal
            elif seasonality_type == SeasonalityType.MULTIPLICATIVE:
                residual = values / (trend * seasonal + 1e-8)
            else:
                residual = values - trend
            
            return DecompositionResult(
                trend=trend,
                seasonal=seasonal,
                residual=residual,
                seasonal_patterns=seasonal_patterns,
                seasonality_type=seasonality_type
            )
            
        except Exception as e:
            logger.error(f"时间序列分解失败: {e}")
            return None
    
    def _detect_seasonality_type(self) -> SeasonalityType:
        """
        检测季节性类型
        
        Returns:
            SeasonalityType: 季节性类型
        """
        try:
            if self.config.seasonality_type != SeasonalityType.AUTO:
                return self.config.seasonality_type
            
            values = self.processed_data.values
            
            # 简单的季节性类型检测
            # 检查数据的变异系数
            cv = np.std(values) / np.mean(np.abs(values)) if np.mean(np.abs(values)) > 0 else 0
            
            # 如果变异系数较大，可能是乘法季节性
            if cv > 0.3:
                return SeasonalityType.MULTIPLICATIVE
            else:
                return SeasonalityType.ADDITIVE
                
        except Exception:
            return SeasonalityType.ADDITIVE
    
    def _extract_trend_component(self, values: np.ndarray) -> np.ndarray:
        """
        提取趋势分量
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 趋势分量
        """
        try:
            if self.config.detrend_method == "linear":
                return self._linear_trend(values)
            elif self.config.detrend_method == "polynomial":
                return self._polynomial_trend(values)
            elif self.config.detrend_method == "moving_average":
                return self._moving_average_trend(values)
            else:
                return self._linear_trend(values)
                
        except Exception as e:
            logger.warning(f"趋势提取失败: {e}")
            return np.full_like(values, np.mean(values))
    
    def _linear_trend(self, values: np.ndarray) -> np.ndarray:
        """
        线性趋势
        
        Args:
            values: 数值数组
            
        Returns:
            np.ndarray: 线性趋势
        """
        try:
            x = np.arange(len(values))
            
            if SCIPY_AVAILABLE:
                slope, intercept, r_value, p_value, std_err = stats.linregress(x, values)
            else:
                slope = np.sum((x - np.mean(x)) * (values - np.mean(values))) / np.sum((x - np.mean(x))**2)
                intercept = np.mean(values) - slope * np.mean(x)
            
            return slope * x + intercept
            
        except Exception:
            return np.full_like(values, np.mean(values))
    
    def _polynomial_trend(self, values: np.ndarray, degree: int = 2) -> np.ndarray:
        """
        多项式趋势
        
        Args:
            values: 数值数组
            degree: 多项式度数
            
        Returns:
            np.ndarray: 多项式趋势
        """
        try:
            x = np.arange(len(values))
            coeffs = np.polyfit(x, values, degree)
            return np.polyval(coeffs, x)
            
        except Exception:
            return self._linear_trend(values)
    
    def _moving_average_trend(self, values: np.ndarray, window: Optional[int] = None) -> np.ndarray:
        """
        移动平均趋势
        
        Args:
            values: 数值数组
            window: 窗口大小
            
        Returns:
            np.ndarray: 移动平均趋势
        """
        try:
            if window is None:
                window = max(3, len(values) // 10)
            
            # 简单移动平均
            trend = np.convolve(values, np.ones(window)/window, mode='same')
            
            # 处理边界
            for i in range(window//2):
                trend[i] = np.mean(values[:i+window//2+1])
                trend[-(i+1)] = np.mean(values[-(i+window//2+1):])
            
            return trend
            
        except Exception:
            return np.full_like(values, np.mean(values))
    
    def _extract_seasonal_component(self, values: np.ndarray, trend: np.ndarray, 
                                  seasonality_type: SeasonalityType) -> Tuple[np.ndarray, List[SeasonalPattern]]:
        """
        提取季节性分量
        
        Args:
            values: 原始数值
            trend: 趋势分量
            seasonality_type: 季节性类型
            
        Returns:
            Tuple[np.ndarray, List[SeasonalPattern]]: 季节性分量和模式
        """
        try:
            # 去除趋势
            if seasonality_type == SeasonalityType.ADDITIVE:
                detrended = values - trend
            elif seasonality_type == SeasonalityType.MULTIPLICATIVE:
                detrended = values / (trend + 1e-8)
            else:
                return np.zeros_like(values), []
            
            # 检测季节性周期
            periods = self._detect_seasonal_periods(detrended)
            
            seasonal_patterns = []
            total_seasonal = np.zeros_like(values)
            
            for period in periods:
                pattern, strength = self._extract_seasonal_pattern(detrended, period)
                
                if strength > 0.1:  # 只保留显著的季节性
                    seasonal_pattern = SeasonalPattern(
                        period=period,
                        strength=strength,
                        pattern=pattern,
                        type=seasonality_type,
                        significance=strength
                    )
                    seasonal_patterns.append(seasonal_pattern)
                    
                    # 生成完整的季节性序列
                    seasonal_series = np.tile(pattern, len(values) // period + 1)[:len(values)]
                    total_seasonal += seasonal_series * strength
            
            return total_seasonal, seasonal_patterns
            
        except Exception as e:
            logger.warning(f"季节性提取失败: {e}")
            return np.zeros_like(values), []
    
    def _detect_seasonal_periods(self, detrended: np.ndarray) -> List[int]:
        """
        检测季节性周期
        
        Args:
            detrended: 去趋势数据
            
        Returns:
            List[int]: 季节性周期列表
        """
        try:
            if self.config.seasonal_periods:
                return self.config.seasonal_periods
            
            # 自动检测周期
            max_period = min(len(detrended) // 3, 100)
            periods = []
            
            for period in range(2, max_period + 1):
                strength = self._calculate_seasonal_strength(detrended, period)
                if strength > 0.2:  # 阈值
                    periods.append(period)
            
            # 返回最强的几个周期
            if len(periods) > 3:
                # 按强度排序，取前3个
                period_strengths = [(p, self._calculate_seasonal_strength(detrended, p)) for p in periods]
                period_strengths.sort(key=lambda x: x[1], reverse=True)
                periods = [p for p, s in period_strengths[:3]]
            
            return periods
            
        except Exception:
            return []
    
    def _calculate_seasonal_strength(self, detrended: np.ndarray, period: int) -> float:
        """
        计算季节性强度
        
        Args:
            detrended: 去趋势数据
            period: 周期
            
        Returns:
            float: 季节性强度
        """
        try:
            if len(detrended) < period * 2:
                return 0.0
            
            # 重塑数据为周期矩阵
            n_complete_cycles = len(detrended) // period
            reshaped = detrended[:n_complete_cycles * period].reshape(n_complete_cycles, period)
            
            # 计算每个位置的方差
            position_means = np.mean(reshaped, axis=0)
            overall_mean = np.mean(detrended)
            
            # 季节性强度
            seasonal_variance = np.var(position_means)
            total_variance = np.var(detrended)
            
            if total_variance == 0:
                return 0.0
            
            strength = seasonal_variance / total_variance
            return min(strength, 1.0)
            
        except Exception:
            return 0.0
    
    def _extract_seasonal_pattern(self, detrended: np.ndarray, period: int) -> Tuple[np.ndarray, float]:
        """
        提取季节性模式
        
        Args:
            detrended: 去趋势数据
            period: 周期
            
        Returns:
            Tuple[np.ndarray, float]: 季节性模式和强度
        """
        try:
            if len(detrended) < period * 2:
                return np.zeros(period), 0.0
            
            # 计算每个位置的平均值
            pattern = np.zeros(period)
            
            for i in range(period):
                indices = np.arange(i, len(detrended), period)
                if len(indices) > 0:
                    pattern[i] = np.mean(detrended[indices])
            
            # 计算强度
            strength = self._calculate_seasonal_strength(detrended, period)
            
            return pattern, strength
            
        except Exception:
            return np.zeros(period), 0.0
    
    def _analyze_seasonality(self):
        """
        分析季节性
        """
        try:
            if self.decomposition is None:
                self.seasonal_patterns = []
                return
            
            self.seasonal_patterns = self.decomposition.seasonal_patterns
            
            logger.debug(f"检测到 {len(self.seasonal_patterns)} 个季节性模式")
            
        except Exception as e:
            logger.warning(f"季节性分析失败: {e}")
            self.seasonal_patterns = []
    
    def _analyze_trend(self) -> Optional[TrendAnalysis]:
        """
        分析趋势
        
        Returns:
            Optional[TrendAnalysis]: 趋势分析结果
        """
        try:
            if self.decomposition is None:
                return None
            
            trend = self.decomposition.trend
            values = self.processed_data.values
            
            # 趋势强度
            trend_variance = np.var(trend)
            total_variance = np.var(values)
            trend_strength = trend_variance / total_variance if total_variance > 0 else 0.0
            
            # 趋势方向
            if len(trend) >= 2:
                slope = (trend[-1] - trend[0]) / (len(trend) - 1)
                trend_direction = np.tanh(slope)  # 归一化
            else:
                slope = 0.0
                trend_direction = 0.0
            
            # 趋势类型
            if abs(slope) < np.std(values) * 0.01:
                trend_type = TrendType.STABLE
            elif slope > 0:
                trend_type = TrendType.INCREASING
            else:
                trend_type = TrendType.DECREASING
            
            # R²
            if SCIPY_AVAILABLE:
                x = np.arange(len(values))
                slope_fit, intercept, r_value, p_value, std_err = stats.linregress(x, values)
                r_squared = r_value ** 2
            else:
                r_squared = trend_strength
            
            # 其他指标
            volatility = np.std(self.decomposition.residual) / (np.mean(np.abs(values)) + 1e-8)
            seasonality_detected = len(self.seasonal_patterns) > 0
            seasonal_period = self.seasonal_patterns[0].period if seasonality_detected else None
            seasonal_strength = self.seasonal_patterns[0].strength if seasonality_detected else 0.0
            
            return TrendAnalysis(
                trend_type=trend_type,
                trend_strength=trend_strength,
                trend_direction=trend_direction,
                slope=slope,
                r_squared=r_squared,
                seasonality_detected=seasonality_detected,
                seasonal_period=seasonal_period,
                seasonal_strength=seasonal_strength,
                volatility=volatility,
                stationarity=self.stationarity_tests.get("is_stationary", True),
                autocorrelation=self._calculate_autocorrelation()
            )
            
        except Exception as e:
            logger.error(f"趋势分析失败: {e}")
            return None
    
    def _calculate_autocorrelation(self, lag: int = 1) -> float:
        """
        计算自相关性
        
        Args:
            lag: 滞后期
            
        Returns:
            float: 自相关系数
        """
        try:
            values = self.processed_data.values
            
            if len(values) <= lag:
                return 0.0
            
            y1 = values[:-lag]
            y2 = values[lag:]
            
            if SCIPY_AVAILABLE:
                correlation, _ = stats.pearsonr(y1, y2)
                return correlation if not np.isnan(correlation) else 0.0
            else:
                mean1, mean2 = np.mean(y1), np.mean(y2)
                numerator = np.sum((y1 - mean1) * (y2 - mean2))
                denominator = np.sqrt(np.sum((y1 - mean1)**2) * np.sum((y2 - mean2)**2))
                
                return numerator / denominator if denominator != 0 else 0.0
                
        except Exception:
            return 0.0
    
    def _fit_models(self) -> bool:
        """
        拟合模型
        
        Returns:
            bool: 拟合是否成功
        """
        try:
            success = True
            
            # 拟合ARIMA模型
            if self.config.auto_arima:
                arima_success = self._fit_auto_arima()
                success = success and arima_success
            
            # 拟合指数平滑模型
            exp_smooth_success = self._fit_exponential_smoothing()
            success = success and exp_smooth_success
            
            return success
            
        except Exception as e:
            logger.error(f"模型拟合失败: {e}")
            return False
    
    def _fit_auto_arima(self) -> bool:
        """
        自动拟合ARIMA模型
        
        Returns:
            bool: 拟合是否成功
        """
        try:
            # 简化的ARIMA参数选择
            values = self.processed_data.values
            
            # 确定差分阶数
            d = 0
            current_series = values.copy()
            
            for i in range(self.config.max_d):
                if self._is_stationary(current_series):
                    d = i
                    break
                current_series = np.diff(current_series)
            
            # 简单的p, q选择（基于AIC准则的简化版）
            best_aic = float('inf')
            best_params = (1, d, 1)
            
            for p in range(self.config.max_p + 1):
                for q in range(self.config.max_q + 1):
                    try:
                        aic = self._calculate_arima_aic(values, p, d, q)
                        if aic < best_aic:
                            best_aic = aic
                            best_params = (p, d, q)
                    except:
                        continue
            
            self.arima_params = {
                "order": best_params,
                "aic": best_aic,
                "fitted_values": self._fit_arima_model(values, best_params)
            }
            
            logger.debug(f"ARIMA模型拟合完成: {best_params}")
            return True
            
        except Exception as e:
            logger.warning(f"ARIMA模型拟合失败: {e}")
            return False
    
    def _is_stationary(self, series: np.ndarray) -> bool:
        """
        简单的平稳性检验
        
        Args:
            series: 时间序列
            
        Returns:
            bool: 是否平稳
        """
        try:
            if len(series) < 10:
                return True
            
            # 简单检验：比较前半部分和后半部分的均值和方差
            mid = len(series) // 2
            first_half = series[:mid]
            second_half = series[mid:]
            
            mean_diff = abs(np.mean(first_half) - np.mean(second_half))
            var_diff = abs(np.var(first_half) - np.var(second_half))
            
            # 相对差异
            mean_threshold = np.std(series) * 0.5
            var_threshold = np.var(series) * 0.5
            
            return mean_diff < mean_threshold and var_diff < var_threshold
            
        except Exception:
            return True
    
    def _calculate_arima_aic(self, values: np.ndarray, p: int, d: int, q: int) -> float:
        """
        计算ARIMA模型的AIC
        
        Args:
            values: 时间序列值
            p: AR阶数
            d: 差分阶数
            q: MA阶数
            
        Returns:
            float: AIC值
        """
        try:
            # 简化的AIC计算
            n = len(values)
            k = p + q + 1  # 参数个数
            
            # 拟合简单模型并计算残差
            fitted_values = self._fit_arima_model(values, (p, d, q))
            
            if fitted_values is None:
                return float('inf')
            
            # 计算残差
            if d > 0:
                # 对于差分序列
                diff_values = values.copy()
                for _ in range(d):
                    diff_values = np.diff(diff_values)
                residuals = diff_values[max(p, q):] - fitted_values[max(p, q):]
            else:
                residuals = values[max(p, q):] - fitted_values[max(p, q):]
            
            # 计算对数似然
            mse = np.mean(residuals ** 2)
            if mse <= 0:
                return float('inf')
            
            log_likelihood = -0.5 * len(residuals) * (np.log(2 * np.pi) + np.log(mse) + 1)
            
            # AIC = -2 * log_likelihood + 2 * k
            aic = -2 * log_likelihood + 2 * k
            
            return aic
            
        except Exception:
            return float('inf')
    
    def _fit_arima_model(self, values: np.ndarray, order: Tuple[int, int, int]) -> Optional[np.ndarray]:
        """
        拟合ARIMA模型
        
        Args:
            values: 时间序列值
            order: ARIMA阶数 (p, d, q)
            
        Returns:
            Optional[np.ndarray]: 拟合值
        """
        try:
            p, d, q = order
            
            # 差分
            diff_values = values.copy()
            for _ in range(d):
                diff_values = np.diff(diff_values)
            
            if len(diff_values) < max(p, q) + 1:
                return None
            
            # 简化的ARIMA拟合（仅AR部分）
            if p > 0:
                fitted = self._fit_ar_model(diff_values, p)
            else:
                fitted = np.full_like(diff_values, np.mean(diff_values))
            
            # 还原差分
            for _ in range(d):
                # 简化的积分过程
                integrated = np.cumsum(fitted)
                fitted = integrated + values[0]  # 加上初始值
            
            return fitted
            
        except Exception:
            return None
    
    def _fit_ar_model(self, values: np.ndarray, p: int) -> np.ndarray:
        """
        拟合AR模型
        
        Args:
            values: 时间序列值
            p: AR阶数
            
        Returns:
            np.ndarray: 拟合值
        """
        try:
            if len(values) <= p:
                return np.full_like(values, np.mean(values))
            
            # 构建设计矩阵
            X = np.zeros((len(values) - p, p))
            y = values[p:]
            
            for i in range(p):
                X[:, i] = values[p-1-i:-1-i]
            
            # 最小二乘估计
            if X.shape[0] > 0 and X.shape[1] > 0:
                try:
                    coeffs = np.linalg.lstsq(X, y, rcond=None)[0]
                except:
                    coeffs = np.zeros(p)
            else:
                coeffs = np.zeros(p)
            
            # 生成拟合值
            fitted = np.zeros_like(values)
            fitted[:p] = values[:p]  # 初始值
            
            for i in range(p, len(values)):
                fitted[i] = np.sum(coeffs * values[i-p:i][::-1])
            
            return fitted
            
        except Exception:
            return np.full_like(values, np.mean(values))
    
    def _fit_exponential_smoothing(self) -> bool:
        """
        拟合指数平滑模型
        
        Returns:
            bool: 拟合是否成功
        """
        try:
            values = self.processed_data.values
            
            # Holt-Winters指数平滑
            alpha = self.config.alpha
            beta = self.config.beta
            gamma = self.config.gamma
            
            # 初始化
            level = values[0]
            trend = 0.0
            seasonal = np.zeros(12)  # 假设12个季节
            
            fitted_values = np.zeros_like(values)
            fitted_values[0] = level
            
            # 拟合过程
            for i in range(1, len(values)):
                # 更新水平
                prev_level = level
                level = alpha * values[i] + (1 - alpha) * (level + trend)
                
                # 更新趋势
                trend = beta * (level - prev_level) + (1 - beta) * trend
                
                # 预测值
                fitted_values[i] = level + trend
            
            self.exponential_smoothing_params = {
                "alpha": alpha,
                "beta": beta,
                "gamma": gamma,
                "final_level": level,
                "final_trend": trend,
                "fitted_values": fitted_values
            }
            
            logger.debug("指数平滑模型拟合完成")
            return True
            
        except Exception as e:
            logger.warning(f"指数平滑模型拟合失败: {e}")
            return False
    
    def _validate_models(self):
        """
        模型验证
        """
        try:
            values = self.processed_data.values
            
            # 分割验证集
            split_point = int(len(values) * (1 - self.config.validation_split))
            train_values = values[:split_point]
            test_values = values[split_point:]
            
            if len(test_values) == 0:
                logger.warning("验证集为空，跳过模型验证")
                return
            
            # 计算验证指标
            metrics = {}
            
            # ARIMA验证
            if self.arima_params:
                arima_pred = self._predict_arima(len(test_values))
                if arima_pred is not None:
                    metrics["arima"] = self._calculate_validation_metrics(test_values, arima_pred)
            
            # 指数平滑验证
            if self.exponential_smoothing_params:
                exp_pred = self._predict_exponential_smoothing(len(test_values))
                if exp_pred is not None:
                    metrics["exponential_smoothing"] = self._calculate_validation_metrics(test_values, exp_pred)
            
            self.validation_metrics = metrics
            
            logger.debug(f"模型验证完成: {list(metrics.keys())}")
            
        except Exception as e:
            logger.warning(f"模型验证失败: {e}")
    
    def _calculate_validation_metrics(self, actual: np.ndarray, predicted: np.ndarray) -> Dict[str, float]:
        """
        计算验证指标
        
        Args:
            actual: 实际值
            predicted: 预测值
            
        Returns:
            Dict[str, float]: 验证指标
        """
        try:
            # 确保长度一致
            min_len = min(len(actual), len(predicted))
            actual = actual[:min_len]
            predicted = predicted[:min_len]
            
            # 计算指标
            mse = np.mean((actual - predicted) ** 2)
            mae = np.mean(np.abs(actual - predicted))
            
            # MAPE
            non_zero_mask = actual != 0
            if np.any(non_zero_mask):
                mape = np.mean(np.abs((actual[non_zero_mask] - predicted[non_zero_mask]) / actual[non_zero_mask])) * 100
            else:
                mape = 0.0
            
            # R²
            ss_res = np.sum((actual - predicted) ** 2)
            ss_tot = np.sum((actual - np.mean(actual)) ** 2)
            r2 = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0.0
            
            return {
                "mse": float(mse),
                "mae": float(mae),
                "mape": float(mape),
                "r2": float(r2),
                "rmse": float(np.sqrt(mse))
            }
            
        except Exception as e:
            logger.warning(f"计算验证指标失败: {e}")
            return {"error": str(e)}
    
    def _generate_future_timestamps(self, horizon: int) -> np.ndarray:
        """
        生成未来时间戳
        
        Args:
            horizon: 预测时间范围
            
        Returns:
            np.ndarray: 未来时间戳
        """
        try:
            timestamps = self.processed_data.timestamps
            
            if len(timestamps) < 2:
                time_step = 1.0
            else:
                time_step = np.median(np.diff(timestamps))
            
            last_timestamp = timestamps[-1]
            future_timestamps = np.array([last_timestamp + (i + 1) * time_step for i in range(horizon)])
            
            return future_timestamps
            
        except Exception as e:
            logger.error(f"生成未来时间戳失败: {e}")
            return np.arange(horizon)
    
    def _generate_time_series_predictions(self, future_timestamps: np.ndarray, 
                                        return_intervals: bool) -> List[PredictionPoint]:
        """
        生成时间序列预测
        
        Args:
            future_timestamps: 未来时间戳
            return_intervals: 是否返回置信区间
            
        Returns:
            List[PredictionPoint]: 预测点列表
        """
        predictions = []
        
        try:
            horizon = len(future_timestamps)
            
            # 获取不同模型的预测
            arima_pred = self._predict_arima(horizon) if self.arima_params else None
            exp_pred = self._predict_exponential_smoothing(horizon) if self.exponential_smoothing_params else None
            
            # 集成预测
            for i, timestamp in enumerate(future_timestamps):
                # 基础预测值（集成多个模型）
                pred_values = []
                
                if arima_pred is not None and i < len(arima_pred):
                    pred_values.append(arima_pred[i])
                
                if exp_pred is not None and i < len(exp_pred):
                    pred_values.append(exp_pred[i])
                
                if pred_values:
                    base_value = np.mean(pred_values)
                else:
                    base_value = self.processed_data.values[-1]  # 默认值
                
                # 分解预测
                trend_component = self._predict_trend_component(i)
                seasonal_component = self._predict_seasonal_component(i)
                
                # 最终预测值
                predicted_value = base_value
                
                # 置信区间
                if return_intervals:
                    confidence_lower, confidence_upper = self._calculate_prediction_intervals(base_value, i)
                else:
                    confidence_lower = confidence_upper = None
                
                # 创建预测点
                prediction_point = PredictionPoint(
                    timestamp=timestamp,
                    value=predicted_value,
                    confidence_lower=confidence_lower,
                    confidence_upper=confidence_upper
                )
                
                predictions.append(prediction_point)
            
            return predictions
            
        except Exception as e:
            logger.error(f"生成时间序列预测失败: {e}")
            return []
    
    def _predict_arima(self, horizon: int) -> Optional[np.ndarray]:
        """
        ARIMA预测
        
        Args:
            horizon: 预测时间范围
            
        Returns:
            Optional[np.ndarray]: 预测值
        """
        try:
            if not self.arima_params:
                return None
            
            values = self.processed_data.values
            p, d, q = self.arima_params["order"]
            
            # 简化的ARIMA预测
            predictions = []
            current_series = values.copy()
            
            for _ in range(horizon):
                # 简单的AR预测
                if p > 0 and len(current_series) >= p:
                    next_value = np.sum(current_series[-p:] * np.linspace(0.1, 0.9, p))
                else:
                    next_value = current_series[-1] if len(current_series) > 0 else 0.0
                
                predictions.append(next_value)
                current_series = np.append(current_series, next_value)
            
            return np.array(predictions)
            
        except Exception as e:
            logger.warning(f"ARIMA预测失败: {e}")
            return None
    
    def _predict_exponential_smoothing(self, horizon: int) -> Optional[np.ndarray]:
        """
        指数平滑预测
        
        Args:
            horizon: 预测时间范围
            
        Returns:
            Optional[np.ndarray]: 预测值
        """
        try:
            if not self.exponential_smoothing_params:
                return None
            
            level = self.exponential_smoothing_params["final_level"]
            trend = self.exponential_smoothing_params["final_trend"]
            
            predictions = []
            
            for i in range(horizon):
                # 简单的线性趋势预测
                pred_value = level + (i + 1) * trend
                predictions.append(pred_value)
            
            return np.array(predictions)
            
        except Exception as e:
            logger.warning(f"指数平滑预测失败: {e}")
            return None
    
    def _predict_trend_component(self, step: int) -> float:
        """
        预测趋势分量
        
        Args:
            step: 预测步数
            
        Returns:
            float: 趋势分量
        """
        try:
            if self.trend_analysis is None:
                return 0.0
            
            # 基于趋势斜率的简单预测
            return self.trend_analysis.slope * step
            
        except Exception:
            return 0.0
    
    def _predict_seasonal_component(self, step: int) -> float:
        """
        预测季节性分量
        
        Args:
            step: 预测步数
            
        Returns:
            float: 季节性分量
        """
        try:
            if not self.seasonal_patterns:
                return 0.0
            
            total_seasonal = 0.0
            
            for pattern in self.seasonal_patterns:
                # 根据周期计算季节性位置
                position = step % pattern.period
                seasonal_value = pattern.pattern[position] * pattern.strength
                total_seasonal += seasonal_value
            
            return total_seasonal
            
        except Exception:
            return 0.0
    
    def _calculate_prediction_intervals(self, base_value: float, step: int) -> Tuple[float, float]:
        """
        计算预测区间
        
        Args:
            base_value: 基础预测值
            step: 预测步数
            
        Returns:
            Tuple[float, float]: 置信区间下界和上界
        """
        try:
            # 基于历史残差的标准差
            if self.decomposition:
                residual_std = np.std(self.decomposition.residual)
            else:
                residual_std = np.std(self.processed_data.values) * 0.1
            
            # 置信水平对应的Z值
            if SCIPY_AVAILABLE:
                z_value = stats.norm.ppf((1 + self.config.confidence_level) / 2)
            else:
                # 常用置信水平的Z值
                z_values = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
                z_value = z_values.get(self.config.confidence_level, 1.96)
            
            # 预测误差随步数增加
            error_multiplier = np.sqrt(step + 1)
            prediction_error = residual_std * error_multiplier
            
            # 计算置信区间
            margin = z_value * prediction_error
            confidence_lower = base_value - margin
            confidence_upper = base_value + margin
            
            return confidence_lower, confidence_upper
            
        except Exception:
            # 默认区间
            margin = abs(base_value) * 0.1
            return base_value - margin, base_value + margin
    
    def _postprocess_predictions(self, predictions: List[PredictionPoint]) -> List[PredictionPoint]:
        """
        后处理预测结果
        
        Args:
            predictions: 原始预测结果
            
        Returns:
            List[PredictionPoint]: 后处理后的预测结果
        """
        try:
            if not predictions:
                return predictions
            
            # 平滑处理
            values = np.array([p.value for p in predictions])
            
            # 简单的移动平均平滑
            window_size = min(3, len(values))
            if window_size > 1:
                smoothed_values = np.convolve(values, np.ones(window_size)/window_size, mode='same')
                
                for i, prediction in enumerate(predictions):
                    prediction.value = smoothed_values[i]
            
            return predictions
            
        except Exception as e:
            logger.warning(f"预测结果后处理失败: {e}")
            return predictions
    
    def _calculate_prediction_metrics(self, predictions: List[PredictionPoint]) -> Dict[str, Any]:
        """
        计算预测指标
        
        Args:
            predictions: 预测结果
            
        Returns:
            Dict[str, Any]: 预测指标
        """
        try:
            if not predictions:
                return {}
            
            values = [p.value for p in predictions]
            
            metrics = {
                "prediction_count": len(predictions),
                "mean_prediction": float(np.mean(values)),
                "std_prediction": float(np.std(values)),
                "min_prediction": float(np.min(values)),
                "max_prediction": float(np.max(values)),
                "prediction_range": float(np.max(values) - np.min(values))
            }
            
            # 置信区间统计
            if predictions[0].confidence_lower is not None:
                lower_bounds = [p.confidence_lower for p in predictions]
                upper_bounds = [p.confidence_upper for p in predictions]
                
                metrics.update({
                    "mean_confidence_width": float(np.mean([u - l for u, l in zip(upper_bounds, lower_bounds)])),
                    "confidence_level": self.config.confidence_level
                })
            
            return metrics
            
        except Exception as e:
            logger.warning(f"计算预测指标失败: {e}")
            return {}
    
    def _get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            Dict[str, Any]: 模型信息
        """
        try:
            info = {
                "model_type": "TimeSeriesPredictor",
                "is_fitted": self.is_fitted,
                "data_points": len(self.processed_data.values) if self.processed_data else 0,
                "config": {
                    "prediction_horizon": self.config.prediction_horizon,
                    "confidence_level": self.config.confidence_level,
                    "seasonality_type": self.config.seasonality_type.value,
                    "trend_component": self.config.trend_component.value
                }
            }
            
            # ARIMA信息
            if self.arima_params:
                info["arima"] = {
                    "order": self.arima_params["order"],
                    "aic": self.arima_params["aic"]
                }
            
            # 指数平滑信息
            if self.exponential_smoothing_params:
                info["exponential_smoothing"] = {
                    "alpha": self.exponential_smoothing_params["alpha"],
                    "beta": self.exponential_smoothing_params["beta"],
                    "gamma": self.exponential_smoothing_params["gamma"]
                }
            
            # 季节性信息
            if self.seasonal_patterns:
                info["seasonality"] = [
                    {
                        "period": p.period,
                        "strength": p.strength,
                        "type": p.type.value
                    }
                    for p in self.seasonal_patterns
                ]
            
            # 验证指标
            if self.validation_metrics:
                info["validation_metrics"] = self.validation_metrics
            
            return info
            
        except Exception as e:
            logger.warning(f"获取模型信息失败: {e}")
            return {"error": str(e)}