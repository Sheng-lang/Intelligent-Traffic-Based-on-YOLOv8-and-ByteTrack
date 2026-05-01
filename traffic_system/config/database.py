# 数据库配置文件
"""MySQL数据库配置"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

# ==================== MySQL 数据库配置 ====================
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 3306)),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', 'root'),
    'database': os.getenv('DB_NAME', 'traffic_system'),
    'charset': 'utf8mb4',
    'pool_size': 10,
    'pool_recycle': 3600,
    'echo': False,
}

# ==================== 数据库表定义 ====================
# 视频源表
VIDEO_SOURCE_TABLE = """
CREATE TABLE IF NOT EXISTS video_sources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL COMMENT '视频源名称',
    url VARCHAR(500) NOT NULL COMMENT '视频URL',
    location VARCHAR(200) COMMENT '位置描述',
    status VARCHAR(20) DEFAULT 'offline' COMMENT '在线状态',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 检测结果表
DETECTION_TABLE = """
CREATE TABLE IF NOT EXISTS detections (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    video_source_id INT NOT NULL COMMENT '视频源ID',
    frame_id BIGINT COMMENT '帧ID',
    timestamp DATETIME NOT NULL COMMENT '时间戳',
    object_id INT COMMENT '目标ID',
    class_id INT COMMENT '类别ID',
    class_name VARCHAR(50) COMMENT '类别名称',
    confidence FLOAT COMMENT '置信度',
    bbox_x1 FLOAT COMMENT '左上角X',
    bbox_y1 FLOAT COMMENT '左上角Y',
    bbox_x2 FLOAT COMMENT '右下角X',
    bbox_y2 FLOAT COMMENT '右下角Y',
    area FLOAT COMMENT '面积',
    INDEX idx_video_time (video_source_id, timestamp),
    INDEX idx_object (object_id),
    FOREIGN KEY (video_source_id) REFERENCES video_sources(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 跟踪轨迹表
TRACK_TABLE = """
CREATE TABLE IF NOT EXISTS tracks (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    video_source_id INT NOT NULL COMMENT '视频源ID',
    track_id INT NOT NULL COMMENT '轨迹ID',
    object_class VARCHAR(50) COMMENT '目标类别',
    center_x FLOAT COMMENT '中心点X',
    center_y FLOAT COMMENT '中心点Y',
    velocity_x FLOAT COMMENT 'X方向速度',
    velocity_y FLOAT COMMENT 'Y方向速度',
    timestamp DATETIME NOT NULL COMMENT '时间戳',
    is_active TINYINT DEFAULT 1 COMMENT '是否活跃',
    INDEX idx_track_time (video_source_id, track_id, timestamp),
    INDEX idx_active (is_active),
    FOREIGN KEY (video_source_id) REFERENCES video_sources(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 交通事件表
EVENT_TABLE = """
CREATE TABLE IF NOT EXISTS traffic_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    video_source_id INT NOT NULL COMMENT '视频源ID',
    event_type VARCHAR(50) NOT NULL COMMENT '事件类型',
    severity VARCHAR(20) COMMENT '严重程度',
    description TEXT COMMENT '事件描述',
    start_time DATETIME NOT NULL COMMENT '开始时间',
    end_time DATETIME COMMENT '结束时间',
    duration INT COMMENT '持续时间(秒)',
    location_x FLOAT COMMENT '位置X',
    location_y FLOAT COMMENT '位置Y',
    involved_tracks VARCHAR(500) COMMENT '涉及轨迹ID',
    status VARCHAR(20) DEFAULT 'active' COMMENT '状态',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_event_type (event_type),
    INDEX idx_time (start_time),
    INDEX idx_status (status),
    FOREIGN KEY (video_source_id) REFERENCES video_sources(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 交通态势数据表
TRAFFIC_SITUATION_TABLE = """
CREATE TABLE IF NOT EXISTS traffic_situations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    video_source_id INT NOT NULL COMMENT '视频源ID',
    timestamp DATETIME NOT NULL COMMENT '时间戳',
    vehicle_count INT DEFAULT 0 COMMENT '车辆数',
    average_speed FLOAT DEFAULT 0 COMMENT '平均速度(km/h)',
    flow_rate INT DEFAULT 0 COMMENT '流量(辆/分钟)',
    congestion_level VARCHAR(20) COMMENT '拥堵等级',
    lane_stats JSON COMMENT '各车道统计',
    INDEX idx_video_time (video_source_id, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 告警记录表
ALARM_TABLE = """
CREATE TABLE IF NOT EXISTS alarms (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    video_source_id INT NOT NULL COMMENT '视频源ID',
    alarm_type VARCHAR(50) NOT NULL COMMENT '告警类型',
    level VARCHAR(20) NOT NULL COMMENT '告警级别',
    message TEXT NOT NULL COMMENT '告警信息',
    acknowledged TINYINT DEFAULT 0 COMMENT '是否确认',
    acknowledged_by VARCHAR(50) COMMENT '确认人',
    acknowledged_at DATETIME COMMENT '确认时间',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_type_level (alarm_type, level),
    INDEX idx_time (created_at),
    FOREIGN KEY (video_source_id) REFERENCES video_sources(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 系统日志表
SYSTEM_LOG_TABLE = """
CREATE TABLE IF NOT EXISTS system_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    level VARCHAR(20) NOT NULL COMMENT '日志级别',
    module VARCHAR(50) COMMENT '模块名称',
    message TEXT COMMENT '日志内容',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_level (level),
    INDEX idx_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 用户管理表
USER_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE COMMENT '用户名',
    password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希',
    role VARCHAR(20) DEFAULT 'user' COMMENT '角色',
    email VARCHAR(100) COMMENT '邮箱',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login DATETIME COMMENT '最后登录时间',
    INDEX idx_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 创建所有表的SQL列表
ALL_TABLES = [
    VIDEO_SOURCE_TABLE,
    DETECTION_TABLE,
    TRACK_TABLE,
    EVENT_TABLE,
    TRAFFIC_SITUATION_TABLE,
    ALARM_TABLE,
    SYSTEM_LOG_TABLE,
    USER_TABLE,
]
