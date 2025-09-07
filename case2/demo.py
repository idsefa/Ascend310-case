#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
昇腾310B实时目标跟踪系统演示脚本

快速测试和演示系统功能
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import cv2
import numpy as np
from main import AscendTrackingSystem

def create_demo_config():
    """
    创建演示配置
    
    Returns:
        演示配置字典
    """
    return {
        'detection': {
            'model_path': 'models/ssd_mobilenet.om',
            'config_path': 'config/detection_config.yaml',
            'confidence_threshold': 0.5,
            'nms_threshold': 0.4,
            'input_size': [300, 300],
            'classes': ['person', 'car', 'bicycle', 'motorbike']
        },
        'tracking': {
            'model_path': 'models/deep_sort.om',
            'config_path': 'config/tracking_config.yaml',
            'max_age': 30,
            'min_hits': 3,
            'iou_threshold': 0.3,
            'max_distance': 0.7
        },
        'video': {
            'buffer_size': 10,
            'fps': 30,
            'resize_width': 1280,
            'resize_height': 720
        },
        'performance': {
            'enable_monitoring': True,
            'log_interval': 100,
            'save_stats': True
        },
        'logging': {
            'main': {
                'level': 'INFO',
                'file': 'logs/demo.log',
                'console': True
            },
            'performance': {
                'level': 'DEBUG',
                'file': 'logs/demo_performance.log',
                'console': False
            }
        }
    }

def demo_webcam():
    """
    演示摄像头实时跟踪
    """
    print("=== 摄像头实时跟踪演示 ===")
    print("按 'q' 或 ESC 退出")
    print("按 'p' 暂停/继续")
    
    # 创建临时配置文件
    config = create_demo_config()
    
    # 检查摄像头
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("错误: 无法打开摄像头")
        return False
    cap.release()
    
    try:
        # 创建系统实例
        system = AscendTrackingSystem(config)
        
        # 运行演示
        success = system.run(
            source=0,  # 摄像头
            display=True
        )
        
        return success
        
    except Exception as e:
        print(f"演示运行失败: {e}")
        return False

def demo_video_file(video_path: str, output_path: str = None):
    """
    演示视频文件处理
    
    Args:
        video_path: 输入视频路径
        output_path: 输出视频路径
    """
    print(f"=== 视频文件处理演示 ===")
    print(f"输入: {video_path}")
    if output_path:
        print(f"输出: {output_path}")
    
    # 检查输入文件
    if not os.path.exists(video_path):
        print(f"错误: 视频文件不存在: {video_path}")
        return False
        
    # 创建临时配置
    config = create_demo_config()
    
    try:
        # 创建系统实例
        system = AscendTrackingSystem(config)
        
        # 运行演示
        success = system.run(
            source=video_path,
            output_path=output_path,
            display=True
        )
        
        return success
        
    except Exception as e:
        print(f"演示运行失败: {e}")
        return False

def demo_synthetic_data():
    """
    演示合成数据处理
    
    生成简单的合成视频数据进行测试
    """
    print("=== 合成数据演示 ===")
    print("生成合成视频数据进行测试")
    
    # 创建合成视频
    width, height = 640, 480
    fps = 30
    duration = 10  # 秒
    total_frames = fps * duration
    
    # 创建临时视频文件
    temp_video = 'temp_demo.mp4'
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(temp_video, fourcc, fps, (width, height))
    
    print(f"生成 {duration} 秒的合成视频...")
    
    for frame_idx in range(total_frames):
        # 创建黑色背景
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        
        # 添加移动的矩形（模拟目标）
        t = frame_idx / fps
        
        # 目标1: 水平移动
        x1 = int(50 + (width - 150) * (t / duration))
        y1 = 100
        cv2.rectangle(frame, (x1, y1), (x1 + 50, y1 + 50), (0, 255, 0), -1)
        cv2.putText(frame, 'Target 1', (x1, y1 - 10), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        
        # 目标2: 圆形移动
        center_x = width // 2
        center_y = height // 2
        radius = 100
        angle = 2 * np.pi * t / 5  # 5秒一圈
        x2 = int(center_x + radius * np.cos(angle))
        y2 = int(center_y + radius * np.sin(angle))
        cv2.rectangle(frame, (x2, y2), (x2 + 40, y2 + 40), (255, 0, 0), -1)
        cv2.putText(frame, 'Target 2', (x2, y2 - 10), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
        
        # 添加帧信息
        cv2.putText(frame, f'Frame: {frame_idx}', (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f'Time: {t:.1f}s', (10, 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        out.write(frame)
        
    out.release()
    print(f"合成视频已生成: {temp_video}")
    
    # 处理合成视频
    try:
        success = demo_video_file(temp_video, 'demo_output.mp4')
        
        # 清理临时文件
        if os.path.exists(temp_video):
            os.remove(temp_video)
            
        return success
        
    except Exception as e:
        print(f"合成数据演示失败: {e}")
        # 清理临时文件
        if os.path.exists(temp_video):
            os.remove(temp_video)
        return False

def demo_performance_test():
    """
    演示性能测试
    
    测试系统在不同条件下的性能
    """
    print("=== 性能测试演示 ===")
    
    # 创建不同分辨率的测试数据
    resolutions = [(320, 240), (640, 480), (1280, 720)]
    
    for width, height in resolutions:
        print(f"\n测试分辨率: {width}x{height}")
        
        # 创建测试帧
        test_frames = []
        for i in range(10):
            frame = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
            # 添加一些简单的目标
            cv2.rectangle(frame, (50 + i*10, 50), (100 + i*10, 100), (0, 255, 0), -1)
            test_frames.append(frame)
            
        # 测试处理时间
        config = create_demo_config()
        config['video']['resize_width'] = width
        config['video']['resize_height'] = height
        
        try:
            system = AscendTrackingSystem(config)
            if not system.initialize_components():
                print(f"  初始化失败")
                continue
                
            import time
            start_time = time.time()
            
            for frame in test_frames:
                result_frame, detections, tracks = system.process_frame(frame)
                
            end_time = time.time()
            
            total_time = end_time - start_time
            avg_time = total_time / len(test_frames)
            fps = 1.0 / avg_time if avg_time > 0 else 0
            
            print(f"  平均处理时间: {avg_time*1000:.2f}ms")
            print(f"  理论FPS: {fps:.1f}")
            
            system.cleanup()
            
        except Exception as e:
            print(f"  测试失败: {e}")
            
def main():
    """
    主演示函数
    """
    print("昇腾310B实时目标跟踪系统演示")
    print("=" * 50)
    
    # 创建必要的目录
    os.makedirs('logs', exist_ok=True)
    os.makedirs('models', exist_ok=True)
    os.makedirs('config', exist_ok=True)
    
    while True:
        print("\n请选择演示模式:")
        print("1. 摄像头实时跟踪")
        print("2. 视频文件处理")
        print("3. 合成数据测试")
        print("4. 性能测试")
        print("5. 退出")
        
        choice = input("请输入选择 (1-5): ").strip()
        
        if choice == '1':
            demo_webcam()
        elif choice == '2':
            video_path = input("请输入视频文件路径: ").strip()
            output_path = input("请输入输出路径 (可选，直接回车跳过): ").strip()
            if not output_path:
                output_path = None
            demo_video_file(video_path, output_path)
        elif choice == '3':
            demo_synthetic_data()
        elif choice == '4':
            demo_performance_test()
        elif choice == '5':
            print("退出演示")
            break
        else:
            print("无效选择，请重新输入")
            
        input("\n按回车键继续...")
        
if __name__ == '__main__':
    main()