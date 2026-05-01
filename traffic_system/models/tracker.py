# ByteTrack 多目标跟踪器
"""基于ByteTrack的多目标跟踪模块"""
import time
import numpy as np
from collections import deque
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
import cv2

from ..config import TRACKER_CONFIG
from ..utils.logger import get_logger
from ..models.detector import DetectionResult

logger = get_logger(__name__)


@dataclass
class TrackState:
    """跟踪状态"""
    track_id: int
    class_name: str
    bbox: np.ndarray  # [x1, y1, x2, y2]
    confidence: float
    center: Tuple[float, float]
    velocity: Tuple[float, float] = (0.0, 0.0)
    timestamp: float = field(default_factory=time.time)
    frame_id: int = 0
    hits: int = 0
    age: int = 0
    time_since_update: int = 0
    trajectory: deque = field(default_factory=lambda: deque(maxlen=30))
    is_active: bool = True
    
    def to_dict(self) -> Dict:
        return {
            'track_id': self.track_id,
            'class_name': self.class_name,
            'bbox': self.bbox.tolist() if isinstance(self.bbox, np.ndarray) else self.bbox,
            'confidence': float(self.confidence),
            'center': [float(x) for x in self.center],
            'velocity': [float(x) for x in self.velocity],
            'timestamp': self.timestamp,
            'frame_id': self.frame_id,
            'is_active': self.is_active,
            'trajectory': list(self.trajectory)
        }


class ByteTracker:
    """ByteTrack多目标跟踪器"""
    
    def __init__(self, config: Optional[Dict] = None):
        """初始化跟踪器
        
        Args:
            config: 配置字典
        """
        self.config = config or TRACKER_CONFIG
        self.track_thresh = self.config.get('track_thresh', 0.5)
        self.track_buffer = self.config.get('track_buffer', 30)
        self.match_thresh = self.config.get('match_thresh', 0.8)
        self.frame_rate = self.config.get('frame_rate', 30)
        self.min_box_area = self.config.get('min_box_area', 10)
        self.aspect_ratio_thresh = self.config.get('aspect_ratio_thresh', 1.6)
        
        self.tracks: Dict[int, TrackState] = {}
        self.track_id_count = 0
        self.frame_id = 0
        self.lost_tracks: Dict[int, TrackState] = {}
        
        # Kalman滤波器参数
        self._kalman_params = {
            'dt': 1.0 / self.frame_rate,
            'process_noise': 1e-4,
            'measurement_noise': 1e-2
        }
        
        logger.info("ByteTracker initialized")
    
    def update(self, detections: List[DetectionResult], frame: Optional[np.ndarray] = None) -> List[TrackState]:
        """更新跟踪器
        
        Args:
            detections: 检测结果列表
            frame: 当前帧图像（可选，用于可视化轨迹）
            
        Returns:
            当前活跃的跟踪目标列表
        """
        self.frame_id += 1
        current_time = time.time()
        
        # 准备检测框用于跟踪
        if not detections:
            # 无检测结果：将当前活跃轨迹更新为“丢失”，并按buffer清理
            for track in list(self.tracks.values()):
                self._mark_lost(track)
            self._handle_lost_tracks()
            return self._get_active_tracks()
        
        # 分类检测结果：高置信度和低置信度
        high_detections = []
        low_detections = []
        
        for det in detections:
            if det.confidence >= self.track_thresh:
                high_detections.append(det)
            elif det.confidence >= 0.1:
                low_detections.append(det)
        
        # 提取跟踪目标
        track_targets = self._extract_track_targets(high_detections)
        
        active_tracks = list(self.tracks.values())

        # 第一次匹配：高置信度检测与活跃轨迹
        matched_tracks, unmatched_target_idxs, unmatched_track_idxs = self._match(
            track_targets,
            active_tracks,
            self.match_thresh
        )
        
        # 更新匹配的轨迹
        for track, detection in matched_tracks:
            self._update_track(track, detection, current_time)

        # 收集本次已经匹配过的检测结果（用于判断是否需要创建新轨迹）
        # 修复：matched_tracks现在是 (TrackState, DetectionResult) 格式
        matched_detections = {det for (_, det) in matched_tracks}

        # 第二次匹配：低置信度检测与丢失轨迹（用于“补回”短暂丢失的目标）
        if unmatched_target_idxs and low_detections and self.lost_tracks:
            unmatched_targets = [track_targets[i] for i in unmatched_target_idxs if i < len(track_targets)]
            lost_targets = self._extract_track_targets(low_detections)

            matched_lost, unmatched_lost_target_idxs, unmatched_lost_track_idxs = self._match(
                lost_targets,
                list(self.lost_tracks.values()),
                self.match_thresh * 0.5
            )

            # 恢复丢失的轨迹
            for track, detection in matched_lost:
                if track is not None and track.track_id in self.lost_tracks:
                    del self.lost_tracks[track.track_id]
                self._update_track(track, detection, current_time)
        
        # 处理未匹配的活跃轨迹（标记丢失）
        for j in unmatched_track_idxs:
            if 0 <= j < len(active_tracks):
                track = active_tracks[j]
                if track.track_id in self.tracks:
                    self._mark_lost(track)
        
        # 启动新轨迹（高置信度未匹配检测）
        for det in high_detections:
            if det not in matched_detections:
                self._initiate_track(det, current_time)
        
        # 处理丢失时间过长的轨迹
        self._handle_lost_tracks()
        
        return self._get_active_tracks()
    
    def _extract_track_targets(self, detections: List[DetectionResult]) -> List:
        """提取用于跟踪的目标"""
        targets = []
        for det in detections:
            target = TrackTarget(det)
            targets.append(target)
        return targets
    
    def _is_matched(self, detection: DetectionResult, targets: List) -> bool:
        """检查检测是否已匹配"""
        for target in targets:
            if target.detection is detection:
                return True
        return False
    
    def _match(self, targets: List, tracks: List[TrackState], threshold: float) -> Tuple[List, List[int], List[int]]:
        """匹配目标(检测)与轨迹(TrackState)

        Returns:
            matched: List[(TrackState, DetectionResult)]
            unmatched_target_idxs: 未匹配到任何轨迹的targets索引
            unmatched_track_idxs: 未匹配到任何检测的tracks索引
        """
        if not targets and not tracks:
            return [], [], []
        if not targets:
            return [], [], list(range(len(tracks)))
        if not tracks:
            return [], list(range(len(targets))), []
        
        # 计算IoU矩阵
        iou_matrix = np.zeros((len(targets), len(tracks)))
        
        for i, target in enumerate(targets):
            for j, track in enumerate(tracks):
                iou_matrix[i, j] = self._calculate_iou(
                    target.detection.bbox, 
                    track.bbox
                )
        
        matched = []
        unmatched_targets: List[int] = []
        unmatched_tracks: List[int] = []
        
        # 贪心匹配
        used_rows = set()
        used_cols = set()
        
        for _ in range(min(len(targets), len(tracks))):
            max_iou = threshold
            max_pos = None
            
            for i in range(len(targets)):
                if i in used_rows:
                    continue
                for j in range(len(tracks)):
                    if j in used_cols:
                        continue
                    if iou_matrix[i, j] > max_iou:
                        max_iou = iou_matrix[i, j]
                        max_pos = (i, j)
            
            if max_pos is None:
                break
            
            i, j = max_pos
            matched.append((tracks[j], targets[i].detection))
            used_rows.add(i)
            used_cols.add(j)
        
        # 未匹配的
        for i in range(len(targets)):
            if i not in used_rows:
                unmatched_targets.append(i)
        
        for j in range(len(tracks)):
            if j not in used_cols:
                unmatched_tracks.append(j)
        
        return matched, unmatched_targets, unmatched_tracks
    
    def _calculate_iou(self, box1: np.ndarray, box2: np.ndarray) -> float:
        """计算两个边界框的IoU"""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        
        union = area1 + area2 - intersection
        
        if union <= 0:
            return 0.0
        
        return intersection / union
    
    def _update_track(self, track: TrackState, detection: DetectionResult, timestamp: float):
        """更新轨迹状态"""
        # 计算速度
        if track.hits > 0:
            dt = timestamp - track.timestamp
            if dt > 0:
                vx = (detection.center[0] - track.center[0]) / dt
                vy = (detection.center[1] - track.center[1]) / dt
                track.velocity = (vx, vy)
        
        # 更新状态
        track.bbox = detection.bbox
        track.confidence = detection.confidence
        track.center = detection.center
        track.timestamp = timestamp
        track.frame_id = self.frame_id
        track.hits += 1
        track.age += 1
        track.time_since_update = 0
        track.is_active = True
        
        # 更新轨迹
        track.trajectory.append(detection.center)
        
        # 重新激活丢失的轨迹
        if track.track_id in self.lost_tracks:
            del self.lost_tracks[track.track_id]
            self.tracks[track.track_id] = track
    
    def _initiate_track(self, detection: DetectionResult, timestamp: float):
        """初始化新轨迹"""
        self.track_id_count += 1
        
        track = TrackState(
            track_id=self.track_id_count,
            class_name=detection.class_name,
            bbox=detection.bbox,
            confidence=detection.confidence,
            center=detection.center,
            timestamp=timestamp,
            frame_id=self.frame_id,
            hits=1,
            age=0,
            time_since_update=0,
            trajectory=deque(maxlen=30),
            is_active=True
        )
        track.trajectory.append(detection.center)
        
        self.tracks[self.track_id_count] = track
    
    def _mark_lost(self, track: TrackState):
        """标记轨迹为丢失"""
        if track.track_id in self.tracks:
            del self.tracks[track.track_id]
        
        track.is_active = False
        track.time_since_update = 0
        self.lost_tracks[track.track_id] = track
    
    def _handle_lost_tracks(self):
        """处理丢失的轨迹"""
        lost_ids = []
        
        for track_id, track in self.lost_tracks.items():
            track.time_since_update += 1
            track.age += 1
            
            # 超过缓冲区大小则移除
            if track.time_since_update > self.track_buffer:
                lost_ids.append(track_id)
        
        for track_id in lost_ids:
            del self.lost_tracks[track_id]
    
    def _get_active_tracks(self) -> List[TrackState]:
        """获取活跃轨迹"""
        return [track for track in self.tracks.values() if track.is_active]
    
    def draw_tracks(self, frame: np.ndarray, tracks: Optional[List[TrackState]] = None) -> np.ndarray:
        """绘制跟踪结果
        
        Args:
            frame: 输入图像
            tracks: 轨迹列表，如果为None则使用当前活跃轨迹
            
        Returns:
            绘制了跟踪结果的图像
        """
        output = frame.copy()
        
        tracks = tracks or self._get_active_tracks()
        
        # 为不同轨迹生成不同颜色
        np.random.seed(42)
        
        for track in tracks:
            # 生成唯一颜色
            color = tuple(map(int, np.random.randint(0, 255, 3)))
            
            # 绘制边界框
            bbox = track.bbox.astype(int)
            cv2.rectangle(output, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)
            
            # 绘制ID和类别
            label = f"ID:{track.track_id} {track.class_name}"
            cv2.putText(output, label, (bbox[0], bbox[1] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # 绘制轨迹
            if len(track.trajectory) > 1:
                points = np.array(track.trajectory, dtype=np.int32)
                cv2.polylines(output, [points], False, color, 2)
        
        return output
    
    def get_tracking_stats(self) -> Dict:
        """获取跟踪统计信息"""
        return {
            'active_tracks': len(self.tracks),
            'lost_tracks': len(self.lost_tracks),
            'total_tracks': self.track_id_count,
            'frame_id': self.frame_id,
        }
    
    def reset(self):
        """重置跟踪器"""
        self.tracks.clear()
        self.lost_tracks.clear()
        self.track_id_count = 0
        self.frame_id = 0
        logger.info("ByteTracker reset")


class TrackTarget:
    """跟踪目标包装类"""
    def __init__(self, detection: DetectionResult):
        self.detection = detection
        self.track: Optional[TrackState] = None


def create_tracker(config: Optional[Dict] = None) -> ByteTracker:
    """创建跟踪器的工厂函数"""
    return ByteTracker(config)
