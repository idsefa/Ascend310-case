#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B性能基准测试工具

测试目标检测和跟踪系统在昇腾310B上的性能表现
"""

import os
import sys
import time
import json
import argparse
import statistics
from pathlib import Path
from typing import Dict, Any, List, Tuple
import logging

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cv2
import numpy as np
from src.detection.ssd_detector import SSDDetector
from src.tracking.deepsort_tracker import DeepSORTTracker
from src.utils.ascend_optimizer import AscendOptimizer
from src.utils.performance_monitor import PerformanceMonitor

class BenchmarkRunner:
    """
    基准测试运行器
    
    执行各种性能测试并生成报告
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化基准测试运行器
        
        Args:
            config: 测试配置
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # 测试结果
        self.results = {
            'system_info': {},
            'detection_tests': {},
            'tracking_tests': {},
            'end_to_end_tests': {},
            'memory_tests': {},
            'throughput_tests': {}
        }
        
        # 组件
        self.detector = None
        self.tracker = None
        self.optimizer = None
        self.performance_monitor = None
        
    def setup_components(self) -> bool:
        """
        设置测试组件
        
        Returns:
            是否设置成功
        """
        try:
            # 初始化昇腾优化器
            self.optimizer = AscendOptimizer(self.config.get('ascend', {}))
            if not self.optimizer.initialize_device():
                self.logger.error("昇腾设备初始化失败")
                return False
                
            # 初始化检测器
            detection_config = self.config.get('detection', {})
            self.detector = SSDDetector(detection_config)
            if not self.detector.load_model():
                self.logger.error("检测器加载失败")
                return False
                
            # 初始化跟踪器
            tracking_config = self.config.get('tracking', {})
            self.tracker = DeepSORTTracker(tracking_config)
            if not self.tracker.load_model():
                self.logger.error("跟踪器加载失败")
                return False
                
            # 初始化性能监控
            self.performance_monitor = PerformanceMonitor()
            
            self.logger.info("测试组件初始化完成")
            return True
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            return False
            
    def collect_system_info(self) -> Dict[str, Any]:
        """
        收集系统信息
        
        Returns:
            系统信息
        """
        import platform
        import psutil
        
        info = {
            'platform': platform.platform(),
            'python_version': platform.python_version(),
            'cpu_count': psutil.cpu_count(),
            'memory_total': psutil.virtual_memory().total / (1024**3),
            'ascend_device': self.optimizer.device_info if self.optimizer else {},
            'opencv_version': cv2.__version__,
            'numpy_version': np.__version__
        }
        
        self.results['system_info'] = info
        return info
        
    def generate_test_data(self, count: int = 100, 
                          resolution: Tuple[int, int] = (640, 480)) -> List[np.ndarray]:
        """
        生成测试数据
        
        Args:
            count: 生成图像数量
            resolution: 图像分辨率 (width, height)
            
        Returns:
            测试图像列表
        """
        width, height = resolution
        images = []
        
        for i in range(count):
            # 生成随机图像
            image = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
            
            # 添加一些简单的目标（矩形）
            num_objects = np.random.randint(1, 6)  # 1-5个目标
            for j in range(num_objects):
                x1 = np.random.randint(0, width - 100)
                y1 = np.random.randint(0, height - 100)
                x2 = x1 + np.random.randint(50, 100)
                y2 = y1 + np.random.randint(50, 100)
                
                color = (np.random.randint(0, 255), 
                        np.random.randint(0, 255), 
                        np.random.randint(0, 255))
                cv2.rectangle(image, (x1, y1), (x2, y2), color, -1)
                
            images.append(image)
            
        return images
        
    def test_detection_performance(self, test_images: List[np.ndarray]) -> Dict[str, Any]:
        """
        测试检测性能
        
        Args:
            test_images: 测试图像列表
            
        Returns:
            检测性能结果
        """
        self.logger.info("开始检测性能测试")
        
        times = []
        detection_counts = []
        
        # 预热
        for _ in range(5):
            self.detector.detect(test_images[0])
            
        # 正式测试
        for image in test_images:
            start_time = time.time()
            detections = self.detector.detect(image)
            end_time = time.time()
            
            times.append(end_time - start_time)
            detection_counts.append(len(detections))
            
        results = {
            'total_images': len(test_images),
            'avg_time_ms': statistics.mean(times) * 1000,
            'min_time_ms': min(times) * 1000,
            'max_time_ms': max(times) * 1000,
            'std_time_ms': statistics.stdev(times) * 1000 if len(times) > 1 else 0,
            'avg_fps': 1.0 / statistics.mean(times),
            'avg_detections': statistics.mean(detection_counts),
            'throughput_fps': len(test_images) / sum(times)
        }
        
        self.results['detection_tests'] = results
        self.logger.info(f"检测性能测试完成，平均FPS: {results['avg_fps']:.2f}")
        return results
        
    def test_tracking_performance(self, test_images: List[np.ndarray]) -> Dict[str, Any]:
        """
        测试跟踪性能
        
        Args:
            test_images: 测试图像列表
            
        Returns:
            跟踪性能结果
        """
        self.logger.info("开始跟踪性能测试")
        
        times = []
        track_counts = []
        
        # 预热
        for _ in range(5):
            detections = self.detector.detect(test_images[0])
            self.tracker.update(detections, test_images[0])
            
        # 正式测试
        for image in test_images:
            # 先检测
            detections = self.detector.detect(image)
            
            # 再跟踪
            start_time = time.time()
            tracks = self.tracker.update(detections, image)
            end_time = time.time()
            
            times.append(end_time - start_time)
            track_counts.append(len([t for t in tracks if t.is_confirmed()]))
            
        results = {
            'total_images': len(test_images),
            'avg_time_ms': statistics.mean(times) * 1000,
            'min_time_ms': min(times) * 1000,
            'max_time_ms': max(times) * 1000,
            'std_time_ms': statistics.stdev(times) * 1000 if len(times) > 1 else 0,
            'avg_fps': 1.0 / statistics.mean(times),
            'avg_tracks': statistics.mean(track_counts),
            'throughput_fps': len(test_images) / sum(times)
        }
        
        self.results['tracking_tests'] = results
        self.logger.info(f"跟踪性能测试完成，平均FPS: {results['avg_fps']:.2f}")
        return results
        
    def test_end_to_end_performance(self, test_images: List[np.ndarray]) -> Dict[str, Any]:
        """
        测试端到端性能
        
        Args:
            test_images: 测试图像列表
            
        Returns:
            端到端性能结果
        """
        self.logger.info("开始端到端性能测试")
        
        total_times = []
        detection_times = []
        tracking_times = []
        
        # 预热
        for _ in range(5):
            detections = self.detector.detect(test_images[0])
            self.tracker.update(detections, test_images[0])
            
        # 正式测试
        for image in test_images:
            start_total = time.time()
            
            # 检测
            start_detection = time.time()
            detections = self.detector.detect(image)
            end_detection = time.time()
            
            # 跟踪
            start_tracking = time.time()
            tracks = self.tracker.update(detections, image)
            end_tracking = time.time()
            
            end_total = time.time()
            
            total_times.append(end_total - start_total)
            detection_times.append(end_detection - start_detection)
            tracking_times.append(end_tracking - start_tracking)
            
        results = {
            'total_images': len(test_images),
            'avg_total_time_ms': statistics.mean(total_times) * 1000,
            'avg_detection_time_ms': statistics.mean(detection_times) * 1000,
            'avg_tracking_time_ms': statistics.mean(tracking_times) * 1000,
            'avg_fps': 1.0 / statistics.mean(total_times),
            'throughput_fps': len(test_images) / sum(total_times),
            'detection_ratio': statistics.mean(detection_times) / statistics.mean(total_times),
            'tracking_ratio': statistics.mean(tracking_times) / statistics.mean(total_times)
        }
        
        self.results['end_to_end_tests'] = results
        self.logger.info(f"端到端性能测试完成，平均FPS: {results['avg_fps']:.2f}")
        return results
        
    def test_memory_usage(self, test_images: List[np.ndarray]) -> Dict[str, Any]:
        """
        测试内存使用
        
        Args:
            test_images: 测试图像列表
            
        Returns:
            内存使用结果
        """
        self.logger.info("开始内存使用测试")
        
        import psutil
        import gc
        
        process = psutil.Process()
        
        # 初始内存
        gc.collect()
        initial_memory = process.memory_info().rss / (1024 * 1024)  # MB
        
        memory_samples = []
        
        # 处理图像并监控内存
        for i, image in enumerate(test_images):
            detections = self.detector.detect(image)
            tracks = self.tracker.update(detections, image)
            
            if i % 10 == 0:  # 每10帧采样一次
                current_memory = process.memory_info().rss / (1024 * 1024)
                memory_samples.append(current_memory)
                
        # 最终内存
        gc.collect()
        final_memory = process.memory_info().rss / (1024 * 1024)
        
        results = {
            'initial_memory_mb': initial_memory,
            'final_memory_mb': final_memory,
            'memory_increase_mb': final_memory - initial_memory,
            'peak_memory_mb': max(memory_samples) if memory_samples else final_memory,
            'avg_memory_mb': statistics.mean(memory_samples) if memory_samples else final_memory,
            'memory_samples': memory_samples
        }
        
        self.results['memory_tests'] = results
        self.logger.info(f"内存使用测试完成，峰值内存: {results['peak_memory_mb']:.2f}MB")
        return results
        
    def test_throughput_scaling(self, base_images: List[np.ndarray]) -> Dict[str, Any]:
        """
        测试吞吐量扩展性
        
        Args:
            base_images: 基础测试图像
            
        Returns:
            吞吐量扩展性结果
        """
        self.logger.info("开始吞吐量扩展性测试")
        
        batch_sizes = [1, 2, 4, 8, 16]
        results = {}
        
        for batch_size in batch_sizes:
            if batch_size > len(base_images):
                continue
                
            self.logger.info(f"测试批大小: {batch_size}")
            
            # 选择测试图像
            test_images = base_images[:batch_size] * (50 // batch_size + 1)
            test_images = test_images[:50]  # 固定50张图像
            
            # 测试处理时间
            start_time = time.time()
            for image in test_images:
                detections = self.detector.detect(image)
                self.tracker.update(detections, image)
            end_time = time.time()
            
            total_time = end_time - start_time
            fps = len(test_images) / total_time
            
            results[f'batch_{batch_size}'] = {
                'batch_size': batch_size,
                'total_time': total_time,
                'fps': fps,
                'images_processed': len(test_images)
            }
            
        self.results['throughput_tests'] = results
        self.logger.info("吞吐量扩展性测试完成")
        return results
        
    def run_all_tests(self) -> Dict[str, Any]:
        """
        运行所有测试
        
        Returns:
            完整测试结果
        """
        self.logger.info("开始运行基准测试套件")
        
        # 收集系统信息
        self.collect_system_info()
        
        # 生成测试数据
        test_resolutions = [(320, 240), (640, 480), (1280, 720)]
        
        for width, height in test_resolutions:
            self.logger.info(f"测试分辨率: {width}x{height}")
            
            # 生成测试图像
            test_images = self.generate_test_data(50, (width, height))
            
            # 运行各项测试
            resolution_key = f"{width}x{height}"
            
            # 检测性能测试
            detection_results = self.test_detection_performance(test_images)
            if resolution_key not in self.results['detection_tests']:
                self.results['detection_tests'][resolution_key] = detection_results
                
            # 跟踪性能测试
            tracking_results = self.test_tracking_performance(test_images)
            if resolution_key not in self.results['tracking_tests']:
                self.results['tracking_tests'][resolution_key] = tracking_results
                
            # 端到端性能测试
            e2e_results = self.test_end_to_end_performance(test_images)
            if resolution_key not in self.results['end_to_end_tests']:
                self.results['end_to_end_tests'][resolution_key] = e2e_results
                
            # 内存使用测试（只在最大分辨率下测试）
            if width == 1280 and height == 720:
                self.test_memory_usage(test_images)
                self.test_throughput_scaling(test_images[:16])
                
        self.logger.info("基准测试套件完成")
        return self.results
        
    def generate_report(self, output_path: str = 'benchmark_report.json') -> str:
        """
        生成测试报告
        
        Args:
            output_path: 报告输出路径
            
        Returns:
            报告内容
        """
        # 添加测试时间戳
        self.results['timestamp'] = time.time()
        self.results['test_date'] = time.strftime('%Y-%m-%d %H:%M:%S')
        
        # 保存JSON报告
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)
            
        # 生成文本报告
        report = self._generate_text_report()
        
        # 保存文本报告
        text_path = output_path.replace('.json', '.txt')
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(report)
            
        self.logger.info(f"测试报告已生成: {output_path}, {text_path}")
        return report
        
    def _generate_text_report(self) -> str:
        """
        生成文本格式报告
        
        Returns:
            文本报告内容
        """
        report = f"""
昇腾310B目标跟踪系统性能基准测试报告
{'='*60}

测试时间: {self.results.get('test_date', 'Unknown')}

系统信息:
{'-'*30}
平台: {self.results['system_info'].get('platform', 'Unknown')}
Python版本: {self.results['system_info'].get('python_version', 'Unknown')}
CPU核心数: {self.results['system_info'].get('cpu_count', 'Unknown')}
系统内存: {self.results['system_info'].get('memory_total', 0):.1f}GB
OpenCV版本: {self.results['system_info'].get('opencv_version', 'Unknown')}

"""
        
        # 检测性能结果
        if 'detection_tests' in self.results:
            report += "检测性能测试结果:\n" + "-"*30 + "\n"
            for resolution, results in self.results['detection_tests'].items():
                if isinstance(results, dict):
                    report += f"分辨率 {resolution}:\n"
                    report += f"  平均FPS: {results.get('avg_fps', 0):.2f}\n"
                    report += f"  平均处理时间: {results.get('avg_time_ms', 0):.2f}ms\n"
                    report += f"  吞吐量: {results.get('throughput_fps', 0):.2f}FPS\n\n"
                    
        # 跟踪性能结果
        if 'tracking_tests' in self.results:
            report += "跟踪性能测试结果:\n" + "-"*30 + "\n"
            for resolution, results in self.results['tracking_tests'].items():
                if isinstance(results, dict):
                    report += f"分辨率 {resolution}:\n"
                    report += f"  平均FPS: {results.get('avg_fps', 0):.2f}\n"
                    report += f"  平均处理时间: {results.get('avg_time_ms', 0):.2f}ms\n"
                    report += f"  吞吐量: {results.get('throughput_fps', 0):.2f}FPS\n\n"
                    
        # 端到端性能结果
        if 'end_to_end_tests' in self.results:
            report += "端到端性能测试结果:\n" + "-"*30 + "\n"
            for resolution, results in self.results['end_to_end_tests'].items():
                if isinstance(results, dict):
                    report += f"分辨率 {resolution}:\n"
                    report += f"  总体FPS: {results.get('avg_fps', 0):.2f}\n"
                    report += f"  检测时间: {results.get('avg_detection_time_ms', 0):.2f}ms\n"
                    report += f"  跟踪时间: {results.get('avg_tracking_time_ms', 0):.2f}ms\n"
                    report += f"  总处理时间: {results.get('avg_total_time_ms', 0):.2f}ms\n\n"
                    
        # 内存使用结果
        if 'memory_tests' in self.results:
            memory_results = self.results['memory_tests']
            report += "内存使用测试结果:\n" + "-"*30 + "\n"
            report += f"初始内存: {memory_results.get('initial_memory_mb', 0):.2f}MB\n"
            report += f"峰值内存: {memory_results.get('peak_memory_mb', 0):.2f}MB\n"
            report += f"内存增长: {memory_results.get('memory_increase_mb', 0):.2f}MB\n\n"
            
        return report
        
    def cleanup(self) -> None:
        """
        清理资源
        """
        try:
            if self.detector:
                self.detector.cleanup()
            if self.tracker:
                self.tracker.cleanup()
            if self.optimizer:
                self.optimizer.cleanup()
                
            self.logger.info("基准测试资源清理完成")
            
        except Exception as e:
            self.logger.error(f"资源清理失败: {e}")
            
def create_benchmark_config() -> Dict[str, Any]:
    """
    创建基准测试配置
    
    Returns:
        测试配置
    """
    return {
        'ascend': {
            'device_id': 0,
            'precision': 'FP16',
            'batch_size': 1
        },
        'detection': {
            'model_path': 'models/ssd_mobilenet.om',
            'config_path': 'config/detection_config.yaml',
            'confidence_threshold': 0.5,
            'nms_threshold': 0.4
        },
        'tracking': {
            'model_path': 'models/deep_sort.om',
            'config_path': 'config/tracking_config.yaml',
            'max_age': 30,
            'min_hits': 3
        }
    }
    
def parse_arguments():
    """
    解析命令行参数
    """
    parser = argparse.ArgumentParser(
        description='昇腾310B性能基准测试工具'
    )
    
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='测试配置文件路径'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        default='benchmark_report.json',
        help='报告输出路径'
    )
    
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='日志级别'
    )
    
    return parser.parse_args()
    
def main():
    """
    主函数
    """
    args = parse_arguments()
    
    # 设置日志
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    try:
        # 加载配置
        if args.config and os.path.exists(args.config):
            with open(args.config, 'r', encoding='utf-8') as f:
                config = json.load(f)
        else:
            config = create_benchmark_config()
            
        # 创建基准测试运行器
        runner = BenchmarkRunner(config)
        
        # 设置组件
        if not runner.setup_components():
            print("组件设置失败")
            return 1
            
        # 运行测试
        print("开始运行基准测试...")
        results = runner.run_all_tests()
        
        # 生成报告
        report = runner.generate_report(args.output)
        print(f"\n测试完成，报告已保存到: {args.output}")
        print("\n测试摘要:")
        print("="*50)
        
        # 显示关键结果
        if 'end_to_end_tests' in results:
            for resolution, result in results['end_to_end_tests'].items():
                if isinstance(result, dict):
                    print(f"{resolution}: {result.get('avg_fps', 0):.2f} FPS")
                    
        return 0
        
    except Exception as e:
        print(f"基准测试失败: {e}")
        return 1
    finally:
        if 'runner' in locals():
            runner.cleanup()
            
if __name__ == '__main__':
    sys.exit(main())