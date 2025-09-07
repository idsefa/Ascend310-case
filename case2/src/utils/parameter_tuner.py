#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
参数调优模块

提供自动化的参数优化功能
"""

import os
import json
import time
import copy
import random
from typing import Dict, Any, List, Tuple, Optional, Callable
import logging
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import yaml

@dataclass
class ParameterRange:
    """
    参数范围定义
    """
    name: str
    min_value: float
    max_value: float
    step: float = 0.1
    param_type: str = 'float'  # float, int, bool, choice
    choices: Optional[List[Any]] = None
    
@dataclass
class OptimizationResult:
    """
    优化结果
    """
    parameters: Dict[str, Any]
    score: float
    metrics: Dict[str, float]
    iteration: int
    timestamp: str
    
class ParameterTuner:
    """
    参数调优器
    
    支持多种优化算法进行参数调优
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化参数调优器
        
        Args:
            config: 调优配置
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # 调优配置
        self.algorithm = self.config.get('algorithm', 'grid_search')  # grid_search, random_search, bayesian, genetic
        self.max_iterations = self.config.get('max_iterations', 100)
        self.max_time = self.config.get('max_time', 3600)  # 秒
        self.early_stopping = self.config.get('early_stopping', True)
        self.patience = self.config.get('patience', 10)
        self.n_jobs = self.config.get('n_jobs', 1)
        
        # 参数空间
        self.parameter_ranges: List[ParameterRange] = []
        self.base_config = {}
        
        # 优化历史
        self.optimization_history: List[OptimizationResult] = []
        self.best_result: Optional[OptimizationResult] = None
        
        # 评估函数
        self.evaluation_function: Optional[Callable] = None
        
        # 状态
        self.is_running = False
        self.start_time = None
        
    def add_parameter_range(self, 
                           name: str,
                           min_value: float,
                           max_value: float,
                           step: float = 0.1,
                           param_type: str = 'float',
                           choices: Optional[List[Any]] = None):
        """
        添加参数范围
        
        Args:
            name: 参数名称
            min_value: 最小值
            max_value: 最大值
            step: 步长
            param_type: 参数类型
            choices: 选择列表（用于choice类型）
        """
        param_range = ParameterRange(
            name=name,
            min_value=min_value,
            max_value=max_value,
            step=step,
            param_type=param_type,
            choices=choices
        )
        self.parameter_ranges.append(param_range)
        
    def set_base_config(self, config: Dict[str, Any]):
        """
        设置基础配置
        
        Args:
            config: 基础配置
        """
        self.base_config = copy.deepcopy(config)
        
    def set_evaluation_function(self, func: Callable[[Dict[str, Any]], float]):
        """
        设置评估函数
        
        Args:
            func: 评估函数，输入配置，返回分数（越高越好）
        """
        self.evaluation_function = func
        
    def optimize(self) -> OptimizationResult:
        """
        开始优化
        
        Returns:
            最佳优化结果
        """
        if not self.evaluation_function:
            raise ValueError("未设置评估函数")
            
        if not self.parameter_ranges:
            raise ValueError("未设置参数范围")
            
        self.logger.info(f"开始参数优化，算法: {self.algorithm}")
        self.is_running = True
        self.start_time = time.time()
        
        try:
            if self.algorithm == 'grid_search':
                result = self._grid_search()
            elif self.algorithm == 'random_search':
                result = self._random_search()
            elif self.algorithm == 'bayesian':
                result = self._bayesian_optimization()
            elif self.algorithm == 'genetic':
                result = self._genetic_algorithm()
            else:
                raise ValueError(f"不支持的优化算法: {self.algorithm}")
                
            self.best_result = result
            self.logger.info(f"优化完成，最佳分数: {result.score:.4f}")
            return result
            
        finally:
            self.is_running = False
            
    def _grid_search(self) -> OptimizationResult:
        """
        网格搜索
        
        Returns:
            最佳结果
        """
        self.logger.info("执行网格搜索")
        
        # 生成参数组合
        param_combinations = self._generate_grid_combinations()
        
        self.logger.info(f"总共 {len(param_combinations)} 个参数组合")
        
        best_result = None
        no_improvement_count = 0
        
        for i, params in enumerate(param_combinations):
            if not self.is_running:
                break
                
            # 检查时间限制
            if time.time() - self.start_time > self.max_time:
                self.logger.info("达到时间限制，停止优化")
                break
                
            # 评估参数
            result = self._evaluate_parameters(params, i)
            self.optimization_history.append(result)
            
            # 更新最佳结果
            if best_result is None or result.score > best_result.score:
                best_result = result
                no_improvement_count = 0
                self.logger.info(f"发现更好的参数组合，分数: {result.score:.4f}")
            else:
                no_improvement_count += 1
                
            # 早停检查
            if self.early_stopping and no_improvement_count >= self.patience:
                self.logger.info(f"连续 {self.patience} 次无改进，提前停止")
                break
                
            # 进度报告
            if (i + 1) % 10 == 0:
                self.logger.info(f"已完成 {i + 1}/{len(param_combinations)} 个组合")
                
        return best_result
        
    def _random_search(self) -> OptimizationResult:
        """
        随机搜索
        
        Returns:
            最佳结果
        """
        self.logger.info("执行随机搜索")
        
        best_result = None
        no_improvement_count = 0
        
        for i in range(self.max_iterations):
            if not self.is_running:
                break
                
            # 检查时间限制
            if time.time() - self.start_time > self.max_time:
                self.logger.info("达到时间限制，停止优化")
                break
                
            # 随机生成参数
            params = self._generate_random_parameters()
            
            # 评估参数
            result = self._evaluate_parameters(params, i)
            self.optimization_history.append(result)
            
            # 更新最佳结果
            if best_result is None or result.score > best_result.score:
                best_result = result
                no_improvement_count = 0
                self.logger.info(f"发现更好的参数组合，分数: {result.score:.4f}")
            else:
                no_improvement_count += 1
                
            # 早停检查
            if self.early_stopping and no_improvement_count >= self.patience:
                self.logger.info(f"连续 {self.patience} 次无改进，提前停止")
                break
                
            # 进度报告
            if (i + 1) % 10 == 0:
                self.logger.info(f"已完成 {i + 1}/{self.max_iterations} 次迭代")
                
        return best_result
        
    def _bayesian_optimization(self) -> OptimizationResult:
        """
        贝叶斯优化
        
        Returns:
            最佳结果
        """
        try:
            from sklearn.gaussian_process import GaussianProcessRegressor
            from sklearn.gaussian_process.kernels import Matern
            from scipy.optimize import minimize
        except ImportError:
            self.logger.warning("scikit-learn未安装，回退到随机搜索")
            return self._random_search()
            
        self.logger.info("执行贝叶斯优化")
        
        # 初始化高斯过程
        kernel = Matern(length_scale=1.0, nu=2.5)
        gp = GaussianProcessRegressor(kernel=kernel, alpha=1e-6, normalize_y=True)
        
        # 初始随机采样
        n_initial = min(10, self.max_iterations // 4)
        X_sample = []
        y_sample = []
        
        best_result = None
        
        for i in range(n_initial):
            params = self._generate_random_parameters()
            result = self._evaluate_parameters(params, i)
            self.optimization_history.append(result)
            
            X_sample.append(self._params_to_vector(params))
            y_sample.append(result.score)
            
            if best_result is None or result.score > best_result.score:
                best_result = result
                
        # 贝叶斯优化循环
        for i in range(n_initial, self.max_iterations):
            if not self.is_running:
                break
                
            # 拟合高斯过程
            gp.fit(X_sample, y_sample)
            
            # 获取下一个采样点
            next_params = self._acquisition_function(gp)
            
            # 评估参数
            result = self._evaluate_parameters(next_params, i)
            self.optimization_history.append(result)
            
            # 更新样本
            X_sample.append(self._params_to_vector(next_params))
            y_sample.append(result.score)
            
            # 更新最佳结果
            if result.score > best_result.score:
                best_result = result
                self.logger.info(f"发现更好的参数组合，分数: {result.score:.4f}")
                
        return best_result
        
    def _genetic_algorithm(self) -> OptimizationResult:
        """
        遗传算法
        
        Returns:
            最佳结果
        """
        self.logger.info("执行遗传算法")
        
        population_size = self.config.get('population_size', 20)
        mutation_rate = self.config.get('mutation_rate', 0.1)
        crossover_rate = self.config.get('crossover_rate', 0.8)
        
        # 初始化种群
        population = []
        for _ in range(population_size):
            params = self._generate_random_parameters()
            population.append(params)
            
        best_result = None
        generation = 0
        
        while generation < self.max_iterations and self.is_running:
            # 评估种群
            fitness_scores = []
            for i, params in enumerate(population):
                result = self._evaluate_parameters(params, generation * population_size + i)
                self.optimization_history.append(result)
                fitness_scores.append(result.score)
                
                if best_result is None or result.score > best_result.score:
                    best_result = result
                    
            # 选择
            selected_indices = self._tournament_selection(fitness_scores, population_size)
            selected_population = [population[i] for i in selected_indices]
            
            # 交叉和变异
            new_population = []
            for i in range(0, population_size, 2):
                parent1 = selected_population[i]
                parent2 = selected_population[min(i + 1, population_size - 1)]
                
                if random.random() < crossover_rate:
                    child1, child2 = self._crossover(parent1, parent2)
                else:
                    child1, child2 = parent1.copy(), parent2.copy()
                    
                if random.random() < mutation_rate:
                    child1 = self._mutate(child1)
                if random.random() < mutation_rate:
                    child2 = self._mutate(child2)
                    
                new_population.extend([child1, child2])
                
            population = new_population[:population_size]
            generation += 1
            
            if generation % 5 == 0:
                self.logger.info(f"第 {generation} 代，最佳分数: {best_result.score:.4f}")
                
        return best_result
        
    def _generate_grid_combinations(self) -> List[Dict[str, Any]]:
        """
        生成网格搜索的参数组合
        
        Returns:
            参数组合列表
        """
        import itertools
        
        param_values = []
        param_names = []
        
        for param_range in self.parameter_ranges:
            param_names.append(param_range.name)
            
            if param_range.param_type == 'choice':
                values = param_range.choices
            elif param_range.param_type == 'bool':
                values = [True, False]
            elif param_range.param_type == 'int':
                values = list(range(int(param_range.min_value), 
                                  int(param_range.max_value) + 1, 
                                  int(param_range.step)))
            else:  # float
                values = []
                current = param_range.min_value
                while current <= param_range.max_value:
                    values.append(current)
                    current += param_range.step
                    
            param_values.append(values)
            
        # 生成所有组合
        combinations = []
        for combination in itertools.product(*param_values):
            params = dict(zip(param_names, combination))
            combinations.append(params)
            
        return combinations
        
    def _generate_random_parameters(self) -> Dict[str, Any]:
        """
        生成随机参数
        
        Returns:
            随机参数字典
        """
        params = {}
        
        for param_range in self.parameter_ranges:
            if param_range.param_type == 'choice':
                value = random.choice(param_range.choices)
            elif param_range.param_type == 'bool':
                value = random.choice([True, False])
            elif param_range.param_type == 'int':
                value = random.randint(int(param_range.min_value), int(param_range.max_value))
            else:  # float
                value = random.uniform(param_range.min_value, param_range.max_value)
                
            params[param_range.name] = value
            
        return params
        
    def _evaluate_parameters(self, params: Dict[str, Any], iteration: int) -> OptimizationResult:
        """
        评估参数组合
        
        Args:
            params: 参数字典
            iteration: 迭代次数
            
        Returns:
            评估结果
        """
        # 创建完整配置
        config = copy.deepcopy(self.base_config)
        self._update_config_with_params(config, params)
        
        # 评估
        try:
            score = self.evaluation_function(config)
            metrics = {'score': score}
        except Exception as e:
            self.logger.error(f"参数评估失败: {e}")
            score = 0.0
            metrics = {'score': score, 'error': str(e)}
            
        return OptimizationResult(
            parameters=params,
            score=score,
            metrics=metrics,
            iteration=iteration,
            timestamp=datetime.now().isoformat()
        )
        
    def _update_config_with_params(self, config: Dict[str, Any], params: Dict[str, Any]):
        """
        用参数更新配置
        
        Args:
            config: 配置字典
            params: 参数字典
        """
        for param_name, value in params.items():
            # 支持嵌套参数，如 "detection.confidence_threshold"
            keys = param_name.split('.')
            current = config
            
            for key in keys[:-1]:
                if key not in current:
                    current[key] = {}
                current = current[key]
                
            current[keys[-1]] = value
            
    def _params_to_vector(self, params: Dict[str, Any]) -> List[float]:
        """
        将参数字典转换为向量
        
        Args:
            params: 参数字典
            
        Returns:
            参数向量
        """
        vector = []
        
        for param_range in self.parameter_ranges:
            value = params[param_range.name]
            
            if param_range.param_type == 'choice':
                # 转换为索引
                vector.append(param_range.choices.index(value))
            elif param_range.param_type == 'bool':
                vector.append(1.0 if value else 0.0)
            else:
                vector.append(float(value))
                
        return vector
        
    def _acquisition_function(self, gp) -> Dict[str, Any]:
        """
        获取函数（贝叶斯优化）
        
        Args:
            gp: 高斯过程回归器
            
        Returns:
            下一个采样点
        """
        # 简化的EI（期望改进）获取函数
        best_score = max([result.score for result in self.optimization_history])
        
        def expected_improvement(x):
            x = np.array(x).reshape(1, -1)
            mu, sigma = gp.predict(x, return_std=True)
            
            if sigma == 0:
                return 0
                
            improvement = mu - best_score
            z = improvement / sigma
            ei = improvement * self._normal_cdf(z) + sigma * self._normal_pdf(z)
            return -ei[0]  # 负号因为我们要最大化
            
        # 随机搜索最优获取点
        best_ei = float('inf')
        best_params = None
        
        for _ in range(100):
            params = self._generate_random_parameters()
            x = self._params_to_vector(params)
            ei = expected_improvement(x)
            
            if ei < best_ei:
                best_ei = ei
                best_params = params
                
        return best_params
        
    def _normal_cdf(self, x):
        """标准正态分布累积分布函数"""
        return 0.5 * (1 + np.tanh(x / np.sqrt(2)))
        
    def _normal_pdf(self, x):
        """标准正态分布概率密度函数"""
        return np.exp(-0.5 * x**2) / np.sqrt(2 * np.pi)
        
    def _tournament_selection(self, fitness_scores: List[float], size: int) -> List[int]:
        """
        锦标赛选择
        
        Args:
            fitness_scores: 适应度分数
            size: 选择数量
            
        Returns:
            选择的索引
        """
        selected = []
        tournament_size = 3
        
        for _ in range(size):
            tournament_indices = random.sample(range(len(fitness_scores)), 
                                             min(tournament_size, len(fitness_scores)))
            winner = max(tournament_indices, key=lambda i: fitness_scores[i])
            selected.append(winner)
            
        return selected
        
    def _crossover(self, parent1: Dict[str, Any], parent2: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        交叉操作
        
        Args:
            parent1: 父代1
            parent2: 父代2
            
        Returns:
            子代1和子代2
        """
        child1 = parent1.copy()
        child2 = parent2.copy()
        
        # 随机选择交叉点
        crossover_point = random.randint(1, len(self.parameter_ranges) - 1)
        
        for i, param_range in enumerate(self.parameter_ranges):
            if i >= crossover_point:
                param_name = param_range.name
                child1[param_name], child2[param_name] = child2[param_name], child1[param_name]
                
        return child1, child2
        
    def _mutate(self, individual: Dict[str, Any]) -> Dict[str, Any]:
        """
        变异操作
        
        Args:
            individual: 个体
            
        Returns:
            变异后的个体
        """
        mutated = individual.copy()
        
        # 随机选择一个参数进行变异
        param_range = random.choice(self.parameter_ranges)
        param_name = param_range.name
        
        if param_range.param_type == 'choice':
            mutated[param_name] = random.choice(param_range.choices)
        elif param_range.param_type == 'bool':
            mutated[param_name] = not mutated[param_name]
        elif param_range.param_type == 'int':
            # 高斯变异
            current_value = mutated[param_name]
            mutation = random.gauss(0, (param_range.max_value - param_range.min_value) * 0.1)
            new_value = int(current_value + mutation)
            mutated[param_name] = max(param_range.min_value, min(param_range.max_value, new_value))
        else:  # float
            # 高斯变异
            current_value = mutated[param_name]
            mutation = random.gauss(0, (param_range.max_value - param_range.min_value) * 0.1)
            new_value = current_value + mutation
            mutated[param_name] = max(param_range.min_value, min(param_range.max_value, new_value))
            
        return mutated
        
    def save_results(self, save_path: str):
        """
        保存优化结果
        
        Args:
            save_path: 保存路径
        """
        results_data = {
            'config': self.config,
            'parameter_ranges': [asdict(pr) for pr in self.parameter_ranges],
            'optimization_history': [asdict(result) for result in self.optimization_history],
            'best_result': asdict(self.best_result) if self.best_result else None,
            'timestamp': datetime.now().isoformat()
        }
        
        with open(save_path, 'w', encoding='utf-8') as f:
            json.dump(results_data, f, indent=2, ensure_ascii=False)
            
        self.logger.info(f"优化结果已保存到: {save_path}")
        
    def load_results(self, load_path: str):
        """
        加载优化结果
        
        Args:
            load_path: 加载路径
        """
        with open(load_path, 'r', encoding='utf-8') as f:
            results_data = json.load(f)
            
        self.config = results_data['config']
        
        # 重建参数范围
        self.parameter_ranges = []
        for pr_data in results_data['parameter_ranges']:
            self.parameter_ranges.append(ParameterRange(**pr_data))
            
        # 重建优化历史
        self.optimization_history = []
        for result_data in results_data['optimization_history']:
            self.optimization_history.append(OptimizationResult(**result_data))
            
        # 重建最佳结果
        if results_data['best_result']:
            self.best_result = OptimizationResult(**results_data['best_result'])
            
        self.logger.info(f"优化结果已从 {load_path} 加载")
        
    def get_optimization_summary(self) -> Dict[str, Any]:
        """
        获取优化摘要
        
        Returns:
            优化摘要
        """
        if not self.optimization_history:
            return {'message': '没有优化历史'}
            
        scores = [result.score for result in self.optimization_history]
        
        summary = {
            'algorithm': self.algorithm,
            'total_iterations': len(self.optimization_history),
            'best_score': max(scores),
            'worst_score': min(scores),
            'average_score': np.mean(scores),
            'score_std': np.std(scores),
            'best_parameters': self.best_result.parameters if self.best_result else None,
            'parameter_ranges': [asdict(pr) for pr in self.parameter_ranges]
        }
        
        return summary
        
def create_detection_tuner(base_config: Dict[str, Any]) -> ParameterTuner:
    """
    创建检测参数调优器
    
    Args:
        base_config: 基础配置
        
    Returns:
        参数调优器
    """
    tuner = ParameterTuner({
        'algorithm': 'random_search',
        'max_iterations': 50,
        'early_stopping': True,
        'patience': 10
    })
    
    tuner.set_base_config(base_config)
    
    # 添加检测参数范围
    tuner.add_parameter_range('detection.confidence_threshold', 0.3, 0.8, 0.05)
    tuner.add_parameter_range('detection.nms_threshold', 0.3, 0.7, 0.05)
    tuner.add_parameter_range('detection.max_detections', 50, 200, 10, 'int')
    
    return tuner
    
def create_tracking_tuner(base_config: Dict[str, Any]) -> ParameterTuner:
    """
    创建跟踪参数调优器
    
    Args:
        base_config: 基础配置
        
    Returns:
        参数调优器
    """
    tuner = ParameterTuner({
        'algorithm': 'bayesian',
        'max_iterations': 30,
        'early_stopping': True,
        'patience': 8
    })
    
    tuner.set_base_config(base_config)
    
    # 添加跟踪参数范围
    tuner.add_parameter_range('tracking.deepsort.max_age', 10, 50, 5, 'int')
    tuner.add_parameter_range('tracking.deepsort.n_init', 2, 5, 1, 'int')
    tuner.add_parameter_range('tracking.deepsort.max_iou_distance', 0.5, 0.9, 0.05)
    tuner.add_parameter_range('tracking.deepsort.max_cosine_distance', 0.1, 0.4, 0.05)
    
    return tuner