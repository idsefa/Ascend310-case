#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据预处理器
负责传感器数据的预处理、特征提取和数据转换
"""

import numpy as np
import pandas as pd
import asyncio
from typing import Dict, Any, List, Optional, Union, Tuple
from dataclasses import dataclass
from enum import Enum
from scipy import signal, stats
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
from sklearn.decomposition import PCA
from sklearn.feature_selection import SelectKBest, f_regression
from loguru import logger


class PreprocessingMethod(Enum):
    """预处理方法"""
    STANDARDIZATION = "standardization"
    NORMALIZATION = "normalization"
    ROBUST_SCALING = "robust_scaling"
    LOG_TRANSFORM = "log_transform"
    POWER_TRANSFORM = "power_transform"
    OUTLIER_REMOVAL = "outlier_removal"
    SMOOTHING = "smoothing"
    DENOISING = "denoising"


class FeatureType(Enum):
    """特征类型"""
    STATISTICAL = "statistical"
    FREQUENCY = "frequency"
    TIME_DOMAIN = "time_domain"
    CORRELATION = "correlation"
    CUSTOM = "custom"


@dataclass
class PreprocessingConfig:
    """预处理配置"""
    methods: List[PreprocessingMethod]
    feature_types: List[FeatureType]
    window_size: int = 100
    overlap_ratio: float = 0.5
    sampling_rate: float = 1.0
    outlier_threshold: float = 3.0
    smoothing_window: int = 5
    enable_feature_selection: bool = True
    max_features: int = 50
    enable_dimensionality_reduction: bool = False
    pca_components: int = 10


@dataclass
class ProcessedData:
    """处理后的数据"""
    features: np.ndarray
    feature_names: List[str]
    timestamps: np.ndarray
    metadata: Dict[str, Any]
    original_shape: Tuple[int, ...]
    processing_time: float


class DataPreprocessor:
    """
    数据预处理器
    负责传感器数据的预处理、特征提取和数据转换
    """
    
    def __init__(self, config: PreprocessingConfig):
        """
        初始化数据预处理器
        
        Args:
            config: 预处理配置
        """
        self.config = config
        self.scalers = {}
        self.feature_selectors = {}
        self.pca_models = {}
        self.statistics = {
            "total_processed": 0,
            "total_features_extracted": 0,
            "average_processing_time": 0.0,
            "feature_importance": {}
        }
        
        logger.info("数据预处理器初始化完成")
    
    async def preprocess(self, data: Union[np.ndarray, pd.DataFrame], 
                        sensor_type: str, timestamps: Optional[np.ndarray] = None) -> ProcessedData:
        """
        预处理数据
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            timestamps: 时间戳
            
        Returns:
            ProcessedData: 处理后的数据
        """
        start_time = asyncio.get_event_loop().time()
        
        try:
            # 转换为numpy数组
            if isinstance(data, pd.DataFrame):
                data_array = data.values
                if timestamps is None:
                    timestamps = data.index.values
            else:
                data_array = np.array(data)
            
            original_shape = data_array.shape
            
            # 生成时间戳（如果没有提供）
            if timestamps is None:
                timestamps = np.arange(len(data_array)) / self.config.sampling_rate
            
            # 数据清洗
            cleaned_data = await self._clean_data(data_array)
            
            # 应用预处理方法
            processed_data = cleaned_data
            for method in self.config.methods:
                processed_data = await self._apply_preprocessing_method(
                    processed_data, method, sensor_type
                )
            
            # 特征提取
            features, feature_names = await self._extract_features(
                processed_data, timestamps, sensor_type
            )
            
            # 特征选择
            if self.config.enable_feature_selection:
                features, feature_names = await self._select_features(
                    features, feature_names, sensor_type
                )
            
            # 降维
            if self.config.enable_dimensionality_reduction:
                features, feature_names = await self._reduce_dimensions(
                    features, feature_names, sensor_type
                )
            
            processing_time = asyncio.get_event_loop().time() - start_time
            
            # 更新统计信息
            self.statistics["total_processed"] += 1
            self.statistics["total_features_extracted"] += len(feature_names)
            self.statistics["average_processing_time"] = (
                (self.statistics["average_processing_time"] * (self.statistics["total_processed"] - 1) +
                 processing_time) / self.statistics["total_processed"]
            )
            
            result = ProcessedData(
                features=features,
                feature_names=feature_names,
                timestamps=timestamps,
                metadata={
                    "sensor_type": sensor_type,
                    "preprocessing_methods": [m.value for m in self.config.methods],
                    "feature_types": [f.value for f in self.config.feature_types],
                    "window_size": self.config.window_size,
                    "sampling_rate": self.config.sampling_rate
                },
                original_shape=original_shape,
                processing_time=processing_time
            )
            
            logger.debug(f"数据预处理完成，提取了 {len(feature_names)} 个特征")
            return result
            
        except Exception as e:
            logger.error(f"数据预处理失败: {e}")
            raise
    
    async def _clean_data(self, data: np.ndarray) -> np.ndarray:
        """
        数据清洗
        
        Args:
            data: 输入数据
            
        Returns:
            np.ndarray: 清洗后的数据
        """
        try:
            # 处理缺失值
            if np.isnan(data).any():
                # 使用线性插值填充缺失值
                for i in range(data.shape[1] if len(data.shape) > 1 else 1):
                    if len(data.shape) > 1:
                        column = data[:, i]
                    else:
                        column = data
                    
                    # 找到非NaN值的索引
                    valid_indices = ~np.isnan(column)
                    if valid_indices.sum() > 1:
                        # 线性插值
                        column[~valid_indices] = np.interp(
                            np.where(~valid_indices)[0],
                            np.where(valid_indices)[0],
                            column[valid_indices]
                        )
                    
                    if len(data.shape) > 1:
                        data[:, i] = column
                    else:
                        data = column
            
            # 处理无穷值
            data = np.where(np.isinf(data), np.nan, data)
            data = np.nan_to_num(data, nan=0.0, posinf=np.finfo(data.dtype).max, 
                               neginf=np.finfo(data.dtype).min)
            
            return data
            
        except Exception as e:
            logger.error(f"数据清洗失败: {e}")
            return data
    
    async def _apply_preprocessing_method(self, data: np.ndarray, 
                                        method: PreprocessingMethod, 
                                        sensor_type: str) -> np.ndarray:
        """
        应用预处理方法
        
        Args:
            data: 输入数据
            method: 预处理方法
            sensor_type: 传感器类型
            
        Returns:
            np.ndarray: 处理后的数据
        """
        try:
            if method == PreprocessingMethod.STANDARDIZATION:
                return await self._standardize(data, sensor_type)
            elif method == PreprocessingMethod.NORMALIZATION:
                return await self._normalize(data, sensor_type)
            elif method == PreprocessingMethod.ROBUST_SCALING:
                return await self._robust_scale(data, sensor_type)
            elif method == PreprocessingMethod.LOG_TRANSFORM:
                return await self._log_transform(data)
            elif method == PreprocessingMethod.POWER_TRANSFORM:
                return await self._power_transform(data)
            elif method == PreprocessingMethod.OUTLIER_REMOVAL:
                return await self._remove_outliers(data)
            elif method == PreprocessingMethod.SMOOTHING:
                return await self._smooth_data(data)
            elif method == PreprocessingMethod.DENOISING:
                return await self._denoise_data(data)
            else:
                logger.warning(f"未知的预处理方法: {method}")
                return data
                
        except Exception as e:
            logger.error(f"应用预处理方法失败 {method}: {e}")
            return data
    
    async def _standardize(self, data: np.ndarray, sensor_type: str) -> np.ndarray:
        """
        标准化数据
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            np.ndarray: 标准化后的数据
        """
        try:
            scaler_key = f"{sensor_type}_standardizer"
            
            if scaler_key not in self.scalers:
                self.scalers[scaler_key] = StandardScaler()
                
                # 如果是一维数据，重塑为二维
                if len(data.shape) == 1:
                    data_reshaped = data.reshape(-1, 1)
                    self.scalers[scaler_key].fit(data_reshaped)
                    return self.scalers[scaler_key].transform(data_reshaped).flatten()
                else:
                    self.scalers[scaler_key].fit(data)
                    return self.scalers[scaler_key].transform(data)
            else:
                if len(data.shape) == 1:
                    data_reshaped = data.reshape(-1, 1)
                    return self.scalers[scaler_key].transform(data_reshaped).flatten()
                else:
                    return self.scalers[scaler_key].transform(data)
                    
        except Exception as e:
            logger.error(f"标准化失败: {e}")
            return data
    
    async def _normalize(self, data: np.ndarray, sensor_type: str) -> np.ndarray:
        """
        归一化数据
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            np.ndarray: 归一化后的数据
        """
        try:
            scaler_key = f"{sensor_type}_normalizer"
            
            if scaler_key not in self.scalers:
                self.scalers[scaler_key] = MinMaxScaler()
                
                if len(data.shape) == 1:
                    data_reshaped = data.reshape(-1, 1)
                    self.scalers[scaler_key].fit(data_reshaped)
                    return self.scalers[scaler_key].transform(data_reshaped).flatten()
                else:
                    self.scalers[scaler_key].fit(data)
                    return self.scalers[scaler_key].transform(data)
            else:
                if len(data.shape) == 1:
                    data_reshaped = data.reshape(-1, 1)
                    return self.scalers[scaler_key].transform(data_reshaped).flatten()
                else:
                    return self.scalers[scaler_key].transform(data)
                    
        except Exception as e:
            logger.error(f"归一化失败: {e}")
            return data
    
    async def _robust_scale(self, data: np.ndarray, sensor_type: str) -> np.ndarray:
        """
        鲁棒缩放
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            np.ndarray: 缩放后的数据
        """
        try:
            scaler_key = f"{sensor_type}_robust_scaler"
            
            if scaler_key not in self.scalers:
                self.scalers[scaler_key] = RobustScaler()
                
                if len(data.shape) == 1:
                    data_reshaped = data.reshape(-1, 1)
                    self.scalers[scaler_key].fit(data_reshaped)
                    return self.scalers[scaler_key].transform(data_reshaped).flatten()
                else:
                    self.scalers[scaler_key].fit(data)
                    return self.scalers[scaler_key].transform(data)
            else:
                if len(data.shape) == 1:
                    data_reshaped = data.reshape(-1, 1)
                    return self.scalers[scaler_key].transform(data_reshaped).flatten()
                else:
                    return self.scalers[scaler_key].transform(data)
                    
        except Exception as e:
            logger.error(f"鲁棒缩放失败: {e}")
            return data
    
    async def _log_transform(self, data: np.ndarray) -> np.ndarray:
        """
        对数变换
        
        Args:
            data: 输入数据
            
        Returns:
            np.ndarray: 变换后的数据
        """
        try:
            # 确保数据为正值
            min_val = np.min(data)
            if min_val <= 0:
                data = data - min_val + 1e-8
            
            return np.log(data)
            
        except Exception as e:
            logger.error(f"对数变换失败: {e}")
            return data
    
    async def _power_transform(self, data: np.ndarray) -> np.ndarray:
        """
        幂变换（Box-Cox变换）
        
        Args:
            data: 输入数据
            
        Returns:
            np.ndarray: 变换后的数据
        """
        try:
            # 确保数据为正值
            min_val = np.min(data)
            if min_val <= 0:
                data = data - min_val + 1e-8
            
            # 应用Box-Cox变换
            transformed_data, _ = stats.boxcox(data.flatten())
            return transformed_data.reshape(data.shape)
            
        except Exception as e:
            logger.error(f"幂变换失败: {e}")
            return data
    
    async def _remove_outliers(self, data: np.ndarray) -> np.ndarray:
        """
        移除异常值
        
        Args:
            data: 输入数据
            
        Returns:
            np.ndarray: 处理后的数据
        """
        try:
            if len(data.shape) == 1:
                # 一维数据
                z_scores = np.abs(stats.zscore(data))
                outlier_mask = z_scores > self.config.outlier_threshold
                
                # 用中位数替换异常值
                median_val = np.median(data[~outlier_mask])
                data[outlier_mask] = median_val
            else:
                # 多维数据
                for i in range(data.shape[1]):
                    column = data[:, i]
                    z_scores = np.abs(stats.zscore(column))
                    outlier_mask = z_scores > self.config.outlier_threshold
                    
                    median_val = np.median(column[~outlier_mask])
                    data[outlier_mask, i] = median_val
            
            return data
            
        except Exception as e:
            logger.error(f"异常值移除失败: {e}")
            return data
    
    async def _smooth_data(self, data: np.ndarray) -> np.ndarray:
        """
        数据平滑
        
        Args:
            data: 输入数据
            
        Returns:
            np.ndarray: 平滑后的数据
        """
        try:
            window_size = min(self.config.smoothing_window, len(data) // 4)
            if window_size < 3:
                return data
            
            if len(data.shape) == 1:
                # 使用Savitzky-Golay滤波器
                return signal.savgol_filter(data, window_size, 2)
            else:
                # 对每列应用平滑
                smoothed_data = np.zeros_like(data)
                for i in range(data.shape[1]):
                    smoothed_data[:, i] = signal.savgol_filter(data[:, i], window_size, 2)
                return smoothed_data
                
        except Exception as e:
            logger.error(f"数据平滑失败: {e}")
            return data
    
    async def _denoise_data(self, data: np.ndarray) -> np.ndarray:
        """
        数据去噪
        
        Args:
            data: 输入数据
            
        Returns:
            np.ndarray: 去噪后的数据
        """
        try:
            # 使用低通滤波器去噪
            nyquist = self.config.sampling_rate / 2
            cutoff = min(nyquist * 0.4, 10)  # 截止频率
            
            # 设计Butterworth低通滤波器
            b, a = signal.butter(4, cutoff / nyquist, btype='low')
            
            if len(data.shape) == 1:
                return signal.filtfilt(b, a, data)
            else:
                denoised_data = np.zeros_like(data)
                for i in range(data.shape[1]):
                    denoised_data[:, i] = signal.filtfilt(b, a, data[:, i])
                return denoised_data
                
        except Exception as e:
            logger.error(f"数据去噪失败: {e}")
            return data
    
    async def _extract_features(self, data: np.ndarray, timestamps: np.ndarray, 
                              sensor_type: str) -> Tuple[np.ndarray, List[str]]:
        """
        提取特征
        
        Args:
            data: 输入数据
            timestamps: 时间戳
            sensor_type: 传感器类型
            
        Returns:
            Tuple[np.ndarray, List[str]]: 特征数组和特征名称列表
        """
        try:
            all_features = []
            feature_names = []
            
            # 根据配置提取不同类型的特征
            for feature_type in self.config.feature_types:
                if feature_type == FeatureType.STATISTICAL:
                    features, names = await self._extract_statistical_features(data, sensor_type)
                elif feature_type == FeatureType.FREQUENCY:
                    features, names = await self._extract_frequency_features(data, sensor_type)
                elif feature_type == FeatureType.TIME_DOMAIN:
                    features, names = await self._extract_time_domain_features(data, timestamps, sensor_type)
                elif feature_type == FeatureType.CORRELATION:
                    features, names = await self._extract_correlation_features(data, sensor_type)
                else:
                    continue
                
                if len(features) > 0:
                    all_features.extend(features)
                    feature_names.extend(names)
            
            if not all_features:
                # 如果没有提取到特征，返回原始数据
                if len(data.shape) == 1:
                    return data.reshape(1, -1), [f"{sensor_type}_raw"]
                else:
                    return data.T, [f"{sensor_type}_raw_{i}" for i in range(data.shape[1])]
            
            return np.array(all_features).reshape(1, -1), feature_names
            
        except Exception as e:
            logger.error(f"特征提取失败: {e}")
            # 返回原始数据作为后备
            if len(data.shape) == 1:
                return data.reshape(1, -1), [f"{sensor_type}_raw"]
            else:
                return data.T, [f"{sensor_type}_raw_{i}" for i in range(data.shape[1])]
    
    async def _extract_statistical_features(self, data: np.ndarray, 
                                           sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取统计特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        try:
            features = []
            feature_names = []
            
            if len(data.shape) == 1:
                data = data.reshape(-1, 1)
            
            for i in range(data.shape[1]):
                column = data[:, i]
                prefix = f"{sensor_type}_col{i}"
                
                # 基本统计特征
                features.extend([
                    np.mean(column),
                    np.std(column),
                    np.var(column),
                    np.min(column),
                    np.max(column),
                    np.median(column),
                    np.percentile(column, 25),
                    np.percentile(column, 75),
                    stats.skew(column),
                    stats.kurtosis(column)
                ])
                
                feature_names.extend([
                    f"{prefix}_mean",
                    f"{prefix}_std",
                    f"{prefix}_var",
                    f"{prefix}_min",
                    f"{prefix}_max",
                    f"{prefix}_median",
                    f"{prefix}_q25",
                    f"{prefix}_q75",
                    f"{prefix}_skew",
                    f"{prefix}_kurtosis"
                ])
                
                # 范围特征
                features.extend([
                    np.max(column) - np.min(column),  # 范围
                    np.percentile(column, 75) - np.percentile(column, 25),  # 四分位距
                    np.mean(np.abs(np.diff(column))),  # 平均绝对差分
                    np.sqrt(np.mean(column**2))  # RMS
                ])
                
                feature_names.extend([
                    f"{prefix}_range",
                    f"{prefix}_iqr",
                    f"{prefix}_mad",
                    f"{prefix}_rms"
                ])
            
            return features, feature_names
            
        except Exception as e:
            logger.error(f"统计特征提取失败: {e}")
            return [], []
    
    async def _extract_frequency_features(self, data: np.ndarray, 
                                        sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取频域特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        try:
            features = []
            feature_names = []
            
            if len(data.shape) == 1:
                data = data.reshape(-1, 1)
            
            for i in range(data.shape[1]):
                column = data[:, i]
                prefix = f"{sensor_type}_col{i}"
                
                # FFT
                fft = np.fft.fft(column)
                freqs = np.fft.fftfreq(len(column), 1/self.config.sampling_rate)
                magnitude = np.abs(fft)
                
                # 只取正频率部分
                positive_freqs = freqs[:len(freqs)//2]
                positive_magnitude = magnitude[:len(magnitude)//2]
                
                if len(positive_magnitude) > 0:
                    # 频域特征
                    features.extend([
                        np.mean(positive_magnitude),
                        np.std(positive_magnitude),
                        np.max(positive_magnitude),
                        positive_freqs[np.argmax(positive_magnitude)],  # 主频率
                        np.sum(positive_magnitude),  # 总能量
                        np.sum(positive_magnitude[:len(positive_magnitude)//4]),  # 低频能量
                        np.sum(positive_magnitude[len(positive_magnitude)//4:len(positive_magnitude)//2]),  # 中频能量
                        np.sum(positive_magnitude[len(positive_magnitude)//2:])  # 高频能量
                    ])
                    
                    feature_names.extend([
                        f"{prefix}_fft_mean",
                        f"{prefix}_fft_std",
                        f"{prefix}_fft_max",
                        f"{prefix}_dominant_freq",
                        f"{prefix}_total_energy",
                        f"{prefix}_low_freq_energy",
                        f"{prefix}_mid_freq_energy",
                        f"{prefix}_high_freq_energy"
                    ])
            
            return features, feature_names
            
        except Exception as e:
            logger.error(f"频域特征提取失败: {e}")
            return [], []
    
    async def _extract_time_domain_features(self, data: np.ndarray, timestamps: np.ndarray, 
                                          sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取时域特征
        
        Args:
            data: 输入数据
            timestamps: 时间戳
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        try:
            features = []
            feature_names = []
            
            if len(data.shape) == 1:
                data = data.reshape(-1, 1)
            
            for i in range(data.shape[1]):
                column = data[:, i]
                prefix = f"{sensor_type}_col{i}"
                
                # 时域特征
                diff = np.diff(column)
                
                features.extend([
                    len(column),  # 序列长度
                    np.mean(diff),  # 平均变化率
                    np.std(diff),  # 变化率标准差
                    np.sum(np.abs(diff)),  # 总变化量
                    len(np.where(np.diff(np.sign(diff)))[0]),  # 零交叉数
                    np.sum(column > np.mean(column)) / len(column),  # 高于均值的比例
                ])
                
                feature_names.extend([
                    f"{prefix}_length",
                    f"{prefix}_mean_diff",
                    f"{prefix}_std_diff",
                    f"{prefix}_total_variation",
                    f"{prefix}_zero_crossings",
                    f"{prefix}_above_mean_ratio"
                ])
                
                # 趋势特征
                if len(column) > 1:
                    # 线性回归斜率
                    slope, intercept, r_value, p_value, std_err = stats.linregress(
                        range(len(column)), column
                    )
                    
                    features.extend([
                        slope,
                        r_value**2,  # R²
                        std_err
                    ])
                    
                    feature_names.extend([
                        f"{prefix}_trend_slope",
                        f"{prefix}_trend_r2",
                        f"{prefix}_trend_error"
                    ])
            
            return features, feature_names
            
        except Exception as e:
            logger.error(f"时域特征提取失败: {e}")
            return [], []
    
    async def _extract_correlation_features(self, data: np.ndarray, 
                                          sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取相关性特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        try:
            features = []
            feature_names = []
            
            if len(data.shape) == 1 or data.shape[1] < 2:
                return features, feature_names
            
            # 计算相关矩阵
            corr_matrix = np.corrcoef(data.T)
            
            # 提取上三角矩阵的相关系数
            for i in range(data.shape[1]):
                for j in range(i+1, data.shape[1]):
                    features.append(corr_matrix[i, j])
                    feature_names.append(f"{sensor_type}_corr_{i}_{j}")
            
            # 相关性统计特征
            upper_triangle = corr_matrix[np.triu_indices_from(corr_matrix, k=1)]
            if len(upper_triangle) > 0:
                features.extend([
                    np.mean(upper_triangle),
                    np.std(upper_triangle),
                    np.max(upper_triangle),
                    np.min(upper_triangle)
                ])
                
                feature_names.extend([
                    f"{sensor_type}_corr_mean",
                    f"{sensor_type}_corr_std",
                    f"{sensor_type}_corr_max",
                    f"{sensor_type}_corr_min"
                ])
            
            return features, feature_names
            
        except Exception as e:
            logger.error(f"相关性特征提取失败: {e}")
            return [], []
    
    async def _select_features(self, features: np.ndarray, feature_names: List[str], 
                             sensor_type: str) -> Tuple[np.ndarray, List[str]]:
        """
        特征选择
        
        Args:
            features: 特征数组
            feature_names: 特征名称
            sensor_type: 传感器类型
            
        Returns:
            Tuple[np.ndarray, List[str]]: 选择后的特征和名称
        """
        try:
            if len(feature_names) <= self.config.max_features:
                return features, feature_names
            
            selector_key = f"{sensor_type}_feature_selector"
            
            if selector_key not in self.feature_selectors:
                # 创建特征选择器
                self.feature_selectors[selector_key] = SelectKBest(
                    score_func=f_regression, 
                    k=min(self.config.max_features, len(feature_names))
                )
                
                # 创建虚拟目标变量（用于无监督特征选择）
                dummy_target = np.random.random(features.shape[0])
                
                selected_features = self.feature_selectors[selector_key].fit_transform(
                    features, dummy_target
                )
                
                # 获取选择的特征索引
                selected_indices = self.feature_selectors[selector_key].get_support(indices=True)
                selected_names = [feature_names[i] for i in selected_indices]
                
                return selected_features, selected_names
            else:
                selected_features = self.feature_selectors[selector_key].transform(features)
                selected_indices = self.feature_selectors[selector_key].get_support(indices=True)
                selected_names = [feature_names[i] for i in selected_indices]
                
                return selected_features, selected_names
                
        except Exception as e:
            logger.error(f"特征选择失败: {e}")
            return features, feature_names
    
    async def _reduce_dimensions(self, features: np.ndarray, feature_names: List[str], 
                               sensor_type: str) -> Tuple[np.ndarray, List[str]]:
        """
        降维
        
        Args:
            features: 特征数组
            feature_names: 特征名称
            sensor_type: 传感器类型
            
        Returns:
            Tuple[np.ndarray, List[str]]: 降维后的特征和名称
        """
        try:
            if features.shape[1] <= self.config.pca_components:
                return features, feature_names
            
            pca_key = f"{sensor_type}_pca"
            
            if pca_key not in self.pca_models:
                self.pca_models[pca_key] = PCA(n_components=self.config.pca_components)
                reduced_features = self.pca_models[pca_key].fit_transform(features)
                
                # 生成新的特征名称
                new_names = [f"{sensor_type}_pca_{i}" for i in range(self.config.pca_components)]
                
                return reduced_features, new_names
            else:
                reduced_features = self.pca_models[pca_key].transform(features)
                new_names = [f"{sensor_type}_pca_{i}" for i in range(self.config.pca_components)]
                
                return reduced_features, new_names
                
        except Exception as e:
            logger.error(f"降维失败: {e}")
            return features, feature_names
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            **self.statistics,
            "scalers_count": len(self.scalers),
            "feature_selectors_count": len(self.feature_selectors),
            "pca_models_count": len(self.pca_models)
        }
    
    async def reset(self):
        """
        重置预处理器
        """
        try:
            self.scalers.clear()
            self.feature_selectors.clear()
            self.pca_models.clear()
            
            self.statistics = {
                "total_processed": 0,
                "total_features_extracted": 0,
                "average_processing_time": 0.0,
                "feature_importance": {}
            }
            
            logger.info("数据预处理器已重置")
            
        except Exception as e:
            logger.error(f"重置预处理器失败: {e}")