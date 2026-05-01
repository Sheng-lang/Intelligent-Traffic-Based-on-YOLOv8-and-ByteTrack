# -*- coding: utf-8 -*-
"""
智能交通分析平台 - 主程序入口
基于YOLOv8与ByteTrack的智能交通分析系统
"""
import os
import sys
import argparse
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from traffic_system.config import WEB_CONFIG, YOLO_CONFIG
from traffic_system.utils import get_logger
from traffic_system.models import VehicleDetector, ByteTracker
from traffic_system.core import VideoProcessor, EventRecognitionEngine, TrafficAnalyzer

logger = get_logger(__name__)


class TrafficSystem:
    """智能交通分析系统主类"""
    
    def __init__(self, config=None):
        """初始化系统"""
        self.config = config or {}
        self.detector = None
        self.tracker = None
        self.event_engine = None
        self.analyzer = None
        self.processor = None
        
    def initialize(self):
        """初始化系统组件"""
        logger.info("=" * 50)
        logger.info("初始化智能交通分析系统...")
        logger.info("=" * 50)
        
        try:
            # 初始化YOLOv8检测器
            logger.info("正在加载YOLOv8检测模型...")
            self.detector = VehicleDetector()
            logger.info(f"检测器初始化完成，设备: {self.detector.device}")
            
            # 初始化ByteTrack跟踪器
            logger.info("正在初始化跟踪器...")
            self.tracker = ByteTracker()
            logger.info("跟踪器初始化完成")
            
            # 初始化事件识别引擎
            logger.info("正在初始化事件识别引擎...")
            self.event_engine = EventRecognitionEngine()
            logger.info("事件识别引擎初始化完成")
            
            # 初始化态势分析器
            logger.info("正在初始化态势分析器...")
            self.analyzer = TrafficAnalyzer()
            logger.info("态势分析器初始化完成")
            
            # 初始化视频处理器
            logger.info("正在初始化视频处理器...")
            self.processor = VideoProcessor(
                detector=self.detector,
                tracker=self.tracker,
                event_engine=self.event_engine,
                analyzer=self.analyzer
            )
            logger.info("视频处理器初始化完成")
            
            logger.info("=" * 50)
            logger.info("系统初始化完成！")
            logger.info("=" * 50)
            
            return True
            
        except Exception as e:
            logger.error(f"系统初始化失败: {e}")
            return False
    
    def process_video_file(self, video_path, output_path=None):
        """处理视频文件
        
        Args:
            video_path: 输入视频路径
            output_path: 输出视频路径
        """
        if not self.processor:
            logger.error("系统未初始化")
            return
        
        logger.info(f"开始处理视频: {video_path}")
        
        # 设置回调
        self.processor.set_event_callback(self._on_event)
        self.processor.set_situation_callback(self._on_situation)
        
        # 处理视频
        results = self.processor.process_video(
            video_path=video_path,
            output_path=output_path,
            show_preview=True,
            save_result=output_path is not None
        )
        
        logger.info(f"视频处理完成，结果: {results}")
        
    def process_image(self, image_path, output_path=None):
        """处理单张图片
        
        Args:
            image_path: 输入图片路径
            output_path: 输出图片路径
        """
        if not self.detector:
            logger.error("系统未初始化")
            return
        
        import cv2
        
        logger.info(f"开始处理图片: {image_path}")
        
        # 读取图片
        image = cv2.imread(str(image_path))
        if image is None:
            logger.error(f"无法读取图片: {image_path}")
            return
        
        # 执行检测
        detections = self.detector.detect(image)
        
        # 统计结果
        class_counts = {}
        for det in detections:
            class_counts[det.class_name] = class_counts.get(det.class_name, 0) + 1
        
        logger.info(f"检测到 {len(detections)} 个目标:")
        for class_name, count in class_counts.items():
            logger.info(f"  - {class_name}: {count}")
        
        # 绘制检测结果
        output_image = self.detector.draw_detections(image, detections)
        
        # 保存结果
        if output_path:
            cv2.imwrite(str(output_path), output_image)
            logger.info(f"结果已保存到: {output_path}")
        else:
            # 默认保存到原图同目录
            output_path = Path(image_path).parent / f"result_{Path(image_path).name}"
            cv2.imwrite(str(output_path), output_image)
            logger.info(f"结果已保存到: {output_path}")
        
        return {
            'detections': [det.to_dict() for det in detections],
            'class_counts': class_counts,
            'output_path': str(output_path)
        }
        
    def process_camera(self, camera_index=0):
        """处理摄像头实时流
        
        Args:
            camera_index: 摄像头索引
        """
        if not self.processor:
            logger.error("系统未初始化")
            return
        
        logger.info(f"开始处理摄像头: {camera_index}")
        
        # 设置回调
        self.processor.set_event_callback(self._on_event)
        self.processor.set_situation_callback(self._on_situation)
        
        # 处理视频流
        results = self.processor.process_video(
            video_path=camera_index,
            show_preview=True
        )
        
        logger.info(f"摄像头处理结束，结果: {results}")
    
    def _on_event(self, events):
        """事件回调"""
        for event in events:
            logger.warning(f"检测到事件: {event.event_type.value} - {event.description}")
    
    def _on_situation(self, situation):
        """态势回调"""
        pass


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='智能交通分析平台',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 处理单张图片
  python main.py --image input.jpg
  python main.py -i input.jpg -o result.jpg --show
  
  # 处理视频文件
  python main.py --video input.mp4
  
  # 处理摄像头
  python main.py --camera
  
  # 处理图片文件夹
  python main.py --folder /path/to/images
  
  # 启动Web服务
  python main.py --web
        """
    )
    
    parser.add_argument('--video', '-v', type=str,
                       help='输入视频文件路径')
    parser.add_argument('--output', '-o', type=str, default=None,
                       help='输出视频/图片文件路径')
    parser.add_argument('--camera', '-c', action='store_true',
                       help='使用摄像头作为输入')
    parser.add_argument('--camera-index', type=int, default=0,
                       help='摄像头索引')
    parser.add_argument('--folder', '-f', type=str,
                       help='输入图片文件夹路径')
    parser.add_argument('--image', '-i', type=str,
                       help='输入单张图片路径')
    parser.add_argument('--web', '-w', action='store_true',
                       help='启动Web服务')
    parser.add_argument('--port', type=int, default=5000,
                       help='Web服务端口')
    parser.add_argument('--debug', action='store_true',
                       help='开启调试模式')
    parser.add_argument('--conf', type=float, default=0.5,
                       help='置信度阈值 (0-1)')
    parser.add_argument('--show', '-s', action='store_true',
                       help='显示检测结果图片')
    
    return parser.parse_args()


def main():
    """主函数"""
    args = parse_args()
    
    # 配置日志
    log_level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 启动Web服务
    if args.web:
        logger.info(f"启动Web服务，端口: {args.port}")
        from traffic_system.web.app import create_app, socketio

        app = create_app()

        socketio.run(
            app,
            host='127.0.0.1',
            port=args.port,
            debug=args.debug,
            allow_unsafe_werkzeug=True,
            use_reloader=False
        )
        return
    
    # 初始化系统
    system = TrafficSystem()
    
    if not system.initialize():
        logger.error("系统初始化失败")
        sys.exit(1)
    
    # 设置置信度阈值
    if args.conf and system.detector:
        system.detector.set_confidence_threshold(args.conf)
        logger.info(f"置信度阈值设置为: {args.conf}")
    
    # 根据参数选择处理模式
    if args.image:
        # 处理单张图片
        logger.info(f"处理单张图片: {args.image}")
        
        output_path = args.output if args.output else None
        result = system.process_image(args.image, output_path)
        
        # 显示结果图片
        if args.show:
            import cv2
            output_img = cv2.imread(result['output_path'] if result else args.output)
            if output_img is not None:
                cv2.imshow('Detection Result', output_img)
                cv2.waitKey(0)
                cv2.destroyAllWindows()
        
    elif args.folder:
        # 处理图片文件夹
        logger.info(f"处理图片文件夹: {args.folder}")
        
        from pathlib import Path
        output_folder = Path(args.folder).parent / 'output'
        output_folder.mkdir(exist_ok=True)
        
        results = system.processor.process_image_folder(
            image_folder=args.folder,
            output_folder=str(output_folder)
        )
        logger.info(f"处理完成: {results}")
        
    elif args.camera:
        # 处理摄像头
        system.process_camera(args.camera_index)
        
    elif args.video:
        # 处理视频文件
        system.process_video_file(args.video, args.output)
        
    else:
        # 显示帮助信息
        logger.info("请指定运行模式，使用 --help 查看帮助")


if __name__ == '__main__':
    main()
