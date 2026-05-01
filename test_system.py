# -*- coding: utf-8 -*-
"""
测试脚本 - 验证系统各模块是否正常工作
"""
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from traffic_system.utils import get_logger

logger = get_logger(__name__)


def test_imports():
    """测试模块导入"""
    test_logger = get_logger(__name__)
    test_logger.info("测试模块导入...")
    
    try:
        # 测试配置模块
        from traffic_system.config import config, database
        test_logger.info("✓ 配置模块导入成功")
        
        # 测试工具模块
        from traffic_system.utils import message_queue
        test_logger.info("✓ 工具模块导入成功")
        
        # 测试模型模块
        from traffic_system.models import detector, tracker
        logger.info("✓ 模型模块导入成功")
        
        # 测试核心模块
        from traffic_system.core import event_recognition, traffic_analyzer, video_processor
        logger.info("✓ 核心模块导入成功")
        
        # 测试数据模块
        from traffic_system.data import database as db_module
        test_logger.info("✓ 数据模块导入成功")
        
        return True
        
    except Exception as e:
        test_logger.error(f"✗ 模块导入失败: {e}")
        return False


def test_detector():
    """测试检测器"""
    test_logger = get_logger(__name__)
    test_logger.info("测试检测器...")
    
    try:
        from traffic_system.models import VehicleDetector
        
        detector = VehicleDetector()
        test_logger.info(f"✓ 检测器初始化成功, 设备: {detector.device}")
        
        # 测试检测
        import numpy as np
        test_image = np.zeros((640, 640, 3), dtype=np.uint8)
        detections = detector.detect(test_image)
        test_logger.info(f"✓ 检测器测试成功, 测试图像检测数: {len(detections)}")
        
        return True
        
    except Exception as e:
        test_logger.error(f"✗ 检测器测试失败: {e}")
        return False


def test_tracker():
    """测试跟踪器"""
    test_logger = get_logger(__name__)
    test_logger.info("测试跟踪器...")
    
    try:
        from traffic_system.models import ByteTracker
        
        tracker = ByteTracker()
        test_logger.info("✓ 跟踪器初始化成功")
        
        # 测试跟踪
        tracks = tracker.update([])
        test_logger.info(f"✓ 跟踪器测试成功, 活跃轨迹数: {len(tracks)}")
        
        return True
        
    except Exception as e:
        test_logger.error(f"✗ 跟踪器测试失败: {e}")
        return False


def test_event_engine():
    """测试事件识别引擎"""
    test_logger = get_logger(__name__)
    test_logger.info("测试事件识别引擎...")
    
    try:
        from traffic_system.core import EventRecognitionEngine
        
        engine = EventRecognitionEngine()
        test_logger.info("✓ 事件识别引擎初始化成功")
        
        # 测试事件识别
        events = engine.update([], (480, 640))
        test_logger.info(f"✓ 事件识别引擎测试成功, 检测到事件: {len(events)}")
        
        return True
        
    except Exception as e:
        test_logger.error(f"✗ 事件识别引擎测试失败: {e}")
        return False


def test_analyzer():
    """测试态势分析器"""
    test_logger = get_logger(__name__)
    test_logger.info("测试态势分析器...")
    
    try:
        from traffic_system.core import TrafficAnalyzer
        
        analyzer = TrafficAnalyzer()
        test_logger.info("✓ 态势分析器初始化成功")
        
        # 测试分析
        situation = analyzer.update([], (480, 640))
        test_logger.info(f"✓ 态势分析器测试成功, 车辆数: {situation.vehicle_count}")
        
        return True
        
    except Exception as e:
        test_logger.error(f"✗ 态势分析器测试失败: {e}")
        return False


def test_video_processor():
    """测试视频处理器"""
    test_logger = get_logger(__name__)
    test_logger.info("测试视频处理器...")
    
    try:
        from traffic_system.models import VehicleDetector, ByteTracker
        from traffic_system.core import VideoProcessor
        
        detector = VehicleDetector()
        tracker = ByteTracker()
        processor = VideoProcessor(detector, tracker)
        
        test_logger.info("✓ 视频处理器初始化成功")
        
        return True
        
    except Exception as e:
        test_logger.error(f"✗ 视频处理器测试失败: {e}")
        return False


def main():
    """运行所有测试"""
    print("=" * 50)
    print("智能交通分析平台 - 模块测试")
    print("=" * 50)
    
    tests = [
        ("模块导入", test_imports),
        ("检测器", test_detector),
        ("跟踪器", test_tracker),
        ("事件识别引擎", test_event_engine),
        ("态势分析器", test_analyzer),
        ("视频处理器", test_video_processor),
    ]
    
    results = []
    
    for name, test_func in tests:
        print(f"\n测试: {name}")
        print("-" * 30)
        result = test_func()
        results.append((name, result))
    
    print("\n" + "=" * 50)
    print("测试结果汇总")
    print("=" * 50)
    
    passed = 0
    failed = 0
    
    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"  {name}: {status}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print("-" * 30)
    print(f"  通过: {passed}, 失败: {failed}")
    print("=" * 50)
    
    return failed == 0


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
