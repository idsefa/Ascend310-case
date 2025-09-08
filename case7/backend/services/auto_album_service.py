import schedule
import time
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import sessionmaker
from models.photo import Photo
from models.album import Album
from models.user import User
from services.recommendation_service import RecommendationService
from services.album_service import AlbumService
from utils.database import get_db_session
from utils.cache import cache_manager
import logging
import json
from collections import defaultdict, Counter

logger = logging.getLogger(__name__)

class AutoAlbumService:
    """
    自动相册生成服务
    定期分析用户照片并自动创建智能相册
    """
    
    def __init__(self):
        self.recommendation_service = RecommendationService()
        self.album_service = AlbumService()
        self.is_running = False
        self.scheduler_thread = None
        
    def start_scheduler(self):
        """
        启动定时任务调度器
        """
        if self.is_running:
            logger.warning("Auto album scheduler is already running")
            return
        
        self.is_running = True
        
        # 设置定时任务
        schedule.every().day.at("02:00").do(self._daily_auto_album_generation)
        schedule.every().week.at("03:00").do(self._weekly_auto_album_generation)
        schedule.every().month.at("04:00").do(self._monthly_auto_album_generation)
        
        # 启动调度器线程
        self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()
        
        logger.info("Auto album scheduler started")
    
    def stop_scheduler(self):
        """
        停止定时任务调度器
        """
        self.is_running = False
        schedule.clear()
        
        if self.scheduler_thread and self.scheduler_thread.is_alive():
            self.scheduler_thread.join(timeout=5)
        
        logger.info("Auto album scheduler stopped")
    
    def _run_scheduler(self):
        """
        运行调度器
        """
        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(60)  # 每分钟检查一次
            except Exception as e:
                logger.error(f"Scheduler error: {str(e)}")
                time.sleep(60)
    
    def _daily_auto_album_generation(self):
        """
        每日自动相册生成
        """
        try:
            logger.info("Starting daily auto album generation")
            
            with get_db_session() as session:
                # 获取所有活跃用户
                active_users = session.query(User).filter(
                    User.status == 'active',
                    User.auto_album_enabled == True
                ).all()
                
                for user in active_users:
                    try:
                        self._generate_daily_albums_for_user(user.id)
                    except Exception as e:
                        logger.error(f"Error generating daily albums for user {user.id}: {str(e)}")
            
            logger.info("Daily auto album generation completed")
            
        except Exception as e:
            logger.error(f"Daily auto album generation failed: {str(e)}")
    
    def _weekly_auto_album_generation(self):
        """
        每周自动相册生成
        """
        try:
            logger.info("Starting weekly auto album generation")
            
            with get_db_session() as session:
                active_users = session.query(User).filter(
                    User.status == 'active',
                    User.auto_album_enabled == True
                ).all()
                
                for user in active_users:
                    try:
                        self._generate_weekly_albums_for_user(user.id)
                    except Exception as e:
                        logger.error(f"Error generating weekly albums for user {user.id}: {str(e)}")
            
            logger.info("Weekly auto album generation completed")
            
        except Exception as e:
            logger.error(f"Weekly auto album generation failed: {str(e)}")
    
    def _monthly_auto_album_generation(self):
        """
        每月自动相册生成
        """
        try:
            logger.info("Starting monthly auto album generation")
            
            with get_db_session() as session:
                active_users = session.query(User).filter(
                    User.status == 'active',
                    User.auto_album_enabled == True
                ).all()
                
                for user in active_users:
                    try:
                        self._generate_monthly_albums_for_user(user.id)
                    except Exception as e:
                        logger.error(f"Error generating monthly albums for user {user.id}: {str(e)}")
            
            logger.info("Monthly auto album generation completed")
            
        except Exception as e:
            logger.error(f"Monthly auto album generation failed: {str(e)}")
    
    def _generate_daily_albums_for_user(self, user_id: int):
        """
        为用户生成每日相册
        """
        try:
            with get_db_session() as session:
                # 获取昨天的照片
                yesterday = datetime.now() - timedelta(days=1)
                start_of_day = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
                end_of_day = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
                
                daily_photos = session.query(Photo).filter(
                    Photo.user_id == user_id,
                    Photo.taken_at >= start_of_day,
                    Photo.taken_at <= end_of_day,
                    Photo.status == 'active'
                ).all()
                
                if len(daily_photos) >= 5:  # 至少5张照片才创建相册
                    # 检查是否已存在该日期的相册
                    existing_album = session.query(Album).filter(
                        Album.user_id == user_id,
                        Album.name == f"{yesterday.strftime('%Y-%m-%d')} 的回忆",
                        Album.is_smart == True
                    ).first()
                    
                    if not existing_album:
                        # 创建每日相册
                        album_data = {
                            'name': f"{yesterday.strftime('%Y-%m-%d')} 的回忆",
                            'description': f"自动生成的 {yesterday.strftime('%Y年%m月%d日')} 照片合集，包含 {len(daily_photos)} 张照片",
                            'is_smart': True,
                            'auto_generated': True,
                            'smart_criteria': json.dumps({
                                'type': 'daily',
                                'date': yesterday.strftime('%Y-%m-%d'),
                                'min_photos': 5
                            })
                        }
                        
                        album = self.album_service.create_album(user_id, album_data)
                        
                        # 添加照片到相册
                        photo_ids = [photo.id for photo in daily_photos]
                        self.album_service.add_photos_to_album(album['id'], photo_ids, user_id)
                        
                        logger.info(f"Created daily album for user {user_id}: {album['name']}")
                
        except Exception as e:
            logger.error(f"Error generating daily albums for user {user_id}: {str(e)}")
            raise
    
    def _generate_weekly_albums_for_user(self, user_id: int):
        """
        为用户生成每周相册
        """
        try:
            with get_db_session() as session:
                # 获取上周的照片
                today = datetime.now()
                last_monday = today - timedelta(days=today.weekday() + 7)
                last_sunday = last_monday + timedelta(days=6)
                
                weekly_photos = session.query(Photo).filter(
                    Photo.user_id == user_id,
                    Photo.taken_at >= last_monday,
                    Photo.taken_at <= last_sunday,
                    Photo.status == 'active'
                ).all()
                
                if len(weekly_photos) >= 10:  # 至少10张照片才创建相册
                    # 分析照片特征，创建主题相册
                    theme_albums = self._analyze_weekly_themes(weekly_photos, user_id, last_monday, last_sunday)
                    
                    for theme_album in theme_albums:
                        # 检查是否已存在该主题的相册
                        existing_album = session.query(Album).filter(
                            Album.user_id == user_id,
                            Album.name == theme_album['name'],
                            Album.is_smart == True
                        ).first()
                        
                        if not existing_album and len(theme_album['photos']) >= 5:
                            album = self.album_service.create_album(user_id, {
                                'name': theme_album['name'],
                                'description': theme_album['description'],
                                'is_smart': True,
                                'auto_generated': True,
                                'smart_criteria': json.dumps(theme_album['criteria'])
                            })
                            
                            # 添加照片到相册
                            photo_ids = [photo.id for photo in theme_album['photos']]
                            self.album_service.add_photos_to_album(album['id'], photo_ids, user_id)
                            
                            logger.info(f"Created weekly theme album for user {user_id}: {theme_album['name']}")
                
        except Exception as e:
            logger.error(f"Error generating weekly albums for user {user_id}: {str(e)}")
            raise
    
    def _generate_monthly_albums_for_user(self, user_id: int):
        """
        为用户生成每月相册
        """
        try:
            with get_db_session() as session:
                # 获取上个月的照片
                today = datetime.now()
                first_day_this_month = today.replace(day=1)
                last_day_last_month = first_day_this_month - timedelta(days=1)
                first_day_last_month = last_day_last_month.replace(day=1)
                
                monthly_photos = session.query(Photo).filter(
                    Photo.user_id == user_id,
                    Photo.taken_at >= first_day_last_month,
                    Photo.taken_at <= last_day_last_month,
                    Photo.status == 'active'
                ).all()
                
                if len(monthly_photos) >= 20:  # 至少20张照片才创建相册
                    # 创建月度精选相册
                    monthly_highlights = self._create_monthly_highlights(monthly_photos, user_id, first_day_last_month)
                    
                    if monthly_highlights and len(monthly_highlights['photos']) >= 10:
                        # 检查是否已存在该月的精选相册
                        existing_album = session.query(Album).filter(
                            Album.user_id == user_id,
                            Album.name == monthly_highlights['name'],
                            Album.is_smart == True
                        ).first()
                        
                        if not existing_album:
                            album = self.album_service.create_album(user_id, {
                                'name': monthly_highlights['name'],
                                'description': monthly_highlights['description'],
                                'is_smart': True,
                                'auto_generated': True,
                                'smart_criteria': json.dumps(monthly_highlights['criteria'])
                            })
                            
                            # 添加照片到相册
                            photo_ids = [photo.id for photo in monthly_highlights['photos']]
                            self.album_service.add_photos_to_album(album['id'], photo_ids, user_id)
                            
                            logger.info(f"Created monthly highlights album for user {user_id}: {monthly_highlights['name']}")
                
        except Exception as e:
            logger.error(f"Error generating monthly albums for user {user_id}: {str(e)}")
            raise
    
    def _analyze_weekly_themes(self, photos: List[Photo], user_id: int, start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
        """
        分析一周照片的主题
        """
        theme_albums = []
        
        try:
            # 按地点分组
            location_groups = defaultdict(list)
            for photo in photos:
                if photo.location:
                    location_groups[photo.location].append(photo)
            
            # 创建地点主题相册
            for location, location_photos in location_groups.items():
                if len(location_photos) >= 5:
                    theme_albums.append({
                        'name': f"{start_date.strftime('%m月%d日')} - {location} 之旅",
                        'description': f"在 {location} 拍摄的 {len(location_photos)} 张照片",
                        'photos': location_photos,
                        'criteria': {
                            'type': 'location_weekly',
                            'location': location,
                            'start_date': start_date.isoformat(),
                            'end_date': end_date.isoformat()
                        }
                    })
            
            # 按标签分组
            tag_groups = defaultdict(list)
            for photo in photos:
                for tag in photo.tags:
                    tag_groups[tag.name].append(photo)
            
            # 创建标签主题相册
            popular_tags = sorted(tag_groups.items(), key=lambda x: len(x[1]), reverse=True)[:3]
            for tag_name, tag_photos in popular_tags:
                if len(tag_photos) >= 5:
                    theme_albums.append({
                        'name': f"{start_date.strftime('%m月%d日')} - {tag_name} 合集",
                        'description': f"包含 {tag_name} 标签的 {len(tag_photos)} 张照片",
                        'photos': tag_photos,
                        'criteria': {
                            'type': 'tag_weekly',
                            'tag': tag_name,
                            'start_date': start_date.isoformat(),
                            'end_date': end_date.isoformat()
                        }
                    })
            
            # 按人物分组
            person_groups = defaultdict(list)
            for photo in photos:
                if hasattr(photo, 'persons') and photo.persons:
                    for person in photo.persons:
                        person_groups[person.name].append(photo)
            
            # 创建人物主题相册
            for person_name, person_photos in person_groups.items():
                if len(person_photos) >= 5:
                    theme_albums.append({
                        'name': f"{start_date.strftime('%m月%d日')} - 与{person_name}的时光",
                        'description': f"包含 {person_name} 的 {len(person_photos)} 张照片",
                        'photos': person_photos,
                        'criteria': {
                            'type': 'person_weekly',
                            'person': person_name,
                            'start_date': start_date.isoformat(),
                            'end_date': end_date.isoformat()
                        }
                    })
            
            return theme_albums
            
        except Exception as e:
            logger.error(f"Error analyzing weekly themes: {str(e)}")
            return []
    
    def _create_monthly_highlights(self, photos: List[Photo], user_id: int, month_start: datetime) -> Optional[Dict[str, Any]]:
        """
        创建月度精选
        """
        try:
            # 按质量分数排序，选择最佳照片
            quality_photos = sorted(
                [p for p in photos if hasattr(p, 'quality_score') and p.quality_score],
                key=lambda x: x.quality_score,
                reverse=True
            )[:30]  # 选择质量最高的30张
            
            # 按用户互动排序
            interaction_photos = sorted(
                photos,
                key=lambda x: (x.view_count or 0) + (x.favorite_count or 0) * 2,
                reverse=True
            )[:20]  # 选择互动最多的20张
            
            # 合并并去重
            highlight_photos = list(set(quality_photos + interaction_photos))
            
            # 确保多样性
            diverse_photos = self._ensure_diversity(highlight_photos)
            
            if len(diverse_photos) >= 10:
                return {
                    'name': f"{month_start.strftime('%Y年%m月')} 精选回忆",
                    'description': f"{month_start.strftime('%Y年%m月')} 的精选照片合集，包含 {len(diverse_photos)} 张高质量照片",
                    'photos': diverse_photos,
                    'criteria': {
                        'type': 'monthly_highlights',
                        'month': month_start.strftime('%Y-%m'),
                        'selection_criteria': ['quality_score', 'user_interaction', 'diversity']
                    }
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error creating monthly highlights: {str(e)}")
            return None
    
    def _ensure_diversity(self, photos: List[Photo], max_photos: int = 25) -> List[Photo]:
        """
        确保照片的多样性
        """
        if len(photos) <= max_photos:
            return photos
        
        try:
            # 按时间分组
            time_groups = defaultdict(list)
            for photo in photos:
                if photo.taken_at:
                    day_key = photo.taken_at.strftime('%Y-%m-%d')
                    time_groups[day_key].append(photo)
            
            # 从每个时间组中选择照片
            diverse_photos = []
            photos_per_group = max(1, max_photos // len(time_groups))
            
            for day_photos in time_groups.values():
                # 按质量排序，选择最佳照片
                sorted_photos = sorted(
                    day_photos,
                    key=lambda x: (x.quality_score or 0) + (x.view_count or 0) * 0.1,
                    reverse=True
                )
                diverse_photos.extend(sorted_photos[:photos_per_group])
            
            # 如果还有空间，添加剩余的高质量照片
            if len(diverse_photos) < max_photos:
                remaining_photos = [p for p in photos if p not in diverse_photos]
                remaining_sorted = sorted(
                    remaining_photos,
                    key=lambda x: (x.quality_score or 0),
                    reverse=True
                )
                diverse_photos.extend(remaining_sorted[:max_photos - len(diverse_photos)])
            
            return diverse_photos[:max_photos]
            
        except Exception as e:
            logger.error(f"Error ensuring diversity: {str(e)}")
            return photos[:max_photos]
    
    def generate_event_albums(self, user_id: int, force_regenerate: bool = False) -> List[Dict[str, Any]]:
        """
        生成事件相册（手动触发）
        """
        try:
            with get_db_session() as session:
                # 获取用户最近3个月的照片
                end_date = datetime.now()
                start_date = end_date - timedelta(days=90)
                
                photos = session.query(Photo).filter(
                    Photo.user_id == user_id,
                    Photo.taken_at >= start_date,
                    Photo.taken_at <= end_date,
                    Photo.status == 'active'
                ).order_by(Photo.taken_at).all()
                
                if len(photos) < 10:
                    return []
                
                # 检测事件
                events = self._detect_events(photos)
                
                created_albums = []
                for event in events:
                    if len(event['photos']) >= 5:
                        # 检查是否已存在该事件的相册
                        existing_album = None
                        if not force_regenerate:
                            existing_album = session.query(Album).filter(
                                Album.user_id == user_id,
                                Album.name == event['name'],
                                Album.is_smart == True
                            ).first()
                        
                        if not existing_album:
                            album = self.album_service.create_album(user_id, {
                                'name': event['name'],
                                'description': event['description'],
                                'is_smart': True,
                                'auto_generated': True,
                                'smart_criteria': json.dumps(event['criteria'])
                            })
                            
                            # 添加照片到相册
                            photo_ids = [photo.id for photo in event['photos']]
                            self.album_service.add_photos_to_album(album['id'], photo_ids, user_id)
                            
                            created_albums.append(album)
                            logger.info(f"Created event album for user {user_id}: {event['name']}")
                
                return created_albums
                
        except Exception as e:
            logger.error(f"Error generating event albums for user {user_id}: {str(e)}")
            return []
    
    def _detect_events(self, photos: List[Photo]) -> List[Dict[str, Any]]:
        """
        检测照片中的事件
        """
        events = []
        
        try:
            # 按时间排序
            sorted_photos = sorted(photos, key=lambda x: x.taken_at or datetime.min)
            
            # 时间聚类检测事件
            current_event = []
            current_event_start = None
            
            for photo in sorted_photos:
                if not photo.taken_at:
                    continue
                
                if not current_event:
                    current_event = [photo]
                    current_event_start = photo.taken_at
                else:
                    # 如果照片时间间隔小于4小时，认为是同一事件
                    time_diff = (photo.taken_at - current_event[-1].taken_at).total_seconds() / 3600
                    
                    if time_diff <= 4:
                        current_event.append(photo)
                    else:
                        # 结束当前事件，开始新事件
                        if len(current_event) >= 5:
                            event_end = current_event[-1].taken_at
                            events.append({
                                'name': f"{current_event_start.strftime('%m月%d日')} 的活动",
                                'description': f"从 {current_event_start.strftime('%H:%M')} 到 {event_end.strftime('%H:%M')} 的 {len(current_event)} 张照片",
                                'photos': current_event,
                                'criteria': {
                                    'type': 'time_event',
                                    'start_time': current_event_start.isoformat(),
                                    'end_time': event_end.isoformat(),
                                    'max_gap_hours': 4
                                }
                            })
                        
                        current_event = [photo]
                        current_event_start = photo.taken_at
            
            # 处理最后一个事件
            if len(current_event) >= 5:
                event_end = current_event[-1].taken_at
                events.append({
                    'name': f"{current_event_start.strftime('%m月%d日')} 的活动",
                    'description': f"从 {current_event_start.strftime('%H:%M')} 到 {event_end.strftime('%H:%M')} 的 {len(current_event)} 张照片",
                    'photos': current_event,
                    'criteria': {
                        'type': 'time_event',
                        'start_time': current_event_start.isoformat(),
                        'end_time': event_end.isoformat(),
                        'max_gap_hours': 4
                    }
                })
            
            return events
            
        except Exception as e:
            logger.error(f"Error detecting events: {str(e)}")
            return []
    
    def update_smart_albums(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """
        更新智能相册内容
        """
        try:
            with get_db_session() as session:
                # 获取需要更新的智能相册
                query = session.query(Album).filter(
                    Album.is_smart == True,
                    Album.auto_update == True
                )
                
                if user_id:
                    query = query.filter(Album.user_id == user_id)
                
                smart_albums = query.all()
                
                updated_count = 0
                for album in smart_albums:
                    try:
                        result = self.recommendation_service.update_smart_album_content(
                            album.id, album.user_id
                        )
                        if result:
                            updated_count += 1
                    except Exception as e:
                        logger.error(f"Error updating smart album {album.id}: {str(e)}")
                
                return {
                    'total_albums': len(smart_albums),
                    'updated_albums': updated_count,
                    'status': 'completed'
                }
                
        except Exception as e:
            logger.error(f"Error updating smart albums: {str(e)}")
            return {
                'total_albums': 0,
                'updated_albums': 0,
                'status': 'failed',
                'error': str(e)
            }
    
    def get_auto_album_stats(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """
        获取自动相册统计信息
        """
        try:
            with get_db_session() as session:
                query = session.query(Album).filter(
                    Album.auto_generated == True
                )
                
                if user_id:
                    query = query.filter(Album.user_id == user_id)
                
                auto_albums = query.all()
                
                # 按类型统计
                type_stats = defaultdict(int)
                for album in auto_albums:
                    if album.smart_criteria:
                        criteria = json.loads(album.smart_criteria)
                        album_type = criteria.get('type', 'unknown')
                        type_stats[album_type] += 1
                
                # 按创建时间统计
                recent_albums = [a for a in auto_albums if a.created_at >= datetime.now() - timedelta(days=30)]
                
                return {
                    'total_auto_albums': len(auto_albums),
                    'recent_auto_albums': len(recent_albums),
                    'type_distribution': dict(type_stats),
                    'total_photos_in_auto_albums': sum(album.photo_count or 0 for album in auto_albums),
                    'scheduler_status': 'running' if self.is_running else 'stopped'
                }
                
        except Exception as e:
            logger.error(f"Error getting auto album stats: {str(e)}")
            return {
                'total_auto_albums': 0,
                'recent_auto_albums': 0,
                'type_distribution': {},
                'total_photos_in_auto_albums': 0,
                'scheduler_status': 'error'
            }

# 全局实例
auto_album_service = AutoAlbumService()

def start_auto_album_service():
    """
    启动自动相册服务
    """
    auto_album_service.start_scheduler()

def stop_auto_album_service():
    """
    停止自动相册服务
    """
    auto_album_service.stop_scheduler()