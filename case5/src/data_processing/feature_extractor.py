#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
特征提取器
实现高级特征提取功能，包括时域、频域、统计特征等
"""

import numpy as np
import scipy.signal as signal
import scipy.stats as stats
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger
import warnings
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif

# 忽略一些不重要的警告
warnings.filterwarnings('ignore', category=RuntimeWarning)


class FeatureCategory(Enum):
    """特征类别"""
    STATISTICAL = "statistical"      # 统计特征
    TIME_DOMAIN = "time_domain"      # 时域特征
    FREQUENCY_DOMAIN = "frequency_domain"  # 频域特征
    WAVELET = "wavelet"              # 小波特征
    NONLINEAR = "nonlinear"          # 非线性特征
    CORRELATION = "correlation"      # 相关性特征
    MORPHOLOGICAL = "morphological"  # 形态学特征
    CUSTOM = "custom"                # 自定义特征


@dataclass
class FeatureConfig:
    """特征提取配置"""
    categories: List[FeatureCategory] = field(default_factory=lambda: [
        FeatureCategory.STATISTICAL,
        FeatureCategory.TIME_DOMAIN,
        FeatureCategory.FREQUENCY_DOMAIN
    ])
    sampling_rate: float = 1.0
    window_size: int = 100
    overlap_ratio: float = 0.5
    frequency_bands: List[Tuple[float, float]] = field(default_factory=lambda: [
        (0.1, 0.5), (0.5, 2.0), (2.0, 10.0), (10.0, 50.0)
    ])
    wavelet_name: str = "db4"
    wavelet_levels: int = 4
    pca_components: Optional[int] = None
    feature_selection_k: Optional[int] = None
    normalize_features: bool = True
    remove_nan: bool = True


@dataclass
class ExtractedFeatures:
    """提取的特征"""
    features: np.ndarray
    feature_names: List[str]
    feature_categories: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


class FeatureExtractor:
    """
    特征提取器
    实现高级特征提取功能，包括时域、频域、统计特征等
    """
    
    def __init__(self, config: FeatureConfig):
        """
        初始化特征提取器
        
        Args:
            config: 特征提取配置
        """
        self.config = config
        self.scaler = StandardScaler() if config.normalize_features else None
        self.pca = PCA(n_components=config.pca_components) if config.pca_components else None
        self.feature_selector = SelectKBest(f_classif, k=config.feature_selection_k) if config.feature_selection_k else None
        
        # 特征提取函数映射
        self.feature_extractors = {
            FeatureCategory.STATISTICAL: self._extract_statistical_features,
            FeatureCategory.TIME_DOMAIN: self._extract_time_domain_features,
            FeatureCategory.FREQUENCY_DOMAIN: self._extract_frequency_domain_features,
            FeatureCategory.WAVELET: self._extract_wavelet_features,
            FeatureCategory.NONLINEAR: self._extract_nonlinear_features,
            FeatureCategory.CORRELATION: self._extract_correlation_features,
            FeatureCategory.MORPHOLOGICAL: self._extract_morphological_features
        }
        
        # 统计信息
        self.statistics = {
            "total_extractions": 0,
            "successful_extractions": 0,
            "failed_extractions": 0,
            "average_feature_count": 0.0,
            "last_extraction_time": 0.0
        }
        
        logger.info(f"特征提取器初始化完成，类别: {[cat.value for cat in config.categories]}")
    
    def extract_features(self, data: np.ndarray, sensor_type: str = "unknown") -> ExtractedFeatures:
        """
        提取特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            ExtractedFeatures: 提取的特征
        """
        try:
            self.statistics["total_extractions"] += 1
            
            # 数据预处理
            processed_data = self._preprocess_data(data)
            
            if processed_data is None or processed_data.size == 0:
                logger.warning("数据预处理后为空")
                return self._create_empty_features()
            
            # 提取各类特征
            all_features = []
            all_feature_names = []
            all_categories = []
            
            for category in self.config.categories:
                if category in self.feature_extractors:
                    try:
                        features, names = self.feature_extractors[category](processed_data, sensor_type)
                        if features is not None and len(features) > 0:
                            all_features.extend(features)
                            all_feature_names.extend(names)
                            all_categories.extend([category.value] * len(features))
                    except Exception as e:
                        logger.error(f"提取 {category.value} 特征失败: {e}")
            
            if not all_features:
                logger.warning("未提取到任何特征")
                return self._create_empty_features()
            
            # 转换为numpy数组
            features_array = np.array(all_features, dtype=np.float32)
            
            # 处理NaN值
            if self.config.remove_nan:
                features_array = self._handle_nan_values(features_array)
            
            # 特征后处理
            features_array = self._postprocess_features(features_array)
            
            # 创建结果
            result = ExtractedFeatures(
                features=features_array,
                feature_names=all_feature_names,
                feature_categories=all_categories,
                metadata={
                    "sensor_type": sensor_type,
                    "original_shape": data.shape,
                    "processed_shape": processed_data.shape,
                    "feature_count": len(all_features),
                    "categories_used": [cat.value for cat in self.config.categories],
                    "sampling_rate": self.config.sampling_rate
                }
            )
            
            # 更新统计
            self.statistics["successful_extractions"] += 1
            self._update_statistics(result)
            
            return result
            
        except Exception as e:
            logger.error(f"特征提取失败: {e}")
            self.statistics["failed_extractions"] += 1
            return self._create_empty_features()
    
    def _preprocess_data(self, data: np.ndarray) -> Optional[np.ndarray]:
        """
        数据预处理
        
        Args:
            data: 输入数据
            
        Returns:
            Optional[np.ndarray]: 预处理后的数据
        """
        try:
            # 确保数据是1D或2D
            if data.ndim > 2:
                data = data.reshape(-1)
            elif data.ndim == 2:
                # 如果是2D，取第一列或展平
                if data.shape[1] == 1:
                    data = data.flatten()
                else:
                    # 多通道数据，暂时只处理第一通道
                    data = data[:, 0] if data.shape[0] > data.shape[1] else data[0, :]
            
            # 移除无穷值和NaN
            data = data[np.isfinite(data)]
            
            if len(data) == 0:
                return None
            
            # 确保最小长度
            if len(data) < 3:
                logger.warning(f"数据长度过短: {len(data)}")
                return None
            
            return data.astype(np.float32)
            
        except Exception as e:
            logger.error(f"数据预处理失败: {e}")
            return None
    
    def _extract_statistical_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取统计特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            # 基本统计量
            features.extend([
                np.mean(data),
                np.std(data),
                np.var(data),
                np.min(data),
                np.max(data),
                np.ptp(data),  # 极差
                np.median(data)
            ])
            names.extend([
                'mean', 'std', 'var', 'min', 'max', 'range', 'median'
            ])
            
            # 分位数
            percentiles = [25, 75, 90, 95, 99]
            for p in percentiles:
                features.append(np.percentile(data, p))
                names.append(f'percentile_{p}')
            
            # 高阶统计量
            features.extend([
                stats.skew(data),      # 偏度
                stats.kurtosis(data),  # 峰度
                stats.variation(data)  # 变异系数
            ])
            names.extend(['skewness', 'kurtosis', 'coefficient_of_variation'])
            
            # 四分位距
            q75, q25 = np.percentile(data, [75, 25])
            features.append(q75 - q25)
            names.append('iqr')
            
            # 均值绝对偏差
            features.append(np.mean(np.abs(data - np.mean(data))))
            names.append('mean_absolute_deviation')
            
            # 中位数绝对偏差
            features.append(np.median(np.abs(data - np.median(data))))
            names.append('median_absolute_deviation')
            
            # 能量
            features.append(np.sum(data ** 2))
            names.append('energy')
            
            # RMS
            features.append(np.sqrt(np.mean(data ** 2)))
            names.append('rms')
            
        except Exception as e:
            logger.error(f"提取统计特征失败: {e}")
        
        return features, names
    
    def _extract_time_domain_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取时域特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            # 零交叉率
            zero_crossings = np.sum(np.diff(np.sign(data)) != 0)
            features.append(zero_crossings / len(data))
            names.append('zero_crossing_rate')
            
            # 峰值数量
            peaks, _ = signal.find_peaks(data)
            features.append(len(peaks) / len(data))
            names.append('peak_rate')
            
            # 平均绝对差值
            features.append(np.mean(np.abs(np.diff(data))))
            names.append('mean_absolute_difference')
            
            # 一阶差分的统计量
            diff1 = np.diff(data)
            if len(diff1) > 0:
                features.extend([
                    np.mean(diff1),
                    np.std(diff1),
                    np.max(np.abs(diff1))
                ])
                names.extend(['diff1_mean', 'diff1_std', 'diff1_max_abs'])
            
            # 二阶差分的统计量
            if len(data) > 2:
                diff2 = np.diff(data, n=2)
                if len(diff2) > 0:
                    features.extend([
                        np.mean(diff2),
                        np.std(diff2)
                    ])
                    names.extend(['diff2_mean', 'diff2_std'])
            
            # 自相关特征
            if len(data) > 10:
                autocorr = np.correlate(data, data, mode='full')
                autocorr = autocorr[autocorr.size // 2:]
                autocorr = autocorr / autocorr[0]  # 归一化
                
                # 第一个最小值的位置
                min_idx = np.argmin(autocorr[1:10]) + 1 if len(autocorr) > 10 else 1
                features.append(min_idx / len(autocorr))
                names.append('autocorr_first_min')
                
                # 自相关在lag=1处的值
                if len(autocorr) > 1:
                    features.append(autocorr[1])
                    names.append('autocorr_lag1')
            
            # 趋势特征
            if len(data) > 3:
                x = np.arange(len(data))
                slope, intercept, r_value, p_value, std_err = stats.linregress(x, data)
                features.extend([slope, r_value ** 2])  # 斜率和R²
                names.extend(['trend_slope', 'trend_r_squared'])
            
            # 波形因子
            if np.mean(np.abs(data)) != 0:
                features.append(np.sqrt(np.mean(data ** 2)) / np.mean(np.abs(data)))
                names.append('form_factor')
            
            # 峰值因子
            rms = np.sqrt(np.mean(data ** 2))
            if rms != 0:
                features.append(np.max(np.abs(data)) / rms)
                names.append('crest_factor')
            
            # 脉冲因子
            mean_abs = np.mean(np.abs(data))
            if mean_abs != 0:
                features.append(np.max(np.abs(data)) / mean_abs)
                names.append('impulse_factor')
            
        except Exception as e:
            logger.error(f"提取时域特征失败: {e}")
        
        return features, names
    
    def _extract_frequency_domain_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取频域特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            # FFT
            fft = np.fft.fft(data)
            freqs = np.fft.fftfreq(len(data), 1/self.config.sampling_rate)
            
            # 只取正频率部分
            positive_freqs = freqs[:len(freqs)//2]
            magnitude = np.abs(fft[:len(fft)//2])
            power = magnitude ** 2
            
            if len(magnitude) == 0:
                return features, names
            
            # 频域统计特征
            features.extend([
                np.mean(magnitude),
                np.std(magnitude),
                np.max(magnitude),
                np.sum(power)  # 总功率
            ])
            names.extend(['freq_mean', 'freq_std', 'freq_max', 'total_power'])
            
            # 主频率
            dominant_freq_idx = np.argmax(magnitude)
            if len(positive_freqs) > dominant_freq_idx:
                features.append(positive_freqs[dominant_freq_idx])
                names.append('dominant_frequency')
            
            # 频率重心
            if np.sum(magnitude) > 0:
                freq_centroid = np.sum(positive_freqs * magnitude) / np.sum(magnitude)
                features.append(freq_centroid)
                names.append('spectral_centroid')
            
            # 频谱扩散
            if np.sum(magnitude) > 0 and len(positive_freqs) > 0:
                freq_centroid = np.sum(positive_freqs * magnitude) / np.sum(magnitude)
                spectral_spread = np.sqrt(np.sum(((positive_freqs - freq_centroid) ** 2) * magnitude) / np.sum(magnitude))
                features.append(spectral_spread)
                names.append('spectral_spread')
            
            # 频谱滚降
            cumsum_power = np.cumsum(power)
            total_power = cumsum_power[-1]
            if total_power > 0:
                rolloff_idx = np.where(cumsum_power >= 0.85 * total_power)[0]
                if len(rolloff_idx) > 0 and rolloff_idx[0] < len(positive_freqs):
                    features.append(positive_freqs[rolloff_idx[0]])
                    names.append('spectral_rolloff')
            
            # 频带能量比
            for i, (low_freq, high_freq) in enumerate(self.config.frequency_bands):
                band_mask = (positive_freqs >= low_freq) & (positive_freqs <= high_freq)
                band_power = np.sum(power[band_mask])
                if total_power > 0:
                    features.append(band_power / total_power)
                    names.append(f'band_power_ratio_{i}')
            
            # 频谱熵
            if np.sum(power) > 0:
                normalized_power = power / np.sum(power)
                # 避免log(0)
                normalized_power = normalized_power[normalized_power > 0]
                if len(normalized_power) > 0:
                    spectral_entropy = -np.sum(normalized_power * np.log2(normalized_power))
                    features.append(spectral_entropy)
                    names.append('spectral_entropy')
            
            # 频谱平坦度
            if len(magnitude) > 0 and np.all(magnitude > 0):
                geometric_mean = np.exp(np.mean(np.log(magnitude)))
                arithmetic_mean = np.mean(magnitude)
                if arithmetic_mean > 0:
                    features.append(geometric_mean / arithmetic_mean)
                    names.append('spectral_flatness')
            
        except Exception as e:
            logger.error(f"提取频域特征失败: {e}")
        
        return features, names
    
    def _extract_wavelet_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取小波特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            import pywt
            
            # 小波分解
            coeffs = pywt.wavedec(data, self.config.wavelet_name, level=self.config.wavelet_levels)
            
            # 提取各层系数的统计特征
            for i, coeff in enumerate(coeffs):
                if len(coeff) > 0:
                    # 能量
                    energy = np.sum(coeff ** 2)
                    features.append(energy)
                    names.append(f'wavelet_energy_level_{i}')
                    
                    # 标准差
                    features.append(np.std(coeff))
                    names.append(f'wavelet_std_level_{i}')
                    
                    # 最大值
                    features.append(np.max(np.abs(coeff)))
                    names.append(f'wavelet_max_level_{i}')
            
            # 相对能量
            total_energy = sum(np.sum(coeff ** 2) for coeff in coeffs)
            if total_energy > 0:
                for i, coeff in enumerate(coeffs):
                    if len(coeff) > 0:
                        relative_energy = np.sum(coeff ** 2) / total_energy
                        features.append(relative_energy)
                        names.append(f'wavelet_relative_energy_level_{i}')
            
        except ImportError:
            logger.warning("PyWavelets未安装，跳过小波特征提取")
        except Exception as e:
            logger.error(f"提取小波特征失败: {e}")
        
        return features, names
    
    def _extract_nonlinear_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取非线性特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            # 样本熵（简化版本）
            def sample_entropy(data, m=2, r=None):
                if r is None:
                    r = 0.2 * np.std(data)
                
                N = len(data)
                if N < m + 1:
                    return 0
                
                def _maxdist(xi, xj, m):
                    return max([abs(ua - va) for ua, va in zip(xi, xj)])
                
                def _phi(m):
                    patterns = np.array([data[i:i + m] for i in range(N - m + 1)])
                    C = np.zeros(N - m + 1)
                    for i in range(N - m + 1):
                        template_i = patterns[i]
                        for j in range(N - m + 1):
                            if _maxdist(template_i, patterns[j], m) <= r:
                                C[i] += 1
                    phi = np.mean(np.log(C / (N - m + 1)))
                    return phi
                
                try:
                    return _phi(m) - _phi(m + 1)
                except:
                    return 0
            
            if len(data) > 10:
                samp_ent = sample_entropy(data)
                features.append(samp_ent)
                names.append('sample_entropy')
            
            # 近似熵（简化版本）
            def approximate_entropy(data, m=2, r=None):
                if r is None:
                    r = 0.2 * np.std(data)
                
                N = len(data)
                if N < m + 1:
                    return 0
                
                def _maxdist(xi, xj, m):
                    return max([abs(ua - va) for ua, va in zip(xi, xj)])
                
                def _phi(m):
                    patterns = np.array([data[i:i + m] for i in range(N - m + 1)])
                    C = np.zeros(N - m + 1)
                    for i in range(N - m + 1):
                        template_i = patterns[i]
                        for j in range(N - m + 1):
                            if _maxdist(template_i, patterns[j], m) <= r:
                                C[i] += 1
                    phi = np.mean([np.log(c / (N - m + 1)) for c in C if c > 0])
                    return phi
                
                try:
                    return _phi(m) - _phi(m + 1)
                except:
                    return 0
            
            if len(data) > 10:
                app_ent = approximate_entropy(data)
                features.append(app_ent)
                names.append('approximate_entropy')
            
            # Higuchi分形维数（简化版本）
            def higuchi_fd(data, kmax=10):
                N = len(data)
                if N < kmax:
                    return 1.0
                
                L = []
                x = np.array(data)
                
                for k in range(1, kmax + 1):
                    Lk = []
                    for m in range(k):
                        Lmk = 0
                        for i in range(1, int((N - m) / k)):
                            Lmk += abs(x[m + i * k] - x[m + (i - 1) * k])
                        Lmk = Lmk * (N - 1) / (((N - m) / k) * k) / k
                        Lk.append(Lmk)
                    L.append(np.mean(Lk))
                
                L = np.array(L)
                k_values = np.arange(1, kmax + 1)
                
                # 线性拟合
                try:
                    coeffs = np.polyfit(np.log(k_values), np.log(L), 1)
                    return -coeffs[0]
                except:
                    return 1.0
            
            if len(data) > 20:
                hfd = higuchi_fd(data)
                features.append(hfd)
                names.append('higuchi_fractal_dimension')
            
            # Petrosian分形维数
            def petrosian_fd(data):
                diff = np.diff(data)
                N_delta = np.sum(diff[1:-1] * diff[0:-2] < 0)
                n = len(data)
                return np.log10(n) / (np.log10(n) + np.log10(n / (n + 0.4 * N_delta)))
            
            if len(data) > 3:
                pfd = petrosian_fd(data)
                features.append(pfd)
                names.append('petrosian_fractal_dimension')
            
        except Exception as e:
            logger.error(f"提取非线性特征失败: {e}")
        
        return features, names
    
    def _extract_correlation_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取相关性特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            # 如果数据是多维的，计算通道间相关性
            if data.ndim > 1 and data.shape[1] > 1:
                corr_matrix = np.corrcoef(data.T)
                
                # 上三角相关系数
                upper_tri_indices = np.triu_indices(corr_matrix.shape[0], k=1)
                correlations = corr_matrix[upper_tri_indices]
                
                # 相关性统计
                features.extend([
                    np.mean(correlations),
                    np.std(correlations),
                    np.max(correlations),
                    np.min(correlations)
                ])
                names.extend([
                    'mean_correlation',
                    'std_correlation', 
                    'max_correlation',
                    'min_correlation'
                ])
            
            # 自相关特征（更详细）
            if len(data) > 20:
                # 计算多个lag的自相关
                max_lag = min(20, len(data) // 4)
                autocorrs = []
                
                for lag in range(1, max_lag + 1):
                    if len(data) > lag:
                        corr = np.corrcoef(data[:-lag], data[lag:])[0, 1]
                        if not np.isnan(corr):
                            autocorrs.append(corr)
                
                if autocorrs:
                    features.extend([
                        np.mean(autocorrs),
                        np.std(autocorrs),
                        autocorrs[0] if len(autocorrs) > 0 else 0,  # lag-1
                        autocorrs[4] if len(autocorrs) > 4 else 0   # lag-5
                    ])
                    names.extend([
                        'mean_autocorr',
                        'std_autocorr',
                        'autocorr_lag1',
                        'autocorr_lag5'
                    ])
            
            # 互信息（简化版本）
            def mutual_information(x, y, bins=10):
                try:
                    hist_xy, _, _ = np.histogram2d(x, y, bins=bins)
                    hist_x, _ = np.histogram(x, bins=bins)
                    hist_y, _ = np.histogram(y, bins=bins)
                    
                    # 归一化
                    hist_xy = hist_xy / np.sum(hist_xy)
                    hist_x = hist_x / np.sum(hist_x)
                    hist_y = hist_y / np.sum(hist_y)
                    
                    mi = 0
                    for i in range(bins):
                        for j in range(bins):
                            if hist_xy[i, j] > 0 and hist_x[i] > 0 and hist_y[j] > 0:
                                mi += hist_xy[i, j] * np.log2(hist_xy[i, j] / (hist_x[i] * hist_y[j]))
                    
                    return mi
                except:
                    return 0
            
            # 计算延迟互信息
            if len(data) > 20:
                lag = min(5, len(data) // 4)
                if len(data) > lag:
                    mi = mutual_information(data[:-lag], data[lag:])
                    features.append(mi)
                    names.append('mutual_information_lag5')
            
        except Exception as e:
            logger.error(f"提取相关性特征失败: {e}")
        
        return features, names
    
    def _extract_morphological_features(self, data: np.ndarray, sensor_type: str) -> Tuple[List[float], List[str]]:
        """
        提取形态学特征
        
        Args:
            data: 输入数据
            sensor_type: 传感器类型
            
        Returns:
            Tuple[List[float], List[str]]: 特征值和特征名称
        """
        features = []
        names = []
        
        try:
            # 峰值特征
            peaks, peak_properties = signal.find_peaks(data, height=np.mean(data))
            valleys, valley_properties = signal.find_peaks(-data, height=-np.mean(data))
            
            # 峰值数量
            features.extend([
                len(peaks) / len(data),
                len(valleys) / len(data)
            ])
            names.extend(['peak_density', 'valley_density'])
            
            # 峰值高度统计
            if len(peaks) > 0:
                peak_heights = data[peaks]
                features.extend([
                    np.mean(peak_heights),
                    np.std(peak_heights)
                ])
                names.extend(['mean_peak_height', 'std_peak_height'])
            
            # 峰值间距
            if len(peaks) > 1:
                peak_distances = np.diff(peaks)
                features.extend([
                    np.mean(peak_distances),
                    np.std(peak_distances)
                ])
                names.extend(['mean_peak_distance', 'std_peak_distance'])
            
            # 波形的上升和下降时间
            if len(peaks) > 0 and len(valleys) > 0:
                # 简化的上升/下降时间计算
                rise_times = []
                fall_times = []
                
                for peak in peaks:
                    # 找到峰值前的谷值
                    prev_valleys = valleys[valleys < peak]
                    if len(prev_valleys) > 0:
                        rise_times.append(peak - prev_valleys[-1])
                    
                    # 找到峰值后的谷值
                    next_valleys = valleys[valleys > peak]
                    if len(next_valleys) > 0:
                        fall_times.append(next_valleys[0] - peak)
                
                if rise_times:
                    features.append(np.mean(rise_times))
                    names.append('mean_rise_time')
                
                if fall_times:
                    features.append(np.mean(fall_times))
                    names.append('mean_fall_time')
            
            # 信号的对称性
            if len(data) > 10:
                # 计算信号的对称性（与中心的对称程度）
                center = len(data) // 2
                left_half = data[:center]
                right_half = data[-center:]
                
                if len(left_half) == len(right_half):
                    symmetry = np.corrcoef(left_half, right_half[::-1])[0, 1]
                    if not np.isnan(symmetry):
                        features.append(symmetry)
                        names.append('signal_symmetry')
            
            # 信号的平滑度
            if len(data) > 2:
                second_diff = np.diff(data, n=2)
                smoothness = np.sum(second_diff ** 2) / len(data)
                features.append(smoothness)
                names.append('signal_smoothness')
            
            # 信号的复杂度（基于Lempel-Ziv复杂度的简化版本）
            def lz_complexity(data, normalize=True):
                # 二值化
                binary_data = (data > np.median(data)).astype(int)
                
                n = len(binary_data)
                i, k, l = 0, 1, 1
                c = 1
                k_max = 1
                
                while k + l <= n:
                    if binary_data[i + l - 1] == binary_data[k + l - 1]:
                        l += 1
                    else:
                        if l > k_max:
                            k_max = l
                        i = k
                        k += 1
                        l = 1
                        c += 1
                
                if normalize:
                    return c / (n / np.log2(n)) if n > 1 else 1
                else:
                    return c
            
            if len(data) > 10:
                complexity = lz_complexity(data)
                features.append(complexity)
                names.append('lz_complexity')
            
        except Exception as e:
            logger.error(f"提取形态学特征失败: {e}")
        
        return features, names
    
    def _handle_nan_values(self, features: np.ndarray) -> np.ndarray:
        """
        处理NaN值
        
        Args:
            features: 特征数组
            
        Returns:
            np.ndarray: 处理后的特征数组
        """
        try:
            # 替换NaN为0
            features = np.nan_to_num(features, nan=0.0, posinf=1e6, neginf=-1e6)
            
            # 替换无穷值
            features = np.clip(features, -1e6, 1e6)
            
            return features
            
        except Exception as e:
            logger.error(f"处理NaN值失败: {e}")
            return features
    
    def _postprocess_features(self, features: np.ndarray) -> np.ndarray:
        """
        特征后处理
        
        Args:
            features: 特征数组
            
        Returns:
            np.ndarray: 后处理的特征数组
        """
        try:
            # 标准化
            if self.scaler is not None and len(features) > 0:
                features = features.reshape(1, -1)
                features = self.scaler.fit_transform(features).flatten()
            
            # PCA降维
            if self.pca is not None and len(features) > self.config.pca_components:
                features = features.reshape(1, -1)
                features = self.pca.fit_transform(features).flatten()
            
            return features
            
        except Exception as e:
            logger.error(f"特征后处理失败: {e}")
            return features
    
    def _create_empty_features(self) -> ExtractedFeatures:
        """
        创建空特征结果
        
        Returns:
            ExtractedFeatures: 空特征结果
        """
        return ExtractedFeatures(
            features=np.array([]),
            feature_names=[],
            feature_categories=[],
            metadata={"error": "特征提取失败"}
        )
    
    def _update_statistics(self, result: ExtractedFeatures):
        """
        更新统计信息
        
        Args:
            result: 特征提取结果
        """
        try:
            import time
            
            # 更新特征数量统计
            total_extractions = self.statistics["successful_extractions"]
            current_avg = self.statistics["average_feature_count"]
            feature_count = len(result.features)
            
            self.statistics["average_feature_count"] = (
                (current_avg * (total_extractions - 1) + feature_count) / total_extractions
            )
            
            self.statistics["last_extraction_time"] = time.time()
            
        except Exception as e:
            logger.error(f"更新统计信息失败: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            **self.statistics,
            "config": {
                "categories": [cat.value for cat in self.config.categories],
                "sampling_rate": self.config.sampling_rate,
                "window_size": self.config.window_size,
                "normalize_features": self.config.normalize_features
            }
        }
    
    def get_feature_info(self) -> Dict[str, Any]:
        """
        获取特征信息
        
        Returns:
            Dict[str, Any]: 特征信息
        """
        feature_info = {}
        
        for category in self.config.categories:
            if category in self.feature_extractors:
                # 创建示例数据来获取特征名称
                try:
                    dummy_data = np.random.randn(100)
                    _, names = self.feature_extractors[category](dummy_data, "test")
                    feature_info[category.value] = {
                        "count": len(names),
                        "names": names
                    }
                except Exception as e:
                    feature_info[category.value] = {
                        "count": 0,
                        "names": [],
                        "error": str(e)
                    }
        
        return feature_info