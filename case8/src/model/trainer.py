#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势识别模型训练器
实现模型训练、验证和评估功能
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
import numpy as np
from typing import Dict, List, Tuple, Optional, Callable
import logging
import time
import os
from tqdm import tqdm
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
import seaborn as sns

from .gesture_model import GestureRecognitionModel, GestureModelConfig

class GestureLoss(nn.Module):
    """手势识别损失函数"""
    
    def __init__(self, 
                 static_weight: float = 1.0,
                 dynamic_weight: float = 1.0,
                 type_weight: float = 0.5,
                 label_smoothing: float = 0.1):
        """
        初始化损失函数
        
        Args:
            static_weight: 静态手势损失权重
            dynamic_weight: 动态手势损失权重
            type_weight: 手势类型损失权重
            label_smoothing: 标签平滑参数
        """
        super(GestureLoss, self).__init__()
        
        self.static_weight = static_weight
        self.dynamic_weight = dynamic_weight
        self.type_weight = type_weight
        
        self.static_criterion = nn.CrossEntropyLoss(label_smoothing=label_smoothing)
        self.dynamic_criterion = nn.CrossEntropyLoss(label_smoothing=label_smoothing)
        self.type_criterion = nn.CrossEntropyLoss(label_smoothing=label_smoothing)
    
    def forward(self, outputs: Dict[str, torch.Tensor], targets: Dict[str, torch.Tensor]) -> Dict[str, torch.Tensor]:
        """
        计算损失
        
        Args:
            outputs: 模型输出
            targets: 目标标签
            
        Returns:
            Dict: 各种损失值
        """
        # 静态手势损失
        static_loss = self.static_criterion(
            outputs['static_logits'], targets['static_labels']
        )
        
        # 动态手势损失
        dynamic_loss = self.dynamic_criterion(
            outputs['dynamic_logits'], targets['dynamic_labels']
        )
        
        # 手势类型损失
        type_loss = self.type_criterion(
            outputs['gesture_type_logits'], targets['gesture_type_labels']
        )
        
        # 总损失
        total_loss = (
            self.static_weight * static_loss +
            self.dynamic_weight * dynamic_loss +
            self.type_weight * type_loss
        )
        
        return {
            'total_loss': total_loss,
            'static_loss': static_loss,
            'dynamic_loss': dynamic_loss,
            'type_loss': type_loss
        }

class MetricsCalculator:
    """评估指标计算器"""
    
    def __init__(self, config: GestureModelConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
    
    def calculate_accuracy(self, predictions: torch.Tensor, targets: torch.Tensor) -> float:
        """计算准确率"""
        correct = (predictions == targets).sum().item()
        total = targets.size(0)
        return correct / total if total > 0 else 0.0
    
    def calculate_metrics(self, 
                         predictions: Dict[str, torch.Tensor], 
                         targets: Dict[str, torch.Tensor]) -> Dict[str, float]:
        """
        计算各种评估指标
        
        Args:
            predictions: 预测结果
            targets: 真实标签
            
        Returns:
            Dict: 评估指标
        """
        metrics = {}
        
        # 静态手势指标
        static_preds = predictions['static_predictions'].cpu().numpy()
        static_targets = targets['static_labels'].cpu().numpy()
        
        metrics['static_accuracy'] = accuracy_score(static_targets, static_preds)
        static_precision, static_recall, static_f1, _ = precision_recall_fscore_support(
            static_targets, static_preds, average='weighted', zero_division=0
        )
        metrics['static_precision'] = static_precision
        metrics['static_recall'] = static_recall
        metrics['static_f1'] = static_f1
        
        # 动态手势指标
        dynamic_preds = predictions['dynamic_predictions'].cpu().numpy()
        dynamic_targets = targets['dynamic_labels'].cpu().numpy()
        
        metrics['dynamic_accuracy'] = accuracy_score(dynamic_targets, dynamic_preds)
        dynamic_precision, dynamic_recall, dynamic_f1, _ = precision_recall_fscore_support(
            dynamic_targets, dynamic_preds, average='weighted', zero_division=0
        )
        metrics['dynamic_precision'] = dynamic_precision
        metrics['dynamic_recall'] = dynamic_recall
        metrics['dynamic_f1'] = dynamic_f1
        
        # 手势类型指标
        type_preds = predictions['gesture_type_predictions'].cpu().numpy()
        type_targets = targets['gesture_type_labels'].cpu().numpy()
        
        metrics['type_accuracy'] = accuracy_score(type_targets, type_preds)
        type_precision, type_recall, type_f1, _ = precision_recall_fscore_support(
            type_targets, type_preds, average='weighted', zero_division=0
        )
        metrics['type_precision'] = type_precision
        metrics['type_recall'] = type_recall
        metrics['type_f1'] = type_f1
        
        # 整体准确率
        metrics['overall_accuracy'] = (
            metrics['static_accuracy'] + 
            metrics['dynamic_accuracy'] + 
            metrics['type_accuracy']
        ) / 3
        
        return metrics
    
    def plot_confusion_matrix(self, 
                             predictions: np.ndarray, 
                             targets: np.ndarray, 
                             class_names: List[str],
                             title: str = 'Confusion Matrix',
                             save_path: Optional[str] = None):
        """
        绘制混淆矩阵
        
        Args:
            predictions: 预测结果
            targets: 真实标签
            class_names: 类别名称
            title: 图表标题
            save_path: 保存路径
        """
        cm = confusion_matrix(targets, predictions)
        
        plt.figure(figsize=(10, 8))
        sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                   xticklabels=class_names, yticklabels=class_names)
        plt.title(title)
        plt.xlabel('Predicted')
        plt.ylabel('Actual')
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.show()

class GestureTrainer:
    """手势识别模型训练器"""
    
    def __init__(self, 
                 model: GestureRecognitionModel,
                 config: GestureModelConfig,
                 device: torch.device = None):
        """
        初始化训练器
        
        Args:
            model: 手势识别模型
            config: 模型配置
            device: 计算设备
        """
        self.model = model
        self.config = config
        self.device = device if device else torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        self.model.to(self.device)
        
        # 损失函数
        self.criterion = GestureLoss()
        
        # 优化器
        self.optimizer = optim.AdamW(
            self.model.parameters(),
            lr=config.learning_rate,
            weight_decay=config.weight_decay
        )
        
        # 学习率调度器
        self.scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer, mode='min', factor=0.5, patience=10, verbose=True
        )
        
        # 评估指标计算器
        self.metrics_calculator = MetricsCalculator(config)
        
        # 训练历史
        self.train_history = {
            'loss': [], 'static_loss': [], 'dynamic_loss': [], 'type_loss': [],
            'accuracy': [], 'static_accuracy': [], 'dynamic_accuracy': [], 'type_accuracy': []
        }
        self.val_history = {
            'loss': [], 'static_loss': [], 'dynamic_loss': [], 'type_loss': [],
            'accuracy': [], 'static_accuracy': [], 'dynamic_accuracy': [], 'type_accuracy': []
        }
        
        self.logger = logging.getLogger(__name__)
        
        # 最佳模型状态
        self.best_val_loss = float('inf')
        self.best_model_state = None
    
    def train_epoch(self, train_loader: DataLoader) -> Dict[str, float]:
        """
        训练一个epoch
        
        Args:
            train_loader: 训练数据加载器
            
        Returns:
            Dict: 训练指标
        """
        self.model.train()
        
        total_loss = 0.0
        total_static_loss = 0.0
        total_dynamic_loss = 0.0
        total_type_loss = 0.0
        
        all_static_preds = []
        all_dynamic_preds = []
        all_type_preds = []
        all_static_targets = []
        all_dynamic_targets = []
        all_type_targets = []
        
        progress_bar = tqdm(train_loader, desc='Training')
        
        for batch_idx, batch in enumerate(progress_bar):
            # 移动数据到设备
            inputs = batch['sequences'].to(self.device)
            lengths = batch['lengths'].to(self.device)
            static_labels = batch['static_labels'].to(self.device)
            dynamic_labels = batch['dynamic_labels'].to(self.device)
            type_labels = batch['gesture_type_labels'].to(self.device)
            
            # 前向传播
            outputs = self.model(inputs, lengths)
            
            # 计算损失
            targets = {
                'static_labels': static_labels,
                'dynamic_labels': dynamic_labels,
                'gesture_type_labels': type_labels
            }
            
            losses = self.criterion(outputs, targets)
            
            # 反向传播
            self.optimizer.zero_grad()
            losses['total_loss'].backward()
            
            # 梯度裁剪
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            
            self.optimizer.step()
            
            # 累计损失
            total_loss += losses['total_loss'].item()
            total_static_loss += losses['static_loss'].item()
            total_dynamic_loss += losses['dynamic_loss'].item()
            total_type_loss += losses['type_loss'].item()
            
            # 收集预测结果
            predictions = self.model.predict(inputs, lengths)
            
            all_static_preds.extend(predictions['static_predictions'].cpu().numpy())
            all_dynamic_preds.extend(predictions['dynamic_predictions'].cpu().numpy())
            all_type_preds.extend(predictions['gesture_type_predictions'].cpu().numpy())
            
            all_static_targets.extend(static_labels.cpu().numpy())
            all_dynamic_targets.extend(dynamic_labels.cpu().numpy())
            all_type_targets.extend(type_labels.cpu().numpy())
            
            # 更新进度条
            progress_bar.set_postfix({
                'Loss': f'{losses["total_loss"].item():.4f}',
                'LR': f'{self.optimizer.param_groups[0]["lr"]:.6f}'
            })
        
        # 计算平均损失
        num_batches = len(train_loader)
        avg_loss = total_loss / num_batches
        avg_static_loss = total_static_loss / num_batches
        avg_dynamic_loss = total_dynamic_loss / num_batches
        avg_type_loss = total_type_loss / num_batches
        
        # 计算准确率
        static_accuracy = accuracy_score(all_static_targets, all_static_preds)
        dynamic_accuracy = accuracy_score(all_dynamic_targets, all_dynamic_preds)
        type_accuracy = accuracy_score(all_type_targets, all_type_preds)
        overall_accuracy = (static_accuracy + dynamic_accuracy + type_accuracy) / 3
        
        return {
            'loss': avg_loss,
            'static_loss': avg_static_loss,
            'dynamic_loss': avg_dynamic_loss,
            'type_loss': avg_type_loss,
            'accuracy': overall_accuracy,
            'static_accuracy': static_accuracy,
            'dynamic_accuracy': dynamic_accuracy,
            'type_accuracy': type_accuracy
        }
    
    def validate_epoch(self, val_loader: DataLoader) -> Dict[str, float]:
        """
        验证一个epoch
        
        Args:
            val_loader: 验证数据加载器
            
        Returns:
            Dict: 验证指标
        """
        self.model.eval()
        
        total_loss = 0.0
        total_static_loss = 0.0
        total_dynamic_loss = 0.0
        total_type_loss = 0.0
        
        all_static_preds = []
        all_dynamic_preds = []
        all_type_preds = []
        all_static_targets = []
        all_dynamic_targets = []
        all_type_targets = []
        
        with torch.no_grad():
            progress_bar = tqdm(val_loader, desc='Validation')
            
            for batch in progress_bar:
                # 移动数据到设备
                inputs = batch['sequences'].to(self.device)
                lengths = batch['lengths'].to(self.device)
                static_labels = batch['static_labels'].to(self.device)
                dynamic_labels = batch['dynamic_labels'].to(self.device)
                type_labels = batch['gesture_type_labels'].to(self.device)
                
                # 前向传播
                outputs = self.model(inputs, lengths)
                
                # 计算损失
                targets = {
                    'static_labels': static_labels,
                    'dynamic_labels': dynamic_labels,
                    'gesture_type_labels': type_labels
                }
                
                losses = self.criterion(outputs, targets)
                
                # 累计损失
                total_loss += losses['total_loss'].item()
                total_static_loss += losses['static_loss'].item()
                total_dynamic_loss += losses['dynamic_loss'].item()
                total_type_loss += losses['type_loss'].item()
                
                # 收集预测结果
                predictions = self.model.predict(inputs, lengths)
                
                all_static_preds.extend(predictions['static_predictions'].cpu().numpy())
                all_dynamic_preds.extend(predictions['dynamic_predictions'].cpu().numpy())
                all_type_preds.extend(predictions['gesture_type_predictions'].cpu().numpy())
                
                all_static_targets.extend(static_labels.cpu().numpy())
                all_dynamic_targets.extend(dynamic_labels.cpu().numpy())
                all_type_targets.extend(type_labels.cpu().numpy())
        
        # 计算平均损失
        num_batches = len(val_loader)
        avg_loss = total_loss / num_batches
        avg_static_loss = total_static_loss / num_batches
        avg_dynamic_loss = total_dynamic_loss / num_batches
        avg_type_loss = total_type_loss / num_batches
        
        # 计算准确率
        static_accuracy = accuracy_score(all_static_targets, all_static_preds)
        dynamic_accuracy = accuracy_score(all_dynamic_targets, all_dynamic_preds)
        type_accuracy = accuracy_score(all_type_targets, all_type_preds)
        overall_accuracy = (static_accuracy + dynamic_accuracy + type_accuracy) / 3
        
        return {
            'loss': avg_loss,
            'static_loss': avg_static_loss,
            'dynamic_loss': avg_dynamic_loss,
            'type_loss': avg_type_loss,
            'accuracy': overall_accuracy,
            'static_accuracy': static_accuracy,
            'dynamic_accuracy': dynamic_accuracy,
            'type_accuracy': type_accuracy
        }
    
    def train(self, 
              train_loader: DataLoader, 
              val_loader: DataLoader,
              num_epochs: int = None,
              save_dir: str = 'models',
              save_best_only: bool = True) -> Dict[str, List[float]]:
        """
        训练模型
        
        Args:
            train_loader: 训练数据加载器
            val_loader: 验证数据加载器
            num_epochs: 训练轮数
            save_dir: 模型保存目录
            save_best_only: 是否只保存最佳模型
            
        Returns:
            Dict: 训练历史
        """
        if num_epochs is None:
            num_epochs = self.config.num_epochs
        
        os.makedirs(save_dir, exist_ok=True)
        
        self.logger.info(f"开始训练，共 {num_epochs} 轮")
        self.logger.info(f"设备: {self.device}")
        self.logger.info(f"模型参数数量: {sum(p.numel() for p in self.model.parameters()):,}")
        
        for epoch in range(num_epochs):
            start_time = time.time()
            
            # 训练
            train_metrics = self.train_epoch(train_loader)
            
            # 验证
            val_metrics = self.validate_epoch(val_loader)
            
            # 更新学习率
            self.scheduler.step(val_metrics['loss'])
            
            # 记录历史
            for key in self.train_history.keys():
                if key in train_metrics:
                    self.train_history[key].append(train_metrics[key])
                if key in val_metrics:
                    self.val_history[key].append(val_metrics[key])
            
            # 保存最佳模型
            if val_metrics['loss'] < self.best_val_loss:
                self.best_val_loss = val_metrics['loss']
                self.best_model_state = self.model.state_dict().copy()
                
                if save_best_only:
                    self.save_model(os.path.join(save_dir, 'best_model.pth'))
            
            # 打印进度
            epoch_time = time.time() - start_time
            self.logger.info(
                f"Epoch {epoch+1}/{num_epochs} ({epoch_time:.2f}s) - "
                f"Train Loss: {train_metrics['loss']:.4f}, "
                f"Val Loss: {val_metrics['loss']:.4f}, "
                f"Train Acc: {train_metrics['accuracy']:.4f}, "
                f"Val Acc: {val_metrics['accuracy']:.4f}"
            )
        
        # 加载最佳模型
        if self.best_model_state is not None:
            self.model.load_state_dict(self.best_model_state)
        
        self.logger.info("训练完成")
        
        return {
            'train_history': self.train_history,
            'val_history': self.val_history
        }
    
    def save_model(self, save_path: str):
        """
        保存模型
        
        Args:
            save_path: 保存路径
        """
        torch.save({
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'config': self.config.to_dict(),
            'train_history': self.train_history,
            'val_history': self.val_history,
            'best_val_loss': self.best_val_loss
        }, save_path)
        
        self.logger.info(f"模型已保存到: {save_path}")
    
    def load_model(self, load_path: str):
        """
        加载模型
        
        Args:
            load_path: 模型路径
        """
        checkpoint = torch.load(load_path, map_location=self.device)
        
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        
        if 'train_history' in checkpoint:
            self.train_history = checkpoint['train_history']
        if 'val_history' in checkpoint:
            self.val_history = checkpoint['val_history']
        if 'best_val_loss' in checkpoint:
            self.best_val_loss = checkpoint['best_val_loss']
        
        self.logger.info(f"模型已从 {load_path} 加载")
    
    def plot_training_history(self, save_path: Optional[str] = None):
        """
        绘制训练历史
        
        Args:
            save_path: 保存路径
        """
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        
        # 损失曲线
        axes[0, 0].plot(self.train_history['loss'], label='Train Loss')
        axes[0, 0].plot(self.val_history['loss'], label='Val Loss')
        axes[0, 0].set_title('Loss')
        axes[0, 0].set_xlabel('Epoch')
        axes[0, 0].set_ylabel('Loss')
        axes[0, 0].legend()
        axes[0, 0].grid(True)
        
        # 准确率曲线
        axes[0, 1].plot(self.train_history['accuracy'], label='Train Accuracy')
        axes[0, 1].plot(self.val_history['accuracy'], label='Val Accuracy')
        axes[0, 1].set_title('Overall Accuracy')
        axes[0, 1].set_xlabel('Epoch')
        axes[0, 1].set_ylabel('Accuracy')
        axes[0, 1].legend()
        axes[0, 1].grid(True)
        
        # 静态手势准确率
        axes[1, 0].plot(self.train_history['static_accuracy'], label='Train Static Acc')
        axes[1, 0].plot(self.val_history['static_accuracy'], label='Val Static Acc')
        axes[1, 0].set_title('Static Gesture Accuracy')
        axes[1, 0].set_xlabel('Epoch')
        axes[1, 0].set_ylabel('Accuracy')
        axes[1, 0].legend()
        axes[1, 0].grid(True)
        
        # 动态手势准确率
        axes[1, 1].plot(self.train_history['dynamic_accuracy'], label='Train Dynamic Acc')
        axes[1, 1].plot(self.val_history['dynamic_accuracy'], label='Val Dynamic Acc')
        axes[1, 1].set_title('Dynamic Gesture Accuracy')
        axes[1, 1].set_xlabel('Epoch')
        axes[1, 1].set_ylabel('Accuracy')
        axes[1, 1].legend()
        axes[1, 1].grid(True)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.show()

if __name__ == "__main__":
    # 测试训练器
    from .gesture_model import create_model
    
    logging.basicConfig(level=logging.INFO)
    
    config = GestureModelConfig()
    model = create_model(config)
    
    trainer = GestureTrainer(model, config)
    
    print(f"训练器初始化完成")
    print(f"设备: {trainer.device}")
    print(f"模型参数数量: {sum(p.numel() for p in model.parameters()):,}")