#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
趋势预测器
实现时间序列趋势分析和预测功能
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
    from scipy.signal import savgol_filter
    from sklearn.linear_model import LinearRegression
    from sklearn.preprocessing import PolynomialFeatures
    from sklearn.metrics import mean_squared_error, mean_absolute_error
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    logger.warning("科学计算库不可用，将使用基础实现")


class TrendType(Enum):
    """趋势类型"""
    INCREASING = "increasing"  # 上升趋势
    DECREASING = "decreasing"  # 下降趋势
    STABLE = "stable"         # 稳定趋势
    VOLATILE = "volatile"     # 波动趋势
    SEASONAL = "seasonal"     # 季节性趋势
    CYCLICAL = "cyclical"     # 周期性趋势
    UNKNOWN = "unknown"       # 未知趋势


class PredictionMethod(Enum):
    """预测方法"""
    LINEAR = "linear"                    # 线性回归
    POLYNOMIAL = "polynomial"            # 多项式回归
    EXPONENTIAL = "exponential"          # 指数平滑
    MOVING_AVERAGE = "moving_average"    # 移动平均
    WEIGHTED_AVERAGE = "weighted_average" # 加权移动平均
    SEASONAL_DECOMPOSE = "seasonal_decompose" # 季节性分解
    AUTO = "auto"                       # 自动选择


@dataclass
class PredictionConfig:
    """预测配置"""
    method: PredictionMethod = PredictionMethod.AUTO
    prediction_horizon: int = 24  # 预测时间范围
    confidence_level: float = 0.95  # 置信水平
    window_size: int = 10  # 窗口大小
    polynomial_degree: int = 2  # 多项式度数
    smoothing_factor: float = 0.3  # 平滑因子
    enable_seasonality: bool = True  # 启用季节性检测
    enable_trend: bool = True  # 启用趋势检测
    seasonal_period: Optional[int] = None  # 季节性周期
    min_data_points: int = 10  # 最小数据点数
    outlier_threshold: float = 3.0  # 异常值阈值
    auto_optimize: bool = True  # 自动优化参数


@dataclass
class PredictionPoint:
    """预测点"""
    timestamp: float
    value: float
    confidence_lower: float
    confidence_upper: float
    trend_component: float
    seasonal_component: float
    residual: float


@dataclass
class TrendAnalysis:
    """趋势分析结果"""
    trend_type: TrendType
    trend_strength: float  # 趋势强度 (0-1)
    trend_direction: float  # 趋势方向 (-1到1)
    slope: float  # 斜率
    r_squared: float  # 拟合优度
    seasonality_detected: bool
    seasonal_period: Optional[int]
    seasonal_strength: float
    volatility: float  # 波动性
    stationarity: bool  # 平稳性
    autocorrelation: float  # 自相关性


@dataclass
class PredictionResult:
    """预测结果"""
    predictions: List[PredictionPoint]
    trend_analysis: TrendAnalysis
    method_used: PredictionMethod
    accuracy_metrics: Dict[str, float]
    confidence_level: float
    prediction_horizon: int
    timestamp: float
    model_info: Dict[str, Any]
    warnings: List[str]
    recommendations: List[str]


class TrendPredictor:
    """
    趋势预测器
    实现多种时间序列预测算法和趋势分析
    """
    
    def __init__(self, config: PredictionConfig):
        """
        初始化趋势预测器
        
        Args:
            config: 预测配置
        """
        self.config = config
        self.is_fitted = False
        
        # 训练数据
        self.training_data = None
        self.timestamps = None
        self.values = None
        
        # 模型组件
        self.trend_model = None
        self.seasonal_model = None
        self.residual_model = None
        
        # 分析结果
        self.trend_analysis = None
        self.decomposition = None
        
        # 性能统计
        self.prediction_history = []
        self.accuracy_history = []
        
        logger.info(f"趋势预测器初始化完成，方法: {config.method.value}")
    
    def fit(self, data: Union[np.ndarray, pd.DataFrame, List]) -> bool:
        """
        训练预测模型
        
        Args:
            data: 时间序列数据
            
        Returns:
            bool: 训练是否成功
        """
        try:
            # 数据预处理
            self.timestamps, self.values = self._prepare_data(data)
            
            if len(self.values) < self.config.min_data_points:
                logger.error(f"数据点不足: {len(self.values)} < {self.config.min_data_points}")
                return False
            
            logger.info(f"开始训练预测模型，数据点数: {len(self.values)}")
            
            # 数据清洗
            self._clean_data()
            
            # 趋势分析
            self.trend_analysis = self._analyze_trend()
            
            # 时间序列分解
            if self.config.enable_seasonality or self.config.enable_trend:
                self._decompose_series()
            
            # 选择和训练模型
            method = self._select_method() if self.config.method == PredictionMethod.AUTO else self.config.method
            success = self._fit_model(method)
            
            if success:
                self.is_fitted = True
                logger.info(f"模型训练成功，使用方法: {method.value}")
            else:
                logger.error("模型训练失败")
            
            return success
            
        except Exception as e:
            logger.error(f"训练预测模型失败: {e}")
            return False
    
    def predict(self, horizon: Optional[int] = None) -> PredictionResult:
        """
        进行预测
        
        Args:
            horizon: 预测时间范围
            
        Returns:
            PredictionResult: 预测结果
        """
        try:
            if not self.is_fitted:
                raise ValueError("模型未训练")
            
            horizon = horizon or self.config.prediction_horizon
            
            logger.info(f"开始预测，时间范围: {horizon}")
            
            # 生成预测时间点
            last_timestamp = self.timestamps[-1]
            time_step = self._estimate_time_step()
            future_timestamps = [last_timestamp + (i + 1) * time_step for i in range(horizon)]
            
            # 执行预测
            predictions = self._generate_predictions(future_timestamps)
            
            # 计算准确性指标
            accuracy_metrics = self._calculate_accuracy_metrics()
            
            # 生成警告和建议
            warnings, recommendations = self._generate_insights(predictions)
            
            # 创建结果
            result = PredictionResult(
                predictions=predictions,
                trend_analysis=self.trend_analysis,
                method_used=self.config.method,
                accuracy_metrics=accuracy_metrics,
                confidence_level=self.config.confidence_level,
                prediction_horizon=horizon,
                timestamp=time.time(),
                model_info=self._get_model_info(),
                warnings=warnings,
                recommendations=recommendations
            )
            
            # 记录预测历史
            self._record_prediction(result)
            
            logger.info(f"预测完成，生成 {len(predictions)} 个预测点")
            return result
            
        except Exception as e:
            logger.error(f"预测失败: {e}")
            return self._create_empty_result(str(e))
    
    def _prepare_data(self, data: Union[np.ndarray, pd.DataFrame, List]) -> Tuple[np.ndarray, np.ndarray]:
        """
        准备数据
        
        Args:
            data: 输入数据
            
        Returns:
            Tuple[np.ndarray, np.ndarray]: 时间戳和数值
        """
        if isinstance(data, pd.DataFrame):
            if len(data.columns) >= 2:
                timestamps = pd.to_datetime(data.iloc[:, 0]).astype(np.int64) // 10**9
                values = data.iloc[:, 1].astype(float)
            else:
                timestamps = np.arange(len(data))
                values = data.iloc[:, 0].astype(float)
        elif isinstance(data, np.ndarray):
            if data.ndim == 2 and data.shape[1] >= 2:
                timestamps = data[:, 0]
                values = data[:, 1]
            else:
                timestamps = np.arange(len(data))
                values = data.flatten()
        elif isinstance(data, list):
            if len(data) > 0 and isinstance(data[0], (list, tuple)) and len(data[0]) >= 2:
                timestamps = np.array([item[0] for item in data])
                values = np.array([item[1] for item in data])
            else:
                timestamps = np.arange(len(data))
                values = np.array(data)
        else:
            raise ValueError(f"不支持的数据类型: {type(data)}")
        
        return timestamps.astype(float), values.astype(float)
    
    def _clean_data(self):
        """
        数据清洗
        """
        try:
            # 处理缺失值
            mask = ~(np.isnan(self.values) | np.isinf(self.values))
            self.timestamps = self.timestamps[mask]
            self.values = self.values[mask]
            
            # 处理异常值
            if self.config.outlier_threshold > 0:
                z_scores = np.abs(stats.zscore(self.values)) if SCIPY_AVAILABLE else np.abs((self.values - np.mean(self.values)) / np.std(self.values))
                outlier_mask = z_scores < self.config.outlier_threshold
                
                outlier_count = np.sum(~outlier_mask)
                if outlier_count > 0:
                    logger.info(f"检测到 {outlier_count} 个异常值")
                    
                    # 保留大部分数据
                    if outlier_count < len(self.values) * 0.1:  # 异常值少于10%
                        self.timestamps = self.timestamps[outlier_mask]
                        self.values = self.values[outlier_mask]
            
            # 排序
            sort_indices = np.argsort(self.timestamps)
            self.timestamps = self.timestamps[sort_indices]
            self.values = self.values[sort_indices]
            
            logger.debug(f"数据清洗完成，剩余数据点: {len(self.values)}")
            
        except Exception as e:
            logger.warning(f"数据清洗失败: {e}")
    
    def _analyze_trend(self) -> TrendAnalysis:
        """
        分析趋势
        
        Returns:
            TrendAnalysis: 趋势分析结果
        """
        try:
            # 线性趋势分析
            if SCIPY_AVAILABLE:
                slope, intercept, r_value, p_value, std_err = stats.linregress(self.timestamps, self.values)
                r_squared = r_value ** 2
            else:
                # 简单线性回归
                n = len(self.timestamps)
                x_mean = np.mean(self.timestamps)
                y_mean = np.mean(self.values)
                
                numerator = np.sum((self.timestamps - x_mean) * (self.values - y_mean))
                denominator = np.sum((self.timestamps - x_mean) ** 2)
                
                slope = numerator / denominator if denominator != 0 else 0
                intercept = y_mean - slope * x_mean
                
                # 计算R²
                y_pred = slope * self.timestamps + intercept
                ss_res = np.sum((self.values - y_pred) ** 2)
                ss_tot = np.sum((self.values - y_mean) ** 2)
                r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
            
            # 趋势类型判断
            trend_type = self._classify_trend(slope, r_squared)
            
            # 趋势强度
            trend_strength = min(abs(r_squared), 1.0)
            
            # 趋势方向
            trend_direction = np.tanh(slope * 1000)  # 归一化到[-1, 1]
            
            # 季节性检测
            seasonality_detected, seasonal_period, seasonal_strength = self._detect_seasonality()
            
            # 波动性计算
            volatility = np.std(self.values) / (np.mean(np.abs(self.values)) + 1e-8)
            
            # 平稳性检测
            stationarity = self._test_stationarity()
            
            # 自相关性
            autocorrelation = self._calculate_autocorrelation()
            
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
                stationarity=stationarity,
                autocorrelation=autocorrelation
            )
            
        except Exception as e:
            logger.error(f"趋势分析失败: {e}")
            return self._create_default_trend_analysis()
    
    def _classify_trend(self, slope: float, r_squared: float) -> TrendType:
        """
        分类趋势类型
        
        Args:
            slope: 斜率
            r_squared: 拟合优度
            
        Returns:
            TrendType: 趋势类型
        """
        # 阈值设定
        slope_threshold = np.std(self.values) / (np.max(self.timestamps) - np.min(self.timestamps)) * 0.1
        r_squared_threshold = 0.3
        volatility_threshold = 0.5
        
        volatility = np.std(self.values) / (np.mean(np.abs(self.values)) + 1e-8)
        
        if volatility > volatility_threshold:
            return TrendType.VOLATILE
        elif r_squared < r_squared_threshold:
            return TrendType.STABLE
        elif slope > slope_threshold:
            return TrendType.INCREASING
        elif slope < -slope_threshold:
            return TrendType.DECREASING
        else:
            return TrendType.STABLE
    
    def _detect_seasonality(self) -> Tuple[bool, Optional[int], float]:
        """
        检测季节性
        
        Returns:
            Tuple[bool, Optional[int], float]: 是否有季节性、周期、强度
        """
        try:
            if len(self.values) < 20:  # 数据太少无法检测季节性
                return False, None, 0.0
            
            # 尝试不同的周期长度
            max_period = min(len(self.values) // 3, 50)
            periods_to_test = range(2, max_period + 1)
            
            best_period = None
            best_strength = 0.0
            
            for period in periods_to_test:
                try:
                    # 计算周期性强度
                    strength = self._calculate_seasonal_strength(period)
                    
                    if strength > best_strength:
                        best_strength = strength
                        best_period = period
                        
                except Exception:
                    continue
            
            # 判断是否有显著的季节性
            seasonality_detected = best_strength > 0.3 and best_period is not None
            
            return seasonality_detected, best_period, best_strength
            
        except Exception as e:
            logger.warning(f"季节性检测失败: {e}")
            return False, None, 0.0
    
    def _calculate_seasonal_strength(self, period: int) -> float:
        """
        计算季节性强度
        
        Args:
            period: 周期长度
            
        Returns:
            float: 季节性强度
        """
        try:
            if len(self.values) < period * 2:
                return 0.0
            
            # 将数据重塑为周期矩阵
            n_complete_cycles = len(self.values) // period
            reshaped_data = self.values[:n_complete_cycles * period].reshape(n_complete_cycles, period)
            
            # 计算每个位置的平均值和标准差
            seasonal_means = np.mean(reshaped_data, axis=0)
            overall_mean = np.mean(self.values)
            
            # 季节性强度 = 季节性变异 / 总变异
            seasonal_variance = np.var(seasonal_means)
            total_variance = np.var(self.values)
            
            if total_variance == 0:
                return 0.0
            
            strength = seasonal_variance / total_variance
            return min(strength, 1.0)
            
        except Exception:
            return 0.0
    
    def _test_stationarity(self) -> bool:
        """
        测试平稳性
        
        Returns:
            bool: 是否平稳
        """
        try:
            # 简单的平稳性测试：检查均值和方差的稳定性
            n = len(self.values)
            if n < 20:
                return True  # 数据太少，假设平稳
            
            # 分割数据为两部分
            mid = n // 2
            first_half = self.values[:mid]
            second_half = self.values[mid:]
            
            # 比较均值和方差
            mean_diff = abs(np.mean(first_half) - np.mean(second_half))
            var_diff = abs(np.var(first_half) - np.var(second_half))
            
            # 相对差异
            mean_threshold = np.std(self.values) * 0.5
            var_threshold = np.var(self.values) * 0.5
            
            return mean_diff < mean_threshold and var_diff < var_threshold
            
        except Exception:
            return True  # 默认假设平稳
    
    def _calculate_autocorrelation(self, lag: int = 1) -> float:
        """
        计算自相关性
        
        Args:
            lag: 滞后期
            
        Returns:
            float: 自相关系数
        """
        try:
            if len(self.values) <= lag:
                return 0.0
            
            # 计算滞后自相关
            y1 = self.values[:-lag]
            y2 = self.values[lag:]
            
            if SCIPY_AVAILABLE:
                correlation, _ = stats.pearsonr(y1, y2)
                return correlation if not np.isnan(correlation) else 0.0
            else:
                # 手动计算相关系数
                mean1, mean2 = np.mean(y1), np.mean(y2)
                numerator = np.sum((y1 - mean1) * (y2 - mean2))
                denominator = np.sqrt(np.sum((y1 - mean1)**2) * np.sum((y2 - mean2)**2))
                
                return numerator / denominator if denominator != 0 else 0.0
                
        except Exception:
            return 0.0
    
    def _decompose_series(self):
        """
        时间序列分解
        """
        try:
            # 简单的分解方法
            trend_component = self._extract_trend()
            seasonal_component = self._extract_seasonal()
            residual_component = self.values - trend_component - seasonal_component
            
            self.decomposition = {
                "trend": trend_component,
                "seasonal": seasonal_component,
                "residual": residual_component
            }
            
            logger.debug("时间序列分解完成")
            
        except Exception as e:
            logger.warning(f"时间序列分解失败: {e}")
            self.decomposition = None
    
    def _extract_trend(self) -> np.ndarray:
        """
        提取趋势分量
        
        Returns:
            np.ndarray: 趋势分量
        """
        try:
            # 使用移动平均提取趋势
            window_size = min(self.config.window_size, len(self.values) // 3)
            if window_size < 3:
                window_size = 3
            
            # 简单移动平均
            trend = np.convolve(self.values, np.ones(window_size)/window_size, mode='same')
            
            # 处理边界
            for i in range(window_size//2):
                trend[i] = np.mean(self.values[:i+window_size//2+1])
                trend[-(i+1)] = np.mean(self.values[-(i+window_size//2+1):])
            
            return trend
            
        except Exception:
            # 如果失败，返回线性趋势
            slope = (self.values[-1] - self.values[0]) / (len(self.values) - 1)
            return self.values[0] + slope * np.arange(len(self.values))
    
    def _extract_seasonal(self) -> np.ndarray:
        """
        提取季节性分量
        
        Returns:
            np.ndarray: 季节性分量
        """
        try:
            if not self.trend_analysis.seasonality_detected:
                return np.zeros(len(self.values))
            
            period = self.trend_analysis.seasonal_period
            if period is None or period <= 1:
                return np.zeros(len(self.values))
            
            # 去除趋势后的数据
            detrended = self.values - self.decomposition.get("trend", np.zeros(len(self.values)))
            
            # 计算季节性模式
            seasonal_pattern = np.zeros(period)
            for i in range(period):
                indices = np.arange(i, len(detrended), period)
                if len(indices) > 0:
                    seasonal_pattern[i] = np.mean(detrended[indices])
            
            # 扩展到整个序列
            seasonal = np.tile(seasonal_pattern, len(self.values) // period + 1)[:len(self.values)]
            
            return seasonal
            
        except Exception:
            return np.zeros(len(self.values))
    
    def _select_method(self) -> PredictionMethod:
        """
        自动选择预测方法
        
        Returns:
            PredictionMethod: 选择的方法
        """
        try:
            # 基于数据特征选择方法
            if self.trend_analysis.seasonality_detected:
                return PredictionMethod.SEASONAL_DECOMPOSE
            elif self.trend_analysis.trend_strength > 0.7:
                if self.trend_analysis.r_squared > 0.8:
                    return PredictionMethod.LINEAR
                else:
                    return PredictionMethod.POLYNOMIAL
            elif self.trend_analysis.volatility > 0.5:
                return PredictionMethod.EXPONENTIAL
            else:
                return PredictionMethod.MOVING_AVERAGE
                
        except Exception:
            return PredictionMethod.LINEAR  # 默认方法
    
    def _fit_model(self, method: PredictionMethod) -> bool:
        """
        训练模型
        
        Args:
            method: 预测方法
            
        Returns:
            bool: 训练是否成功
        """
        try:
            if method == PredictionMethod.LINEAR:
                return self._fit_linear_model()
            elif method == PredictionMethod.POLYNOMIAL:
                return self._fit_polynomial_model()
            elif method == PredictionMethod.EXPONENTIAL:
                return self._fit_exponential_model()
            elif method == PredictionMethod.MOVING_AVERAGE:
                return self._fit_moving_average_model()
            elif method == PredictionMethod.WEIGHTED_AVERAGE:
                return self._fit_weighted_average_model()
            elif method == PredictionMethod.SEASONAL_DECOMPOSE:
                return self._fit_seasonal_model()
            else:
                logger.warning(f"不支持的预测方法: {method.value}")
                return False
                
        except Exception as e:
            logger.error(f"训练模型失败: {e}")
            return False
    
    def _fit_linear_model(self) -> bool:
        """
        训练线性模型
        
        Returns:
            bool: 训练是否成功
        """
        try:
            if SCIPY_AVAILABLE:
                from sklearn.linear_model import LinearRegression
                self.trend_model = LinearRegression()
                X = self.timestamps.reshape(-1, 1)
                self.trend_model.fit(X, self.values)
            else:
                # 简单线性回归
                n = len(self.timestamps)
                x_mean = np.mean(self.timestamps)
                y_mean = np.mean(self.values)
                
                numerator = np.sum((self.timestamps - x_mean) * (self.values - y_mean))
                denominator = np.sum((self.timestamps - x_mean) ** 2)
                
                slope = numerator / denominator if denominator != 0 else 0
                intercept = y_mean - slope * x_mean
                
                self.trend_model = {"slope": slope, "intercept": intercept}
            
            return True
            
        except Exception as e:
            logger.error(f"线性模型训练失败: {e}")
            return False
    
    def _fit_polynomial_model(self) -> bool:
        """
        训练多项式模型
        
        Returns:
            bool: 训练是否成功
        """
        try:
            degree = min(self.config.polynomial_degree, len(self.values) // 3)
            
            if SCIPY_AVAILABLE:
                from sklearn.preprocessing import PolynomialFeatures
                from sklearn.linear_model import LinearRegression
                from sklearn.pipeline import Pipeline
                
                self.trend_model = Pipeline([
                    ('poly', PolynomialFeatures(degree=degree)),
                    ('linear', LinearRegression())
                ])
                
                X = self.timestamps.reshape(-1, 1)
                self.trend_model.fit(X, self.values)
            else:
                # 简单多项式拟合
                coeffs = np.polyfit(self.timestamps, self.values, degree)
                self.trend_model = {"coefficients": coeffs, "degree": degree}
            
            return True
            
        except Exception as e:
            logger.error(f"多项式模型训练失败: {e}")
            return False
    
    def _fit_exponential_model(self) -> bool:
        """
        训练指数平滑模型
        
        Returns:
            bool: 训练是否成功
        """
        try:
            alpha = self.config.smoothing_factor
            
            # 简单指数平滑
            smoothed = np.zeros(len(self.values))
            smoothed[0] = self.values[0]
            
            for i in range(1, len(self.values)):
                smoothed[i] = alpha * self.values[i] + (1 - alpha) * smoothed[i-1]
            
            self.trend_model = {
                "type": "exponential",
                "alpha": alpha,
                "last_value": smoothed[-1],
                "last_raw_value": self.values[-1]
            }
            
            return True
            
        except Exception as e:
            logger.error(f"指数平滑模型训练失败: {e}")
            return False
    
    def _fit_moving_average_model(self) -> bool:
        """
        训练移动平均模型
        
        Returns:
            bool: 训练是否成功
        """
        try:
            window_size = min(self.config.window_size, len(self.values))
            
            # 计算移动平均
            recent_values = self.values[-window_size:]
            
            self.trend_model = {
                "type": "moving_average",
                "window_size": window_size,
                "recent_values": recent_values,
                "mean": np.mean(recent_values)
            }
            
            return True
            
        except Exception as e:
            logger.error(f"移动平均模型训练失败: {e}")
            return False
    
    def _fit_weighted_average_model(self) -> bool:
        """
        训练加权移动平均模型
        
        Returns:
            bool: 训练是否成功
        """
        try:
            window_size = min(self.config.window_size, len(self.values))
            recent_values = self.values[-window_size:]
            
            # 线性递减权重
            weights = np.linspace(1, window_size, window_size)
            weights = weights / np.sum(weights)
            
            weighted_mean = np.sum(recent_values * weights)
            
            self.trend_model = {
                "type": "weighted_average",
                "window_size": window_size,
                "recent_values": recent_values,
                "weights": weights,
                "weighted_mean": weighted_mean
            }
            
            return True
            
        except Exception as e:
            logger.error(f"加权移动平均模型训练失败: {e}")
            return False
    
    def _fit_seasonal_model(self) -> bool:
        """
        训练季节性模型
        
        Returns:
            bool: 训练是否成功
        """
        try:
            if self.decomposition is None:
                self._decompose_series()
            
            if self.decomposition is None:
                return False
            
            self.trend_model = {
                "type": "seasonal",
                "decomposition": self.decomposition,
                "seasonal_period": self.trend_analysis.seasonal_period
            }
            
            return True
            
        except Exception as e:
            logger.error(f"季节性模型训练失败: {e}")
            return False
    
    def _generate_predictions(self, future_timestamps: List[float]) -> List[PredictionPoint]:
        """
        生成预测
        
        Args:
            future_timestamps: 未来时间戳
            
        Returns:
            List[PredictionPoint]: 预测点列表
        """
        predictions = []
        
        for timestamp in future_timestamps:
            try:
                # 基础预测值
                base_value = self._predict_single_point(timestamp)
                
                # 趋势分量
                trend_component = self._predict_trend_component(timestamp)
                
                # 季节性分量
                seasonal_component = self._predict_seasonal_component(timestamp)
                
                # 最终预测值
                predicted_value = base_value
                
                # 置信区间
                confidence_interval = self._calculate_confidence_interval(timestamp, predicted_value)
                
                # 残差（预测时为0）
                residual = 0.0
                
                prediction = PredictionPoint(
                    timestamp=timestamp,
                    value=predicted_value,
                    confidence_lower=confidence_interval[0],
                    confidence_upper=confidence_interval[1],
                    trend_component=trend_component,
                    seasonal_component=seasonal_component,
                    residual=residual
                )
                
                predictions.append(prediction)
                
            except Exception as e:
                logger.warning(f"预测时间点 {timestamp} 失败: {e}")
                continue
        
        return predictions
    
    def _predict_single_point(self, timestamp: float) -> float:
        """
        预测单个点
        
        Args:
            timestamp: 时间戳
            
        Returns:
            float: 预测值
        """
        try:
            model_type = self.trend_model.get("type", "unknown")
            
            if hasattr(self.trend_model, 'predict'):  # sklearn模型
                return float(self.trend_model.predict([[timestamp]])[0])
            elif model_type == "exponential":
                # 指数平滑预测
                return self.trend_model["last_value"]
            elif model_type == "moving_average":
                # 移动平均预测
                return self.trend_model["mean"]
            elif model_type == "weighted_average":
                # 加权移动平均预测
                return self.trend_model["weighted_mean"]
            elif model_type == "seasonal":
                # 季节性预测
                return self._predict_seasonal_point(timestamp)
            elif "slope" in self.trend_model:  # 简单线性模型
                return self.trend_model["slope"] * timestamp + self.trend_model["intercept"]
            elif "coefficients" in self.trend_model:  # 简单多项式模型
                return np.polyval(self.trend_model["coefficients"], timestamp)
            else:
                # 默认：返回最后一个值
                return self.values[-1]
                
        except Exception as e:
            logger.warning(f"预测单点失败: {e}")
            return self.values[-1] if len(self.values) > 0 else 0.0
    
    def _predict_seasonal_point(self, timestamp: float) -> float:
        """
        预测季节性点
        
        Args:
            timestamp: 时间戳
            
        Returns:
            float: 预测值
        """
        try:
            decomposition = self.trend_model["decomposition"]
            period = self.trend_model["seasonal_period"]
            
            if period is None or period <= 1:
                return self.values[-1]
            
            # 计算在周期中的位置
            time_step = self._estimate_time_step()
            steps_from_start = int((timestamp - self.timestamps[0]) / time_step)
            seasonal_index = steps_from_start % period
            
            # 获取季节性分量
            if seasonal_index < len(decomposition["seasonal"]):
                seasonal_component = decomposition["seasonal"][seasonal_index]
            else:
                seasonal_component = 0.0
            
            # 获取趋势分量（线性外推）
            trend_values = decomposition["trend"]
            if len(trend_values) >= 2:
                trend_slope = (trend_values[-1] - trend_values[-2]) / time_step
                steps_ahead = (timestamp - self.timestamps[-1]) / time_step
                trend_component = trend_values[-1] + trend_slope * steps_ahead
            else:
                trend_component = self.values[-1]
            
            return trend_component + seasonal_component
            
        except Exception as e:
            logger.warning(f"季节性预测失败: {e}")
            return self.values[-1]
    
    def _predict_trend_component(self, timestamp: float) -> float:
        """
        预测趋势分量
        
        Args:
            timestamp: 时间戳
            
        Returns:
            float: 趋势分量
        """
        try:
            if self.decomposition is not None:
                # 使用分解的趋势分量
                trend_values = self.decomposition["trend"]
                if len(trend_values) >= 2:
                    time_step = self._estimate_time_step()
                    trend_slope = (trend_values[-1] - trend_values[-2]) / time_step
                    steps_ahead = (timestamp - self.timestamps[-1]) / time_step
                    return trend_values[-1] + trend_slope * steps_ahead
            
            # 使用线性趋势
            return self.trend_analysis.slope * timestamp
            
        except Exception:
            return 0.0
    
    def _predict_seasonal_component(self, timestamp: float) -> float:
        """
        预测季节性分量
        
        Args:
            timestamp: 时间戳
            
        Returns:
            float: 季节性分量
        """
        try:
            if not self.trend_analysis.seasonality_detected:
                return 0.0
            
            period = self.trend_analysis.seasonal_period
            if period is None or period <= 1:
                return 0.0
            
            if self.decomposition is not None:
                seasonal_values = self.decomposition["seasonal"]
                time_step = self._estimate_time_step()
                steps_from_start = int((timestamp - self.timestamps[0]) / time_step)
                seasonal_index = steps_from_start % period
                
                if seasonal_index < len(seasonal_values):
                    return seasonal_values[seasonal_index]
            
            return 0.0
            
        except Exception:
            return 0.0
    
    def _calculate_confidence_interval(self, timestamp: float, predicted_value: float) -> Tuple[float, float]:
        """
        计算置信区间
        
        Args:
            timestamp: 时间戳
            predicted_value: 预测值
            
        Returns:
            Tuple[float, float]: 置信区间下界和上界
        """
        try:
            # 计算预测误差的标准差
            if len(self.values) > 1:
                residuals = self._calculate_residuals()
                std_error = np.std(residuals)
            else:
                std_error = np.std(self.values) * 0.1
            
            # 置信水平对应的z值
            confidence_level = self.config.confidence_level
            if SCIPY_AVAILABLE:
                z_value = stats.norm.ppf((1 + confidence_level) / 2)
            else:
                # 近似z值
                z_values = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
                z_value = z_values.get(confidence_level, 1.96)
            
            # 计算置信区间
            margin_of_error = z_value * std_error
            
            lower_bound = predicted_value - margin_of_error
            upper_bound = predicted_value + margin_of_error
            
            return lower_bound, upper_bound
            
        except Exception as e:
            logger.warning(f"计算置信区间失败: {e}")
            # 默认使用数据标准差的一定比例
            std_dev = np.std(self.values) if len(self.values) > 1 else abs(predicted_value) * 0.1
            margin = std_dev * 0.5
            return predicted_value - margin, predicted_value + margin
    
    def _calculate_residuals(self) -> np.ndarray:
        """
        计算残差
        
        Returns:
            np.ndarray: 残差数组
        """
        try:
            predicted_values = []
            
            for timestamp in self.timestamps:
                predicted = self._predict_single_point(timestamp)
                predicted_values.append(predicted)
            
            predicted_values = np.array(predicted_values)
            residuals = self.values - predicted_values
            
            return residuals
            
        except Exception:
            # 如果计算失败，返回零残差
            return np.zeros(len(self.values))
    
    def _estimate_time_step(self) -> float:
        """
        估计时间步长
        
        Returns:
            float: 时间步长
        """
        if len(self.timestamps) < 2:
            return 1.0
        
        # 计算相邻时间戳的差值
        time_diffs = np.diff(self.timestamps)
        
        # 使用中位数作为典型时间步长
        return np.median(time_diffs)
    
    def _calculate_accuracy_metrics(self) -> Dict[str, float]:
        """
        计算准确性指标
        
        Returns:
            Dict[str, float]: 准确性指标
        """
        try:
            if len(self.values) < 2:
                return {"mse": 0.0, "mae": 0.0, "mape": 0.0, "r2": 0.0}
            
            # 计算残差
            residuals = self._calculate_residuals()
            
            # MSE (均方误差)
            mse = np.mean(residuals ** 2)
            
            # MAE (平均绝对误差)
            mae = np.mean(np.abs(residuals))
            
            # MAPE (平均绝对百分比误差)
            non_zero_mask = self.values != 0
            if np.any(non_zero_mask):
                mape = np.mean(np.abs(residuals[non_zero_mask] / self.values[non_zero_mask])) * 100
            else:
                mape = 0.0
            
            # R² (决定系数)
            r2 = self.trend_analysis.r_squared if self.trend_analysis else 0.0
            
            return {
                "mse": float(mse),
                "mae": float(mae),
                "mape": float(mape),
                "r2": float(r2),
                "rmse": float(np.sqrt(mse))
            }
            
        except Exception as e:
            logger.warning(f"计算准确性指标失败: {e}")
            return {"mse": 0.0, "mae": 0.0, "mape": 0.0, "r2": 0.0, "rmse": 0.0}
    
    def _generate_insights(self, predictions: List[PredictionPoint]) -> Tuple[List[str], List[str]]:
        """
        生成洞察和建议
        
        Args:
            predictions: 预测结果
            
        Returns:
            Tuple[List[str], List[str]]: 警告和建议
        """
        warnings = []
        recommendations = []
        
        try:
            # 数据质量警告
            if len(self.values) < self.config.min_data_points * 2:
                warnings.append(f"训练数据较少({len(self.values)}个点)，预测可能不够准确")
            
            # 趋势分析警告
            if self.trend_analysis.r_squared < 0.5:
                warnings.append(f"数据拟合度较低(R²={self.trend_analysis.r_squared:.3f})，预测不确定性较高")
            
            if self.trend_analysis.volatility > 0.7:
                warnings.append("数据波动性较大，预测结果可能存在较大偏差")
            
            # 预测范围警告
            if len(predictions) > len(self.values):
                warnings.append("预测时间范围超过训练数据长度，远期预测准确性可能下降")
            
            # 建议生成
            if self.trend_analysis.trend_type == TrendType.INCREASING:
                recommendations.append("检测到上升趋势，建议关注峰值预警")
            elif self.trend_analysis.trend_type == TrendType.DECREASING:
                recommendations.append("检测到下降趋势，建议关注低值预警")
            elif self.trend_analysis.trend_type == TrendType.VOLATILE:
                recommendations.append("数据波动较大，建议增加监控频率")
            
            if self.trend_analysis.seasonality_detected:
                recommendations.append(f"检测到周期性模式(周期={self.trend_analysis.seasonal_period})，建议基于周期制定策略")
            
            # 数据改进建议
            if len(self.values) < 50:
                recommendations.append("建议收集更多历史数据以提高预测准确性")
            
            if not self.trend_analysis.stationarity:
                recommendations.append("数据非平稳，建议进行差分或变换处理")
            
        except Exception as e:
            logger.warning(f"生成洞察失败: {e}")
            warnings.append("洞察生成过程中出现错误")
        
        return warnings, recommendations
    
    def _get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            Dict[str, Any]: 模型信息
        """
        try:
            info = {
                "method": self.config.method.value,
                "is_fitted": self.is_fitted,
                "data_points": len(self.values) if self.values is not None else 0,
                "time_range": {
                    "start": float(self.timestamps[0]) if len(self.timestamps) > 0 else 0,
                    "end": float(self.timestamps[-1]) if len(self.timestamps) > 0 else 0,
                    "duration": float(self.timestamps[-1] - self.timestamps[0]) if len(self.timestamps) > 1 else 0
                },
                "config": {
                    "prediction_horizon": self.config.prediction_horizon,
                    "confidence_level": self.config.confidence_level,
                    "window_size": self.config.window_size
                }
            }
            
            if self.trend_analysis:
                info["trend_analysis"] = {
                    "trend_type": self.trend_analysis.trend_type.value,
                    "trend_strength": self.trend_analysis.trend_strength,
                    "seasonality_detected": self.trend_analysis.seasonality_detected,
                    "seasonal_period": self.trend_analysis.seasonal_period,
                    "volatility": self.trend_analysis.volatility
                }
            
            return info
            
        except Exception as e:
            logger.warning(f"获取模型信息失败: {e}")
            return {"error": str(e)}
    
    def _record_prediction(self, result: PredictionResult):
        """
        记录预测历史
        
        Args:
            result: 预测结果
        """
        try:
            history_entry = {
                "timestamp": result.timestamp,
                "method": result.method_used.value,
                "prediction_count": len(result.predictions),
                "accuracy_metrics": result.accuracy_metrics,
                "trend_type": result.trend_analysis.trend_type.value
            }
            
            self.prediction_history.append(history_entry)
            
            # 保持历史记录大小
            if len(self.prediction_history) > 100:
                self.prediction_history = self.prediction_history[-100:]
                
        except Exception as e:
            logger.warning(f"记录预测历史失败: {e}")
    
    def _create_default_trend_analysis(self) -> TrendAnalysis:
        """
        创建默认趋势分析
        
        Returns:
            TrendAnalysis: 默认趋势分析
        """
        return TrendAnalysis(
            trend_type=TrendType.UNKNOWN,
            trend_strength=0.0,
            trend_direction=0.0,
            slope=0.0,
            r_squared=0.0,
            seasonality_detected=False,
            seasonal_period=None,
            seasonal_strength=0.0,
            volatility=0.0,
            stationarity=True,
            autocorrelation=0.0
        )
    
    def _create_empty_result(self, error_msg: str) -> PredictionResult:
        """
        创建空预测结果
        
        Args:
            error_msg: 错误信息
            
        Returns:
            PredictionResult: 空结果
        """
        return PredictionResult(
            predictions=[],
            trend_analysis=self._create_default_trend_analysis(),
            method_used=self.config.method,
            accuracy_metrics={"error": error_msg},
            confidence_level=self.config.confidence_level,
            prediction_horizon=self.config.prediction_horizon,
            timestamp=time.time(),
            model_info={"error": error_msg},
            warnings=[error_msg],
            recommendations=["请检查输入数据和配置"]
        )
    
    def update_config(self, **kwargs):
        """
        更新配置
        
        Args:
            **kwargs: 配置参数
        """
        try:
            for key, value in kwargs.items():
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
                    logger.info(f"配置已更新: {key} = {value}")
                else:
                    logger.warning(f"无效的配置参数: {key}")
                    
        except Exception as e:
            logger.error(f"更新配置失败: {e}")
    
    def get_prediction_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        获取预测历史
        
        Args:
            limit: 返回的最大数量
            
        Returns:
            List[Dict[str, Any]]: 预测历史
        """
        return self.prediction_history[-limit:] if self.prediction_history else []
    
    def export_model(self) -> Dict[str, Any]:
        """
        导出模型
        
        Returns:
            Dict[str, Any]: 模型数据
        """
        try:
            return {
                "config": self.config.__dict__,
                "is_fitted": self.is_fitted,
                "trend_analysis": self.trend_analysis.__dict__ if self.trend_analysis else None,
                "model_info": self._get_model_info(),
                "prediction_history": self.prediction_history
            }
        except Exception as e:
            logger.error(f"导出模型失败: {e}")
            return {"error": str(e)}