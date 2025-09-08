import schedule
import time
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from models.photo import Photo
from models.user import User
from models.user_interaction import UserInteraction
from ml.recommendation_model import recommendation_model
from services.recommendation_service import RecommendationService
from utils.database import get_db_session
from utils.cache import cache_manager
import logging
import json
import numpy as np
from collections import defaultdict
import os
from pathlib import Path

logger = logging.getLogger(__name__)

class ModelTrainingScheduler:
    """
    机器学习模型训练调度器
    定期重新训练推荐模型以保持准确性
    """
    
    def __init__(self):
        self.recommendation_service = RecommendationService()
        self.is_running = False
        self.scheduler_thread = None
        self.training_in_progress = False
        self.last_training_time = None
        self.training_stats = {
            'total_trainings': 0,
            'successful_trainings': 0,
            'failed_trainings': 0,
            'last_training_duration': 0
        }
    
    def start_scheduler(self):
        """
        启动模型训练调度器
        """
        if self.is_running:
            logger.warning("Model training scheduler is already running")
            return
        
        self.is_running = True
        
        # 设置定时任务
        schedule.every().day.at("01:00").do(self._daily_model_update)
        schedule.every().week.at("02:00").do(self._weekly_full_training)
        schedule.every().month.at("03:00").do(self._monthly_model_optimization)
        
        # 启动调度器线程
        self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()
        
        logger.info("Model training scheduler started")
    
    def stop_scheduler(self):
        """
        停止模型训练调度器
        """
        self.is_running = False
        schedule.clear()
        
        if self.scheduler_thread and self.scheduler_thread.is_alive():
            self.scheduler_thread.join(timeout=10)
        
        logger.info("Model training scheduler stopped")
    
    def _run_scheduler(self):
        """
        运行调度器
        """
        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(300)  # 每5分钟检查一次
            except Exception as e:
                logger.error(f"Scheduler error: {str(e)}")
                time.sleep(300)
    
    def _daily_model_update(self):
        """
        每日模型增量更新
        """
        if self.training_in_progress:
            logger.warning("Training already in progress, skipping daily update")
            return
        
        try:
            logger.info("Starting daily model update")
            self.training_in_progress = True
            start_time = time.time()
            
            # 获取昨天的新数据
            yesterday = datetime.now() - timedelta(days=1)
            start_of_day = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
            end_of_day = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            with get_db_session() as session:
                # 检查是否有足够的新数据进行更新
                new_interactions = session.query(UserInteraction).filter(
                    UserInteraction.created_at >= start_of_day,
                    UserInteraction.created_at <= end_of_day
                ).count()
                
                if new_interactions < 10:  # 如果新交互少于10个，跳过更新
                    logger.info(f"Insufficient new interactions ({new_interactions}), skipping daily update")
                    return
                
                # 执行增量更新
                success = self._incremental_model_update(session, start_of_day, end_of_day)
                
                if success:
                    self.training_stats['successful_trainings'] += 1
                    logger.info("Daily model update completed successfully")
                else:
                    self.training_stats['failed_trainings'] += 1
                    logger.error("Daily model update failed")
                
                self.training_stats['total_trainings'] += 1
                self.training_stats['last_training_duration'] = time.time() - start_time
                self.last_training_time = datetime.now()
                
        except Exception as e:
            logger.error(f"Daily model update failed: {str(e)}")
            self.training_stats['failed_trainings'] += 1
        finally:
            self.training_in_progress = False
    
    def _weekly_full_training(self):
        """
        每周完整模型重训练
        """
        if self.training_in_progress:
            logger.warning("Training already in progress, skipping weekly training")
            return
        
        try:
            logger.info("Starting weekly full model training")
            self.training_in_progress = True
            start_time = time.time()
            
            # 执行完整训练
            success = self.train_all_models()
            
            if success:
                self.training_stats['successful_trainings'] += 1
                logger.info("Weekly full model training completed successfully")
                
                # 清理缓存
                cache_manager.clear_pattern('recommendation:*')
                cache_manager.clear_pattern('similar_photos:*')
            else:
                self.training_stats['failed_trainings'] += 1
                logger.error("Weekly full model training failed")
            
            self.training_stats['total_trainings'] += 1
            self.training_stats['last_training_duration'] = time.time() - start_time
            self.last_training_time = datetime.now()
            
        except Exception as e:
            logger.error(f"Weekly full model training failed: {str(e)}")
            self.training_stats['failed_trainings'] += 1
        finally:
            self.training_in_progress = False
    
    def _monthly_model_optimization(self):
        """
        每月模型优化和清理
        """
        if self.training_in_progress:
            logger.warning("Training already in progress, skipping monthly optimization")
            return
        
        try:
            logger.info("Starting monthly model optimization")
            self.training_in_progress = True
            start_time = time.time()
            
            # 执行模型优化
            success = self._optimize_models()
            
            if success:
                self.training_stats['successful_trainings'] += 1
                logger.info("Monthly model optimization completed successfully")
            else:
                self.training_stats['failed_trainings'] += 1
                logger.error("Monthly model optimization failed")
            
            self.training_stats['total_trainings'] += 1
            self.training_stats['last_training_duration'] = time.time() - start_time
            self.last_training_time = datetime.now()
            
        except Exception as e:
            logger.error(f"Monthly model optimization failed: {str(e)}")
            self.training_stats['failed_trainings'] += 1
        finally:
            self.training_in_progress = False
    
    def _incremental_model_update(self, session, start_date: datetime, end_date: datetime) -> bool:
        """
        增量模型更新
        """
        try:
            # 获取新的交互数据
            new_interactions = session.query(UserInteraction).filter(
                UserInteraction.created_at >= start_date,
                UserInteraction.created_at <= end_date
            ).all()
            
            if not new_interactions:
                return True
            
            # 更新用户-物品交互矩阵
            self._update_interaction_matrix(new_interactions)
            
            # 如果有新用户或新照片，需要重新训练
            new_users = set()
            new_photos = set()
            
            for interaction in new_interactions:
                if interaction.user_id not in recommendation_model.user_id_map:
                    new_users.add(interaction.user_id)
                if interaction.photo_id not in recommendation_model.item_id_map:
                    new_photos.add(interaction.photo_id)
            
            if new_users or new_photos:
                logger.info(f"Found {len(new_users)} new users and {len(new_photos)} new photos, triggering full retrain")
                return self.train_all_models()
            
            # 否则只更新现有模型
            if hasattr(recommendation_model, 'collaborative_model') and recommendation_model.collaborative_model:
                # 重新训练协同过滤模型
                recommendation_model.train_collaborative_filtering()
            
            # 保存更新的模型
            recommendation_model.save_models()
            
            return True
            
        except Exception as e:
            logger.error(f"Error in incremental model update: {str(e)}")
            return False
    
    def _update_interaction_matrix(self, new_interactions: List[UserInteraction]):
        """
        更新交互矩阵
        """
        try:
            if recommendation_model.user_item_matrix is None:
                return
            
            for interaction in new_interactions:
                if (interaction.user_id in recommendation_model.user_id_map and 
                    interaction.photo_id in recommendation_model.item_id_map):
                    
                    user_idx = recommendation_model.user_id_map[interaction.user_id]
                    item_idx = recommendation_model.item_id_map[interaction.photo_id]
                    
                    # 计算交互分数
                    score = self._calculate_interaction_score(interaction)
                    
                    # 更新矩阵
                    recommendation_model.user_item_matrix[user_idx, item_idx] += score
            
        except Exception as e:
            logger.error(f"Error updating interaction matrix: {str(e)}")
    
    def _calculate_interaction_score(self, interaction: UserInteraction) -> float:
        """
        计算交互分数
        """
        score = 0
        if interaction.action == 'view':
            score = 1
        elif interaction.action == 'like':
            score = 3
        elif interaction.action == 'favorite':
            score = 5
        elif interaction.action == 'share':
            score = 4
        elif interaction.action == 'download':
            score = 6
        
        # 考虑时间衰减
        if interaction.created_at:
            days_ago = (datetime.now() - interaction.created_at).days
            time_decay = np.exp(-days_ago / 30)  # 30天衰减
            score *= time_decay
        
        return score
    
    def _optimize_models(self) -> bool:
        """
        优化模型
        """
        try:
            # 清理旧的模型文件
            self._cleanup_old_models()
            
            # 重新训练所有模型
            success = self.train_all_models()
            
            if success:
                # 模型性能评估
                self._evaluate_model_performance()
                
                # 优化模型参数
                self._tune_model_parameters()
            
            return success
            
        except Exception as e:
            logger.error(f"Error optimizing models: {str(e)}")
            return False
    
    def _cleanup_old_models(self):
        """
        清理旧的模型文件
        """
        try:
            model_dir = Path(recommendation_model.model_dir)
            if model_dir.exists():
                # 保留最近7天的模型文件
                cutoff_time = datetime.now() - timedelta(days=7)
                
                for file_path in model_dir.glob('*.pkl'):
                    if file_path.stat().st_mtime < cutoff_time.timestamp():
                        # 创建备份目录
                        backup_dir = model_dir / 'backup'
                        backup_dir.mkdir(exist_ok=True)
                        
                        # 移动到备份目录
                        backup_path = backup_dir / file_path.name
                        file_path.rename(backup_path)
                        
                        logger.info(f"Moved old model file to backup: {file_path.name}")
            
        except Exception as e:
            logger.error(f"Error cleaning up old models: {str(e)}")
    
    def _evaluate_model_performance(self):
        """
        评估模型性能
        """
        try:
            with get_db_session() as session:
                # 获取测试数据
                test_interactions = session.query(UserInteraction).filter(
                    UserInteraction.created_at >= datetime.now() - timedelta(days=7)
                ).limit(1000).all()
                
                if len(test_interactions) < 10:
                    logger.warning("Insufficient test data for model evaluation")
                    return
                
                # 计算推荐准确率
                correct_predictions = 0
                total_predictions = 0
                
                for interaction in test_interactions:
                    if (interaction.user_id in recommendation_model.user_id_map and 
                        interaction.photo_id in recommendation_model.item_id_map):
                        
                        # 获取推荐
                        recommendations = recommendation_model.get_recommendations(
                            interaction.user_id, n_recommendations=20
                        )
                        
                        # 检查是否推荐了用户实际交互的照片
                        recommended_ids = [r['photo_id'] for r in recommendations]
                        if interaction.photo_id in recommended_ids:
                            correct_predictions += 1
                        
                        total_predictions += 1
                
                if total_predictions > 0:
                    accuracy = correct_predictions / total_predictions
                    logger.info(f"Model accuracy: {accuracy:.4f} ({correct_predictions}/{total_predictions})")
                    
                    # 记录性能指标
                    self.training_stats['last_accuracy'] = accuracy
            
        except Exception as e:
            logger.error(f"Error evaluating model performance: {str(e)}")
    
    def _tune_model_parameters(self):
        """
        调优模型参数
        """
        try:
            # 基于性能指标调整参数
            current_accuracy = self.training_stats.get('last_accuracy', 0)
            
            if current_accuracy < 0.1:  # 如果准确率太低
                # 增加因子数量
                recommendation_model.n_factors = min(100, recommendation_model.n_factors + 10)
                logger.info(f"Increased n_factors to {recommendation_model.n_factors}")
                
                # 重新训练协同过滤模型
                if recommendation_model.user_item_matrix is not None:
                    recommendation_model.train_collaborative_filtering(
                        n_factors=recommendation_model.n_factors
                    )
            
        except Exception as e:
            logger.error(f"Error tuning model parameters: {str(e)}")
    
    def train_all_models(self, force_retrain: bool = False) -> bool:
        """
        训练所有推荐模型
        """
        try:
            logger.info("Starting full model training")
            
            # 获取训练数据
            training_data = self._prepare_training_data()
            if not training_data:
                logger.error("Failed to prepare training data")
                return False
            
            photos_data, interactions_data, users_data = training_data
            
            # 准备训练数据
            recommendation_model.prepare_training_data(
                photos_data, interactions_data, users_data
            )
            
            # 训练协同过滤模型
            logger.info("Training collaborative filtering model")
            cf_result = recommendation_model.train_collaborative_filtering()
            logger.info(f"Collaborative filtering result: {cf_result}")
            
            # 训练基于内容的模型
            logger.info("Training content-based model")
            content_result = recommendation_model.train_content_based()
            logger.info(f"Content-based result: {content_result}")
            
            # 训练混合模型
            logger.info("Training hybrid model")
            hybrid_result = recommendation_model.train_hybrid_model()
            logger.info(f"Hybrid model result: {hybrid_result}")
            
            # 训练聚类模型
            logger.info("Training clustering model")
            clustering_result = recommendation_model.train_clustering_model()
            logger.info(f"Clustering result: {clustering_result}")
            
            # 保存模型
            if recommendation_model.save_models():
                logger.info("All models trained and saved successfully")
                return True
            else:
                logger.error("Failed to save models")
                return False
            
        except Exception as e:
            logger.error(f"Error training all models: {str(e)}")
            return False
    
    def _prepare_training_data(self) -> Optional[tuple]:
        """
        准备训练数据
        """
        try:
            with get_db_session() as session:
                # 获取照片数据
                photos = session.query(Photo).filter(
                    Photo.status == 'active'
                ).all()
                
                photos_data = []
                for photo in photos:
                    photo_dict = {
                        'id': photo.id,
                        'user_id': photo.user_id,
                        'width': photo.width,
                        'height': photo.height,
                        'file_size': photo.file_size,
                        'taken_at': photo.taken_at.isoformat() if photo.taken_at else None,
                        'camera_model': photo.camera_model,
                        'latitude': photo.latitude,
                        'longitude': photo.longitude,
                        'location': photo.location,
                        'quality_score': photo.quality_score,
                        'ai_analysis': photo.ai_analysis
                    }
                    photos_data.append(photo_dict)
                
                # 获取用户交互数据
                interactions = session.query(UserInteraction).filter(
                    UserInteraction.created_at >= datetime.now() - timedelta(days=90)
                ).all()
                
                interactions_data = []
                for interaction in interactions:
                    interaction_dict = {
                        'user_id': interaction.user_id,
                        'photo_id': interaction.photo_id,
                        'action': interaction.action,
                        'timestamp': interaction.created_at.isoformat() if interaction.created_at else None
                    }
                    interactions_data.append(interaction_dict)
                
                # 获取用户数据
                users = session.query(User).filter(
                    User.status == 'active'
                ).all()
                
                users_data = []
                for user in users:
                    user_dict = {
                        'id': user.id,
                        'age': getattr(user, 'age', 25),
                        'gender': getattr(user, 'gender', 'unknown'),
                        'preferences': user.preferences
                    }
                    users_data.append(user_dict)
                
                logger.info(f"Prepared training data: {len(photos_data)} photos, "
                           f"{len(interactions_data)} interactions, {len(users_data)} users")
                
                return photos_data, interactions_data, users_data
            
        except Exception as e:
            logger.error(f"Error preparing training data: {str(e)}")
            return None
    
    def manual_training(self, model_types: List[str] = None) -> Dict[str, Any]:
        """
        手动触发模型训练
        """
        if self.training_in_progress:
            return {
                'status': 'error',
                'message': 'Training already in progress'
            }
        
        try:
            self.training_in_progress = True
            start_time = time.time()
            
            if not model_types:
                # 训练所有模型
                success = self.train_all_models(force_retrain=True)
            else:
                # 训练指定模型
                success = self._train_specific_models(model_types)
            
            duration = time.time() - start_time
            
            if success:
                self.training_stats['successful_trainings'] += 1
                result = {
                    'status': 'success',
                    'message': 'Model training completed successfully',
                    'duration': duration,
                    'models_trained': model_types or ['all']
                }
            else:
                self.training_stats['failed_trainings'] += 1
                result = {
                    'status': 'error',
                    'message': 'Model training failed',
                    'duration': duration
                }
            
            self.training_stats['total_trainings'] += 1
            self.training_stats['last_training_duration'] = duration
            self.last_training_time = datetime.now()
            
            return result
            
        except Exception as e:
            logger.error(f"Manual training failed: {str(e)}")
            return {
                'status': 'error',
                'message': f'Training failed: {str(e)}'
            }
        finally:
            self.training_in_progress = False
    
    def _train_specific_models(self, model_types: List[str]) -> bool:
        """
        训练指定的模型
        """
        try:
            # 准备数据
            training_data = self._prepare_training_data()
            if not training_data:
                return False
            
            photos_data, interactions_data, users_data = training_data
            recommendation_model.prepare_training_data(
                photos_data, interactions_data, users_data
            )
            
            success = True
            
            for model_type in model_types:
                try:
                    if model_type == 'collaborative':
                        recommendation_model.train_collaborative_filtering()
                    elif model_type == 'content':
                        recommendation_model.train_content_based()
                    elif model_type == 'hybrid':
                        recommendation_model.train_hybrid_model()
                    elif model_type == 'clustering':
                        recommendation_model.train_clustering_model()
                    else:
                        logger.warning(f"Unknown model type: {model_type}")
                        continue
                    
                    logger.info(f"Successfully trained {model_type} model")
                    
                except Exception as e:
                    logger.error(f"Failed to train {model_type} model: {str(e)}")
                    success = False
            
            # 保存模型
            if success:
                recommendation_model.save_models()
            
            return success
            
        except Exception as e:
            logger.error(f"Error training specific models: {str(e)}")
            return False
    
    def get_training_status(self) -> Dict[str, Any]:
        """
        获取训练状态
        """
        return {
            'is_running': self.is_running,
            'training_in_progress': self.training_in_progress,
            'last_training_time': self.last_training_time.isoformat() if self.last_training_time else None,
            'training_stats': self.training_stats,
            'model_info': recommendation_model.get_model_info()
        }
    
    def get_next_scheduled_training(self) -> Dict[str, Any]:
        """
        获取下次计划训练时间
        """
        try:
            jobs = schedule.jobs
            next_runs = []
            
            for job in jobs:
                next_runs.append({
                    'job_name': str(job.job_func),
                    'next_run': job.next_run.isoformat() if job.next_run else None
                })
            
            return {
                'scheduled_jobs': next_runs,
                'scheduler_running': self.is_running
            }
            
        except Exception as e:
            logger.error(f"Error getting scheduled training info: {str(e)}")
            return {
                'scheduled_jobs': [],
                'scheduler_running': self.is_running,
                'error': str(e)
            }

# 全局实例
model_training_scheduler = ModelTrainingScheduler()

def start_model_training_service():
    """
    启动模型训练服务
    """
    model_training_scheduler.start_scheduler()

def stop_model_training_service():
    """
    停止模型训练服务
    """
    model_training_scheduler.stop_scheduler()