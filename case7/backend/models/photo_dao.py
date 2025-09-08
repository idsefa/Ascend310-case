from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, desc, asc, text
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
import json
import logging

from .photo_model import (
    Photo, Person, Face, DetectedObject, Scene, Tag, PhotoTag,
    Album, AlbumPhoto, PhotoFeature, SearchHistory, ProcessingLog
)
from .database import get_db_session

logger = logging.getLogger(__name__)

class PhotoDAO:
    """照片数据访问对象"""
    
    @staticmethod
    def create_photo(session: Session, photo_data: dict) -> Photo:
        """创建照片记录"""
        photo = Photo(**photo_data)
        session.add(photo)
        session.flush()
        return photo
    
    @staticmethod
    def get_photo_by_id(session: Session, photo_id: str) -> Optional[Photo]:
        """根据ID获取照片"""
        return session.query(Photo).filter(Photo.id == photo_id).first()
    
    @staticmethod
    def get_photos_by_ids(session: Session, photo_ids: List[str]) -> List[Photo]:
        """根据ID列表获取照片"""
        return session.query(Photo).filter(Photo.id.in_(photo_ids)).all()
    
    @staticmethod
    def get_photos_paginated(session: Session, page: int = 1, per_page: int = 20, 
                           order_by: str = 'upload_date', order_desc: bool = True) -> Tuple[List[Photo], int]:
        """分页获取照片"""
        query = session.query(Photo)
        
        # 排序
        if hasattr(Photo, order_by):
            order_column = getattr(Photo, order_by)
            if order_desc:
                query = query.order_by(desc(order_column))
            else:
                query = query.order_by(asc(order_column))
        
        # 总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * per_page
        photos = query.offset(offset).limit(per_page).all()
        
        return photos, total
    
    @staticmethod
    def search_photos(session: Session, filters: dict, page: int = 1, per_page: int = 20) -> Tuple[List[Photo], int]:
        """搜索照片"""
        query = session.query(Photo)
        
        # 文件名搜索
        if 'filename' in filters and filters['filename']:
            query = query.filter(Photo.filename.contains(filters['filename']))
        
        # 日期范围搜索
        if 'date_from' in filters and filters['date_from']:
            query = query.filter(Photo.taken_date >= filters['date_from'])
        
        if 'date_to' in filters and filters['date_to']:
            query = query.filter(Photo.taken_date <= filters['date_to'])
        
        # 位置搜索
        if 'location' in filters and filters['location']:
            query = query.filter(Photo.location_name.contains(filters['location']))
        
        # 相机信息搜索
        if 'camera_make' in filters and filters['camera_make']:
            query = query.filter(Photo.camera_make.contains(filters['camera_make']))
        
        if 'camera_model' in filters and filters['camera_model']:
            query = query.filter(Photo.camera_model.contains(filters['camera_model']))
        
        # 处理状态搜索
        if 'processed' in filters:
            query = query.filter(Photo.processed == filters['processed'])
        
        # 标签搜索
        if 'tags' in filters and filters['tags']:
            tag_names = filters['tags'] if isinstance(filters['tags'], list) else [filters['tags']]
            query = query.join(PhotoTag).join(Tag).filter(Tag.name.in_(tag_names))
        
        # 人物搜索
        if 'person_name' in filters and filters['person_name']:
            query = query.join(Face).join(Person).filter(Person.name.contains(filters['person_name']))
        
        # 物体搜索
        if 'object_class' in filters and filters['object_class']:
            query = query.join(DetectedObject).filter(DetectedObject.class_name.contains(filters['object_class']))
        
        # 场景搜索
        if 'scene_type' in filters and filters['scene_type']:
            query = query.join(Scene).filter(Scene.scene_type.contains(filters['scene_type']))
        
        # 排序
        order_by = filters.get('order_by', 'upload_date')
        order_desc = filters.get('order_desc', True)
        
        if hasattr(Photo, order_by):
            order_column = getattr(Photo, order_by)
            if order_desc:
                query = query.order_by(desc(order_column))
            else:
                query = query.order_by(asc(order_column))
        
        # 去重（如果有JOIN操作）
        query = query.distinct()
        
        # 总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * per_page
        photos = query.offset(offset).limit(per_page).all()
        
        return photos, total
    
    @staticmethod
    def update_photo(session: Session, photo_id: str, update_data: dict) -> Optional[Photo]:
        """更新照片信息"""
        photo = session.query(Photo).filter(Photo.id == photo_id).first()
        if photo:
            for key, value in update_data.items():
                if hasattr(photo, key):
                    setattr(photo, key, value)
            session.flush()
        return photo
    
    @staticmethod
    def delete_photo(session: Session, photo_id: str) -> bool:
        """删除照片"""
        photo = session.query(Photo).filter(Photo.id == photo_id).first()
        if photo:
            session.delete(photo)
            session.flush()
            return True
        return False
    
    @staticmethod
    def get_photos_by_date_range(session: Session, start_date: datetime, end_date: datetime) -> List[Photo]:
        """根据日期范围获取照片"""
        return session.query(Photo).filter(
            and_(Photo.taken_date >= start_date, Photo.taken_date <= end_date)
        ).order_by(desc(Photo.taken_date)).all()
    
    @staticmethod
    def get_photos_by_location(session: Session, latitude: float, longitude: float, radius_km: float = 1.0) -> List[Photo]:
        """根据地理位置获取照片"""
        # 简单的距离计算（实际应用中可能需要更精确的地理计算）
        lat_range = radius_km / 111.0  # 大约1度纬度 = 111km
        lng_range = radius_km / (111.0 * abs(latitude) / 90.0) if latitude != 0 else radius_km / 111.0
        
        return session.query(Photo).filter(
            and_(
                Photo.latitude.between(latitude - lat_range, latitude + lat_range),
                Photo.longitude.between(longitude - lng_range, longitude + lng_range)
            )
        ).all()
    
    @staticmethod
    def get_unprocessed_photos(session: Session, limit: int = 100) -> List[Photo]:
        """获取未处理的照片"""
        return session.query(Photo).filter(
            Photo.processed == False
        ).order_by(asc(Photo.upload_date)).limit(limit).all()
    
    @staticmethod
    def mark_photo_processed(session: Session, photo_id: str, status: str = 'completed') -> bool:
        """标记照片为已处理"""
        photo = session.query(Photo).filter(Photo.id == photo_id).first()
        if photo:
            photo.processed = True
            photo.processing_status = status
            session.flush()
            return True
        return False

class PersonDAO:
    """人物数据访问对象"""
    
    @staticmethod
    def create_person(session: Session, person_data: dict) -> Person:
        """创建人物记录"""
        person = Person(**person_data)
        session.add(person)
        session.flush()
        return person
    
    @staticmethod
    def get_person_by_id(session: Session, person_id: str) -> Optional[Person]:
        """根据ID获取人物"""
        return session.query(Person).filter(Person.id == person_id).first()
    
    @staticmethod
    def get_person_by_name(session: Session, name: str) -> Optional[Person]:
        """根据姓名获取人物"""
        return session.query(Person).filter(Person.name == name).first()
    
    @staticmethod
    def get_all_persons(session: Session) -> List[Person]:
        """获取所有人物"""
        return session.query(Person).order_by(desc(Person.photo_count)).all()
    
    @staticmethod
    def search_persons(session: Session, name_pattern: str) -> List[Person]:
        """搜索人物"""
        return session.query(Person).filter(
            Person.name.contains(name_pattern)
        ).order_by(desc(Person.photo_count)).all()
    
    @staticmethod
    def update_person_photo_count(session: Session, person_id: str) -> bool:
        """更新人物照片数量"""
        person = session.query(Person).filter(Person.id == person_id).first()
        if person:
            count = session.query(Face).filter(Face.person_id == person_id).count()
            person.photo_count = count
            person.updated_date = datetime.utcnow()
            session.flush()
            return True
        return False

class FaceDAO:
    """人脸数据访问对象"""
    
    @staticmethod
    def create_face(session: Session, face_data: dict) -> Face:
        """创建人脸记录"""
        face = Face(**face_data)
        session.add(face)
        session.flush()
        return face
    
    @staticmethod
    def get_faces_by_photo(session: Session, photo_id: str) -> List[Face]:
        """获取照片中的所有人脸"""
        return session.query(Face).filter(Face.photo_id == photo_id).all()
    
    @staticmethod
    def get_faces_by_person(session: Session, person_id: str) -> List[Face]:
        """获取某人的所有人脸"""
        return session.query(Face).filter(Face.person_id == person_id).all()
    
    @staticmethod
    def get_unidentified_faces(session: Session, limit: int = 100) -> List[Face]:
        """获取未识别的人脸"""
        return session.query(Face).filter(
            Face.person_id.is_(None)
        ).order_by(desc(Face.confidence)).limit(limit).all()

class TagDAO:
    """标签数据访问对象"""
    
    @staticmethod
    def create_tag(session: Session, tag_data: dict) -> Tag:
        """创建标签"""
        tag = Tag(**tag_data)
        session.add(tag)
        session.flush()
        return tag
    
    @staticmethod
    def get_tag_by_name(session: Session, name: str) -> Optional[Tag]:
        """根据名称获取标签"""
        return session.query(Tag).filter(Tag.name == name).first()
    
    @staticmethod
    def get_or_create_tag(session: Session, name: str, category: str = 'auto') -> Tag:
        """获取或创建标签"""
        tag = TagDAO.get_tag_by_name(session, name)
        if not tag:
            tag = TagDAO.create_tag(session, {
                'name': name,
                'category': category
            })
        return tag
    
    @staticmethod
    def get_popular_tags(session: Session, limit: int = 50) -> List[Tag]:
        """获取热门标签"""
        return session.query(Tag).order_by(desc(Tag.usage_count)).limit(limit).all()
    
    @staticmethod
    def add_photo_tag(session: Session, photo_id: str, tag_name: str, 
                     source: str = 'auto', confidence: float = None) -> PhotoTag:
        """为照片添加标签"""
        tag = TagDAO.get_or_create_tag(session, tag_name)
        
        # 检查是否已存在
        existing = session.query(PhotoTag).filter(
            and_(PhotoTag.photo_id == photo_id, PhotoTag.tag_id == tag.id)
        ).first()
        
        if existing:
            return existing
        
        photo_tag = PhotoTag(
            photo_id=photo_id,
            tag_id=tag.id,
            source=source,
            confidence=confidence
        )
        session.add(photo_tag)
        
        # 更新标签使用次数
        tag.usage_count += 1
        
        session.flush()
        return photo_tag

class AlbumDAO:
    """相册数据访问对象"""
    
    @staticmethod
    def create_album(session: Session, album_data: dict) -> Album:
        """创建相册"""
        album = Album(**album_data)
        session.add(album)
        session.flush()
        return album
    
    @staticmethod
    def get_album_by_id(session: Session, album_id: str) -> Optional[Album]:
        """根据ID获取相册"""
        return session.query(Album).filter(Album.id == album_id).first()
    
    @staticmethod
    def get_all_albums(session: Session) -> List[Album]:
        """获取所有相册"""
        return session.query(Album).order_by(desc(Album.updated_date)).all()
    
    @staticmethod
    def add_photo_to_album(session: Session, album_id: str, photo_id: str) -> AlbumPhoto:
        """将照片添加到相册"""
        # 检查是否已存在
        existing = session.query(AlbumPhoto).filter(
            and_(AlbumPhoto.album_id == album_id, AlbumPhoto.photo_id == photo_id)
        ).first()
        
        if existing:
            return existing
        
        # 获取下一个排序索引
        max_order = session.query(func.max(AlbumPhoto.order_index)).filter(
            AlbumPhoto.album_id == album_id
        ).scalar() or 0
        
        album_photo = AlbumPhoto(
            album_id=album_id,
            photo_id=photo_id,
            order_index=max_order + 1
        )
        session.add(album_photo)
        
        # 更新相册照片数量
        album = session.query(Album).filter(Album.id == album_id).first()
        if album:
            album.photo_count += 1
            album.updated_date = datetime.utcnow()
        
        session.flush()
        return album_photo
    
    @staticmethod
    def get_album_photos(session: Session, album_id: str, page: int = 1, per_page: int = 20) -> Tuple[List[Photo], int]:
        """获取相册中的照片"""
        query = session.query(Photo).join(AlbumPhoto).filter(
            AlbumPhoto.album_id == album_id
        ).order_by(asc(AlbumPhoto.order_index))
        
        total = query.count()
        
        offset = (page - 1) * per_page
        photos = query.offset(offset).limit(per_page).all()
        
        return photos, total

class SearchHistoryDAO:
    """搜索历史数据访问对象"""
    
    @staticmethod
    def create_search_record(session: Session, query: str, query_type: str, 
                           result_count: int, user_id: str = None) -> SearchHistory:
        """创建搜索记录"""
        search_record = SearchHistory(
            query=query,
            query_type=query_type,
            result_count=result_count,
            user_id=user_id
        )
        session.add(search_record)
        session.flush()
        return search_record
    
    @staticmethod
    def get_popular_searches(session: Session, days: int = 30, limit: int = 10) -> List[dict]:
        """获取热门搜索"""
        since_date = datetime.utcnow() - timedelta(days=days)
        
        result = session.query(
            SearchHistory.query,
            func.count(SearchHistory.query).label('count')
        ).filter(
            SearchHistory.search_date >= since_date
        ).group_by(
            SearchHistory.query
        ).order_by(
            desc('count')
        ).limit(limit).all()
        
        return [{'query': r.query, 'count': r.count} for r in result]

class ProcessingLogDAO:
    """处理日志数据访问对象"""
    
    @staticmethod
    def create_log(session: Session, log_data: dict) -> ProcessingLog:
        """创建处理日志"""
        log = ProcessingLog(**log_data)
        session.add(log)
        session.flush()
        return log
    
    @staticmethod
    def get_processing_stats(session: Session, days: int = 7) -> dict:
        """获取处理统计信息"""
        since_date = datetime.utcnow() - timedelta(days=days)
        
        # 总处理次数
        total_processes = session.query(ProcessingLog).filter(
            ProcessingLog.start_time >= since_date
        ).count()
        
        # 成功次数
        successful_processes = session.query(ProcessingLog).filter(
            and_(
                ProcessingLog.start_time >= since_date,
                ProcessingLog.status == 'success'
            )
        ).count()
        
        # 平均处理时间
        avg_time = session.query(func.avg(ProcessingLog.processing_time)).filter(
            and_(
                ProcessingLog.start_time >= since_date,
                ProcessingLog.status == 'success'
            )
        ).scalar() or 0
        
        return {
            'total_processes': total_processes,
            'successful_processes': successful_processes,
            'success_rate': successful_processes / total_processes if total_processes > 0 else 0,
            'average_processing_time': float(avg_time)
        }