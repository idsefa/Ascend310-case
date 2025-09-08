# 昇腾310B智能数据采集与分析系统
# Ascend310B Intelligent Data Collection and Analysis System

__version__ = "1.0.0"
__author__ = "Ascend AI Team"
__description__ = "基于昇腾310B平台的多功能智能数据采集与分析系统"

# 导入核心模块
from .core import SystemCore
from .sensors import SensorManager
from .ai_engine import AIEngine
from .data_processor import DataProcessor
from .web_server import WebServer

__all__ = [
    "SystemCore",
    "SensorManager", 
    "AIEngine",
    "DataProcessor",
    "WebServer"
]