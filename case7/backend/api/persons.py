from flask import request, jsonify
import logging
from typing import Dict, Any, List, Optional

from . import api_bp
from ..models.database import get_db_session
from ..models.photo_dao import PersonDAO, FaceDAO, PhotoDAO

logger = logging.getLogger(__name__)

@api_bp.route('/persons', methods=['GET'])
def get_persons():
    """获取人物列表"""
    try:
        # 获取查询参数
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        search_query = request.args.get('q', '').strip()
        
        # 排序参数
        order_by = request.args.get('order_by', 'face_count')  # name, face_count, created_date
        order_desc = request.args.get('order_desc', 'true').lower() == 'true'
        
        with get_db_session() as session:
            if search_query:
                persons = PersonDAO.search_persons(session, search_query, limit=per_page * 10)
                total = len(persons)
                # 手动分页
                start_idx = (page - 1) * per_page
                end_idx = start_idx + per_page
                persons = persons[start_idx:end_idx]
            else:
                persons, total = PersonDAO.get_persons_paginated(
                    session, 
                    page=page, 
                    per_page=per_page,
                    order_by=order_by,
                    order_desc=order_desc
                )
            
            person_list = []
            for person in persons:
                # 获取人物的照片数量
                photo_count = PersonDAO.get_person_photo_count(session, person.id)
                
                person_dict = {
                    'id': person.id,
                    'name': person.name,
                    'face_count': len(person.faces),
                    'photo_count': photo_count,
                    'created_date': person.created_date.isoformat() if person.created_date else None,
                    'updated_date': person.updated_date.isoformat() if person.updated_date else None,
                    'description': person.description
                }
                
                # 获取代表性照片（第一张人脸照片）
                if person.faces:
                    representative_face = person.faces[0]
                    if representative_face.photo:
                        person_dict['representative_photo'] = {
                            'id': representative_face.photo.id,
                            'filename': representative_face.photo.filename,
                            'thumbnail_path': representative_face.photo.thumbnail_path
                        }
                
                person_list.append(person_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'persons': person_list,
                    'pagination': {
                        'page': page,
                        'per_page': per_page,
                        'total': total,
                        'total_pages': total_pages,
                        'has_next': has_next,
                        'has_prev': has_prev
                    }
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get persons: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/<person_id>', methods=['GET'])
def get_person_details(person_id: str):
    """获取人物详细信息"""
    try:
        with get_db_session() as session:
            person = PersonDAO.get_person_by_id(session, person_id)
            
            if not person:
                return jsonify({
                    'success': False,
                    'error': 'Person not found'
                }), 404
            
            # 获取人物的所有人脸
            faces = FaceDAO.get_faces_by_person(session, person_id)
            
            # 获取人物出现的所有照片
            photos = PersonDAO.get_person_photos(session, person_id)
            
            face_list = []
            for face in faces:
                face_dict = {
                    'id': face.id,
                    'photo_id': face.photo_id,
                    'bbox': {
                        'x': face.bbox_x,
                        'y': face.bbox_y,
                        'width': face.bbox_width,
                        'height': face.bbox_height
                    },
                    'confidence': face.confidence,
                    'detected_date': face.detected_date.isoformat() if face.detected_date else None
                }
                
                if face.photo:
                    face_dict['photo'] = {
                        'id': face.photo.id,
                        'filename': face.photo.filename,
                        'thumbnail_path': face.photo.thumbnail_path
                    }
                
                face_list.append(face_dict)
            
            photo_list = []
            for photo in photos:
                photo_dict = {
                    'id': photo.id,
                    'filename': photo.filename,
                    'original_filename': photo.original_filename,
                    'thumbnail_path': photo.thumbnail_path,
                    'upload_date': photo.upload_date.isoformat(),
                    'taken_date': photo.taken_date.isoformat() if photo.taken_date else None,
                    'location_name': photo.location_name
                }
                photo_list.append(photo_dict)
            
            person_details = {
                'id': person.id,
                'name': person.name,
                'description': person.description,
                'face_count': len(faces),
                'photo_count': len(photos),
                'created_date': person.created_date.isoformat() if person.created_date else None,
                'updated_date': person.updated_date.isoformat() if person.updated_date else None,
                'faces': face_list,
                'photos': photo_list
            }
            
            return jsonify({
                'success': True,
                'data': person_details
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get person details: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/<person_id>', methods=['PUT'])
def update_person(person_id: str):
    """更新人物信息"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        # 允许更新的字段
        allowed_fields = {'name', 'description'}
        
        update_data = {}
        for field, value in data.items():
            if field in allowed_fields:
                update_data[field] = value
        
        if not update_data:
            return jsonify({
                'success': False,
                'error': 'No valid fields to update'
            }), 400
        
        with get_db_session() as session:
            updated_person = PersonDAO.update_person(session, person_id, update_data)
            
            if not updated_person:
                return jsonify({
                    'success': False,
                    'error': 'Person not found'
                }), 404
            
            person_dict = {
                'id': updated_person.id,
                'name': updated_person.name,
                'description': updated_person.description,
                'face_count': len(updated_person.faces),
                'created_date': updated_person.created_date.isoformat() if updated_person.created_date else None,
                'updated_date': updated_person.updated_date.isoformat() if updated_person.updated_date else None
            }
            
            return jsonify({
                'success': True,
                'message': 'Person updated successfully',
                'data': person_dict
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to update person: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/<person_id>', methods=['DELETE'])
def delete_person(person_id: str):
    """删除人物"""
    try:
        with get_db_session() as session:
            success = PersonDAO.delete_person(session, person_id)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Person deleted successfully'
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'error': 'Person not found'
                }), 404
    
    except Exception as e:
        logger.error(f"Failed to delete person: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/<person_id>/merge', methods=['POST'])
def merge_persons(person_id: str):
    """合并人物（将其他人物的人脸合并到当前人物）"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        target_person_ids = data.get('target_person_ids', [])
        
        if not target_person_ids or not isinstance(target_person_ids, list):
            return jsonify({
                'success': False,
                'error': 'Target person IDs are required'
            }), 400
        
        with get_db_session() as session:
            # 检查主人物是否存在
            main_person = PersonDAO.get_person_by_id(session, person_id)
            if not main_person:
                return jsonify({
                    'success': False,
                    'error': 'Main person not found'
                }), 404
            
            merged_count = 0
            failed_merges = []
            
            for target_id in target_person_ids:
                try:
                    success = PersonDAO.merge_persons(session, person_id, target_id)
                    if success:
                        merged_count += 1
                    else:
                        failed_merges.append(target_id)
                except Exception as e:
                    logger.error(f"Failed to merge person {target_id}: {e}")
                    failed_merges.append(target_id)
            
            return jsonify({
                'success': merged_count > 0,
                'message': f'Merged {merged_count} persons successfully',
                'data': {
                    'merged_count': merged_count,
                    'failed_merges': failed_merges
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to merge persons: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/<person_id>/faces', methods=['GET'])
def get_person_faces(person_id: str):
    """获取人物的所有人脸"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        with get_db_session() as session:
            faces, total = FaceDAO.get_faces_by_person_paginated(
                session, 
                person_id, 
                page=page, 
                per_page=per_page
            )
            
            face_list = []
            for face in faces:
                face_dict = {
                    'id': face.id,
                    'photo_id': face.photo_id,
                    'bbox': {
                        'x': face.bbox_x,
                        'y': face.bbox_y,
                        'width': face.bbox_width,
                        'height': face.bbox_height
                    },
                    'confidence': face.confidence,
                    'detected_date': face.detected_date.isoformat() if face.detected_date else None
                }
                
                if face.photo:
                    face_dict['photo'] = {
                        'id': face.photo.id,
                        'filename': face.photo.filename,
                        'thumbnail_path': face.photo.thumbnail_path,
                        'upload_date': face.photo.upload_date.isoformat()
                    }
                
                face_list.append(face_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'faces': face_list,
                    'pagination': {
                        'page': page,
                        'per_page': per_page,
                        'total': total,
                        'total_pages': total_pages,
                        'has_next': has_next,
                        'has_prev': has_prev
                    }
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get person faces: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/<person_id>/photos', methods=['GET'])
def get_person_photos(person_id: str):
    """获取人物出现的所有照片"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        with get_db_session() as session:
            photos, total = PersonDAO.get_person_photos_paginated(
                session, 
                person_id, 
                page=page, 
                per_page=per_page
            )
            
            photo_list = []
            for photo in photos:
                photo_dict = {
                    'id': photo.id,
                    'filename': photo.filename,
                    'original_filename': photo.original_filename,
                    'thumbnail_path': photo.thumbnail_path,
                    'upload_date': photo.upload_date.isoformat(),
                    'taken_date': photo.taken_date.isoformat() if photo.taken_date else None,
                    'location_name': photo.location_name,
                    'file_size': photo.file_size,
                    'width': photo.width,
                    'height': photo.height
                }
                photo_list.append(photo_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'photos': photo_list,
                    'pagination': {
                        'page': page,
                        'per_page': per_page,
                        'total': total,
                        'total_pages': total_pages,
                        'has_next': has_next,
                        'has_prev': has_prev
                    }
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get person photos: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/unknown', methods=['GET'])
def get_unknown_faces():
    """获取未识别的人脸"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        with get_db_session() as session:
            faces, total = FaceDAO.get_unknown_faces_paginated(
                session, 
                page=page, 
                per_page=per_page
            )
            
            face_list = []
            for face in faces:
                face_dict = {
                    'id': face.id,
                    'photo_id': face.photo_id,
                    'bbox': {
                        'x': face.bbox_x,
                        'y': face.bbox_y,
                        'width': face.bbox_width,
                        'height': face.bbox_height
                    },
                    'confidence': face.confidence,
                    'detected_date': face.detected_date.isoformat() if face.detected_date else None
                }
                
                if face.photo:
                    face_dict['photo'] = {
                        'id': face.photo.id,
                        'filename': face.photo.filename,
                        'thumbnail_path': face.photo.thumbnail_path,
                        'upload_date': face.photo.upload_date.isoformat()
                    }
                
                face_list.append(face_dict)
            
            # 计算分页信息
            total_pages = (total + per_page - 1) // per_page
            has_next = page < total_pages
            has_prev = page > 1
            
            return jsonify({
                'success': True,
                'data': {
                    'faces': face_list,
                    'pagination': {
                        'page': page,
                        'per_page': per_page,
                        'total': total,
                        'total_pages': total_pages,
                        'has_next': has_next,
                        'has_prev': has_prev
                    }
                }
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get unknown faces: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/assign_face', methods=['POST'])
def assign_face_to_person():
    """将人脸分配给人物"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        face_id = data.get('face_id')
        person_id = data.get('person_id')
        person_name = data.get('person_name')  # 如果提供了新名字，创建新人物
        
        if not face_id:
            return jsonify({
                'success': False,
                'error': 'Face ID is required'
            }), 400
        
        if not person_id and not person_name:
            return jsonify({
                'success': False,
                'error': 'Either person_id or person_name is required'
            }), 400
        
        with get_db_session() as session:
            # 如果提供了新名字，创建新人物
            if person_name and not person_id:
                new_person = PersonDAO.create_person(session, {
                    'name': person_name,
                    'description': data.get('description', '')
                })
                person_id = new_person.id
            
            # 分配人脸给人物
            success = FaceDAO.assign_face_to_person(session, face_id, person_id)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Face assigned to person successfully',
                    'data': {
                        'face_id': face_id,
                        'person_id': person_id
                    }
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'error': 'Failed to assign face to person'
                }), 400
    
    except Exception as e:
        logger.error(f"Failed to assign face to person: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/persons/statistics', methods=['GET'])
def get_person_statistics():
    """获取人物统计信息"""
    try:
        with get_db_session() as session:
            stats = PersonDAO.get_person_statistics(session)
            
            return jsonify({
                'success': True,
                'data': stats
            }), 200
    
    except Exception as e:
        logger.error(f"Failed to get person statistics: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500