# 交通事件识别模块
"""基于规则引擎和时序分析的交通事件识别模块"""
import time
import numpy as np
from collections import defaultdict, deque
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from enum import Enum

from ..models.tracker import TrackState
from ..config import EVENT_CONFIG
from ..utils.logger import get_logger

logger = get_logger(__name__)


class EventType(Enum):
    """事件类型枚举"""
    PARKING_VIOLATION = "parking_violation"  # 违章停车
    REVERSE_DRIVING = "reverse_driving"  # 逆行
    CONGESTION = "congestion"  # 拥堵
    ABNORMAL_SPEED = "abnormal_speed"  # 异常速度
    SUDDEN_STOP = "sudden_stop"  # 急刹车
    ACCIDENT = "accident"  # 事故


class EventSeverity(Enum):
    """事件严重程度"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class TrafficEvent:
    """交通事件数据类"""
    event_id: int
    event_type: EventType
    severity: EventSeverity
    video_source_id: int
    start_time: float
    end_time: Optional[float] = None
    location: Tuple[float, float] = (0.0, 0.0)
    description: str = ""
    involved_tracks: List[int] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)
    is_active: bool = True
    
    def to_dict(self) -> Dict:
        return {
            'event_id': self.event_id,
            'event_type': self.event_type.value,
            'severity': self.severity.value,
            'video_source_id': self.video_source_id,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'location': self.location,
            'description': self.description,
            'involved_tracks': self.involved_tracks,
            'is_active': self.is_active,
            'metadata': self.metadata
        }


class EventRecognitionEngine:
    """交通事件识别引擎"""
    
    def __init__(self, config: Optional[Dict] = None, video_source_id: int = 1):
        """初始化事件识别引擎
        
        Args:
            config: 配置字典
            video_source_id: 视频源ID
        """
        self.config = config or EVENT_CONFIG
        self.video_source_id = video_source_id
        
        # 违章停车参数
        self.parking_duration_threshold = self.config.get('parking_duration_threshold', 300)
        self.parking_area_threshold = self.config.get('parking_area_threshold', 0.1)
        
        # 逆行检测参数
        self.reverse_direction_threshold = self.config.get('reverse_direction_threshold', 0.7)
        
        # 拥堵参数
        self.congestion_vehicle_count = self.config.get('congestion_vehicle_count', 15)
        self.congestion_area_ratio = self.config.get('congestion_area_ratio', 0.3)
        self.congestion_speed_threshold = self.config.get('congestion_speed_threshold', 5.0)
        
        # 异常行为参数
        self.abnormal_speed_threshold = self.config.get('abnormal_speed_threshold', 120.0)
        self.sudden_stop_threshold = self.config.get('sudden_stop_threshold', 8.0)
        
        # 状态存储
        self.event_id_counter = 0
        self.active_events: Dict[int, TrafficEvent] = {}
        self.completed_events: List[TrafficEvent] = []
        
        # 轨迹历史
        self.track_history: Dict[int, deque] = defaultdict(lambda: deque(maxlen=60))
        self.track_stationary_time: Dict[int, float] = defaultdict(float)
        self.last_track_positions: Dict[int, Tuple[float, float]] = {}
        self.last_track_time: Dict[int, float] = {}
        
        # 统计缓存
        self.vehicle_count_history = deque(maxlen=300)  # 5分钟历史
        self.speed_history = deque(maxlen=300)
        
        # 道路方向（用于逆行检测）
        self.road_direction = 'horizontal'  # horizontal 或 vertical
        self.traffic_flow_direction = 1  # 1 或 -1
        
        logger.info("EventRecognitionEngine initialized")
    
    def update(self, tracks: List[TrackState], frame_shape: Tuple[int, int]) -> List[TrafficEvent]:
        """更新事件识别
        
        Args:
            tracks: 当前帧的跟踪目标列表
            frame_shape: 帧尺寸 (height, width)
            
        Returns:
            识别到的事件列表
        """
        current_time = time.time()
        frame_height, frame_width = frame_shape
        
        # 更新轨迹历史
        for track in tracks:
            self._update_track_history(track, current_time)
        
        # 识别各类事件
        events = []
        
        # 1. 违章停车检测
        parking_events = self._detect_parking_violation(tracks, current_time)
        events.extend(parking_events)
        
        # 2. 逆行检测
        reverse_events = self._detect_reverse_driving(tracks)
        events.extend(reverse_events)
        
        # 3. 拥堵检测
        congestion_events = self._detect_congestion(tracks, frame_shape)
        events.extend(congestion_events)
        
        # 4. 异常速度检测
        speed_events = self._detect_abnormal_speed(tracks)
        events.extend(speed_events)
        
        # 5. 急刹车检测
        stop_events = self._detect_sudden_stop(tracks, current_time)
        events.extend(stop_events)
        
        # 更新统计信息
        self.vehicle_count_history.append(len(tracks))
        avg_speed = np.mean([np.sqrt(vx**2 + vy**2) for t in tracks for vx, vy in [t.velocity]]) if tracks else 0
        self.speed_history.append(avg_speed)
        
        return events
    
    def _update_track_history(self, track: TrackState, current_time: float):
        """更新轨迹历史"""
        track_id = track.track_id
        
        # 记录位置历史
        self.track_history[track_id].append({
            'center': track.center,
            'timestamp': current_time,
            'velocity': track.velocity,
            'bbox': track.bbox
        })
        
        # 记录上次位置和时间
        if track_id in self.last_track_positions:
            # 计算移动距离
            prev_pos = self.last_track_positions[track_id]
            curr_pos = track.center
            distance = np.sqrt((curr_pos[0] - prev_pos[0])**2 + (curr_pos[1] - prev_pos[1])**2)
            
            # 判断是否静止
            if distance < 1.0:  # 移动小于1像素视为静止
                time_diff = current_time - self.last_track_time[track_id]
                self.track_stationary_time[track_id] += time_diff
            else:
                self.track_stationary_time[track_id] = 0
        else:
            self.track_stationary_time[track_id] = 0
        
        self.last_track_positions[track_id] = track.center
        self.last_track_time[track_id] = current_time
    
    def _detect_parking_violation(self, tracks: List[TrackState], current_time: float) -> List[TrafficEvent]:
        """检测违章停车"""
        events = []
        
        for track in tracks:
            # 检查是否静止
            if self.track_stationary_time[track.track_id] >= self.parking_duration_threshold:
                # 检查是否已经有活跃的违章停车事件
                existing = self._find_active_event(EventType.PARKING_VIOLATION, track.track_id)
                
                if existing is None:
                    self.event_id_counter += 1
                    event = TrafficEvent(
                        event_id=self.event_id_counter,
                        event_type=EventType.PARKING_VIOLATION,
                        severity=EventSeverity.MEDIUM,
                        video_source_id=self.video_source_id,
                        start_time=current_time,
                        location=track.center,
                        description=f"车辆 {track.track_id} 违章停车超过 {self.parking_duration_threshold} 秒",
                        involved_tracks=[track.track_id],
                        metadata={
                            'duration': self.track_stationary_time[track.track_id],
                            'class': track.class_name
                        }
                    )
                    self.active_events[event.event_id] = event
                    events.append(event)
                    logger.warning(f"Parking violation detected: Track {track.track_id}")
        
        return events
    
    def _detect_reverse_driving(self, tracks: List[TrackState]) -> List[TrafficEvent]:
        """检测逆行"""
        events = []
        
        for track in tracks:
            if len(self.track_history[track.track_id]) < 10:
                continue
            
            # 获取最近移动方向
            recent_positions = list(self.track_history[track.track_id])[-10:]
            positions = [p['center'] for p in recent_positions]
            
            # 计算整体移动方向
            if len(positions) >= 2:
                start_pos = positions[0]
                end_pos = positions[-1]
                
                if self.road_direction == 'horizontal':
                    direction = (end_pos[0] - start_pos[0]) / (abs(end_pos[0] - start_pos[0]) + 1e-6)
                else:
                    direction = (end_pos[1] - start_pos[1]) / (abs(end_pos[1] - start_pos[1]) + 1e-6)
                
                # 检查是否逆行
                if direction * self.traffic_flow_direction < -self.reverse_direction_threshold:
                    existing = self._find_active_event(EventType.REVERSE_DRIVING, track.track_id)
                    
                    if existing is None:
                        self.event_id_counter += 1
                        event = TrafficEvent(
                            event_id=self.event_id_counter,
                            event_type=EventType.REVERSE_DRIVING,
                            severity=EventSeverity.HIGH,
                            video_source_id=self.video_source_id,
                            start_time=track.timestamp,
                            location=track.center,
                            description=f"车辆 {track.track_id} 逆行",
                            involved_tracks=[track.track_id],
                            metadata={'direction': direction}
                        )
                        self.active_events[event.event_id] = event
                        events.append(event)
                        logger.warning(f"Reverse driving detected: Track {track.track_id}")
        
        return events
    
    def _detect_congestion(self, tracks: List[TrackState], frame_shape: Tuple[int, int]) -> List[TrafficEvent]:
        """检测拥堵"""
        events = []
        
        # 检查车辆数量是否超过阈值
        if len(tracks) >= self.congestion_vehicle_count:
            # 检查是否存在活跃拥堵事件
            active_congestion = self._find_active_event_by_type(EventType.CONGESTION)
            
            if active_congestion is None:
                self.event_id_counter += 1
                
                # 计算平均速度
                avg_speed = 0
                if tracks:
                    speeds = [np.sqrt(vx**2 + vy**2) for t in tracks for vx, vy in [t.velocity]]
                    avg_speed = np.mean(speeds) if speeds else 0
                
                severity = EventSeverity.LOW
                if len(tracks) >= self.congestion_vehicle_count * 2:
                    severity = EventSeverity.HIGH
                elif len(tracks) >= self.congestion_vehicle_count * 1.5:
                    severity = EventSeverity.MEDIUM
                
                # 计算中心位置
                center_x = np.mean([t.center[0] for t in tracks])
                center_y = np.mean([t.center[1] for t in tracks])
                
                event = TrafficEvent(
                    event_id=self.event_id_counter,
                    event_type=EventType.CONGESTION,
                    severity=severity,
                    video_source_id=self.video_source_id,
                    start_time=time.time(),
                    location=(center_x, center_y),
                    description=f"拥堵: {len(tracks)} 辆车, 平均速度 {avg_speed:.1f} m/s",
                    involved_tracks=[t.track_id for t in tracks],
                    metadata={
                        'vehicle_count': len(tracks),
                        'avg_speed': avg_speed
                    }
                )
                self.active_events[event.event_id] = event
                events.append(event)
                logger.warning(f"Congestion detected: {len(tracks)} vehicles")
        
        return events
    
    def _detect_abnormal_speed(self, tracks: List[TrackState]) -> List[TrafficEvent]:
        """检测异常速度"""
        events = []
        
        for track in tracks:
            speed = np.sqrt(track.velocity[0]**2 + track.velocity[1]**2)
            
            if speed >= self.abnormal_speed_threshold:
                existing = self._find_active_event(EventType.ABNORMAL_SPEED, track.track_id)
                
                if existing is None:
                    self.event_id_counter += 1
                    event = TrafficEvent(
                        event_id=self.event_id_counter,
                        event_type=EventType.ABNORMAL_SPEED,
                        severity=EventSeverity.CRITICAL,
                        video_source_id=self.video_source_id,
                        start_time=track.timestamp,
                        location=track.center,
                        description=f"车辆 {track.track_id} 异常速度 {speed:.1f} m/s",
                        involved_tracks=[track.track_id],
                        metadata={
                            'speed': speed,
                            'velocity': list(track.velocity)
                        }
                    )
                    self.active_events[event.event_id] = event
                    events.append(event)
                    logger.warning(f"Abnormal speed detected: Track {track.track_id}, speed={speed:.1f}")
        
        return events
    
    def _detect_sudden_stop(self, tracks: List[TrackState], current_time: float) -> List[TrafficEvent]:
        """检测急刹车"""
        events = []
        
        for track in tracks:
            if track.track_id not in self.track_history or len(self.track_history[track.track_id]) < 2:
                continue
            
            # 获取最近的速度变化
            history = list(self.track_history[track.track_id])[-5:]
            
            if len(history) >= 2:
                prev_velocity = history[-2]['velocity']
                curr_velocity = track.velocity
                
                # 计算速度变化
                vx_change = curr_velocity[0] - prev_velocity[0]
                vy_change = curr_velocity[1] - prev_velocity[1]
                acceleration = np.sqrt(vx_change**2 + vy_change**2)
                
                # 检查是否急刹车（速度急剧降低）
                if (prev_velocity[0] > 5 or prev_velocity[1] > 5) and acceleration > self.sudden_stop_threshold:
                    existing = self._find_active_event(EventType.SUDDEN_STOP, track.track_id)
                    
                    if existing is None:
                        self.event_id_counter += 1
                        event = TrafficEvent(
                            event_id=self.event_id_counter,
                            event_type=EventType.SUDDEN_STOP,
                            severity=EventSeverity.MEDIUM,
                            video_source_id=self.video_source_id,
                            start_time=current_time,
                            location=track.center,
                            description=f"车辆 {track.track_id} 急刹车",
                            involved_tracks=[track.track_id],
                            metadata={
                                'acceleration': acceleration,
                                'prev_velocity': list(prev_velocity),
                                'curr_velocity': list(curr_velocity)
                            }
                        )
                        self.active_events[event.event_id] = event
                        events.append(event)
                        logger.warning(f"Sudden stop detected: Track {track.track_id}")
        
        return events
    
    def _find_active_event(self, event_type: EventType, track_id: int) -> Optional[TrafficEvent]:
        """查找活跃事件"""
        for event in self.active_events.values():
            if event.event_type == event_type and track_id in event.involved_tracks:
                return event
        return None
    
    def _find_active_event_by_type(self, event_type: EventType) -> Optional[TrafficEvent]:
        """按类型查找活跃事件"""
        for event in self.active_events.values():
            if event.event_type == event_type:
                return event
        return None
    
    def end_event(self, event_id: int):
        """结束事件"""
        if event_id in self.active_events:
            event = self.active_events[event_id]
            event.end_time = time.time()
            event.is_active = False
            event.duration = event.end_time - event.start_time
            
            self.completed_events.append(event)
            del self.active_events[event_id]
            logger.info(f"Event ended: {event.event_type.value}, duration={event.duration:.1f}s")
    
    def get_active_events(self) -> List[TrafficEvent]:
        """获取所有活跃事件"""
        return list(self.active_events.values())
    
    def get_event_statistics(self) -> Dict:
        """获取事件统计"""
        stats = {
            'total_events': self.event_id_counter,
            'active_events': len(self.active_events),
            'completed_events': len(self.completed_events),
            'event_types': {}
        }
        
        for event in self.completed_events:
            event_type = event.event_type.value
            if event_type not in stats['event_types']:
                stats['event_types'][event_type] = 0
            stats['event_types'][event_type] += 1
        
        return stats
    
    def reset(self):
        """重置引擎状态"""
        self.active_events.clear()
        self.completed_events.clear()
        self.track_history.clear()
        self.track_stationary_time.clear()
        self.last_track_positions.clear()
        self.last_track_time.clear()
        self.vehicle_count_history.clear()
        self.speed_history.clear()
        logger.info("EventRecognitionEngine reset")


def create_event_engine(config: Optional[Dict] = None, video_source_id: int = 1) -> EventRecognitionEngine:
    """创建事件识别引擎的工厂函数"""
    return EventRecognitionEngine(config, video_source_id)
