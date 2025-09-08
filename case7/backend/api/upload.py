import os
import tempfile
from flask import request, jsonify, current_app
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge
import logging
from typing import List, Dict, Any

from . import api_bp
from ..services.photo_service import PhotoService
from ..utils.config_loader import get_config

logger = logging.getLogger(__name__)

# 初始化照片服务
photo_service = PhotoService()

# 支持的文件格式
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'}

def allowed_file(filename: str) -> bool:
    """检查文件格式是否支持"""
    return '.' in filename and \
           os.path.splitext(filename.lower())[1] in ALLOWED_EXTENSIONS

@api_bp.route('/upload/single', methods=['POST'])
def upload_single_photo():
    """上传单张照片"""
    try:
        # 检查是否有文件
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        
        # 检查文件名
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400
        
        # 检查文件格式
        if not allowed_file(file.filename):
            return jsonify({
                'success': False,
                'error': f'Unsupported file format. Allowed formats: {", ".join(ALLOWED_EXTENSIONS)}'
            }), 400
        
        # 获取处理选项
        process_immediately = request.form.get('process_immediately', 'true').lower() == 'true'
        
        # 保存临时文件
        filename = secure_filename(file.filename)
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filename)[1])
        
        try:
            file.save(temp_file.name)
            temp_file.close()
            
            # 上传照片
            photo_id = photo_service.upload_photo(
                temp_file.name, 
                filename, 
                process_immediately=process_immediately
            )
            
            if photo_id:
                # 获取照片详情
                photo_details = photo_service.get_photo_details(photo_id)
                
                return jsonify({
                    'success': True,
                    'message': 'Photo uploaded successfully',
                    'data': {
                        'photo_id': photo_id,
                        'photo': photo_details
                    }
                }), 201
            else:
                return jsonify({
                    'success': False,
                    'error': 'Failed to upload photo'
                }), 500
                
        finally:
            # 清理临时文件
            if os.path.exists(temp_file.name):
                os.unlink(temp_file.name)
    
    except RequestEntityTooLarge:
        return jsonify({
            'success': False,
            'error': 'File too large'
        }), 413
    
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/upload/multiple', methods=['POST'])
def upload_multiple_photos():
    """上传多张照片"""
    try:
        # 检查是否有文件
        if 'files' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No files provided'
            }), 400
        
        files = request.files.getlist('files')
        
        if not files or len(files) == 0:
            return jsonify({
                'success': False,
                'error': 'No files selected'
            }), 400
        
        # 获取处理选项
        process_immediately = request.form.get('process_immediately', 'true').lower() == 'true'
        
        results = []
        successful_uploads = 0
        failed_uploads = 0
        
        for file in files:
            if file.filename == '':
                results.append({
                    'filename': 'unknown',
                    'success': False,
                    'error': 'Empty filename'
                })
                failed_uploads += 1
                continue
            
            if not allowed_file(file.filename):
                results.append({
                    'filename': file.filename,
                    'success': False,
                    'error': 'Unsupported file format'
                })
                failed_uploads += 1
                continue
            
            # 保存临时文件
            filename = secure_filename(file.filename)
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filename)[1])
            
            try:
                file.save(temp_file.name)
                temp_file.close()
                
                # 上传照片
                photo_id = photo_service.upload_photo(
                    temp_file.name, 
                    filename, 
                    process_immediately=process_immediately
                )
                
                if photo_id:
                    results.append({
                        'filename': filename,
                        'success': True,
                        'photo_id': photo_id
                    })
                    successful_uploads += 1
                else:
                    results.append({
                        'filename': filename,
                        'success': False,
                        'error': 'Upload failed'
                    })
                    failed_uploads += 1
                    
            except Exception as e:
                logger.error(f"Failed to upload {filename}: {e}")
                results.append({
                    'filename': filename,
                    'success': False,
                    'error': str(e)
                })
                failed_uploads += 1
                
            finally:
                # 清理临时文件
                if os.path.exists(temp_file.name):
                    os.unlink(temp_file.name)
        
        return jsonify({
            'success': successful_uploads > 0,
            'message': f'Uploaded {successful_uploads} photos successfully, {failed_uploads} failed',
            'data': {
                'total_files': len(files),
                'successful_uploads': successful_uploads,
                'failed_uploads': failed_uploads,
                'results': results
            }
        }), 200 if successful_uploads > 0 else 400
    
    except RequestEntityTooLarge:
        return jsonify({
            'success': False,
            'error': 'Files too large'
        }), 413
    
    except Exception as e:
        logger.error(f"Multiple upload failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/upload/batch', methods=['POST'])
def upload_batch_from_directory():
    """从目录批量上传照片"""
    try:
        data = request.get_json()
        
        if not data or 'directory_path' not in data:
            return jsonify({
                'success': False,
                'error': 'Directory path is required'
            }), 400
        
        directory_path = data['directory_path']
        process_immediately = data.get('process_immediately', True)
        recursive = data.get('recursive', False)
        
        # 检查目录是否存在
        if not os.path.exists(directory_path) or not os.path.isdir(directory_path):
            return jsonify({
                'success': False,
                'error': 'Directory not found or not accessible'
            }), 400
        
        # 扫描目录中的图片文件
        image_files = []
        
        if recursive:
            for root, dirs, files in os.walk(directory_path):
                for file in files:
                    if allowed_file(file):
                        image_files.append(os.path.join(root, file))
        else:
            for file in os.listdir(directory_path):
                file_path = os.path.join(directory_path, file)
                if os.path.isfile(file_path) and allowed_file(file):
                    image_files.append(file_path)
        
        if not image_files:
            return jsonify({
                'success': False,
                'error': 'No supported image files found in directory'
            }), 400
        
        # 批量上传
        results = []
        successful_uploads = 0
        failed_uploads = 0
        
        for file_path in image_files:
            try:
                filename = os.path.basename(file_path)
                
                photo_id = photo_service.upload_photo(
                    file_path, 
                    filename, 
                    process_immediately=process_immediately
                )
                
                if photo_id:
                    results.append({
                        'file_path': file_path,
                        'filename': filename,
                        'success': True,
                        'photo_id': photo_id
                    })
                    successful_uploads += 1
                else:
                    results.append({
                        'file_path': file_path,
                        'filename': filename,
                        'success': False,
                        'error': 'Upload failed'
                    })
                    failed_uploads += 1
                    
            except Exception as e:
                logger.error(f"Failed to upload {file_path}: {e}")
                results.append({
                    'file_path': file_path,
                    'filename': os.path.basename(file_path),
                    'success': False,
                    'error': str(e)
                })
                failed_uploads += 1
        
        return jsonify({
            'success': successful_uploads > 0,
            'message': f'Uploaded {successful_uploads} photos successfully, {failed_uploads} failed',
            'data': {
                'directory_path': directory_path,
                'total_files': len(image_files),
                'successful_uploads': successful_uploads,
                'failed_uploads': failed_uploads,
                'results': results
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Batch upload failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/upload/status', methods=['GET'])
def get_upload_status():
    """获取上传状态和配置信息"""
    try:
        config = get_config()
        upload_config = config.get('upload', {})
        
        return jsonify({
            'success': True,
            'data': {
                'max_file_size': upload_config.get('max_file_size', '16MB'),
                'max_files_per_request': upload_config.get('max_files_per_request', 10),
                'allowed_extensions': list(ALLOWED_EXTENSIONS),
                'auto_process': upload_config.get('auto_process', True),
                'storage_info': {
                    'photos_path': config.get('storage', {}).get('photos_path', 'data/photos'),
                    'thumbnails_path': config.get('storage', {}).get('thumbnails_path', 'data/thumbnails')
                }
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Failed to get upload status: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500

@api_bp.route('/upload/validate', methods=['POST'])
def validate_files():
    """验证文件是否可以上传（不实际上传）"""
    try:
        data = request.get_json()
        
        if not data or 'filenames' not in data:
            return jsonify({
                'success': False,
                'error': 'Filenames are required'
            }), 400
        
        filenames = data['filenames']
        if not isinstance(filenames, list):
            filenames = [filenames]
        
        results = []
        valid_count = 0
        invalid_count = 0
        
        for filename in filenames:
            is_valid = allowed_file(filename)
            
            result = {
                'filename': filename,
                'valid': is_valid
            }
            
            if not is_valid:
                result['error'] = 'Unsupported file format'
                invalid_count += 1
            else:
                valid_count += 1
            
            results.append(result)
        
        return jsonify({
            'success': True,
            'data': {
                'total_files': len(filenames),
                'valid_files': valid_count,
                'invalid_files': invalid_count,
                'results': results
            }
        }), 200
    
    except Exception as e:
        logger.error(f"File validation failed: {e}")
        return jsonify({
            'success': False,
            'error': 'Internal server error'
        }), 500