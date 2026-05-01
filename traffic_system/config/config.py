# 配置文件
"""系统配置文件"""
import os
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).parent.parent

# ==================== YOLOv8 模型配置 ====================
YOLO_CONFIG = {
    'model_path': BASE_DIR / 'weights' / 'yolov8n.pt',  # 模型权重路径
    'confidence_threshold': 0.15,  # 置信度阈值，降低以提高检出率 (原0.25)
    'iou_threshold': 0.45,  # IOU阈值
    'classes': ['car', 'truck', 'bus', 'motorcycle', 'bicycle', 'person'],  # 检测类别
    'device': 'auto',  # cuda/cpu/auto，自动检测可用设备
    'img_size': 640,  # 输入图像尺寸
    'half': True,  # 启用FP16加速（GPU环境）
}

# ==================== ByteTrack 跟踪器配置 ====================
TRACKER_CONFIG = {
    'track_thresh': 0.25,  # 跟踪置信度阈值（建议 <= 检测阈值，否则容易无轨迹）
    'track_buffer': 30,  # 跟踪缓冲区大小
    'match_thresh': 0.8,  # 匹配阈值
    'frame_rate': 30,  # 帧率
    'min_box_area': 10,  # 最小框面积
    'aspect_ratio_thresh': 1.6,  # 宽高比阈值
}

# ==================== 交通事件识别配置 ====================
EVENT_CONFIG = {
    # 违章停车参数
    'parking_duration_threshold': 300,  # 停车超过5分钟判定为违章停车(秒)
    'parking_area_threshold': 0.1,  # 停车区域占比阈值
    
    # 逆行检测参数
    'reverse_direction_threshold': 0.7,  # 逆行方向阈值
    
    # 异常拥堵参数
    'congestion_vehicle_count': 15,  # 拥堵车辆数阈值
    'congestion_area_ratio': 0.3,  # 拥堵面积占比
    'congestion_speed_threshold': 5.0,  # 拥堵速度阈值(km/h)
    
    # 异常行为参数
    'abnormal_speed_threshold': 120.0,  # 异常速度阈值(km/h)
    'sudden_stop_threshold': 8.0,  # 急刹车阈值(m/s²)
}

# ==================== 消息队列配置 ====================
MQ_CONFIG = {
    'host': 'localhost',
    'port': 5672,
    'username': 'guest',
    'password': 'guest',
    'queue_name': 'traffic_data',
    'exchange': 'traffic_exchange',
}

# ==================== Web服务配置 ====================
WEB_CONFIG = {
    'host': '0.0.0.0',
    'port': 5000,
    'debug': True,
    'secret_key': 'traffic-system-secret-key-2024',
    'upload_folder': BASE_DIR / 'uploads',
    'max_content_length': 500 * 1024 * 1024,  # 500MB
}

# ==================== 日志配置 ====================
LOG_CONFIG = {
    'level': 'INFO',
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'file': BASE_DIR / 'logs' / 'traffic_system.log',
    'max_bytes': 10 * 1024 * 1024,  # 10MB
    'backup_count': 5,
}

# ==================== 视频配置 ====================
VIDEO_CONFIG = {
    'default_sources': [
        'rtsp://admin:admin123@192.168.1.1:554/stream1',
    ],
    'frame_skip': 0,  # 跳帧处理，0表示不跳帧（每帧都处理）
    'buffer_size': 1,
    'timeout': 30,  # 超时时间(秒)
}

# ==================== 性能配置 ====================
PERFORMANCE_CONFIG = {
    'enable_gpu': True,
    'batch_size': 1,
    'num_workers': 4,
    'prefetch_frames': 2,
}

# ==================== 分析参数 ====================
ANALYSIS_CONFIG = {
    'update_interval': 1.0,  # 态势更新间隔(秒)
    'statistics_window': 300,  # 统计窗口(秒)
    'speed_estimation_enabled': True,  # 速度估算
    'lane_count_enabled': True,  # 车道流量统计
}

# ==================== 告警配置 ====================
ALARM_CONFIG = {
    'enabled': True,
    'congestion_level': {
        '畅通': 0.3,
        '缓行': 0.5,
        '拥堵': 0.7,
        '严重拥堵': 0.9,
    },
    'sound_enabled': True,
    'email_enabled': False,
    'email_recipients': [],
}
