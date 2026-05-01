# 交通态势分析模块
"""交通态势分析与统计模块"""
import time
import numpy as np
from collections import defaultdict, deque
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field

from ..models.tracker import TrackState
from ..config import ANALYSIS_CONFIG
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class TrafficSituation:
    """交通态势数据"""
    timestamp: float
    vehicle_count: int
    average_speed: float
    flow_rate: int  # 辆/分钟
    congestion_level: str
    lane_stats: Dict[str, Dict] = field(default_factory=dict)
    vehicle_types: Dict[str, int] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            'timestamp': self.timestamp,
            'vehicle_count': self.vehicle_count,
            'average_speed': round(self.average_speed, 2),
            'flow_rate': self.flow_rate,
            'congestion_level': self.congestion_level,
            'lane_stats': self.lane_stats,
            'vehicle_types': self.vehicle_types
        }


class TrafficAnalyzer:
    """交通态势分析器"""
    
    def __init__(self, config: Optional[Dict] = None, video_source_id: int = 1):
        """初始化分析器
        
        Args:
            config: 配置字典
            video_source_id: 视频源ID
        """
        self.config = config or ANALYSIS_CONFIG
        self.video_source_id = video_source_id
        
        self.update_interval = self.config.get('update_interval', 1.0)
        self.statistics_window = self.config.get('statistics_window', 300)
        
        # 历史数据缓存
        self.vehicle_count_history = deque(maxlen=3600)  # 1小时历史
        self.speed_history = deque(maxlen=3600)
        self.flow_history = deque(maxlen=3600)

        # 平滑处理参数
        self.smoothed_speed = 0.0
        self.speed_smoothing_factor = 0.15  # 降低敏感度
        self.speed_update_interval = 1.0  # 每秒更新一次
        self.last_speed_update_time = 0
        self.speed_buffer = deque(maxlen=30)  # 缓冲30帧的速度数据

        # 进入/离开计数
        self.enter_count = 0
        self.exit_count = 0
        self.total_vehicles = 0
        self.track_entered: set = set()
        
        # 车道定义（简单划分）
        self.lane_regions = self._init_lane_regions()
        
        # 上一帧态势
        self.last_situation: Optional[TrafficSituation] = None
        
        # 统计开始时间
        self.start_time = time.time()
        
        logger.info("TrafficAnalyzer initialized")
    
    def _init_lane_regions(self) -> Dict:
        """初始化车道区域"""
        # 默认水平道路，左到右
        return {
            'lane_1': {'x_range': (0, 0.33), 'direction': 1},
            'lane_2': {'x_range': (0.33, 0.66), 'direction': 1},
            'lane_3': {'x_range': (0.66, 1.0), 'direction': 1}
        }
    
    def update(self, tracks: List[TrackState], frame_shape: Tuple[int, int]) -> TrafficSituation:
        """更新交通态势分析
        
        Args:
            tracks: 当前帧的跟踪目标列表
            frame_shape: 帧尺寸 (height, width)
            
        Returns:
            当前交通态势
        """
        current_time = time.time()
        frame_height, frame_width = frame_shape
        
        # 统计车辆数
        vehicle_count = len(tracks)
        
        # 统计车型
        vehicle_types = defaultdict(int)
        for track in tracks:
            vehicle_types[track.class_name] += 1
        
        # 计算平均速度（使用时间窗口平滑）
        if tracks:
            speeds = [np.sqrt(track.velocity[0]**2 + track.velocity[1]**2) for track in tracks]
            instant_speed = np.mean(speeds)
            self.speed_buffer.append(instant_speed)
        
        # 每秒更新一次显示速度
        current_time = time.time()
        if current_time - self.last_speed_update_time >= self.speed_update_interval:
            if self.speed_buffer:
                # 使用缓冲区的平均值
                window_avg = np.mean(list(self.speed_buffer))
                # 指数移动平均
                self.smoothed_speed = (self.speed_smoothing_factor * window_avg +
                                       (1 - self.speed_smoothing_factor) * self.smoothed_speed)
            else:
                # 没有车辆时，缓慢衰减
                self.smoothed_speed = self.smoothed_speed * 0.9
            self.last_speed_update_time = current_time
        
        average_speed = self.smoothed_speed
        
        # 车道统计
        lane_stats = self._analyze_lanes(tracks, frame_width)
        
        # 计算流量（辆/分钟）
        flow_rate = self._calculate_flow_rate()
        
        # 判定拥堵等级
        congestion_level = self._calculate_congestion_level(vehicle_count, average_speed, lane_stats)
        
        # 创建态势对象
        situation = TrafficSituation(
            timestamp=current_time,
            vehicle_count=vehicle_count,
            average_speed=average_speed,
            flow_rate=flow_rate,
            congestion_level=congestion_level,
            lane_stats=lane_stats,
            vehicle_types=dict(vehicle_types)
        )
        
        # 更新历史数据
        self.vehicle_count_history.append(vehicle_count)
        self.speed_history.append(average_speed)
        self.flow_history.append(flow_rate)
        
        # 更新车辆计数
        self._update_vehicle_count(tracks)
        
        self.last_situation = situation
        
        return situation
    
    def _analyze_lanes(self, tracks: List[TrackState], frame_width: int) -> Dict[str, Dict]:
        """分析各车道交通状态"""
        lane_stats = {}
        
        for lane_name, lane_info in self.lane_regions.items():
            x_min = int(lane_info['x_range'][0] * frame_width)
            x_max = int(lane_info['x_range'][1] * frame_width)
            
            # 统计该车道的车辆
            lane_tracks = [t for t in tracks if x_min <= t.center[0] <= x_max]
            
            lane_stats[lane_name] = {
                'vehicle_count': len(lane_tracks),
                'avg_speed': 0,
                'direction': lane_info['direction']
            }
            
            if lane_tracks:
                speeds = [np.sqrt(t.velocity[0]**2 + t.velocity[1]**2) for t in lane_tracks]
                lane_stats[lane_name]['avg_speed'] = float(np.mean(speeds))
        
        return lane_stats
    
    def _calculate_flow_rate(self) -> int:
        """计算流量（辆/分钟）"""
        # 简单实现：使用最近1分钟的平均值
        window_size = 60  # 1分钟
        if len(self.vehicle_count_history) < window_size:
            return int(np.mean(list(self.vehicle_count_history))) if self.vehicle_count_history else 0
        
        recent_counts = list(self.vehicle_count_history)[-window_size:]
        return int(np.mean(recent_counts))
    
    def _calculate_congestion_level(self, vehicle_count: int, avg_speed: float, 
                                   lane_stats: Dict) -> str:
        """计算拥堵等级"""
        # 基于车辆密度和速度计算拥堵等级
        
        if vehicle_count == 0:
            return "畅通"
        
        # 计算平均车道占用率
        lane_vehicle_counts = [stats['vehicle_count'] for stats in lane_stats.values()]
        avg_lane_count = np.mean(lane_vehicle_counts) if lane_vehicle_counts else 0
        
        # 综合判定
        if vehicle_count <= 5 and avg_speed > 30:
            return "畅通"
        elif vehicle_count <= 10 and avg_speed > 20:
            return "畅通"
        elif vehicle_count <= 15 and avg_speed > 15:
            return "缓行"
        elif vehicle_count <= 25 and avg_speed > 10:
            return "缓行"
        elif vehicle_count <= 35 and avg_speed > 5:
            return "拥堵"
        elif avg_speed <= 3:
            return "严重拥堵"
        else:
            return "拥堵"
    
    def _update_vehicle_count(self, tracks: List[TrackState]):
        """更新车辆计数"""
        current_track_ids = {track.track_id for track in tracks}
        
        # 新进入的车辆
        new_tracks = current_track_ids - self.track_entered
        self.enter_count += len(new_tracks)
        self.track_entered = current_track_ids
        
        self.total_vehicles = self.enter_count
    
    def get_current_situation(self) -> Optional[TrafficSituation]:
        """获取当前态势"""
        return self.last_situation
    
    def get_historical_data(self, duration: int = 300) -> Dict:
        """获取历史数据
        
        Args:
            duration: 时间范围（秒）
            
        Returns:
            历史数据字典
        """
        current_time = time.time()
        
        # 截取指定时间范围的数据
        vehicle_counts = list(self.vehicle_count_history)
        speeds = list(self.speed_history)
        
        return {
            'vehicle_counts': vehicle_counts[-duration:],
            'speeds': speeds[-duration:],
            'enter_count': self.enter_count,
            'total_vehicles': self.total_vehicles
        }
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        stats = {
            'total_vehicles': self.total_vehicles,
            'enter_count': self.enter_count,
            'exit_count': self.exit_count,
            'avg_vehicle_count': 0,
            'avg_speed': 0,
            'congestion_distribution': {}
        }
        
        if self.vehicle_count_history:
            stats['avg_vehicle_count'] = float(np.mean(list(self.vehicle_count_history)))
        
        if self.speed_history:
            stats['avg_speed'] = float(np.mean(list(self.speed_history)))
        
        # 拥堵分布统计
        if self.vehicle_count_history:
            counts = list(self.vehicle_count_history)
            stats['congestion_distribution'] = {
                '畅通': len([c for c in counts if c <= 10]),
                '缓行': len([c for c in counts if 10 < c <= 20]),
                '拥堵': len([c for c in counts if 20 < c <= 30]),
                '严重拥堵': len([c for c in counts if c > 30])
            }
        
        return stats
    
    def reset(self):
        """重置分析器状态"""
        self.vehicle_count_history.clear()
        self.speed_history.clear()
        self.flow_history.clear()
        self.speed_buffer.clear()
        self.enter_count = 0
        self.exit_count = 0
        self.total_vehicles = 0
        self.track_entered.clear()
        self.last_situation = None
        self.smoothed_speed = 0.0
        self.last_speed_update_time = 0
        logger.info("TrafficAnalyzer reset")


def create_analyzer(config: Optional[Dict] = None, video_source_id: int = 1) -> TrafficAnalyzer:
    """创建交通分析器的工厂函数"""
    return TrafficAnalyzer(config, video_source_id)
