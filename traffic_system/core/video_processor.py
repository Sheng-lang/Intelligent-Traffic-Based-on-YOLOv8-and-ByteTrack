# 视频处理模块
"""视频流处理与算法集成模块"""
import time
import cv2
import numpy as np
from pathlib import Path
from typing import Optional, List, Callable, Dict, Any
from threading import Thread, Event
import queue

from ..models.detector import VehicleDetector, DetectionResult
from ..models.tracker import ByteTracker, TrackState
from ..core.event_recognition import EventRecognitionEngine, TrafficEvent
from ..core.traffic_analyzer import TrafficAnalyzer, TrafficSituation
from ..utils.logger import get_logger
from ..config import VIDEO_CONFIG

logger = get_logger(__name__)


class VideoProcessor:
    """视频处理器 - 整合检测、跟踪、事件识别"""
    
    def __init__(
        self,
        detector: VehicleDetector,
        tracker: ByteTracker,
        event_engine: Optional[EventRecognitionEngine] = None,
        analyzer: Optional[TrafficAnalyzer] = None,
        video_source_id: int = 1
    ):
        """初始化视频处理器
        
        Args:
            detector: 车辆检测器
            tracker: 目标跟踪器
            event_engine: 事件识别引擎
            analyzer: 态势分析器
            video_source_id: 视频源ID
        """
        self.detector = detector
        self.tracker = tracker
        self.event_engine = event_engine or EventRecognitionEngine(video_source_id=video_source_id)
        self.analyzer = analyzer or TrafficAnalyzer(video_source_id=video_source_id)
        self.video_source_id = video_source_id
        
        # 处理状态
        self.is_processing = False
        self.is_paused = False
        self.frame_count = 0
        self.fps = 0
        self.video_fps = 0  # 原始视频帧率
        self.start_time = None
        
        # 回调函数
        self.frame_callback: Optional[Callable] = None
        self.event_callback: Optional[Callable[[List[TrafficEvent]], None]] = None
        self.situation_callback: Optional[Callable[[TrafficSituation], None]] = None
        
        # 控制线程
        self._stop_event = Event()
        self._pause_event = Event()

        # 跳帧配置
        self.frame_skip = VIDEO_CONFIG.get('frame_skip', 0)
        self._frame_skip_counter = 0

        logger.info("VideoProcessor initialized")
    
    def process_video(
        self,
        video_path: str,
        output_path: Optional[str] = None,
        show_preview: bool = True,
        save_result: bool = False
    ) -> Dict[str, Any]:
        """处理视频文件
        
        Args:
            video_path: 视频文件路径
            output_path: 输出视频路径
            show_preview: 是否显示预览
            save_result: 是否保存结果
            
        Returns:
            处理结果统计
        """
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            logger.error(f"Failed to open video: {video_path}")
            return {'error': 'Failed to open video'}
        
        # 获取视频信息
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # 保存原始视频帧率
        self.video_fps = fps if fps > 0 else 25
        logger.info(f"Video info: {width}x{height} @ {fps}fps, {total_frames} frames")
        
        # 视频写入器
        writer = None
        if save_result and output_path:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        # 开始新一轮处理前，清理停止/暂停标记
        self._stop_event.clear()
        self._pause_event.clear()
        self.is_paused = False

        # 记录开始时间
        self.start_time = time.time()
        self.is_processing = True
        self.frame_count = 0
        self._frame_skip_counter = 0
        self._last_output_frame = None  # 保存上一帧的处理结果，用于跳帧时显示
        
        results = {
            'total_frames': total_frames,
            'total_detections': 0,
            'total_events': 0,
            'fps': 0
        }
        
        try:
            while self.is_processing:
                # 检查暂停
                if self.is_paused:
                    time.sleep(0.1)
                    continue

                # 检查停止
                if self._stop_event.is_set():
                    break

                ret, frame = cap.read()
                if not ret:
                    break

                # 跳帧处理：每 N 帧只处理 1 帧
                self._frame_skip_counter += 1
                if self.frame_skip > 0 and self._frame_skip_counter <= self.frame_skip:
                    # 跳过此帧，但仍然显示上一帧的处理结果
                    if self._last_output_frame is not None:
                        output_frame = self._last_output_frame.copy()
                    else:
                        output_frame = frame.copy()

                    # 仍然发送给回调
                    if self.frame_callback is not None:
                        try:
                            self.frame_callback(output_frame)
                        except Exception as e:
                            logger.error(f"Frame callback error: {e}")

                    if writer:
                        writer.write(output_frame)

                    if show_preview:
                        cv2.imshow('Traffic Analysis', output_frame)
                        key = cv2.waitKey(1) & 0xFF
                        if key == ord('q'):
                            break
                        elif key == ord(' '):
                            self.is_paused = not self.is_paused

                    self.frame_count += 1

                    # 计算FPS
                    elapsed = time.time() - self.start_time
                    if elapsed > 0:
                        self.fps = self.frame_count / elapsed
                        results['fps'] = self.fps

                    continue

                # 重置跳帧计数器
                self._frame_skip_counter = 0

                # 处理帧
                frame_result = self.process_frame(frame)
                
                # 绘制结果
                output_frame = self._draw_results(frame, frame_result)

                # 保存当前帧结果，用于跳帧时显示
                self._last_output_frame = output_frame.copy()
                
                # 将结果帧发送给回调（例如Web端实时视频流）
                if self.frame_callback is not None:
                    try:
                        self.frame_callback(output_frame)
                    except Exception as e:
                        logger.error(f"Frame callback error: {e}")
                
                # 写入输出视频
                if writer:
                    writer.write(output_frame)
                
                # 显示预览
                if show_preview:
                    cv2.imshow('Traffic Analysis', output_frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        break
                    elif key == ord(' '):
                        self.is_paused = not self.is_paused
                
                self.frame_count += 1
                results['total_detections'] += frame_result['detection_count']
                results['total_events'] += len(frame_result['events'])
                
                # 计算FPS
                elapsed = time.time() - self.start_time
                if elapsed > 0:
                    self.fps = self.frame_count / elapsed
                    results['fps'] = self.fps
                
                # 打印进度
                if self.frame_count % 30 == 0:
                    logger.info(f"Processed {self.frame_count}/{total_frames} frames, FPS: {self.fps:.1f}")
        
        finally:
            cap.release()
            if writer:
                writer.release()
            if show_preview:
                cv2.destroyAllWindows()
            
            self.is_processing = False
            logger.info(f"Video processing completed. Total frames: {self.frame_count}")
        
        return results
    
    def process_frame(self, frame: np.ndarray) -> Dict[str, Any]:
        """处理单帧图像

        Args:
            frame: 输入图像

        Returns:
            处理结果
        """
        # 1. 车辆检测
        detections = self.detector.detect(frame)

        # 2. 目标跟踪
        tracks = self.tracker.update(detections, frame)

        # 3. 事件识别
        events = self.event_engine.update(tracks, frame.shape[:2])

        # 4. 态势分析
        situation = self.analyzer.update(tracks, frame.shape[:2])

        # 回调
        if self.event_callback and events:
            self.event_callback(events)

        if self.situation_callback:
            self.situation_callback(situation)
        
        return {
            'detections': detections,
            'tracks': tracks,
            'events': events,
            'situation': situation,
            'detection_count': len(detections),
            'track_count': len(tracks)
        }
    
    def _draw_results(self, frame: np.ndarray, result: Dict) -> np.ndarray:
        """绘制结果到图像"""
        output = frame.copy()

        tracks = result.get('tracks', [])
        events = result.get('events', [])
        situation = result.get('situation')

        # 绘制跟踪结果（显示类别、置信度和ID）
        output = self._draw_detections_with_labels(output, result.get('detections', []), tracks)

        # 绘制事件告警
        for event in events:
            if event.is_active:
                color = (0, 0, 255)  # 红色
                cv2.putText(
                    output,
                    f"ALERT: {event.event_type.value}",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    color,
                    2
                )

        # 绘制态势信息
        if situation:
            info_lines = [
                f"Vehicles: {situation.vehicle_count}",
                f"Speed: {situation.average_speed:.1f} m/s",
                f"Flow: {situation.flow_rate}/min",
                f"Level: {situation.congestion_level}",
                f"FPS: {self.fps:.1f}"
            ]

            y_offset = output.shape[0] - 120
            for line in info_lines:
                cv2.putText(
                    output,
                    line,
                    (10, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )
                y_offset += 22

        return output

    def _draw_detections_with_labels(self, frame, detections, tracks):
        """绘制检测结果，类似数据集标注样式"""
        output = frame.copy()

        # 创建track_id到track的映射
        track_dict = {t.track_id: t for t in tracks}

        # 颜色映射
        colors = {
            'car': (0, 255, 0),        # 绿色
            'truck': (255, 0, 0),      # 蓝色
            'bus': (0, 165, 255),      # 橙色
            'motorcycle': (255, 0, 255),  # 紫色
            'bicycle': (255, 255, 0),  # 青色
            'person': (0, 0, 255),     # 红色
        }

        # 优先使用tracks（有跟踪ID的）
        if tracks:
            for track in tracks:
                bbox = track.bbox.astype(int)
                class_name = track.class_name
                confidence = track.confidence
                track_id = track.track_id

                color = colors.get(class_name, (0, 255, 0))

                # 绘制边界框
                cv2.rectangle(output, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)

                # 绘制标签（类别 + 置信度 + ID）
                label = f"{class_name} {confidence:.2f} ID:{track_id}"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)

                # 标签背景
                cv2.rectangle(output,
                             (bbox[0], bbox[1] - label_size[1] - 8),
                             (bbox[0] + label_size[0] + 4, bbox[1]),
                             color, -1)

                # 标签文字 - 加大字体提升可读性
                cv2.putText(output, label, (bbox[0] + 2, bbox[1] - 4),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        # 如果没有tracks，使用原始detections
        elif detections:
            for det in detections:
                bbox = det.bbox.astype(int)
                class_name = det.class_name
                confidence = det.confidence

                color = colors.get(class_name, (0, 255, 0))

                # 绘制边界框
                cv2.rectangle(output, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)

                # 绘制标签
                label = f"{class_name} {confidence:.2f}"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)

                cv2.rectangle(output,
                             (bbox[0], bbox[1] - label_size[1] - 8),
                             (bbox[0] + label_size[0] + 4, bbox[1]),
                             color, -1)

                cv2.putText(output, label, (bbox[0] + 2, bbox[1] - 4),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

        return output
    
    def process_image_folder(
        self,
        image_folder: str,
        output_folder: Optional[str] = None
    ) -> Dict[str, Any]:
        """处理图片文件夹
        
        Args:
            image_folder: 输入图片文件夹
            output_folder: 输出图片文件夹
            
        Returns:
            处理结果统计
        """
        folder_path = Path(image_folder)
        image_files = sorted(list(folder_path.glob('*.jpg')) + list(folder_path.glob('*.jpeg')))
        
        if not image_files:
            logger.warning(f"No images found in {image_folder}")
            return {'error': 'No images found'}
        
        logger.info(f"Processing {len(image_files)} images from {image_folder}")
        
        results = {
            'total_images': len(image_files),
            'total_detections': 0
        }
        
        for i, img_path in enumerate(image_files):
            frame = cv2.imread(str(img_path))
            if frame is None:
                continue
            
            result = self.process_frame(frame)
            results['total_detections'] += result['detection_count']
            
            # 绘制并输出结果帧
            output_frame = self._draw_results(frame, result)
            
            # 将结果帧发送给回调（例如Web端实时预览最后一帧）
            if self.frame_callback is not None:
                try:
                    self.frame_callback(output_frame)
                except Exception as e:
                    logger.error(f"Frame callback error: {e}")
            
            # 保存结果
            if output_folder:
                output_path = Path(output_folder) / img_path.name
                cv2.imwrite(str(output_path), output_frame)
            
            if (i + 1) % 100 == 0:
                logger.info(f"Processed {i+1}/{len(image_files)} images")
        
        return results
    
    def set_frame_callback(self, callback: Callable):
        """设置帧处理回调"""
        self.frame_callback = callback
    
    def set_event_callback(self, callback: Callable[[List[TrafficEvent]], None]):
        """设置事件回调"""
        self.event_callback = callback
    
    def set_situation_callback(self, callback: Callable[[TrafficSituation], None]):
        """设置态势回调"""
        self.situation_callback = callback
    
    def pause(self):
        """暂停处理"""
        self.is_paused = True
    
    def resume(self):
        """恢复处理"""
        self.is_paused = False
    
    def stop(self):
        """停止处理"""
        self.is_processing = False
        self._stop_event.set()
    
    def reset(self):
        """重置处理器"""
        # 允许在 stop() 之后再次启动
        self._stop_event.clear()
        self._pause_event.clear()
        self.is_processing = False
        self.is_paused = False

        self.tracker.reset()
        self.event_engine.reset()
        self.analyzer.reset()
        self.frame_count = 0
        self.fps = 0
        self.start_time = None
        self._frame_skip_counter = 0
        self._last_output_frame = None
        logger.info("VideoProcessor reset")

    def set_frame_skip(self, skip: int):
        """设置跳帧数

        Args:
            skip: 跳帧数，每隔skip帧处理一次（如skip=2表示每3帧处理1帧）
        """
        self.frame_skip = max(0, skip)
        logger.info(f"Frame skip set to: {self.frame_skip}")


def create_processor(
    detector: Optional[VehicleDetector] = None,
    tracker: Optional[ByteTracker] = None,
    video_source_id: int = 1
) -> VideoProcessor:
    """创建视频处理器的工厂函数"""
    detector = detector or VehicleDetector()
    tracker = tracker or ByteTracker()
    
    return VideoProcessor(
        detector=detector,
        tracker=tracker,
        video_source_id=video_source_id
    )
