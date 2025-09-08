from sqlalchemy import Column, Integer, String, DateTime, Text, Float, Boolean, JSON, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

Base = declarative_base()

class Photo(Base):
    """照片主表模型"""
    __tablename__ = 'photos'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    thumbnail_path = Column(String(500))
    file_size = Column(Integer)
    width = Column(Integer)
    height = Column(Integer)
    format = Column(String(10))
    
    # 拍摄信息
    taken_date = Column(DateTime)
    camera_make = Column(String(100))
    camera_model = Column(String(100))
    iso = Column(Integer)
    aperture = Column(Float)
    shutter_speed = Column(String(50))
    focal_length = Column(Float)
    
    # GPS信息
    latitude = Column(Float)
    longitude = Column(Float)
    location_name = Column(String(200))
    
    # 系统信息
    upload_date = Column(DateTime, default=datetime.utcnow)
    processed = Column(Boolean, default=False)
    processing_status = Column(String(50), default='pending')
    
    # 关联关系
    faces = relationship("Face", back_populates="photo", cascade="all, delete-orphan")
    objects = relationship("DetectedObject", back_populates="photo", cascade="all, delete-orphan")
    scenes = relationship("Scene", back_populates="photo", cascade="all, delete-orphan")
    tags = relationship("PhotoTag", back_populates="photo", cascade="all, delete-orphan")
    features = relationship("PhotoFeature", back_populates="photo", cascade="all, delete-orphan")
    albums = relationship("AlbumPhoto", back_populates="photo")

class Person(Base):
    """人物表模型"""
    __tablename__ = 'persons'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100))
    encoding = Column(Text)  # 人脸编码特征
    photo_count = Column(Integer, default=0)
    created_date = Column(DateTime, default=datetime.utcnow)
    updated_date = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    faces = relationship("Face", back_populates="person")

class Face(Base):
    """人脸检测结果表"""
    __tablename__ = 'faces'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    photo_id = Column(String(36), ForeignKey('photos.id'), nullable=False)
    person_id = Column(String(36), ForeignKey('persons.id'))
    
    # 人脸位置信息
    x = Column(Integer, nullable=False)
    y = Column(Integer, nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    
    # 人脸特征
    encoding = Column(Text)  # 人脸编码
    confidence = Column(Float)  # 识别置信度
    
    # 人脸属性
    age_estimate = Column(Integer)
    gender = Column(String(10))
    emotion = Column(String(20))
    
    detected_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    photo = relationship("Photo", back_populates="faces")
    person = relationship("Person", back_populates="faces")

class DetectedObject(Base):
    """物体检测结果表"""
    __tablename__ = 'detected_objects'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    photo_id = Column(String(36), ForeignKey('photos.id'), nullable=False)
    
    # 物体信息
    class_name = Column(String(100), nullable=False)
    confidence = Column(Float, nullable=False)
    
    # 位置信息
    x = Column(Integer, nullable=False)
    y = Column(Integer, nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    
    detected_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    photo = relationship("Photo", back_populates="objects")

class Scene(Base):
    """场景分类结果表"""
    __tablename__ = 'scenes'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    photo_id = Column(String(36), ForeignKey('photos.id'), nullable=False)
    
    # 场景信息
    scene_type = Column(String(100), nullable=False)
    confidence = Column(Float, nullable=False)
    
    # 场景属性
    indoor_outdoor = Column(String(20))
    time_of_day = Column(String(20))
    weather = Column(String(50))
    
    detected_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    photo = relationship("Photo", back_populates="scenes")

class Tag(Base):
    """标签表"""
    __tablename__ = 'tags'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False)
    category = Column(String(50))  # 标签分类：人物、物体、场景、自定义等
    color = Column(String(7))  # 标签颜色
    usage_count = Column(Integer, default=0)
    created_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    photos = relationship("PhotoTag", back_populates="tag")

class PhotoTag(Base):
    """照片标签关联表"""
    __tablename__ = 'photo_tags'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    photo_id = Column(String(36), ForeignKey('photos.id'), nullable=False)
    tag_id = Column(String(36), ForeignKey('tags.id'), nullable=False)
    
    # 标签来源
    source = Column(String(20), default='auto')  # auto, manual
    confidence = Column(Float)
    
    created_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    photo = relationship("Photo", back_populates="tags")
    tag = relationship("Tag", back_populates="photos")

class Album(Base):
    """相册表"""
    __tablename__ = 'albums'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(200), nullable=False)
    description = Column(Text)
    cover_photo_id = Column(String(36), ForeignKey('photos.id'))
    
    # 相册类型
    album_type = Column(String(20), default='manual')  # manual, auto, smart
    
    # 智能相册规则
    smart_rules = Column(JSON)  # 智能相册的筛选规则
    
    photo_count = Column(Integer, default=0)
    created_date = Column(DateTime, default=datetime.utcnow)
    updated_date = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    photos = relationship("AlbumPhoto", back_populates="album")
    cover_photo = relationship("Photo", foreign_keys=[cover_photo_id])

class AlbumPhoto(Base):
    """相册照片关联表"""
    __tablename__ = 'album_photos'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    album_id = Column(String(36), ForeignKey('albums.id'), nullable=False)
    photo_id = Column(String(36), ForeignKey('photos.id'), nullable=False)
    
    order_index = Column(Integer, default=0)
    added_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    album = relationship("Album", back_populates="photos")
    photo = relationship("Photo", back_populates="albums")

class PhotoFeature(Base):
    """照片特征向量表"""
    __tablename__ = 'photo_features'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    photo_id = Column(String(36), ForeignKey('photos.id'), nullable=False)
    
    # 特征类型
    feature_type = Column(String(50), nullable=False)  # color, texture, shape, deep_feature
    
    # 特征向量
    feature_vector = Column(Text)  # JSON格式存储特征向量
    
    # 特征元数据
    dimension = Column(Integer)
    model_name = Column(String(100))
    model_version = Column(String(50))
    
    extracted_date = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    photo = relationship("Photo", back_populates="features")

class SearchHistory(Base):
    """搜索历史表"""
    __tablename__ = 'search_history'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    query = Column(String(500), nullable=False)
    query_type = Column(String(20))  # text, image, face, similar
    
    # 搜索结果统计
    result_count = Column(Integer, default=0)
    
    # 用户信息（如果有用户系统）
    user_id = Column(String(36))
    
    search_date = Column(DateTime, default=datetime.utcnow)
    
class ProcessingLog(Base):
    """处理日志表"""
    __tablename__ = 'processing_logs'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    photo_id = Column(String(36), ForeignKey('photos.id'))
    
    # 处理信息
    process_type = Column(String(50), nullable=False)  # upload, face_detection, object_detection, etc.
    status = Column(String(20), nullable=False)  # success, failed, processing
    
    # 处理结果
    result_data = Column(JSON)
    error_message = Column(Text)
    
    # 性能信息
    processing_time = Column(Float)  # 处理耗时（秒）
    memory_usage = Column(Float)  # 内存使用（MB）
    
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime)
    
    # 关联关系
    photo = relationship("Photo")