#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹图像预处理模块

本模块实现掌纹图像的预处理功能，包括：
- 图像增强
- 噪声去除
- 几何校正
- 归一化处理

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import cv2
import numpy as np
from typing import Tuple, Optional, List
from loguru import logger
import math
from scipy import ndimage
from skimage import filters, morphology, measure


class ImageProcessor:
    """
    图像预处理器
    
    负责掌纹图像的预处理和增强
    """
    
    def __init__(self, config: dict):
        """
        初始化图像处理器
        
        Args:
            config: 系统配置字典
        """
        self.config = config
        self.preprocessing_config = config.get('preprocessing', {})
        self.data_config = config.get('data', {})
        
        # 目标图像尺寸
        self.target_size = tuple(self.data_config.get('image_size', [224, 224]))
        
        logger.info(f"图像处理器初始化完成，目标尺寸: {self.target_size}")
    
    def process(self, image: np.ndarray) -> np.ndarray:
        """
        完整的图像预处理流程
        
        Args:
            image: 输入图像
            
        Returns:
            处理后的图像
        """
        if image is None:
            logger.error("输入图像为空")
            return None
        
        try:
            # 1. 几何校正
            corrected_image = self.geometric_correction(image)
            
            # 2. 图像增强
            enhanced_image = self.enhance_image(corrected_image)
            
            # 3. 噪声去除
            denoised_image = self.denoise_image(enhanced_image)
            
            # 4. 尺寸归一化
            normalized_image = self.resize_and_normalize(denoised_image)
            
            return normalized_image
            
        except Exception as e:
            logger.error(f"图像处理过程中发生错误: {e}")
            return None
    
    def geometric_correction(self, image: np.ndarray) -> np.ndarray:
        """
        几何校正
        
        Args:
            image: 输入图像
            
        Returns:
            校正后的图像
        """
        geometric_config = self.preprocessing_config.get('geometric', {})
        
        corrected_image = image.copy()
        
        # 旋转校正
        if geometric_config.get('rotation_correction', True):
            corrected_image = self.correct_rotation(corrected_image)
        
        # 透视校正
        if geometric_config.get('perspective_correction', True):
            corrected_image = self.correct_perspective(corrected_image)
        
        return corrected_image
    
    def correct_rotation(self, image: np.ndarray) -> np.ndarray:
        """
        旋转校正
        
        Args:
            image: 输入图像
            
        Returns:
            校正后的图像
        """
        try:
            # 转换为灰度图
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # 检测边缘
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)
            
            # 霍夫直线检测
            lines = cv2.HoughLines(edges, 1, np.pi/180, threshold=100)
            
            if lines is not None and len(lines) > 0:
                # 计算主要方向角度
                angles = []
                for line in lines:
                    rho, theta = line[0]
                    angle = theta * 180 / np.pi
                    # 将角度转换到[-45, 45]范围
                    if angle > 45:
                        angle -= 90
                    elif angle < -45:
                        angle += 90
                    angles.append(angle)
                
                # 使用中位数作为校正角度
                correction_angle = np.median(angles)
                
                # 如果角度偏差较大，进行旋转校正
                if abs(correction_angle) > 2:  # 阈值可调整
                    h, w = image.shape[:2]
                    center = (w // 2, h // 2)
                    
                    # 计算旋转矩阵
                    rotation_matrix = cv2.getRotationMatrix2D(center, -correction_angle, 1.0)
                    
                    # 应用旋转
                    corrected_image = cv2.warpAffine(image, rotation_matrix, (w, h), 
                                                   flags=cv2.INTER_LINEAR,
                                                   borderMode=cv2.BORDER_REFLECT)
                    
                    logger.debug(f"旋转校正: {correction_angle:.2f}度")
                    return corrected_image
            
            return image
            
        except Exception as e:
            logger.warning(f"旋转校正失败: {e}")
            return image
    
    def correct_perspective(self, image: np.ndarray) -> np.ndarray:
        """
        透视校正
        
        Args:
            image: 输入图像
            
        Returns:
            校正后的图像
        """
        try:
            # 转换为灰度图
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # 查找轮廓
            contours, _ = cv2.findContours(gray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # 找到最大轮廓（假设是手掌轮廓）
                largest_contour = max(contours, key=cv2.contourArea)
                
                # 轮廓近似
                epsilon = 0.02 * cv2.arcLength(largest_contour, True)
                approx = cv2.approxPolyDP(largest_contour, epsilon, True)
                
                # 如果近似轮廓有4个点，进行透视校正
                if len(approx) == 4:
                    # 排序角点
                    pts = approx.reshape(4, 2)
                    rect = self._order_points(pts)
                    
                    # 计算目标矩形尺寸
                    (tl, tr, br, bl) = rect
                    widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
                    widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
                    maxWidth = max(int(widthA), int(widthB))
                    
                    heightA = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
                    heightB = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
                    maxHeight = max(int(heightA), int(heightB))
                    
                    # 目标点
                    dst = np.array([
                        [0, 0],
                        [maxWidth - 1, 0],
                        [maxWidth - 1, maxHeight - 1],
                        [0, maxHeight - 1]
                    ], dtype="float32")
                    
                    # 计算透视变换矩阵
                    M = cv2.getPerspectiveTransform(rect, dst)
                    
                    # 应用透视变换
                    warped = cv2.warpPerspective(image, M, (maxWidth, maxHeight))
                    
                    logger.debug("透视校正完成")
                    return warped
            
            return image
            
        except Exception as e:
            logger.warning(f"透视校正失败: {e}")
            return image
    
    def _order_points(self, pts: np.ndarray) -> np.ndarray:
        """
        排序四个角点：左上、右上、右下、左下
        
        Args:
            pts: 四个角点
            
        Returns:
            排序后的角点
        """
        rect = np.zeros((4, 2), dtype="float32")
        
        # 左上角点的和最小，右下角点的和最大
        s = pts.sum(axis=1)
        rect[0] = pts[np.argmin(s)]
        rect[2] = pts[np.argmax(s)]
        
        # 右上角点的差最小，左下角点的差最大
        diff = np.diff(pts, axis=1)
        rect[1] = pts[np.argmin(diff)]
        rect[3] = pts[np.argmax(diff)]
        
        return rect
    
    def enhance_image(self, image: np.ndarray) -> np.ndarray:
        """
        图像增强
        
        Args:
            image: 输入图像
            
        Returns:
            增强后的图像
        """
        enhancement_config = self.preprocessing_config.get('enhancement', {})
        
        enhanced_image = image.copy()
        
        # 直方图均衡化
        if enhancement_config.get('histogram_equalization', True):
            enhanced_image = self.histogram_equalization(enhanced_image)
        
        # 锐化
        if enhancement_config.get('sharpen', True):
            enhanced_image = self.sharpen_image(enhanced_image)
        
        # 高斯模糊（可选）
        if enhancement_config.get('gaussian_blur', False):
            enhanced_image = cv2.GaussianBlur(enhanced_image, (3, 3), 0)
        
        return enhanced_image
    
    def histogram_equalization(self, image: np.ndarray) -> np.ndarray:
        """
        直方图均衡化
        
        Args:
            image: 输入图像
            
        Returns:
            均衡化后的图像
        """
        if len(image.shape) == 3:
            # 彩色图像：转换到LAB空间，只对L通道进行均衡化
            lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            
            # 对L通道进行CLAHE（限制对比度自适应直方图均衡化）
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            l = clahe.apply(l)
            
            # 合并通道并转换回BGR
            lab = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        else:
            # 灰度图像：直接进行CLAHE
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(image)
        
        return enhanced
    
    def sharpen_image(self, image: np.ndarray) -> np.ndarray:
        """
        图像锐化
        
        Args:
            image: 输入图像
            
        Returns:
            锐化后的图像
        """
        # 锐化核
        kernel = np.array([[-1, -1, -1],
                          [-1,  9, -1],
                          [-1, -1, -1]])
        
        # 应用锐化
        sharpened = cv2.filter2D(image, -1, kernel)
        
        # 混合原图和锐化图像
        alpha = 0.7  # 锐化强度
        enhanced = cv2.addWeighted(image, 1 - alpha, sharpened, alpha, 0)
        
        return enhanced
    
    def denoise_image(self, image: np.ndarray) -> np.ndarray:
        """
        图像去噪
        
        Args:
            image: 输入图像
            
        Returns:
            去噪后的图像
        """
        denoising_config = self.preprocessing_config.get('denoising', {})
        method = denoising_config.get('method', 'bilateral')
        
        if method == 'bilateral':
            # 双边滤波
            sigma_color = denoising_config.get('sigma_color', 75)
            sigma_space = denoising_config.get('sigma_space', 75)
            
            if len(image.shape) == 3:
                denoised = cv2.bilateralFilter(image, 9, sigma_color, sigma_space)
            else:
                denoised = cv2.bilateralFilter(image, 9, sigma_color, sigma_space)
        
        elif method == 'gaussian':
            # 高斯滤波
            denoised = cv2.GaussianBlur(image, (5, 5), 0)
        
        elif method == 'median':
            # 中值滤波
            denoised = cv2.medianBlur(image, 5)
        
        elif method == 'morphological':
            # 形态学去噪
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            denoised = cv2.morphologyEx(image, cv2.MORPH_CLOSE, kernel)
            denoised = cv2.morphologyEx(denoised, cv2.MORPH_OPEN, kernel)
        
        else:
            logger.warning(f"未知的去噪方法: {method}，使用双边滤波")
            denoised = cv2.bilateralFilter(image, 9, 75, 75)
        
        return denoised
    
    def resize_and_normalize(self, image: np.ndarray) -> np.ndarray:
        """
        尺寸调整和归一化
        
        Args:
            image: 输入图像
            
        Returns:
            归一化后的图像
        """
        # 调整尺寸
        resized = cv2.resize(image, self.target_size, interpolation=cv2.INTER_LINEAR)
        
        # 数据类型转换和归一化
        if resized.dtype != np.float32:
            normalized = resized.astype(np.float32) / 255.0
        else:
            normalized = resized / 255.0 if resized.max() > 1.0 else resized
        
        # 确保值在[0, 1]范围内
        normalized = np.clip(normalized, 0.0, 1.0)
        
        return normalized
    
    def extract_palm_region(self, image: np.ndarray) -> np.ndarray:
        """
        提取掌纹区域
        
        Args:
            image: 输入图像
            
        Returns:
            掌纹区域图像
        """
        try:
            # 转换为灰度图
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # 二值化
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # 形态学操作
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
            binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
            
            # 查找轮廓
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # 找到最大轮廓
                largest_contour = max(contours, key=cv2.contourArea)
                
                # 创建掩码
                mask = np.zeros(gray.shape, dtype=np.uint8)
                cv2.fillPoly(mask, [largest_contour], 255)
                
                # 应用掩码
                if len(image.shape) == 3:
                    result = cv2.bitwise_and(image, image, mask=mask)
                else:
                    result = cv2.bitwise_and(image, image, mask=mask)
                
                return result
            
            return image
            
        except Exception as e:
            logger.warning(f"掌纹区域提取失败: {e}")
            return image
    
    def enhance_palm_lines(self, image: np.ndarray) -> np.ndarray:
        """
        增强掌纹线条
        
        Args:
            image: 输入图像
            
        Returns:
            线条增强后的图像
        """
        try:
            # 转换为灰度图
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Gabor滤波器增强纹理
            enhanced = np.zeros_like(gray, dtype=np.float32)
            
            # 多方向Gabor滤波
            for theta in range(0, 180, 30):  # 6个方向
                kernel = cv2.getGaborKernel((21, 21), 3, np.radians(theta), 
                                          2*np.pi*0.1, 0.5, 0, ktype=cv2.CV_32F)
                filtered = cv2.filter2D(gray, cv2.CV_8UC3, kernel)
                enhanced += filtered.astype(np.float32)
            
            # 归一化
            enhanced = cv2.normalize(enhanced, None, 0, 255, cv2.NORM_MINMAX)
            enhanced = enhanced.astype(np.uint8)
            
            return enhanced
            
        except Exception as e:
            logger.warning(f"掌纹线条增强失败: {e}")
            return image
    
    def get_processing_stats(self, original: np.ndarray, processed: np.ndarray) -> dict:
        """
        获取处理统计信息
        
        Args:
            original: 原始图像
            processed: 处理后图像
            
        Returns:
            统计信息字典
        """
        stats = {}
        
        try:
            # 原始图像统计
            if len(original.shape) == 3:
                orig_gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)
            else:
                orig_gray = original
            
            stats['original'] = {
                'shape': original.shape,
                'mean': float(np.mean(orig_gray)),
                'std': float(np.std(orig_gray)),
                'min': float(np.min(orig_gray)),
                'max': float(np.max(orig_gray))
            }
            
            # 处理后图像统计
            if len(processed.shape) == 3:
                proc_gray = cv2.cvtColor(processed, cv2.COLOR_BGR2GRAY)
            else:
                proc_gray = processed
            
            stats['processed'] = {
                'shape': processed.shape,
                'mean': float(np.mean(proc_gray)),
                'std': float(np.std(proc_gray)),
                'min': float(np.min(proc_gray)),
                'max': float(np.max(proc_gray))
            }
            
            # 质量改善指标
            stats['improvement'] = {
                'contrast_ratio': float(np.std(proc_gray) / np.std(orig_gray)),
                'brightness_change': float(np.mean(proc_gray) - np.mean(orig_gray))
            }
            
        except Exception as e:
            logger.error(f"统计信息计算失败: {e}")
        
        return stats


if __name__ == "__main__":
    # 测试代码
    import yaml
    
    # 加载配置
    with open("../../config/config.yaml", 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 创建图像处理器
    processor = ImageProcessor(config)
    
    # 测试图像处理
    test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    
    print("开始测试图像处理...")
    processed_image = processor.process(test_image)
    
    if processed_image is not None:
        print(f"处理成功，输出尺寸: {processed_image.shape}")
        
        # 获取统计信息
        stats = processor.get_processing_stats(test_image, processed_image)
        print(f"处理统计: {stats}")
    else:
        print("处理失败")