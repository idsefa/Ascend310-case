#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据集处理工具
用于手势训练数据的收集、标注、预处理和增强
"""

import os
import cv2
import json
import numpy as np
import pandas as pd
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any
from datetime import datetime
import logging
import pickle
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import albumentations as A
from albumentations.pytorch import ToTensorV2

class DatasetCollector:
    """数据集收集器"""
    
    def __init__(self, 
                 output_dir: str,
                 gesture_classes: List[str],
                 camera_id: int = 0,
                 sequence_length: int = 10):
        """
        初始化数据集收集器
        
        Args:
            output_dir: 输出目录
            gesture_classes: 手势类别列表
            camera_id: 摄像头ID
            sequence_length: 序列长度
        """
        self.output_dir = Path(output_dir)
        self.gesture_classes = gesture_classes
        self.camera_id = camera_id
        self.sequence_length = sequence_length
        
        # 创建目录结构
        self._create_directories()
        
        # 初始化摄像头
        self.cap = cv2.VideoCapture(camera_id)
        if not self.cap.isOpened():
            raise RuntimeError(f"无法打开摄像头 {camera_id}")
        
        # 设置摄像头参数
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        
        # 收集状态
        self.current_gesture = None
        self.collecting = False
        self.frame_buffer = []
        
        # 统计信息
        self.collection_stats = {gesture: 0 for gesture in gesture_classes}
        
        logging.info(f"数据集收集器初始化完成，输出目录: {output_dir}")
    
    def _create_directories(self):
        """创建目录结构"""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 为每个手势类别创建目录
        for gesture in self.gesture_classes:
            (self.output_dir / gesture).mkdir(exist_ok=True)
        
        # 创建元数据目录
        (self.output_dir / 'metadata').mkdir(exist_ok=True)
    
    def start_collection(self, gesture_name: str):
        """开始收集指定手势"""
        if gesture_name not in self.gesture_classes:
            raise ValueError(f"未知手势类别: {gesture_name}")
        
        self.current_gesture = gesture_name
        self.collecting = True
        self.frame_buffer = []
        
        print(f"开始收集手势: {gesture_name}")
        print("按空格键开始/停止录制，按ESC退出")
    
    def collect_interactive(self):
        """交互式收集数据"""
        print("=== 手势数据收集工具 ===")
        print("手势类别:")
        for i, gesture in enumerate(self.gesture_classes):
            print(f"  {i+1}. {gesture}")
        print("\n操作说明:")
        print("  数字键 1-9: 选择手势类别")
        print("  空格键: 开始/停止录制")
        print("  ESC: 退出")
        print("  S: 显示统计信息")
        
        recording = False
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            # 显示当前状态
            display_frame = frame.copy()
            
            # 添加状态信息
            status_text = f"当前手势: {self.current_gesture or 'None'}"
            cv2.putText(display_frame, status_text, (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            if recording:
                cv2.putText(display_frame, "RECORDING", (10, 60), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                
                # 添加到缓冲区
                self.frame_buffer.append(frame.copy())
                
                # 显示进度
                progress = len(self.frame_buffer)
                cv2.putText(display_frame, f"Frames: {progress}/{self.sequence_length}", 
                           (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
                
                # 达到序列长度时自动保存
                if len(self.frame_buffer) >= self.sequence_length:
                    self._save_sequence()
                    recording = False
                    self.frame_buffer = []
            
            cv2.imshow('Gesture Data Collection', display_frame)
            
            key = cv2.waitKey(1) & 0xFF
            
            # 处理按键
            if key == 27:  # ESC
                break
            elif key == ord(' '):  # 空格键
                if self.current_gesture:
                    recording = not recording
                    if not recording and self.frame_buffer:
                        self._save_sequence()
                        self.frame_buffer = []
                else:
                    print("请先选择手势类别")
            elif key == ord('s') or key == ord('S'):
                self._print_statistics()
            elif ord('1') <= key <= ord('9'):
                gesture_idx = key - ord('1')
                if gesture_idx < len(self.gesture_classes):
                    self.current_gesture = self.gesture_classes[gesture_idx]
                    recording = False
                    self.frame_buffer = []
                    print(f"选择手势: {self.current_gesture}")
        
        self.cleanup()
    
    def _save_sequence(self):
        """保存序列数据"""
        if not self.current_gesture or len(self.frame_buffer) == 0:
            return
        
        # 生成文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"{self.current_gesture}_{timestamp}.npz"
        filepath = self.output_dir / self.current_gesture / filename
        
        # 转换为numpy数组
        frames = np.array(self.frame_buffer)
        
        # 保存数据
        np.savez_compressed(
            filepath,
            frames=frames,
            gesture=self.current_gesture,
            timestamp=timestamp,
            sequence_length=len(self.frame_buffer)
        )
        
        # 更新统计
        self.collection_stats[self.current_gesture] += 1
        
        print(f"保存序列: {filename} ({len(self.frame_buffer)} 帧)")
    
    def _print_statistics(self):
        """打印收集统计"""
        print("\n=== 收集统计 ===")
        total = sum(self.collection_stats.values())
        for gesture, count in self.collection_stats.items():
            print(f"  {gesture}: {count} 个序列")
        print(f"  总计: {total} 个序列")
        print()
    
    def cleanup(self):
        """清理资源"""
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        
        # 保存收集统计
        stats_file = self.output_dir / 'metadata' / 'collection_stats.json'
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(self.collection_stats, f, indent=2, ensure_ascii=False)
        
        print(f"数据收集完成，统计信息已保存到: {stats_file}")

class DatasetAnnotator:
    """数据集标注器"""
    
    def __init__(self, dataset_dir: str):
        """
        初始化数据集标注器
        
        Args:
            dataset_dir: 数据集目录
        """
        self.dataset_dir = Path(dataset_dir)
        self.annotations = []
        
        # 加载现有标注
        self.annotation_file = self.dataset_dir / 'metadata' / 'annotations.json'
        self._load_annotations()
    
    def _load_annotations(self):
        """加载现有标注"""
        if self.annotation_file.exists():
            with open(self.annotation_file, 'r', encoding='utf-8') as f:
                self.annotations = json.load(f)
            print(f"加载了 {len(self.annotations)} 个标注")
    
    def auto_annotate(self):
        """自动标注数据集"""
        print("开始自动标注...")
        
        # 遍历所有手势目录
        for gesture_dir in self.dataset_dir.iterdir():
            if not gesture_dir.is_dir() or gesture_dir.name == 'metadata':
                continue
            
            gesture_name = gesture_dir.name
            print(f"处理手势: {gesture_name}")
            
            # 处理该手势的所有文件
            for data_file in gesture_dir.glob('*.npz'):
                # 检查是否已标注
                if any(ann['file_path'] == str(data_file) for ann in self.annotations):
                    continue
                
                # 加载数据
                data = np.load(data_file)
                frames = data['frames']
                
                # 创建标注
                annotation = {
                    'file_path': str(data_file),
                    'gesture_name': gesture_name,
                    'sequence_length': len(frames),
                    'frame_shape': frames.shape[1:],
                    'timestamp': data.get('timestamp', ''),
                    'quality_score': self._assess_quality(frames),
                    'is_valid': True,
                    'notes': ''
                }
                
                self.annotations.append(annotation)
        
        # 保存标注
        self._save_annotations()
        print(f"自动标注完成，共 {len(self.annotations)} 个样本")
    
    def _assess_quality(self, frames: np.ndarray) -> float:
        """评估序列质量"""
        # 简单的质量评估：基于帧间差异
        if len(frames) < 2:
            return 0.5
        
        # 计算帧间差异
        diffs = []
        for i in range(1, len(frames)):
            diff = cv2.absdiff(frames[i-1], frames[i])
            diffs.append(np.mean(diff))
        
        # 质量分数：适中的运动量最好
        avg_diff = np.mean(diffs)
        if 5 <= avg_diff <= 50:  # 经验值
            return 0.9
        elif avg_diff < 5:  # 太静态
            return 0.6
        else:  # 运动过大
            return 0.7
    
    def manual_review(self):
        """手动审核标注"""
        print("开始手动审核...")
        print("按键说明:")
        print("  Y: 标记为有效")
        print("  N: 标记为无效")
        print("  S: 跳过")
        print("  Q: 退出审核")
        
        for i, annotation in enumerate(self.annotations):
            if 'reviewed' in annotation and annotation['reviewed']:
                continue
            
            print(f"\n审核进度: {i+1}/{len(self.annotations)}")
            print(f"文件: {annotation['file_path']}")
            print(f"手势: {annotation['gesture_name']}")
            print(f"质量分数: {annotation['quality_score']:.2f}")
            
            # 显示序列
            self._show_sequence(annotation['file_path'])
            
            while True:
                choice = input("请选择 (Y/N/S/Q): ").upper()
                if choice == 'Y':
                    annotation['is_valid'] = True
                    annotation['reviewed'] = True
                    break
                elif choice == 'N':
                    annotation['is_valid'] = False
                    annotation['reviewed'] = True
                    notes = input("请输入备注 (可选): ")
                    if notes:
                        annotation['notes'] = notes
                    break
                elif choice == 'S':
                    break
                elif choice == 'Q':
                    self._save_annotations()
                    return
        
        self._save_annotations()
        print("手动审核完成")
    
    def _show_sequence(self, file_path: str):
        """显示序列"""
        try:
            data = np.load(file_path)
            frames = data['frames']
            
            for frame in frames:
                cv2.imshow('Sequence Review', frame)
                if cv2.waitKey(100) & 0xFF == 27:  # ESC退出
                    break
            
            cv2.destroyAllWindows()
            
        except Exception as e:
            print(f"无法显示序列: {e}")
    
    def _save_annotations(self):
        """保存标注"""
        self.annotation_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.annotation_file, 'w', encoding='utf-8') as f:
            json.dump(self.annotations, f, indent=2, ensure_ascii=False)
    
    def get_statistics(self) -> Dict:
        """获取标注统计"""
        stats = {
            'total_samples': len(self.annotations),
            'valid_samples': sum(1 for ann in self.annotations if ann['is_valid']),
            'invalid_samples': sum(1 for ann in self.annotations if not ann['is_valid']),
            'reviewed_samples': sum(1 for ann in self.annotations if ann.get('reviewed', False)),
            'gesture_distribution': {},
            'quality_distribution': {'high': 0, 'medium': 0, 'low': 0}
        }
        
        # 手势分布
        for ann in self.annotations:
            gesture = ann['gesture_name']
            if gesture not in stats['gesture_distribution']:
                stats['gesture_distribution'][gesture] = 0
            stats['gesture_distribution'][gesture] += 1
        
        # 质量分布
        for ann in self.annotations:
            score = ann['quality_score']
            if score >= 0.8:
                stats['quality_distribution']['high'] += 1
            elif score >= 0.6:
                stats['quality_distribution']['medium'] += 1
            else:
                stats['quality_distribution']['low'] += 1
        
        return stats

class DatasetPreprocessor:
    """数据集预处理器"""
    
    def __init__(self, 
                 dataset_dir: str,
                 output_dir: str,
                 target_size: Tuple[int, int] = (224, 224),
                 sequence_length: int = 10):
        """
        初始化数据集预处理器
        
        Args:
            dataset_dir: 原始数据集目录
            output_dir: 输出目录
            target_size: 目标图像尺寸
            sequence_length: 目标序列长度
        """
        self.dataset_dir = Path(dataset_dir)
        self.output_dir = Path(output_dir)
        self.target_size = target_size
        self.sequence_length = sequence_length
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载标注
        annotation_file = self.dataset_dir / 'metadata' / 'annotations.json'
        if annotation_file.exists():
            with open(annotation_file, 'r', encoding='utf-8') as f:
                self.annotations = json.load(f)
        else:
            self.annotations = []
        
        # 数据增强配置
        self.augmentation = A.Compose([
            A.RandomBrightnessContrast(p=0.3),
            A.HueSaturationValue(p=0.3),
            A.GaussNoise(p=0.2),
            A.Blur(blur_limit=3, p=0.2),
            A.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        
        # 标签编码器
        self.label_encoder = LabelEncoder()
    
    def preprocess_dataset(self, 
                          train_ratio: float = 0.7,
                          val_ratio: float = 0.15,
                          test_ratio: float = 0.15,
                          augment_factor: int = 3):
        """预处理整个数据集"""
        print("开始预处理数据集...")
        
        # 过滤有效样本
        valid_annotations = [ann for ann in self.annotations if ann.get('is_valid', True)]
        print(f"有效样本数: {len(valid_annotations)}")
        
        if len(valid_annotations) == 0:
            raise ValueError("没有有效样本")
        
        # 准备数据
        X, y, metadata = self._prepare_data(valid_annotations)
        
        # 编码标签
        y_encoded = self.label_encoder.fit_transform(y)
        
        # 划分数据集
        X_train, X_temp, y_train, y_temp, meta_train, meta_temp = train_test_split(
            X, y_encoded, metadata, test_size=(val_ratio + test_ratio), 
            stratify=y_encoded, random_state=42
        )
        
        val_test_ratio = test_ratio / (val_ratio + test_ratio)
        X_val, X_test, y_val, y_test, meta_val, meta_test = train_test_split(
            X_temp, y_temp, meta_temp, test_size=val_test_ratio,
            stratify=y_temp, random_state=42
        )
        
        print(f"训练集: {len(X_train)} 样本")
        print(f"验证集: {len(X_val)} 样本")
        print(f"测试集: {len(X_test)} 样本")
        
        # 数据增强（仅训练集）
        if augment_factor > 1:
            print(f"进行数据增强，增强因子: {augment_factor}")
            X_train_aug, y_train_aug, meta_train_aug = self._augment_data(
                X_train, y_train, meta_train, augment_factor
            )
            X_train = np.concatenate([X_train, X_train_aug])
            y_train = np.concatenate([y_train, y_train_aug])
            meta_train.extend(meta_train_aug)
            print(f"增强后训练集: {len(X_train)} 样本")
        
        # 保存预处理后的数据
        self._save_processed_data({
            'train': (X_train, y_train, meta_train),
            'val': (X_val, y_val, meta_val),
            'test': (X_test, y_test, meta_test)
        })
        
        # 保存标签编码器
        with open(self.output_dir / 'label_encoder.pkl', 'wb') as f:
            pickle.dump(self.label_encoder, f)
        
        # 保存数据集信息
        dataset_info = {
            'num_classes': len(self.label_encoder.classes_),
            'class_names': self.label_encoder.classes_.tolist(),
            'sequence_length': self.sequence_length,
            'image_size': self.target_size,
            'train_samples': len(X_train),
            'val_samples': len(X_val),
            'test_samples': len(X_test),
            'augment_factor': augment_factor
        }
        
        with open(self.output_dir / 'dataset_info.json', 'w', encoding='utf-8') as f:
            json.dump(dataset_info, f, indent=2, ensure_ascii=False)
        
        print(f"数据集预处理完成，输出目录: {self.output_dir}")
        return dataset_info
    
    def _prepare_data(self, annotations: List[Dict]) -> Tuple[np.ndarray, List[str], List[Dict]]:
        """准备数据"""
        X = []
        y = []
        metadata = []
        
        for ann in annotations:
            try:
                # 加载序列数据
                data = np.load(ann['file_path'])
                frames = data['frames']
                
                # 预处理序列
                processed_sequence = self._preprocess_sequence(frames)
                
                if processed_sequence is not None:
                    X.append(processed_sequence)
                    y.append(ann['gesture_name'])
                    metadata.append({
                        'file_path': ann['file_path'],
                        'gesture_name': ann['gesture_name'],
                        'quality_score': ann.get('quality_score', 0.5),
                        'original_length': len(frames)
                    })
                
            except Exception as e:
                print(f"处理文件失败 {ann['file_path']}: {e}")
                continue
        
        return np.array(X), y, metadata
    
    def _preprocess_sequence(self, frames: np.ndarray) -> Optional[np.ndarray]:
        """预处理单个序列"""
        try:
            # 调整序列长度
            if len(frames) > self.sequence_length:
                # 均匀采样
                indices = np.linspace(0, len(frames)-1, self.sequence_length, dtype=int)
                frames = frames[indices]
            elif len(frames) < self.sequence_length:
                # 重复最后一帧
                last_frame = frames[-1]
                padding = np.repeat(last_frame[np.newaxis], 
                                  self.sequence_length - len(frames), axis=0)
                frames = np.concatenate([frames, padding])
            
            # 调整图像尺寸和归一化
            processed_frames = []
            for frame in frames:
                # 调整尺寸
                resized = cv2.resize(frame, self.target_size)
                
                # 转换为RGB
                if len(resized.shape) == 3 and resized.shape[2] == 3:
                    resized = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
                
                # 归一化到[0,1]
                normalized = resized.astype(np.float32) / 255.0
                
                processed_frames.append(normalized)
            
            return np.array(processed_frames)
            
        except Exception as e:
            print(f"序列预处理失败: {e}")
            return None
    
    def _augment_data(self, X: np.ndarray, y: np.ndarray, metadata: List[Dict], 
                     factor: int) -> Tuple[np.ndarray, np.ndarray, List[Dict]]:
        """数据增强"""
        X_aug = []
        y_aug = []
        meta_aug = []
        
        for i in range(len(X)):
            sequence = X[i]
            label = y[i]
            meta = metadata[i]
            
            # 生成增强样本
            for aug_idx in range(factor - 1):  # factor-1个增强样本
                aug_sequence = []
                
                for frame in sequence:
                    # 应用数据增强
                    augmented = self.augmentation(image=(frame * 255).astype(np.uint8))
                    aug_frame = augmented['image'].astype(np.float32) / 255.0
                    aug_sequence.append(aug_frame)
                
                X_aug.append(np.array(aug_sequence))
                y_aug.append(label)
                
                # 更新元数据
                aug_meta = meta.copy()
                aug_meta['augmented'] = True
                aug_meta['aug_index'] = aug_idx
                meta_aug.append(aug_meta)
        
        return np.array(X_aug), np.array(y_aug), meta_aug
    
    def _save_processed_data(self, data_splits: Dict):
        """保存预处理后的数据"""
        for split_name, (X, y, metadata) in data_splits.items():
            split_dir = self.output_dir / split_name
            split_dir.mkdir(exist_ok=True)
            
            # 保存数据
            np.save(split_dir / 'X.npy', X)
            np.save(split_dir / 'y.npy', y)
            
            # 保存元数据
            with open(split_dir / 'metadata.json', 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            
            print(f"保存 {split_name} 数据: {len(X)} 样本")

def main():
    """主函数 - 演示数据集处理流程"""
    import argparse
    
    parser = argparse.ArgumentParser(description='手势数据集处理工具')
    parser.add_argument('--mode', choices=['collect', 'annotate', 'preprocess'], 
                       required=True, help='处理模式')
    parser.add_argument('--dataset-dir', required=True, help='数据集目录')
    parser.add_argument('--output-dir', help='输出目录')
    parser.add_argument('--camera-id', type=int, default=0, help='摄像头ID')
    
    args = parser.parse_args()
    
    # 手势类别
    gesture_classes = [
        'thumbs_up', 'thumbs_down', 'stop', 'ok', 'victory',
        'point_up', 'point_down', 'point_left', 'point_right', 'fist',
        'wave', 'swipe_left', 'swipe_right', 'zoom_in', 'zoom_out'
    ]
    
    if args.mode == 'collect':
        # 数据收集
        collector = DatasetCollector(
            output_dir=args.dataset_dir,
            gesture_classes=gesture_classes,
            camera_id=args.camera_id
        )
        collector.collect_interactive()
    
    elif args.mode == 'annotate':
        # 数据标注
        annotator = DatasetAnnotator(args.dataset_dir)
        annotator.auto_annotate()
        
        # 可选：手动审核
        review = input("是否进行手动审核? (y/N): ")
        if review.lower() == 'y':
            annotator.manual_review()
        
        # 显示统计
        stats = annotator.get_statistics()
        print("\n=== 标注统计 ===")
        for key, value in stats.items():
            print(f"{key}: {value}")
    
    elif args.mode == 'preprocess':
        # 数据预处理
        if not args.output_dir:
            args.output_dir = args.dataset_dir + '_processed'
        
        preprocessor = DatasetPreprocessor(
            dataset_dir=args.dataset_dir,
            output_dir=args.output_dir
        )
        
        dataset_info = preprocessor.preprocess_dataset()
        print("\n=== 数据集信息 ===")
        for key, value in dataset_info.items():
            print(f"{key}: {value}")

if __name__ == "__main__":
    main()