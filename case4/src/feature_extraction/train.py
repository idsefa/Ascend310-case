#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹特征提取模型训练脚本

本模块实现掌纹特征提取网络的训练功能，包括：
- 数据加载和预处理
- 模型训练
- 验证和测试
- 模型保存

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
import torchvision.transforms as transforms
import numpy as np
import cv2
from pathlib import Path
import yaml
import argparse
from tqdm import tqdm
from loguru import logger
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
import random
from typing import List, Tuple, Dict

from feature_extractor import PalmNetBackbone, TripletLoss


class PalmDataset(Dataset):
    """
    掌纹数据集类
    
    用于加载和预处理掌纹图像数据
    """
    
    def __init__(self, data_dir: str, transform=None, mode: str = 'train'):
        """
        初始化数据集
        
        Args:
            data_dir: 数据目录
            transform: 图像变换
            mode: 模式 ('train', 'val', 'test')
        """
        self.data_dir = Path(data_dir)
        self.transform = transform
        self.mode = mode
        
        # 加载数据
        self.samples = self._load_samples()
        self.classes = sorted(list(set([sample[1] for sample in self.samples])))
        self.class_to_idx = {cls: idx for idx, cls in enumerate(self.classes)}
        
        logger.info(f"加载 {mode} 数据集: {len(self.samples)} 个样本, {len(self.classes)} 个类别")
    
    def _load_samples(self) -> List[Tuple[str, str]]:
        """
        加载样本列表
        
        Returns:
            样本列表 [(image_path, class_name), ...]
        """
        samples = []
        
        # 遍历数据目录
        for class_dir in self.data_dir.iterdir():
            if class_dir.is_dir():
                class_name = class_dir.name
                
                # 遍历类别目录中的图像
                for img_file in class_dir.glob('*.jpg'):
                    samples.append((str(img_file), class_name))
                for img_file in class_dir.glob('*.png'):
                    samples.append((str(img_file), class_name))
        
        return samples
    
    def __len__(self) -> int:
        return len(self.samples)
    
    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        img_path, class_name = self.samples[idx]
        
        # 加载图像
        image = cv2.imread(img_path)
        if image is None:
            # 如果图像加载失败，返回随机图像
            image = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
        
        # 转换颜色空间
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # 应用变换
        if self.transform:
            image = self.transform(image)
        
        # 获取类别索引
        class_idx = self.class_to_idx[class_name]
        
        return image, class_idx


class TripletDataset(Dataset):
    """
    三元组数据集类
    
    用于三元组损失训练
    """
    
    def __init__(self, palm_dataset: PalmDataset):
        """
        初始化三元组数据集
        
        Args:
            palm_dataset: 掌纹数据集
        """
        self.palm_dataset = palm_dataset
        self.samples_by_class = self._group_samples_by_class()
    
    def _group_samples_by_class(self) -> Dict[int, List[int]]:
        """
        按类别分组样本
        
        Returns:
            类别到样本索引列表的映射
        """
        samples_by_class = {}
        
        for idx, (_, class_name) in enumerate(self.palm_dataset.samples):
            class_idx = self.palm_dataset.class_to_idx[class_name]
            if class_idx not in samples_by_class:
                samples_by_class[class_idx] = []
            samples_by_class[class_idx].append(idx)
        
        return samples_by_class
    
    def __len__(self) -> int:
        return len(self.palm_dataset)
    
    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        # 获取锚点样本
        anchor_img, anchor_class = self.palm_dataset[idx]
        
        # 选择正样本（同类别）
        positive_candidates = self.samples_by_class[anchor_class]
        positive_candidates = [i for i in positive_candidates if i != idx]
        if positive_candidates:
            positive_idx = random.choice(positive_candidates)
        else:
            positive_idx = idx  # 如果没有其他同类样本，使用自己
        positive_img, _ = self.palm_dataset[positive_idx]
        
        # 选择负样本（不同类别）
        negative_classes = [c for c in self.samples_by_class.keys() if c != anchor_class]
        if negative_classes:
            negative_class = random.choice(negative_classes)
            negative_idx = random.choice(self.samples_by_class[negative_class])
        else:
            negative_idx = idx  # 如果只有一个类别，使用自己
        negative_img, _ = self.palm_dataset[negative_idx]
        
        return anchor_img, positive_img, negative_img


class PalmTrainer:
    """
    掌纹模型训练器
    
    负责模型的训练、验证和测试
    """
    
    def __init__(self, config: dict):
        """
        初始化训练器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.model_config = config.get('model', {})
        self.training_config = self.model_config.get('training', {})
        
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 初始化模型
        self._init_model()
        
        # 初始化优化器和调度器
        self._init_optimizer()
        
        # 初始化损失函数
        self._init_loss_function()
        
        # 训练历史
        self.train_history = {
            'loss': [],
            'accuracy': [],
            'val_loss': [],
            'val_accuracy': []
        }
        
        logger.info(f"训练器初始化完成，设备: {self.device}")
    
    def _init_model(self):
        """初始化模型"""
        backbone_name = self.model_config.get('backbone', 'resnet50')
        feature_dim = self.model_config.get('feature_dim', 512)
        pretrained = self.model_config.get('pretrained', True)
        
        self.model = PalmNetBackbone(backbone_name, feature_dim, pretrained)
        self.model.to(self.device)
        
        logger.info(f"模型初始化: {backbone_name}, 特征维度: {feature_dim}")
    
    def _init_optimizer(self):
        """初始化优化器和调度器"""
        lr = self.training_config.get('learning_rate', 0.001)
        weight_decay = self.training_config.get('weight_decay', 0.0001)
        optimizer_name = self.training_config.get('optimizer', 'Adam')
        
        if optimizer_name == 'Adam':
            self.optimizer = optim.Adam(self.model.parameters(), lr=lr, weight_decay=weight_decay)
        elif optimizer_name == 'SGD':
            self.optimizer = optim.SGD(self.model.parameters(), lr=lr, 
                                     momentum=0.9, weight_decay=weight_decay)
        else:
            raise ValueError(f"不支持的优化器: {optimizer_name}")
        
        # 学习率调度器
        scheduler_name = self.training_config.get('scheduler', 'StepLR')
        if scheduler_name == 'StepLR':
            step_size = self.training_config.get('step_size', 30)
            gamma = self.training_config.get('gamma', 0.1)
            self.scheduler = optim.lr_scheduler.StepLR(self.optimizer, step_size=step_size, gamma=gamma)
        elif scheduler_name == 'CosineAnnealingLR':
            T_max = self.training_config.get('epochs', 100)
            self.scheduler = optim.lr_scheduler.CosineAnnealingLR(self.optimizer, T_max=T_max)
        else:
            self.scheduler = None
        
        logger.info(f"优化器: {optimizer_name}, 学习率: {lr}")
    
    def _init_loss_function(self):
        """初始化损失函数"""
        loss_config = self.model_config.get('loss', {})
        loss_type = loss_config.get('type', 'TripletLoss')
        
        if loss_type == 'TripletLoss':
            margin = loss_config.get('margin', 0.3)
            self.criterion = TripletLoss(margin=margin)
        else:
            raise ValueError(f"不支持的损失函数: {loss_type}")
        
        logger.info(f"损失函数: {loss_type}")
    
    def _get_data_transforms(self) -> Tuple[transforms.Compose, transforms.Compose]:
        """
        获取数据变换
        
        Returns:
            训练和验证的数据变换
        """
        # 训练时的数据增强
        train_transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((256, 256)),
            transforms.RandomCrop((224, 224)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=15),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                               std=[0.229, 0.224, 0.225])
        ])
        
        # 验证时的数据变换
        val_transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                               std=[0.229, 0.224, 0.225])
        ])
        
        return train_transform, val_transform
    
    def train_epoch(self, dataloader: DataLoader) -> Tuple[float, float]:
        """
        训练一个epoch
        
        Args:
            dataloader: 数据加载器
            
        Returns:
            平均损失和准确率
        """
        self.model.train()
        total_loss = 0.0
        total_samples = 0
        
        progress_bar = tqdm(dataloader, desc='Training')
        
        for batch_idx, (anchor, positive, negative) in enumerate(progress_bar):
            anchor = anchor.to(self.device)
            positive = positive.to(self.device)
            negative = negative.to(self.device)
            
            # 前向传播
            anchor_features = self.model(anchor)
            positive_features = self.model(positive)
            negative_features = self.model(negative)
            
            # 计算损失
            loss = self.criterion(anchor_features, positive_features, negative_features)
            
            # 反向传播
            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
            
            # 统计
            total_loss += loss.item()
            total_samples += anchor.size(0)
            
            # 更新进度条
            progress_bar.set_postfix({
                'Loss': f'{loss.item():.4f}',
                'Avg Loss': f'{total_loss / (batch_idx + 1):.4f}'
            })
        
        avg_loss = total_loss / len(dataloader)
        
        return avg_loss, 0.0  # 三元组损失没有直接的准确率
    
    def validate_epoch(self, dataloader: DataLoader) -> Tuple[float, float]:
        """
        验证一个epoch
        
        Args:
            dataloader: 数据加载器
            
        Returns:
            平均损失和准确率
        """
        self.model.eval()
        total_loss = 0.0
        total_samples = 0
        
        with torch.no_grad():
            progress_bar = tqdm(dataloader, desc='Validation')
            
            for batch_idx, (anchor, positive, negative) in enumerate(progress_bar):
                anchor = anchor.to(self.device)
                positive = positive.to(self.device)
                negative = negative.to(self.device)
                
                # 前向传播
                anchor_features = self.model(anchor)
                positive_features = self.model(positive)
                negative_features = self.model(negative)
                
                # 计算损失
                loss = self.criterion(anchor_features, positive_features, negative_features)
                
                # 统计
                total_loss += loss.item()
                total_samples += anchor.size(0)
                
                # 更新进度条
                progress_bar.set_postfix({
                    'Loss': f'{loss.item():.4f}',
                    'Avg Loss': f'{total_loss / (batch_idx + 1):.4f}'
                })
        
        avg_loss = total_loss / len(dataloader)
        
        return avg_loss, 0.0
    
    def train(self, train_data_dir: str, val_data_dir: str = None, 
              epochs: int = None, save_dir: str = None) -> bool:
        """
        训练模型
        
        Args:
            train_data_dir: 训练数据目录
            val_data_dir: 验证数据目录
            epochs: 训练轮数
            save_dir: 模型保存目录
            
        Returns:
            是否训练成功
        """
        try:
            # 参数设置
            epochs = epochs or self.training_config.get('epochs', 100)
            batch_size = self.training_config.get('batch_size', 32)
            save_dir = save_dir or self.model_config.get('checkpoint_path', 'models/trained')
            
            # 创建保存目录
            save_path = Path(save_dir)
            save_path.mkdir(parents=True, exist_ok=True)
            
            # 获取数据变换
            train_transform, val_transform = self._get_data_transforms()
            
            # 创建数据集
            train_dataset = PalmDataset(train_data_dir, transform=train_transform, mode='train')
            train_triplet_dataset = TripletDataset(train_dataset)
            train_loader = DataLoader(train_triplet_dataset, batch_size=batch_size, 
                                    shuffle=True, num_workers=4)
            
            val_loader = None
            if val_data_dir and Path(val_data_dir).exists():
                val_dataset = PalmDataset(val_data_dir, transform=val_transform, mode='val')
                val_triplet_dataset = TripletDataset(val_dataset)
                val_loader = DataLoader(val_triplet_dataset, batch_size=batch_size, 
                                      shuffle=False, num_workers=4)
            
            logger.info(f"开始训练，共 {epochs} 个epoch")
            
            best_val_loss = float('inf')
            
            for epoch in range(epochs):
                logger.info(f"Epoch {epoch + 1}/{epochs}")
                
                # 训练
                train_loss, train_acc = self.train_epoch(train_loader)
                self.train_history['loss'].append(train_loss)
                self.train_history['accuracy'].append(train_acc)
                
                # 验证
                if val_loader:
                    val_loss, val_acc = self.validate_epoch(val_loader)
                    self.train_history['val_loss'].append(val_loss)
                    self.train_history['val_accuracy'].append(val_acc)
                    
                    logger.info(f"Train Loss: {train_loss:.4f}, Val Loss: {val_loss:.4f}")
                    
                    # 保存最佳模型
                    if val_loss < best_val_loss:
                        best_val_loss = val_loss
                        self.save_model(save_path / 'best_model.pth')
                        logger.info("保存最佳模型")
                else:
                    logger.info(f"Train Loss: {train_loss:.4f}")
                
                # 更新学习率
                if self.scheduler:
                    self.scheduler.step()
                
                # 定期保存模型
                if (epoch + 1) % 10 == 0:
                    self.save_model(save_path / f'model_epoch_{epoch + 1}.pth')
            
            # 保存最终模型
            self.save_model(save_path / 'final_model.pth')
            
            # 保存训练历史
            self.save_training_history(save_path / 'training_history.png')
            
            logger.info("训练完成")
            return True
            
        except Exception as e:
            logger.error(f"训练过程中发生错误: {e}")
            return False
    
    def save_model(self, save_path: str):
        """
        保存模型
        
        Args:
            save_path: 保存路径
        """
        torch.save({
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'config': self.config,
            'train_history': self.train_history
        }, save_path)
    
    def save_training_history(self, save_path: str):
        """
        保存训练历史图表
        
        Args:
            save_path: 保存路径
        """
        try:
            fig, axes = plt.subplots(1, 2, figsize=(12, 4))
            
            # 损失曲线
            axes[0].plot(self.train_history['loss'], label='Train Loss')
            if self.train_history['val_loss']:
                axes[0].plot(self.train_history['val_loss'], label='Val Loss')
            axes[0].set_title('Loss Curve')
            axes[0].set_xlabel('Epoch')
            axes[0].set_ylabel('Loss')
            axes[0].legend()
            axes[0].grid(True)
            
            # 准确率曲线（如果有）
            if any(self.train_history['accuracy']):
                axes[1].plot(self.train_history['accuracy'], label='Train Accuracy')
                if self.train_history['val_accuracy']:
                    axes[1].plot(self.train_history['val_accuracy'], label='Val Accuracy')
                axes[1].set_title('Accuracy Curve')
                axes[1].set_xlabel('Epoch')
                axes[1].set_ylabel('Accuracy')
                axes[1].legend()
                axes[1].grid(True)
            else:
                axes[1].text(0.5, 0.5, 'No Accuracy Data', 
                           ha='center', va='center', transform=axes[1].transAxes)
            
            plt.tight_layout()
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"训练历史图表已保存: {save_path}")
            
        except Exception as e:
            logger.error(f"保存训练历史图表失败: {e}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='掌纹特征提取模型训练')
    parser.add_argument('--config', default='../../config/config.yaml', help='配置文件路径')
    parser.add_argument('--train-data', required=True, help='训练数据目录')
    parser.add_argument('--val-data', help='验证数据目录')
    parser.add_argument('--epochs', type=int, help='训练轮数')
    parser.add_argument('--save-dir', help='模型保存目录')
    
    args = parser.parse_args()
    
    # 加载配置
    with open(args.config, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 创建训练器
    trainer = PalmTrainer(config)
    
    # 开始训练
    success = trainer.train(
        train_data_dir=args.train_data,
        val_data_dir=args.val_data,
        epochs=args.epochs,
        save_dir=args.save_dir
    )
    
    if success:
        print("训练完成")
    else:
        print("训练失败")


if __name__ == "__main__":
    main()