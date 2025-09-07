"""昇腾310B实时目标跟踪系统

本模块提供了基于昇腾310B的高效实时目标跟踪系统，
结合SSD MobileNet目标检测和DeepSORT多目标跟踪算法。
"""

__version__ = "1.0.0"
__author__ = "Ascend AI Team"
__email__ = "support@ascend.ai"

from .detection import SSDDetector, AscendInference
from .tracking import DeepSORTTracker
from .main import VideoTracker, RealTimeTracker
from .utils import VideoProcessor, ConfigManager, PerformanceMonitor

__all__ = [
    'SSDDetector',
    'AscendInference', 
    'DeepSORTTracker',
    'VideoTracker',
    'RealTimeTracker',
    'VideoProcessor',
    'ConfigManager',
    'PerformanceMonitor'
]