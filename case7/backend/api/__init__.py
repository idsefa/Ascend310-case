from flask import Blueprint

# 创建API蓝图
api_bp = Blueprint('api', __name__, url_prefix='/api/v1')

# 导入所有路由模块
from . import photos
from . import persons
from . import albums
from . import tags
from . import search
from . import upload
from . import system

__all__ = ['api_bp']