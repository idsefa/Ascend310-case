import os
import shutil
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple
from PIL import Image, ExifTags
from PIL.ExifTags import TAGS, GPSTAGS
import hashlib
import logging
import json
from pathlib import Path

from ..models.database import get_db_session
from ..models.photo_dao import (
    PhotoDAO, PersonDAO, FaceDAO, TagDAO, AlbumDAO, 
    SearchHistoryDAO, ProcessingLogDAO
)
from ..models.photo_model import Photo, Person, Face, DetectedObject, Scene
from ..utils.config_loader import get_config
from .ai_service import AIService

logger = logging.getLogger(__name__)

class PhotoService:
    """照片服务类"""
    
    def __init__(self):
        self.config = get_config()
        self.storage_config = self.config.get('storage', {})
        self.ai_service = AIService()
        
        # 存储路径配置
        self.photos_dir = self.storage_config.get('photos_path', 'data/photos')
        self.thumbnails_dir = self.storage_config.get('thumbnails_path', 'data/thumbnails')
        
        # 确保目录存在
        os.makedirs(self.photos_dir, exist_ok=True)
        os.makedirs(self.thumbnails_dir, exist_ok=True)
        
        # 支持的图片格式
        self.supported_formats = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'}
    
    def upload_photo(self, file_path: str, original_filename: str, 
                    process_immediately: bool = True) -> Optional[str]:
        """上传照片"""
        try:
            with get_db_session() as session:
                # 验证文件
                if not os.path.exists(file_path):
                    raise ValueError(f"File not found: {file_path}")
                
                file_ext = Path(original_filename).suffix.lower()
                if file_ext not in self.supported_formats:
                    raise ValueError(f"Unsupported file format: {file_ext}")
                
                # 计算文件哈希
                file_hash = self._calculate_file_hash(file_path)
                
                # 检查是否已存在相同文件
                existing_photo = session.query(Photo).filter(
                    Photo.filename == f"{file_hash}{file_ext}"
                ).first()
                
                if existing_photo:
                    logger.info(f"Photo already exists: {existing_photo.id}")
                    return existing_photo.id
                
                # 生成新文件名
                new_filename = f"{file_hash}{file_ext}"
                new_file_path = os.path.join(self.photos_dir, new_filename)
                
                # 复制文件到存储目录
                shutil.copy2(file_path, new_file_path)
                
                # 提取图片信息
                image_info = self._extract_image_info(new_file_path)
                exif_info = self._extract_exif_info(new_file_path)
                
                # 生成缩略图
                thumbnail_path = self._generate_thumbnail(new_file_path, new_filename)
                
                # 创建照片记录
                photo_data = {
                    'filename': new_filename,
                    'original_filename': original_filename,
                    'file_path': new_file_path,
                    'thumbnail_path': thumbnail_path,
                    'file_size': os.path.getsize(new_file_path),
                    'width': image_info.get('width'),
                    'height': image_info.get('height'),
                    'format': image_info.get('format'),
                    **exif_info
                }
                
                photo = PhotoDAO.create_photo(session, photo_data)
                
                # 记录处理日志
                ProcessingLogDAO.create_log(session, {
                    'photo_id': photo.id,
                    'process_type': 'upload',
                    'status': 'success',
                    'result_data': {'file_size': photo.file_size, 'dimensions': f"{photo.width}x{photo.height}"},
                    'start_time': datetime.utcnow(),
                    'end_time': datetime.utcnow()
                })
                
                # 立即处理或加入处理队列
                if process_immediately:
                    self._process_photo_async(photo.id)
                
                logger.info(f"Photo uploaded successfully: {photo.id}")
                return photo.id
                
        except Exception as e:
            logger.error(f"Failed to upload photo: {e}")
            # 清理已复制的文件
            if 'new_file_path' in locals() and os.path.exists(new_file_path):
                os.remove(new_file_path)
            raise
    
    def process_photo(self, photo_id: str) -> bool:
        """处理照片（AI分析）"""
        start_time = datetime.utcnow()
        
        try:
            with get_db_session() as session:
                photo = PhotoDAO.get_photo_by_id(session, photo_id)
                if not photo:
                    raise ValueError(f"Photo not found: {photo_id}")
                
                if photo.processed:
                    logger.info(f"Photo already processed: {photo_id}")
                    return True
                
                # 更新处理状态
                PhotoDAO.update_photo(session, photo_id, {'processing_status': 'processing'})
                
                # AI分析
                analysis_result = self.ai_service.process_image(photo.file_path)
                
                # 保存人脸识别结果
                if 'faces' in analysis_result:
                    for face_data in analysis_result['faces']:
                        # 查找或创建人物
                        person = None
                        if face_data.get('person_name'):
                            person = PersonDAO.get_person_by_name(session, face_data['person_name'])
                            if not person:
                                person = PersonDAO.create_person(session, {
                                    'name': face_data['person_name'],
                                    'encoding': face_data.get('encoding')
                                })
                        
                        # 创建人脸记录
                        face_record = FaceDAO.create_face(session, {
                            'photo_id': photo_id,
                            'person_id': person.id if person else None,
                            'x': face_data['bbox'][0],
                            'y': face_data['bbox'][1],
                            'width': face_data['bbox'][2],
                            'height': face_data['bbox'][3],
                            'encoding': face_data.get('encoding'),
                            'confidence': face_data.get('confidence'),
                            'age_estimate': face_data.get('age'),
                            'gender': face_data.get('gender'),
                            'emotion': face_data.get('emotion')
                        })
                        
                        # 更新人物照片数量
                        if person:
                            PersonDAO.update_person_photo_count(session, person.id)
                
                # 保存物体检测结果
                if 'objects' in analysis_result:
                    for obj_data in analysis_result['objects']:
                        session.add(DetectedObject(
                            photo_id=photo_id,
                            class_name=obj_data['class'],
                            confidence=obj_data['confidence'],
                            x=obj_data['bbox'][0],
                            y=obj_data['bbox'][1],
                            width=obj_data['bbox'][2],
                            height=obj_data['bbox'][3]
                        ))
                        
                        # 添加物体标签
                        TagDAO.add_photo_tag(session, photo_id, obj_data['class'], 
                                           'auto', obj_data['confidence'])
                
                # 保存场景分类结果
                if 'scenes' in analysis_result:
                    for scene_data in analysis_result['scenes']:
                        session.add(Scene(
                            photo_id=photo_id,
                            scene_type=scene_data['scene'],
                            confidence=scene_data['confidence'],
                            indoor_outdoor=scene_data.get('indoor_outdoor'),
                            time_of_day=scene_data.get('time_of_day'),
                            weather=scene_data.get('weather')
                        ))
                        
                        # 添加场景标签
                        TagDAO.add_photo_tag(session, photo_id, scene_data['scene'], 
                                           'auto', scene_data['confidence'])
                
                # 添加基于EXIF的自动标签
                self._add_exif_tags(session, photo)
                
                # 标记为已处理
                PhotoDAO.mark_photo_processed(session, photo_id, 'completed')
                
                # 记录处理日志
                end_time = datetime.utcnow()
                processing_time = (end_time - start_time).total_seconds()
                
                ProcessingLogDAO.create_log(session, {
                    'photo_id': photo_id,
                    'process_type': 'ai_analysis',
                    'status': 'success',
                    'result_data': {
                        'faces_count': len(analysis_result.get('faces', [])),
                        'objects_count': len(analysis_result.get('objects', [])),
                        'scenes_count': len(analysis_result.get('scenes', []))
                    },
                    'processing_time': processing_time,
                    'start_time': start_time,
                    'end_time': end_time
                })
                
                logger.info(f"Photo processed successfully: {photo_id}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to process photo {photo_id}: {e}")
            
            # 记录错误日志
            with get_db_session() as session:
                end_time = datetime.utcnow()
                processing_time = (end_time - start_time).total_seconds()
                
                ProcessingLogDAO.create_log(session, {
                    'photo_id': photo_id,
                    'process_type': 'ai_analysis',
                    'status': 'failed',
                    'error_message': str(e),
                    'processing_time': processing_time,
                    'start_time': start_time,
                    'end_time': end_time
                })
                
                # 更新处理状态
                PhotoDAO.update_photo(session, photo_id, {'processing_status': 'failed'})
            
            return False
    
    def search_photos(self, query: str, filters: dict = None, 
                     page: int = 1, per_page: int = 20) -> Tuple[List[Dict], int, str]:
        """搜索照片"""
        try:
            with get_db_session() as session:
                # 合并查询条件
                search_filters = filters or {}
                
                # 文本查询处理
                if query:
                    # 可以扩展为更复杂的文本搜索逻辑
                    search_filters['filename'] = query
                
                # 执行搜索
                photos, total = PhotoDAO.search_photos(session, search_filters, page, per_page)
                
                # 转换为字典格式
                photo_list = []
                for photo in photos:
                    photo_dict = {
                        'id': photo.id,
                        'filename': photo.filename,
                        'original_filename': photo.original_filename,
                        'thumbnail_path': photo.thumbnail_path,
                        'width': photo.width,
                        'height': photo.height,
                        'file_size': photo.file_size,
                        'taken_date': photo.taken_date.isoformat() if photo.taken_date else None,
                        'upload_date': photo.upload_date.isoformat(),
                        'location_name': photo.location_name,
                        'camera_make': photo.camera_make,
                        'camera_model': photo.camera_model,
                        'processed': photo.processed
                    }
                    photo_list.append(photo_dict)
                
                # 记录搜索历史
                search_id = SearchHistoryDAO.create_search_record(
                    session, query or 'filter_search', 'text', total
                ).id
                
                return photo_list, total, search_id
                
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
    
    def get_photo_details(self, photo_id: str) -> Optional[Dict]:
        """获取照片详细信息"""
        try:
            with get_db_session() as session:
                photo = session.query(Photo).options(
                    joinedload(Photo.faces).joinedload(Face.person),
                    joinedload(Photo.objects),
                    joinedload(Photo.scenes),
                    joinedload(Photo.tags).joinedload(PhotoTag.tag)
                ).filter(Photo.id == photo_id).first()
                
                if not photo:
                    return None
                
                # 构建详细信息
                photo_details = {
                    'id': photo.id,
                    'filename': photo.filename,
                    'original_filename': photo.original_filename,
                    'file_path': photo.file_path,
                    'thumbnail_path': photo.thumbnail_path,
                    'file_size': photo.file_size,
                    'width': photo.width,
                    'height': photo.height,
                    'format': photo.format,
                    'taken_date': photo.taken_date.isoformat() if photo.taken_date else None,
                    'upload_date': photo.upload_date.isoformat(),
                    'camera_make': photo.camera_make,
                    'camera_model': photo.camera_model,
                    'iso': photo.iso,
                    'aperture': photo.aperture,
                    'shutter_speed': photo.shutter_speed,
                    'focal_length': photo.focal_length,
                    'latitude': photo.latitude,
                    'longitude': photo.longitude,
                    'location_name': photo.location_name,
                    'processed': photo.processed,
                    'processing_status': photo.processing_status,
                    
                    # AI分析结果
                    'faces': [{
                        'id': face.id,
                        'person_name': face.person.name if face.person else None,
                        'bbox': [face.x, face.y, face.width, face.height],
                        'confidence': face.confidence,
                        'age_estimate': face.age_estimate,
                        'gender': face.gender,
                        'emotion': face.emotion
                    } for face in photo.faces],
                    
                    'objects': [{
                        'id': obj.id,
                        'class_name': obj.class_name,
                        'confidence': obj.confidence,
                        'bbox': [obj.x, obj.y, obj.width, obj.height]
                    } for obj in photo.objects],
                    
                    'scenes': [{
                        'id': scene.id,
                        'scene_type': scene.scene_type,
                        'confidence': scene.confidence,
                        'indoor_outdoor': scene.indoor_outdoor,
                        'time_of_day': scene.time_of_day,
                        'weather': scene.weather
                    } for scene in photo.scenes],
                    
                    'tags': [{
                        'id': pt.tag.id,
                        'name': pt.tag.name,
                        'category': pt.tag.category,
                        'source': pt.source,
                        'confidence': pt.confidence
                    } for pt in photo.tags]
                }
                
                return photo_details
                
        except Exception as e:
            logger.error(f"Failed to get photo details: {e}")
            raise
    
    def delete_photo(self, photo_id: str) -> bool:
        """删除照片"""
        try:
            with get_db_session() as session:
                photo = PhotoDAO.get_photo_by_id(session, photo_id)
                if not photo:
                    return False
                
                # 删除文件
                if os.path.exists(photo.file_path):
                    os.remove(photo.file_path)
                
                if photo.thumbnail_path and os.path.exists(photo.thumbnail_path):
                    os.remove(photo.thumbnail_path)
                
                # 删除数据库记录（级联删除相关记录）
                PhotoDAO.delete_photo(session, photo_id)
                
                logger.info(f"Photo deleted successfully: {photo_id}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to delete photo: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取照片统计信息"""
        try:
            with get_db_session() as session:
                # 基础统计
                total_photos = session.query(Photo).count()
                processed_photos = session.query(Photo).filter(Photo.processed == True).count()
                total_persons = session.query(Person).count()
                total_faces = session.query(Face).count()
                
                # 存储统计
                total_size = session.query(func.sum(Photo.file_size)).scalar() or 0
                
                # 处理统计
                processing_stats = ProcessingLogDAO.get_processing_stats(session, days=30)
                
                return {
                    'photos': {
                        'total': total_photos,
                        'processed': processed_photos,
                        'unprocessed': total_photos - processed_photos,
                        'processing_rate': processed_photos / total_photos if total_photos > 0 else 0
                    },
                    'faces': {
                        'total_faces': total_faces,
                        'total_persons': total_persons,
                        'avg_faces_per_person': total_faces / total_persons if total_persons > 0 else 0
                    },
                    'storage': {
                        'total_size_bytes': int(total_size),
                        'total_size_mb': round(total_size / (1024 * 1024), 2),
                        'avg_size_per_photo': int(total_size / total_photos) if total_photos > 0 else 0
                    },
                    'processing': processing_stats
                }
                
        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
            return {}
    
    def _process_photo_async(self, photo_id: str):
        """异步处理照片（可以用任务队列实现）"""
        # 这里可以集成Celery等任务队列
        # 目前直接调用同步处理
        self.process_photo(photo_id)
    
    def _calculate_file_hash(self, file_path: str) -> str:
        """计算文件哈希值"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def _extract_image_info(self, file_path: str) -> Dict[str, Any]:
        """提取图片基本信息"""
        try:
            with Image.open(file_path) as img:
                return {
                    'width': img.width,
                    'height': img.height,
                    'format': img.format
                }
        except Exception as e:
            logger.warning(f"Failed to extract image info: {e}")
            return {}
    
    def _extract_exif_info(self, file_path: str) -> Dict[str, Any]:
        """提取EXIF信息"""
        exif_data = {}
        
        try:
            with Image.open(file_path) as img:
                exif = img._getexif()
                if not exif:
                    return exif_data
                
                for tag_id, value in exif.items():
                    tag = TAGS.get(tag_id, tag_id)
                    
                    if tag == 'DateTime':
                        try:
                            exif_data['taken_date'] = datetime.strptime(value, '%Y:%m:%d %H:%M:%S')
                        except:
                            pass
                    elif tag == 'Make':
                        exif_data['camera_make'] = str(value)
                    elif tag == 'Model':
                        exif_data['camera_model'] = str(value)
                    elif tag == 'ISOSpeedRatings':
                        exif_data['iso'] = int(value)
                    elif tag == 'FNumber':
                        exif_data['aperture'] = float(value)
                    elif tag == 'ExposureTime':
                        exif_data['shutter_speed'] = str(value)
                    elif tag == 'FocalLength':
                        exif_data['focal_length'] = float(value)
                    elif tag == 'GPSInfo':
                        gps_data = self._extract_gps_info(value)
                        exif_data.update(gps_data)
                
        except Exception as e:
            logger.warning(f"Failed to extract EXIF info: {e}")
        
        return exif_data
    
    def _extract_gps_info(self, gps_info: dict) -> Dict[str, Any]:
        """提取GPS信息"""
        gps_data = {}
        
        try:
            if 2 in gps_info and 4 in gps_info:  # Latitude and Longitude
                lat = self._convert_to_degrees(gps_info[2])
                lon = self._convert_to_degrees(gps_info[4])
                
                if gps_info[1] == 'S':
                    lat = -lat
                if gps_info[3] == 'W':
                    lon = -lon
                
                gps_data['latitude'] = lat
                gps_data['longitude'] = lon
        
        except Exception as e:
            logger.warning(f"Failed to extract GPS info: {e}")
        
        return gps_data
    
    def _convert_to_degrees(self, value):
        """将GPS坐标转换为度数"""
        d, m, s = value
        return d + (m / 60.0) + (s / 3600.0)
    
    def _generate_thumbnail(self, file_path: str, filename: str) -> str:
        """生成缩略图"""
        try:
            thumbnail_size = self.storage_config.get('thumbnail_size', [300, 300])
            thumbnail_filename = f"thumb_{filename}"
            thumbnail_path = os.path.join(self.thumbnails_dir, thumbnail_filename)
            
            with Image.open(file_path) as img:
                # 保持宽高比的缩略图
                img.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
                img.save(thumbnail_path, optimize=True, quality=85)
            
            return thumbnail_path
            
        except Exception as e:
            logger.warning(f"Failed to generate thumbnail: {e}")
            return None
    
    def _add_exif_tags(self, session, photo: Photo):
        """基于EXIF信息添加自动标签"""
        try:
            # 相机品牌标签
            if photo.camera_make:
                TagDAO.add_photo_tag(session, photo.id, f"Camera:{photo.camera_make}", 'auto')
            
            # 拍摄时间标签
            if photo.taken_date:
                year = photo.taken_date.year
                month = photo.taken_date.strftime('%B')
                TagDAO.add_photo_tag(session, photo.id, f"Year:{year}", 'auto')
                TagDAO.add_photo_tag(session, photo.id, f"Month:{month}", 'auto')
            
            # 位置标签
            if photo.location_name:
                TagDAO.add_photo_tag(session, photo.id, f"Location:{photo.location_name}", 'auto')
            
        except Exception as e:
            logger.warning(f"Failed to add EXIF tags: {e}")