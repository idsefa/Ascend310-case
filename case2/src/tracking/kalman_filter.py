import numpy as np
from scipy.linalg import cholesky, solve_triangular
from typing import Tuple

class KalmanFilter:
    """卡尔曼滤波器用于目标跟踪"""
    
    def __init__(self, std_weight_position: float = 1./20, std_weight_velocity: float = 1./160):
        """
        初始化卡尔曼滤波器
        
        Args:
            std_weight_position: 位置标准差权重
            std_weight_velocity: 速度标准差权重
        """
        ndim, dt = 4, 1.0
        
        # 状态转移矩阵 (8维状态: [x, y, a, h, vx, vy, va, vh])
        self._motion_mat = np.eye(2 * ndim, 2 * ndim)
        for i in range(ndim):
            self._motion_mat[i, ndim + i] = dt
            
        # 观测矩阵 (观测4维: [x, y, a, h])
        self._update_mat = np.eye(ndim, 2 * ndim)
        
        # 运动和观测不确定性权重
        self._std_weight_position = std_weight_position
        self._std_weight_velocity = std_weight_velocity
        
    def initiate(self, measurement: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        初始化跟踪状态
        
        Args:
            measurement: 初始观测 [center_x, center_y, aspect_ratio, height]
            
        Returns:
            mean: 初始状态均值 [x, y, a, h, vx, vy, va, vh]
            covariance: 初始状态协方差矩阵
        """
        mean_pos = measurement
        mean_vel = np.zeros_like(mean_pos)
        mean = np.r_[mean_pos, mean_vel]
        
        # 初始协方差矩阵
        std = [
            2 * self._std_weight_position * measurement[3],  # x
            2 * self._std_weight_position * measurement[3],  # y
            1e-2,                                            # a
            2 * self._std_weight_position * measurement[3],  # h
            10 * self._std_weight_velocity * measurement[3], # vx
            10 * self._std_weight_velocity * measurement[3], # vy
            1e-5,                                            # va
            10 * self._std_weight_velocity * measurement[3]  # vh
        ]
        covariance = np.diag(np.square(std))
        
        return mean, covariance
        
    def predict(self, mean: np.ndarray, covariance: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        预测下一时刻的状态
        
        Args:
            mean: 当前状态均值
            covariance: 当前状态协方差矩阵
            
        Returns:
            predicted_mean: 预测状态均值
            predicted_covariance: 预测状态协方差矩阵
        """
        # 过程噪声标准差
        std_pos = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            1e-2,
            self._std_weight_position * mean[3]
        ]
        std_vel = [
            self._std_weight_velocity * mean[3],
            self._std_weight_velocity * mean[3],
            1e-5,
            self._std_weight_velocity * mean[3]
        ]
        
        # 过程噪声协方差矩阵
        motion_cov = np.diag(np.square(np.r_[std_pos, std_vel]))
        
        # 状态预测
        predicted_mean = np.dot(self._motion_mat, mean)
        predicted_covariance = np.linalg.multi_dot((
            self._motion_mat, covariance, self._motion_mat.T)) + motion_cov
            
        return predicted_mean, predicted_covariance
        
    def project(self, mean: np.ndarray, covariance: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        将状态投影到观测空间
        
        Args:
            mean: 状态均值
            covariance: 状态协方差矩阵
            
        Returns:
            projected_mean: 投影后的观测均值
            projected_covariance: 投影后的观测协方差矩阵
        """
        # 观测噪声标准差
        std = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            1e-1,
            self._std_weight_position * mean[3]
        ]
        
        # 观测噪声协方差矩阵
        innovation_cov = np.diag(np.square(std))
        
        # 投影到观测空间
        projected_mean = np.dot(self._update_mat, mean)
        projected_covariance = np.linalg.multi_dot((
            self._update_mat, covariance, self._update_mat.T)) + innovation_cov
            
        return projected_mean, projected_covariance
        
    def update(self, mean: np.ndarray, covariance: np.ndarray, 
              measurement: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        更新状态估计
        
        Args:
            mean: 预测状态均值
            covariance: 预测状态协方差矩阵
            measurement: 观测值
            
        Returns:
            updated_mean: 更新后的状态均值
            updated_covariance: 更新后的状态协方差矩阵
        """
        # 投影到观测空间
        projected_mean, projected_cov = self.project(mean, covariance)
        
        # Cholesky分解用于数值稳定性
        chol_factor = cholesky(projected_cov, lower=True)
        
        # 计算卡尔曼增益
        kalman_gain = solve_triangular(
            chol_factor, np.dot(covariance, self._update_mat.T).T,
            lower=True).T
        kalman_gain = solve_triangular(
            chol_factor.T, kalman_gain.T, lower=False).T
            
        # 计算创新（残差）
        innovation = measurement - projected_mean
        
        # 更新状态
        updated_mean = mean + np.dot(innovation, kalman_gain.T)
        updated_covariance = covariance - np.linalg.multi_dot((
            kalman_gain, projected_cov, kalman_gain.T))
            
        return updated_mean, updated_covariance
        
    def gating_distance(self, mean: np.ndarray, covariance: np.ndarray,
                       measurements: np.ndarray, only_position: bool = False) -> np.ndarray:
        """
        计算门控距离（马氏距离）
        
        Args:
            mean: 状态均值
            covariance: 状态协方差矩阵
            measurements: 观测值数组 [N, 4]
            only_position: 是否只考虑位置信息
            
        Returns:
            distances: 门控距离数组
        """
        projected_mean, projected_cov = self.project(mean, covariance)
        
        if only_position:
            projected_mean, projected_cov = projected_mean[:2], projected_cov[:2, :2]
            measurements = measurements[:, :2]
            
        # Cholesky分解
        cholesky_factor = cholesky(projected_cov, lower=True)
        
        # 计算马氏距离
        d = measurements - projected_mean
        z = solve_triangular(cholesky_factor, d.T, lower=True)
        squared_maha = np.sum(z * z, axis=0)
        
        return squared_maha
        
    def compute_innovation_covariance(self, mean: np.ndarray, 
                                    covariance: np.ndarray) -> np.ndarray:
        """
        计算创新协方差矩阵
        
        Args:
            mean: 状态均值
            covariance: 状态协方差矩阵
            
        Returns:
            innovation_covariance: 创新协方差矩阵
        """
        _, projected_cov = self.project(mean, covariance)
        return projected_cov
        
    def likelihood(self, mean: np.ndarray, covariance: np.ndarray,
                  measurement: np.ndarray) -> float:
        """
        计算观测似然度
        
        Args:
            mean: 状态均值
            covariance: 状态协方差矩阵
            measurement: 观测值
            
        Returns:
            likelihood: 似然度
        """
        projected_mean, projected_cov = self.project(mean, covariance)
        
        # 计算创新
        innovation = measurement - projected_mean
        
        # 计算似然度
        try:
            chol_factor = cholesky(projected_cov, lower=True)
            solve = solve_triangular(chol_factor, innovation, lower=True)
            maha_dist = np.dot(solve, solve)
            
            # 多元高斯分布的似然度
            det = np.prod(np.diag(chol_factor)) ** 2
            norm_factor = 1.0 / np.sqrt((2 * np.pi) ** len(innovation) * det)
            likelihood = norm_factor * np.exp(-0.5 * maha_dist)
            
        except np.linalg.LinAlgError:
            # 数值不稳定时返回很小的似然度
            likelihood = 1e-10
            
        return likelihood