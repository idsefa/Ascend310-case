#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
掌纹识别系统主程序

基于昇腾310B平台的高精度掌纹识别系统
提供完整的掌纹采集、预处理、特征提取、匹配识别功能

Author: Ascend Team
Date: 2024-01-09
Version: 1.0.0
"""

import os
import sys
import argparse
import yaml
import json
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
from loguru import logger
import cv2
import numpy as np

# 添加项目根目录到路径
sys.path.append(str(Path(__file__).parent))

from src.data_collection import PalmCaptureSystem
from src.preprocessing import ImageProcessor
from src.feature_extraction import FeatureExtractor, PalmTrainer
from src.recognition import PalmMatcher
from src.deployment import AscendInferenceService
from tests import run_comprehensive_evaluation


class PalmRecognitionSystem:
    """
    掌纹识别系统主类
    
    整合所有功能模块，提供统一的系统接口
    """
    
    def __init__(self, config_path: str = None):
        """
        初始化掌纹识别系统
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self.components = {}
        
        # 配置日志
        self._setup_logging()
        
        # 初始化系统组件
        self._initialize_components()
        
        logger.info("掌纹识别系统初始化完成")
    
    def _load_config(self, config_path: str = None) -> Dict[str, Any]:
        """
        加载配置文件
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            配置字典
        """
        if config_path is None:
            config_path = Path(__file__).parent / "config" / "config.yaml"
        
        if Path(config_path).exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
        else:
            # 默认配置
            config = {
                'system': {
                    'name': '掌纹识别系统',
                    'version': '1.0.0',
                    'image_size': [224, 224],
                    'feature_dim': 512,
                    'device': 'cpu'
                },
                'capture': {
                    'camera_id': 0,
                    'resolution': [640, 480],
                    'fps': 30,
                    'quality_threshold': 0.7
                },
                'preprocessing': {
                    'enable_enhancement': True,
                    'enable_denoising': True,
                    'enable_normalization': True,
                    'target_size': [224, 224]
                },
                'model': {
                    'backbone': 'resnet50',
                    'feature_dim': 512,
                    'pretrained': False,
                    'model_path': 'models/palm_feature_extractor.pth'
                },
                'recognition': {
                    'similarity_threshold': 0.7,
                    'similarity_method': 'cosine',
                    'max_users': 1000,
                    'database_path': 'data/palm_database.pkl'
                },
                'deployment': {
                    'use_ascend': False,
                    'model_format': 'onnx',
                    'batch_size': 1,
                    'precision': 'fp16'
                },
                'logging': {
                    'level': 'INFO',
                    'file': 'logs/palm_recognition.log',
                    'format': '{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}'
                }
            }
            
            # 保存默认配置
            config_dir = Path(__file__).parent / "config"
            config_dir.mkdir(exist_ok=True)
            with open(config_dir / "config.yaml", 'w', encoding='utf-8') as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
        
        return config
    
    def _setup_logging(self):
        """
        设置日志系统
        """
        log_config = self.config.get('logging', {})
        
        # 创建日志目录
        log_file = log_config.get('file', 'logs/palm_recognition.log')
        log_dir = Path(log_file).parent
        log_dir.mkdir(exist_ok=True)
        
        # 配置loguru
        logger.remove()  # 移除默认处理器
        
        # 添加控制台输出
        logger.add(
            sys.stdout,
            level=log_config.get('level', 'INFO'),
            format=log_config.get('format', '{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}')
        )
        
        # 添加文件输出
        logger.add(
            log_file,
            level=log_config.get('level', 'INFO'),
            format=log_config.get('format', '{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}'),
            rotation="10 MB",
            retention="30 days"
        )
    
    def _initialize_components(self):
        """
        初始化系统组件
        """
        try:
            # 数据采集组件
            self.components['capture'] = PalmCaptureSystem(self.config)
            logger.info("数据采集组件初始化完成")
            
            # 图像预处理组件
            self.components['processor'] = ImageProcessor(self.config)
            logger.info("图像预处理组件初始化完成")
            
            # 特征提取组件
            self.components['extractor'] = FeatureExtractor(self.config)
            logger.info("特征提取组件初始化完成")
            
            # 掌纹匹配组件
            self.components['matcher'] = PalmMatcher(self.config)
            logger.info("掌纹匹配组件初始化完成")
            
            # 昇腾推理组件（可选）
            if self.config.get('deployment', {}).get('use_ascend', False):
                self.components['inference'] = AscendInferenceService(self.config)
                logger.info("昇腾推理组件初始化完成")
            
        except Exception as e:
            logger.error(f"组件初始化失败: {e}")
            raise
    
    def register_user(self, user_id: str, user_name: str, num_samples: int = 5) -> bool:
        """
        注册新用户
        
        Args:
            user_id: 用户ID
            user_name: 用户姓名
            num_samples: 采集样本数量
            
        Returns:
            注册是否成功
        """
        try:
            logger.info(f"开始注册用户: {user_name} ({user_id})")
            
            capture_system = self.components['capture']
            processor = self.components['processor']
            extractor = self.components['extractor']
            matcher = self.components['matcher']
            
            # 采集掌纹图像
            palm_images = []
            print(f"\n请将手掌放在摄像头前，将采集 {num_samples} 张图像...")
            
            for i in range(num_samples):
                print(f"正在采集第 {i+1}/{num_samples} 张图像，请保持手掌稳定...")
                
                # 从摄像头采集图像
                image = capture_system.capture_single_image()
                if image is None:
                    print("图像采集失败，请重试")
                    continue
                
                # 检查图像质量
                quality_score = capture_system.assess_image_quality(image)
                if quality_score < self.config.get('capture', {}).get('quality_threshold', 0.7):
                    print(f"图像质量不佳 (质量分数: {quality_score:.3f})，请重新采集")
                    i -= 1  # 重新采集
                    continue
                
                palm_images.append(image)
                print(f"第 {i+1} 张图像采集成功 (质量分数: {quality_score:.3f})")
            
            if len(palm_images) < num_samples:
                logger.warning(f"只采集到 {len(palm_images)} 张有效图像")
            
            # 预处理和特征提取
            features = []
            for img in palm_images:
                # 预处理
                processed_img = processor.process_image(img)
                if processed_img is None:
                    continue
                
                # 特征提取
                feature = extractor.extract_features(processed_img)
                if feature is not None:
                    features.append(feature)
            
            if len(features) == 0:
                logger.error("未能提取到有效特征")
                return False
            
            # 注册用户
            success = matcher.register_palm(user_id, user_name, features)
            
            if success:
                logger.info(f"用户 {user_name} 注册成功，共 {len(features)} 个特征")
                print(f"\n用户 {user_name} 注册成功！")
            else:
                logger.error(f"用户 {user_name} 注册失败")
                print(f"\n用户 {user_name} 注册失败！")
            
            return success
            
        except Exception as e:
            logger.error(f"用户注册过程中发生错误: {e}")
            return False
    
    def identify_user(self, image: np.ndarray = None) -> Dict[str, Any]:
        """
        识别用户身份
        
        Args:
            image: 输入图像，如果为None则从摄像头采集
            
        Returns:
            识别结果字典
        """
        try:
            logger.info("开始用户身份识别")
            
            capture_system = self.components['capture']
            processor = self.components['processor']
            extractor = self.components['extractor']
            matcher = self.components['matcher']
            
            # 获取图像
            if image is None:
                print("请将手掌放在摄像头前进行识别...")
                image = capture_system.capture_single_image()
                if image is None:
                    return {'success': False, 'message': '图像采集失败'}
            
            # 检查图像质量
            quality_score = capture_system.assess_image_quality(image)
            if quality_score < self.config.get('capture', {}).get('quality_threshold', 0.7):
                return {
                    'success': False, 
                    'message': f'图像质量不佳 (质量分数: {quality_score:.3f})'
                }
            
            # 预处理
            processed_img = processor.process_image(image)
            if processed_img is None:
                return {'success': False, 'message': '图像预处理失败'}
            
            # 特征提取
            feature = extractor.extract_features(processed_img)
            if feature is None:
                return {'success': False, 'message': '特征提取失败'}
            
            # 身份识别
            results = matcher.identify_palm(feature, top_k=3)
            
            if results:
                best_match = results[0]
                result = {
                    'success': True,
                    'user_id': best_match[0],
                    'user_name': best_match[1],
                    'similarity': best_match[2],
                    'quality_score': quality_score,
                    'all_matches': results
                }
                
                logger.info(f"识别成功: {best_match[1]} (相似度: {best_match[2]:.3f})")
            else:
                result = {
                    'success': False,
                    'message': '未找到匹配的用户',
                    'quality_score': quality_score
                }
                
                logger.info("未找到匹配的用户")
            
            return result
            
        except Exception as e:
            logger.error(f"用户识别过程中发生错误: {e}")
            return {'success': False, 'message': f'识别过程发生错误: {e}'}
    
    def verify_user(self, user_id: str, image: np.ndarray = None) -> Dict[str, Any]:
        """
        验证用户身份
        
        Args:
            user_id: 用户ID
            image: 输入图像，如果为None则从摄像头采集
            
        Returns:
            验证结果字典
        """
        try:
            logger.info(f"开始验证用户: {user_id}")
            
            capture_system = self.components['capture']
            processor = self.components['processor']
            extractor = self.components['extractor']
            matcher = self.components['matcher']
            
            # 获取图像
            if image is None:
                print(f"请将手掌放在摄像头前验证身份 (用户ID: {user_id})...")
                image = capture_system.capture_single_image()
                if image is None:
                    return {'success': False, 'message': '图像采集失败'}
            
            # 检查图像质量
            quality_score = capture_system.assess_image_quality(image)
            if quality_score < self.config.get('capture', {}).get('quality_threshold', 0.7):
                return {
                    'success': False, 
                    'message': f'图像质量不佳 (质量分数: {quality_score:.3f})'
                }
            
            # 预处理
            processed_img = processor.process_image(image)
            if processed_img is None:
                return {'success': False, 'message': '图像预处理失败'}
            
            # 特征提取
            feature = extractor.extract_features(processed_img)
            if feature is None:
                return {'success': False, 'message': '特征提取失败'}
            
            # 身份验证
            is_match, similarity = matcher.verify_palm(user_id, feature)
            
            result = {
                'success': True,
                'user_id': user_id,
                'is_match': is_match,
                'similarity': similarity,
                'quality_score': quality_score,
                'threshold': self.config.get('recognition', {}).get('similarity_threshold', 0.7)
            }
            
            if is_match:
                logger.info(f"用户 {user_id} 验证成功 (相似度: {similarity:.3f})")
            else:
                logger.info(f"用户 {user_id} 验证失败 (相似度: {similarity:.3f})")
            
            return result
            
        except Exception as e:
            logger.error(f"用户验证过程中发生错误: {e}")
            return {'success': False, 'message': f'验证过程发生错误: {e}'}
    
    def get_system_info(self) -> Dict[str, Any]:
        """
        获取系统状态信息
        
        Returns:
            系统状态信息字典
        """
        try:
            # 检查组件状态
            component_status = {}
            for name, component in self.components.items():
                component_status[name] = component is not None
            
            # 获取数据库统计信息
            db_stats = {}
            if 'matcher' in self.components and self.components['matcher']:
                try:
                    db_stats = self.components['matcher'].get_database_stats()
                except Exception as e:
                    logger.warning(f"获取数据库统计信息失败: {e}")
                    db_stats = {'error': str(e)}
            
            # 系统信息
            info = {
                'system_name': '昇腾310B掌纹识别系统',
                'version': '1.0.0',
                'status': 'running',
                'platform': 'Ascend 310B',
                'components': component_status,
                'database_stats': db_stats,
                'config_loaded': self.config is not None,
                'timestamp': datetime.now().isoformat()
            }
            
            return info
            
        except Exception as e:
            logger.error(f"获取系统信息时发生错误: {e}")
            return {
                'system_name': '昇腾310B掌纹识别系统',
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def save_system_state(self, filepath: str = None) -> bool:
        """
        保存系统状态
        
        Args:
            filepath: 保存路径
            
        Returns:
            是否保存成功
        """
        try:
            if filepath is None:
                filepath = os.path.join(self.config.get('system', {}).get('data_dir', 'data'), 
                                      f'system_state_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
            
            state = {
                'config': self.config,
                'system_info': self.get_system_info(),
                'save_time': datetime.now().isoformat()
            }
            
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            
            logger.info(f"系统状态已保存到: {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"保存系统状态失败: {e}")
            return False
    
    def load_system_state(self, filepath: str) -> bool:
        """
        加载系统状态
        
        Args:
            filepath: 状态文件路径
            
        Returns:
            是否加载成功
        """
        try:
            if not os.path.exists(filepath):
                logger.error(f"状态文件不存在: {filepath}")
                return False
            
            with open(filepath, 'r', encoding='utf-8') as f:
                state = json.load(f)
            
            # 恢复配置
            if 'config' in state:
                self.config.update(state['config'])
                logger.info("配置已从状态文件恢复")
            
            logger.info(f"系统状态已从 {filepath} 加载")
            return True
            
        except Exception as e:
            logger.error(f"加载系统状态失败: {e}")
            return False
    
    def cleanup(self):
        """清理系统资源"""
        logger.info("清理系统资源...")
        
        if hasattr(self, 'capture_system'):
            self.capture_system.cleanup()
        
        if hasattr(self, 'ascend_inference') and self.ascend_inference:
            self.ascend_inference.cleanup()
        
        if hasattr(self, 'db_manager'):
            self.db_manager.close()
        
        logger.info("系统资源清理完成")


def interactive_mode(system: PalmRecognitionSystem):
    """
    交互式模式
    
    Args:
        system: 掌纹识别系统实例
    """
    print("\n=== 昇腾310B掌纹识别系统 - 交互模式 ===")
    print("1. 注册用户")
    print("2. 识别用户")
    print("3. 验证用户")
    print("4. 查看系统状态")
    print("5. 保存系统状态")
    print("6. 加载系统状态")
    print("7. 运行系统评估")
    print("8. 退出")
    
    while True:
        try:
            choice = input("\n请选择操作 (1-8): ").strip()
            
            if choice == "1":
                user_id = input("请输入用户ID: ").strip()
                user_name = input("请输入用户姓名: ").strip()
                
                if user_id and user_name:
                    print(f"\n开始注册用户: {user_name} (ID: {user_id})")
                    result = system.register_user(user_id, user_name)
                    if result:
                        print(f"✓ 用户 {user_name} 注册成功!")
                    else:
                        print(f"✗ 用户注册失败")
                else:
                    print("✗ 用户ID和姓名不能为空!")
                
            elif choice == "2":
                print("\n开始用户识别...")
                result = system.identify_user()
                if result['success']:
                    print(f"✓ 识别成功: {result['user_name']} (ID: {result['user_id']})")
                    print(f"  - 相似度: {result['similarity']:.3f}")
                    print(f"  - 图像质量: {result['quality_score']:.3f}")
                    if 'all_matches' in result and len(result['all_matches']) > 1:
                        print("  - 其他候选:")
                        for i, match in enumerate(result['all_matches'][1:3], 1):
                            print(f"    {i+1}. {match[1]} (相似度: {match[2]:.3f})")
                else:
                    print(f"✗ 识别失败: {result.get('message', '未知错误')}")
                    if 'quality_score' in result:
                        print(f"  - 图像质量: {result['quality_score']:.3f}")
                
            elif choice == "3":
                user_id = input("请输入要验证的用户ID: ").strip()
                if user_id:
                    print(f"\n开始验证用户: {user_id}")
                    result = system.verify_user(user_id)
                    if result['success']:
                        if result['is_match']:
                            print(f"✓ 用户 {user_id} 验证成功")
                        else:
                            print(f"✗ 用户 {user_id} 验证失败")
                        print(f"  - 相似度: {result['similarity']:.3f}")
                        print(f"  - 阈值: {result['threshold']:.3f}")
                        print(f"  - 图像质量: {result['quality_score']:.3f}")
                    else:
                        print(f"✗ 验证过程失败: {result.get('message', '未知错误')}")
                else:
                    print("✗ 用户ID不能为空!")
                
            elif choice == "4":
                print("\n获取系统状态...")
                status = system.get_system_info()
                print("\n=== 系统状态 ===")
                print(f"系统名称: {status.get('system_name', 'N/A')}")
                print(f"版本: {status.get('version', 'N/A')}")
                print(f"平台: {status.get('platform', 'N/A')}")
                print(f"状态: {status.get('status', 'N/A')}")
                print(f"配置已加载: {status.get('config_loaded', False)}")
                
                print("\n组件状态:")
                components = status.get('components', {})
                for name, loaded in components.items():
                    status_icon = "✓" if loaded else "✗"
                    print(f"  {status_icon} {name}: {'已加载' if loaded else '未加载'}")
                
                db_stats = status.get('database_stats', {})
                if db_stats and 'error' not in db_stats:
                    print("\n数据库统计:")
                    for key, value in db_stats.items():
                        print(f"  {key}: {value}")
                
            elif choice == "5":
                filepath = input("请输入保存路径 (留空使用默认路径): ").strip()
                filepath = filepath if filepath else None
                
                print("\n保存系统状态...")
                if system.save_system_state(filepath):
                    print("✓ 系统状态保存成功")
                else:
                    print("✗ 系统状态保存失败")
                
            elif choice == "6":
                filepath = input("请输入状态文件路径: ").strip()
                if filepath:
                    print("\n加载系统状态...")
                    if system.load_system_state(filepath):
                        print("✓ 系统状态加载成功")
                    else:
                        print("✗ 系统状态加载失败")
                else:
                    print("✗ 文件路径不能为空!")
                
            elif choice == "7":
                print("\n开始运行系统评估...")
                try:
                    # 运行综合评估
                    results = run_comprehensive_evaluation()
                    print("\n=== 评估结果 ===")
                    for test_name, result in results.items():
                        status_icon = "✓" if result.get('passed', False) else "✗"
                        print(f"{status_icon} {test_name}: {result.get('message', 'N/A')}")
                        if 'details' in result:
                            for detail in result['details']:
                                print(f"    - {detail}")
                except Exception as e:
                    print(f"✗ 评估过程中发生错误: {e}")
                
            elif choice == "8":
                print("\n正在退出系统...")
                system.cleanup()
                print("✓ 系统已安全退出")
                break
                
            else:
                print("✗ 无效选择，请输入 1-8!")
                
        except KeyboardInterrupt:
            print("\n\n用户中断，正在退出系统...")
            system.cleanup()
            break
        except Exception as e:
            print(f"✗ 操作过程中发生错误: {e}")
            logger.error(f"交互模式错误: {e}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="昇腾310B掌纹识别系统"
    )
    parser.add_argument(
        "--config", 
        default="config/config.yaml",
        help="配置文件路径"
    )
    parser.add_argument(
        "--mode", 
        choices=["register", "recognize", "status", "demo"],
        default="demo",
        help="运行模式"
    )
    parser.add_argument(
        "--user-id", 
        help="用户ID（注册模式使用）"
    )
    parser.add_argument(
        "--user-name", 
        help="用户姓名（注册模式使用）"
    )
    
    args = parser.parse_args()
    
    # 初始化系统
    system = PalmRecognitionSystem(args.config)
    
    try:
        if args.mode == "register":
            if not args.user_id or not args.user_name:
                print("注册模式需要提供 --user-id 和 --user-name 参数")
                return
            
            success = system.register_user(args.user_id, args.user_name)
            if success:
                print(f"用户 {args.user_name} 注册成功")
            else:
                print(f"用户 {args.user_name} 注册失败")
        
        elif args.mode == "recognize":
            result = system.identify_user()
            if result["success"]:
                print(f"识别成功: {result['user_name']} "
                      f"(相似度: {result['similarity']:.3f})")
            else:
                print(f"识别失败: {result['message']}")
        
        elif args.mode == "status":
            status = system.get_system_info()
            print("系统状态:")
            for key, value in status.items():
                print(f"  {key}: {value}")
        
        elif args.mode == "demo":
            interactive_mode(system)
    
    finally:
        system.cleanup()


if __name__ == "__main__":
    main()