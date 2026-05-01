# -*- coding: utf-8 -*-
"""
演示脚本 - 处理图片文件夹中的交通数据
"""
import os
import sys
import time
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from traffic_system.models import VehicleDetector, ByteTracker
from traffic_system.core import VideoProcessor, EventRecognitionEngine, TrafficAnalyzer
from traffic_system.utils import get_logger

logger = get_logger(__name__)


def process_image_folder(detector, tracker, image_folder, output_folder=None):
    """处理图片文件夹
    
    Args:
        detector: 车辆检测器
        tracker: 目标跟踪器
        image_folder: 输入图片文件夹
        output_folder: 输出图片文件夹
    """
    from PIL import Image
    import cv2
    
    folder_path = Path(image_folder)
    
    # 获取所有图片文件
    image_files = sorted(
        list(folder_path.glob('*.jpg')) + 
        list(folder_path.glob('*.jpeg')) +
        list(folder_path.glob('*.png'))
    )
    
    if not image_files:
        logger.warning(f"未找到图片文件: {image_folder}")
        return
    
    logger.info(f"找到 {len(image_files)} 个图片文件")
    
    # 初始化处理器
    event_engine = EventRecognitionEngine()
    analyzer = TrafficAnalyzer()
    processor = VideoProcessor(detector, tracker, event_engine, analyzer)
    
    # 创建输出目录
    if output_folder:
        output_path = Path(output_folder)
        output_path.mkdir(parents=True, exist_ok=True)
    
    # 处理每张图片
    start_time = time.time()
    total_detections = 0
    
    for i, img_path in enumerate(image_files):
        # 读取图片
        img = cv2.imread(str(img_path))
        if img is None:
            logger.warning(f"无法读取图片: {img_path}")
            continue
        
        # 处理图片
        result = processor.process_frame(img)
        
        # 统计
        total_detections += result['detection_count']
        
        # 保存结果
        if output_folder:
            output_frame = processor._draw_results(img, result)
            output_file = output_path / img_path.name
            cv2.imwrite(str(output_file), output_frame)
        
        # 打印进度
        if (i + 1) % 100 == 0:
            elapsed = time.time() - start_time
            fps = (i + 1) / elapsed
            logger.info(f"处理进度: {i+1}/{len(image_files)}, FPS: {fps:.1f}, 检测: {total_detections}")
    
    # 打印结果
    elapsed = time.time() - start_time
    logger.info(f"处理完成!")
    logger.info(f"  总图片数: {len(image_files)}")
    logger.info(f"  总检测数: {total_detections}")
    logger.info(f"  处理时间: {elapsed:.1f}秒")
    logger.info(f"  平均FPS: {len(image_files)/elapsed:.1f}")
    
    # 事件统计
    stats = event_engine.get_event_statistics()
    logger.info(f"  事件统计: {stats}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='处理图片文件夹')
    parser.add_argument('--input', '-i', required=True, help='输入图片文件夹')
    parser.add_argument('--output', '-o', default=None, help='输出文件夹')
    parser.add_argument('--conf', type=float, default=0.5, help='置信度阈值')
    
    args = parser.parse_args()
    
    # 初始化检测器和跟踪器
    logger.info("初始化系统...")
    
    detector = VehicleDetector()
    detector.set_confidence_threshold(args.conf)
    
    tracker = ByteTracker()
    
    # 处理图片文件夹
    logger.info(f"处理图片文件夹: {args.input}")
    process_image_folder(detector, tracker, args.input, args.output)


if __name__ == '__main__':
    main()
