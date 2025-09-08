#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
预测工具函数
提供便捷的预测功能和辅助函数
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass
from enum import Enum
import time
from loguru import logger

from .trend_predictor import TrendPredictor, PredictionConfig, PredictionPoint
from .time_series_predictor import TimeSeriesPredictor, TimeSeriesConfig, TimeSeriesData


class PredictionStrategy(Enum):
    """预测策略"""
    TREND_ONLY = "trend_only"          # 仅趋势预测
    TIME_SERIES = "time_series"        # 时间序列预测
    ENSEMBLE = "ensemble"              # 集成预测
    AUTO = "auto"                      # 自动选择


@dataclass
class QuickPredictionConfig:
    """快速预测配置"""
    strategy: PredictionStrategy = PredictionStrategy.AUTO
    prediction_horizon: int = 24
    confidence_level: float = 0.95
    auto_detect_seasonality: bool = True
    enable_trend_analysis: bool = True
    use_confidence_intervals: bool = True
    min_data_points: int = 10


@dataclass
class PredictionSummary:
    """预测摘要"""
    strategy_used: PredictionStrategy
    prediction_count: int
    mean_prediction: float
    trend_direction: str
    seasonality_detected: bool
    confidence_level: float
    prediction_quality: str  # "high", "medium", "low"
    recommendations: List[str]


def quick_predict(data: Union[np.ndarray, pd.DataFrame, List], 
                 config: Optional[QuickPredictionConfig] = None) -> Dict[str, Any]:
    """
    快速预测函数
    
    Args:
        data: 输入数据
        config: 预测配置
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    try:
        if config is None:
            config = QuickPredictionConfig()
        
        logger.info(f"开始快速预测，数据点数: {len(data)}")
        
        # 数据预处理
        processed_data = _prepare_prediction_data(data)
        
        if len(processed_data) < config.min_data_points:
            logger.warning(f"数据点不足: {len(processed_data)} < {config.min_data_points}")
            return _create_fallback_prediction(processed_data, config)
        
        # 选择预测策略
        strategy = _select_prediction_strategy(processed_data, config)
        
        # 执行预测
        if strategy == PredictionStrategy.TREND_ONLY:
            result = _predict_with_trend_only(processed_data, config)
        elif strategy == PredictionStrategy.TIME_SERIES:
            result = _predict_with_time_series(processed_data, config)
        elif strategy == PredictionStrategy.ENSEMBLE:
            result = _predict_with_ensemble(processed_data, config)
        else:
            result = _predict_with_auto_strategy(processed_data, config)
        
        # 添加预测摘要
        result["summary"] = _create_prediction_summary(result, strategy)
        result["timestamp"] = time.time()
        
        logger.info(f"快速预测完成，策略: {strategy.value}")
        return result
        
    except Exception as e:
        logger.error(f"快速预测失败: {e}")
        return {"error": str(e), "predictions": []}


def _prepare_prediction_data(data: Union[np.ndarray, pd.DataFrame, List]) -> np.ndarray:
    """
    准备预测数据
    
    Args:
        data: 输入数据
        
    Returns:
        np.ndarray: 处理后的数据
    """
    try:
        if isinstance(data, pd.DataFrame):
            # 取第一列数值数据
            if len(data.columns) > 0:
                data = data.iloc[:, -1].values  # 取最后一列作为数值
            else:
                data = np.array([])
        
        elif isinstance(data, list):
            data = np.array(data)
        
        elif not isinstance(data, np.ndarray):
            data = np.array([data])
        
        # 转换为浮点数并处理缺失值
        data = data.astype(float)
        
        # 移除NaN和无穷大
        valid_mask = np.isfinite(data)
        data = data[valid_mask]
        
        return data
        
    except Exception as e:
        logger.warning(f"数据预处理失败: {e}")
        return np.array([])


def _select_prediction_strategy(data: np.ndarray, config: QuickPredictionConfig) -> PredictionStrategy:
    """
    选择预测策略
    
    Args:
        data: 数据
        config: 配置
        
    Returns:
        PredictionStrategy: 选择的策略
    """
    try:
        if config.strategy != PredictionStrategy.AUTO:
            return config.strategy
        
        # 自动选择策略
        data_length = len(data)
        
        # 数据太少，使用趋势预测
        if data_length < 20:
            return PredictionStrategy.TREND_ONLY
        
        # 检测季节性
        has_seasonality = _detect_simple_seasonality(data)
        
        # 检测趋势强度
        trend_strength = _calculate_trend_strength(data)
        
        # 决策逻辑
        if has_seasonality and data_length >= 50:
            return PredictionStrategy.TIME_SERIES
        elif trend_strength > 0.3:
            return PredictionStrategy.TREND_ONLY
        elif data_length >= 100:
            return PredictionStrategy.ENSEMBLE
        else:
            return PredictionStrategy.TIME_SERIES
            
    except Exception:
        return PredictionStrategy.TREND_ONLY


def _detect_simple_seasonality(data: np.ndarray) -> bool:
    """
    简单的季节性检测
    
    Args:
        data: 数据
        
    Returns:
        bool: 是否有季节性
    """
    try:
        if len(data) < 20:
            return False
        
        # 检测常见的季节性周期
        common_periods = [7, 12, 24, 30]  # 周、月、日、月度
        
        for period in common_periods:
            if len(data) < period * 2:
                continue
            
            # 计算周期性强度
            strength = _calculate_seasonal_strength_simple(data, period)
            if strength > 0.2:
                return True
        
        return False
        
    except Exception:
        return False


def _calculate_seasonal_strength_simple(data: np.ndarray, period: int) -> float:
    """
    计算简单的季节性强度
    
    Args:
        data: 数据
        period: 周期
        
    Returns:
        float: 季节性强度
    """
    try:
        if len(data) < period * 2:
            return 0.0
        
        # 重塑数据
        n_complete_cycles = len(data) // period
        reshaped = data[:n_complete_cycles * period].reshape(n_complete_cycles, period)
        
        # 计算每个位置的方差
        position_means = np.mean(reshaped, axis=0)
        overall_mean = np.mean(data)
        
        # 季节性强度
        seasonal_variance = np.var(position_means)
        total_variance = np.var(data)
        
        if total_variance == 0:
            return 0.0
        
        return min(seasonal_variance / total_variance, 1.0)
        
    except Exception:
        return 0.0


def _calculate_trend_strength(data: np.ndarray) -> float:
    """
    计算趋势强度
    
    Args:
        data: 数据
        
    Returns:
        float: 趋势强度
    """
    try:
        if len(data) < 3:
            return 0.0
        
        # 线性回归
        x = np.arange(len(data))
        
        # 计算斜率
        slope = np.sum((x - np.mean(x)) * (data - np.mean(data))) / np.sum((x - np.mean(x))**2)
        
        # 计算R²
        y_pred = slope * x + (np.mean(data) - slope * np.mean(x))
        ss_res = np.sum((data - y_pred) ** 2)
        ss_tot = np.sum((data - np.mean(data)) ** 2)
        
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0.0
        
        return max(0.0, min(1.0, r_squared))
        
    except Exception:
        return 0.0


def _predict_with_trend_only(data: np.ndarray, config: QuickPredictionConfig) -> Dict[str, Any]:
    """
    使用趋势预测
    
    Args:
        data: 数据
        config: 配置
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    try:
        # 创建趋势预测器
        trend_config = PredictionConfig(
            prediction_horizon=config.prediction_horizon,
            confidence_level=config.confidence_level,
            enable_trend_analysis=config.enable_trend_analysis
        )
        
        predictor = TrendPredictor(trend_config)
        
        # 训练和预测
        success = predictor.fit(data)
        if not success:
            return {"error": "趋势预测器训练失败", "predictions": []}
        
        result = predictor.predict(config.prediction_horizon, config.use_confidence_intervals)
        result["strategy"] = PredictionStrategy.TREND_ONLY
        
        return result
        
    except Exception as e:
        logger.error(f"趋势预测失败: {e}")
        return {"error": str(e), "predictions": []}


def _predict_with_time_series(data: np.ndarray, config: QuickPredictionConfig) -> Dict[str, Any]:
    """
    使用时间序列预测
    
    Args:
        data: 数据
        config: 配置
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    try:
        # 创建时间序列预测器
        ts_config = TimeSeriesConfig(
            prediction_horizon=config.prediction_horizon,
            confidence_level=config.confidence_level,
            detect_multiple_seasonality=config.auto_detect_seasonality
        )
        
        predictor = TimeSeriesPredictor(ts_config)
        
        # 准备时间序列数据
        ts_data = TimeSeriesData(
            timestamps=np.arange(len(data)),
            values=data
        )
        
        # 训练和预测
        success = predictor.fit(ts_data)
        if not success:
            return {"error": "时间序列预测器训练失败", "predictions": []}
        
        result = predictor.predict(config.prediction_horizon, config.use_confidence_intervals)
        result["strategy"] = PredictionStrategy.TIME_SERIES
        
        return result
        
    except Exception as e:
        logger.error(f"时间序列预测失败: {e}")
        return {"error": str(e), "predictions": []}


def _predict_with_ensemble(data: np.ndarray, config: QuickPredictionConfig) -> Dict[str, Any]:
    """
    使用集成预测
    
    Args:
        data: 数据
        config: 配置
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    try:
        # 获取趋势预测结果
        trend_result = _predict_with_trend_only(data, config)
        
        # 获取时间序列预测结果
        ts_result = _predict_with_time_series(data, config)
        
        # 检查预测结果
        if "error" in trend_result and "error" in ts_result:
            return {"error": "所有预测方法都失败", "predictions": []}
        
        # 集成预测结果
        if "error" in trend_result:
            result = ts_result
        elif "error" in ts_result:
            result = trend_result
        else:
            result = _ensemble_predictions(trend_result, ts_result, config)
        
        result["strategy"] = PredictionStrategy.ENSEMBLE
        return result
        
    except Exception as e:
        logger.error(f"集成预测失败: {e}")
        return {"error": str(e), "predictions": []}


def _predict_with_auto_strategy(data: np.ndarray, config: QuickPredictionConfig) -> Dict[str, Any]:
    """
    使用自动策略预测
    
    Args:
        data: 数据
        config: 配置
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    try:
        # 尝试时间序列预测
        ts_result = _predict_with_time_series(data, config)
        
        if "error" not in ts_result:
            ts_result["strategy"] = PredictionStrategy.AUTO
            return ts_result
        
        # 回退到趋势预测
        trend_result = _predict_with_trend_only(data, config)
        trend_result["strategy"] = PredictionStrategy.AUTO
        
        return trend_result
        
    except Exception as e:
        logger.error(f"自动策略预测失败: {e}")
        return {"error": str(e), "predictions": []}


def _ensemble_predictions(trend_result: Dict[str, Any], ts_result: Dict[str, Any], 
                         config: QuickPredictionConfig) -> Dict[str, Any]:
    """
    集成多个预测结果
    
    Args:
        trend_result: 趋势预测结果
        ts_result: 时间序列预测结果
        config: 配置
        
    Returns:
        Dict[str, Any]: 集成预测结果
    """
    try:
        trend_predictions = trend_result.get("predictions", [])
        ts_predictions = ts_result.get("predictions", [])
        
        if not trend_predictions or not ts_predictions:
            return ts_result if ts_predictions else trend_result
        
        # 确保预测长度一致
        min_length = min(len(trend_predictions), len(ts_predictions))
        
        # 集成预测
        ensemble_predictions = []
        
        for i in range(min_length):
            trend_pred = trend_predictions[i]
            ts_pred = ts_predictions[i]
            
            # 简单平均
            ensemble_value = (trend_pred.value + ts_pred.value) / 2
            
            # 置信区间（取较宽的）
            if (trend_pred.confidence_lower is not None and ts_pred.confidence_lower is not None):
                confidence_lower = min(trend_pred.confidence_lower, ts_pred.confidence_lower)
                confidence_upper = max(trend_pred.confidence_upper, ts_pred.confidence_upper)
            else:
                confidence_lower = trend_pred.confidence_lower or ts_pred.confidence_lower
                confidence_upper = trend_pred.confidence_upper or ts_pred.confidence_upper
            
            ensemble_pred = PredictionPoint(
                timestamp=trend_pred.timestamp,
                value=ensemble_value,
                confidence_lower=confidence_lower,
                confidence_upper=confidence_upper
            )
            
            ensemble_predictions.append(ensemble_pred)
        
        # 构建集成结果
        result = {
            "predictions": ensemble_predictions,
            "trend_analysis": ts_result.get("trend_analysis"),
            "seasonal_patterns": ts_result.get("seasonal_patterns", []),
            "ensemble_info": {
                "trend_weight": 0.5,
                "time_series_weight": 0.5,
                "trend_metrics": trend_result.get("metrics"),
                "time_series_metrics": ts_result.get("metrics")
            }
        }
        
        return result
        
    except Exception as e:
        logger.error(f"集成预测结果失败: {e}")
        return ts_result  # 回退到时间序列结果


def _create_fallback_prediction(data: np.ndarray, config: QuickPredictionConfig) -> Dict[str, Any]:
    """
    创建回退预测（数据不足时）
    
    Args:
        data: 数据
        config: 配置
        
    Returns:
        Dict[str, Any]: 回退预测结果
    """
    try:
        if len(data) == 0:
            base_value = 0.0
        else:
            base_value = data[-1]  # 使用最后一个值
        
        # 简单的常数预测
        predictions = []
        
        for i in range(config.prediction_horizon):
            timestamp = len(data) + i
            
            # 添加小的随机变化
            noise = np.random.normal(0, abs(base_value) * 0.01) if base_value != 0 else 0
            predicted_value = base_value + noise
            
            # 简单的置信区间
            margin = abs(base_value) * 0.1 if base_value != 0 else 1.0
            
            prediction = PredictionPoint(
                timestamp=timestamp,
                value=predicted_value,
                confidence_lower=predicted_value - margin,
                confidence_upper=predicted_value + margin
            )
            
            predictions.append(prediction)
        
        return {
            "predictions": predictions,
            "strategy": PredictionStrategy.TREND_ONLY,
            "warning": "数据不足，使用简单预测",
            "data_points": len(data)
        }
        
    except Exception as e:
        logger.error(f"创建回退预测失败: {e}")
        return {"error": str(e), "predictions": []}


def _create_prediction_summary(result: Dict[str, Any], strategy: PredictionStrategy) -> PredictionSummary:
    """
    创建预测摘要
    
    Args:
        result: 预测结果
        strategy: 使用的策略
        
    Returns:
        PredictionSummary: 预测摘要
    """
    try:
        predictions = result.get("predictions", [])
        
        if not predictions:
            return PredictionSummary(
                strategy_used=strategy,
                prediction_count=0,
                mean_prediction=0.0,
                trend_direction="unknown",
                seasonality_detected=False,
                confidence_level=0.95,
                prediction_quality="low",
                recommendations=["数据不足，建议收集更多数据"]
            )
        
        # 基本统计
        values = [p.value for p in predictions]
        mean_prediction = np.mean(values)
        
        # 趋势方向
        if len(values) >= 2:
            trend_slope = (values[-1] - values[0]) / (len(values) - 1)
            if abs(trend_slope) < np.std(values) * 0.1:
                trend_direction = "stable"
            elif trend_slope > 0:
                trend_direction = "increasing"
            else:
                trend_direction = "decreasing"
        else:
            trend_direction = "stable"
        
        # 季节性检测
        seasonal_patterns = result.get("seasonal_patterns", [])
        seasonality_detected = len(seasonal_patterns) > 0
        
        # 预测质量评估
        prediction_quality = _assess_prediction_quality(result)
        
        # 建议
        recommendations = _generate_recommendations(result, strategy)
        
        return PredictionSummary(
            strategy_used=strategy,
            prediction_count=len(predictions),
            mean_prediction=float(mean_prediction),
            trend_direction=trend_direction,
            seasonality_detected=seasonality_detected,
            confidence_level=result.get("confidence_level", 0.95),
            prediction_quality=prediction_quality,
            recommendations=recommendations
        )
        
    except Exception as e:
        logger.error(f"创建预测摘要失败: {e}")
        return PredictionSummary(
            strategy_used=strategy,
            prediction_count=0,
            mean_prediction=0.0,
            trend_direction="unknown",
            seasonality_detected=False,
            confidence_level=0.95,
            prediction_quality="low",
            recommendations=["预测摘要生成失败"]
        )


def _assess_prediction_quality(result: Dict[str, Any]) -> str:
    """
    评估预测质量
    
    Args:
        result: 预测结果
        
    Returns:
        str: 质量等级
    """
    try:
        # 检查验证指标
        validation_metrics = result.get("validation_metrics", {})
        
        if validation_metrics:
            # 基于R²评估
            r2_scores = []
            for method, metrics in validation_metrics.items():
                if isinstance(metrics, dict) and "r2" in metrics:
                    r2_scores.append(metrics["r2"])
            
            if r2_scores:
                avg_r2 = np.mean(r2_scores)
                if avg_r2 > 0.8:
                    return "high"
                elif avg_r2 > 0.5:
                    return "medium"
                else:
                    return "low"
        
        # 基于其他指标评估
        trend_analysis = result.get("trend_analysis")
        if trend_analysis:
            if hasattr(trend_analysis, 'r_squared') and trend_analysis.r_squared > 0.7:
                return "high"
            elif hasattr(trend_analysis, 'r_squared') and trend_analysis.r_squared > 0.4:
                return "medium"
        
        # 默认评估
        predictions = result.get("predictions", [])
        if len(predictions) > 0:
            return "medium"
        else:
            return "low"
            
    except Exception:
        return "medium"


def _generate_recommendations(result: Dict[str, Any], strategy: PredictionStrategy) -> List[str]:
    """
    生成建议
    
    Args:
        result: 预测结果
        strategy: 使用的策略
        
    Returns:
        List[str]: 建议列表
    """
    recommendations = []
    
    try:
        # 基于策略的建议
        if strategy == PredictionStrategy.TREND_ONLY:
            recommendations.append("使用了趋势预测，适合有明显趋势的数据")
        elif strategy == PredictionStrategy.TIME_SERIES:
            recommendations.append("使用了时间序列预测，能够捕捉季节性模式")
        elif strategy == PredictionStrategy.ENSEMBLE:
            recommendations.append("使用了集成预测，结合多种方法提高准确性")
        
        # 基于季节性的建议
        seasonal_patterns = result.get("seasonal_patterns", [])
        if seasonal_patterns:
            periods = [p.period for p in seasonal_patterns if hasattr(p, 'period')]
            if periods:
                recommendations.append(f"检测到周期性模式（周期: {periods}），建议关注季节性变化")
        
        # 基于趋势的建议
        trend_analysis = result.get("trend_analysis")
        if trend_analysis and hasattr(trend_analysis, 'trend_type'):
            if trend_analysis.trend_type.value == "increasing":
                recommendations.append("检测到上升趋势，预测值可能持续增长")
            elif trend_analysis.trend_type.value == "decreasing":
                recommendations.append("检测到下降趋势，预测值可能持续下降")
            else:
                recommendations.append("趋势相对稳定，预测值变化较小")
        
        # 基于数据质量的建议
        data_points = result.get("data_points", 0)
        if data_points < 50:
            recommendations.append("数据点较少，建议收集更多历史数据以提高预测准确性")
        
        # 基于置信度的建议
        predictions = result.get("predictions", [])
        if predictions and hasattr(predictions[0], 'confidence_lower'):
            if predictions[0].confidence_lower is not None:
                recommendations.append("提供了置信区间，建议关注预测的不确定性")
        
        # 默认建议
        if not recommendations:
            recommendations.append("预测已完成，建议定期更新数据以保持预测准确性")
        
        return recommendations
        
    except Exception as e:
        logger.warning(f"生成建议失败: {e}")
        return ["预测完成，建议根据实际情况调整预测参数"]


# 便捷函数
def predict_trend(data: Union[np.ndarray, List], horizon: int = 24) -> Dict[str, Any]:
    """
    便捷的趋势预测函数
    
    Args:
        data: 输入数据
        horizon: 预测时间范围
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    config = QuickPredictionConfig(
        strategy=PredictionStrategy.TREND_ONLY,
        prediction_horizon=horizon
    )
    return quick_predict(data, config)


def predict_time_series(data: Union[np.ndarray, List], horizon: int = 24) -> Dict[str, Any]:
    """
    便捷的时间序列预测函数
    
    Args:
        data: 输入数据
        horizon: 预测时间范围
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    config = QuickPredictionConfig(
        strategy=PredictionStrategy.TIME_SERIES,
        prediction_horizon=horizon
    )
    return quick_predict(data, config)


def predict_ensemble(data: Union[np.ndarray, List], horizon: int = 24) -> Dict[str, Any]:
    """
    便捷的集成预测函数
    
    Args:
        data: 输入数据
        horizon: 预测时间范围
        
    Returns:
        Dict[str, Any]: 预测结果
    """
    config = QuickPredictionConfig(
        strategy=PredictionStrategy.ENSEMBLE,
        prediction_horizon=horizon
    )
    return quick_predict(data, config)