# YOLOv8 车辆检测器
"""基于YOLOv8的车辆检测模块"""
import time
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import cv2

try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except ImportError:
    ULTRALYTICS_AVAILABLE = False

from ..config import YOLO_CONFIG
from ..utils.logger import get_logger

logger = get_logger(__name__)


class DetectionResult:
    """检测结果数据类"""
    def __init__(self, bbox: np.ndarray, confidence: float, class_id: int, class_name: str):
        self.bbox = bbox  # [x1, y1, x2, y2]
        self.confidence = confidence
        self.class_id = class_id
        self.class_name = class_name
        self.area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
        self.center = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    
    def to_dict(self) -> Dict:
        return {
            'bbox': self.bbox.tolist(),
            'confidence': float(self.confidence),
            'class_id': int(self.class_id),
            'class_name': self.class_name,
            'area': float(self.area),
            'center': [float(x) for x in self.center]
        }


class VehicleDetector:
    """YOLOv8车辆检测器"""
    
    # COCO数据集车辆相关类别
    VEHICLE_CLASSES = {
        2: 'car',
        3: 'motorcycle', 
        5: 'bus',
        7: 'truck',
    }
    
    def __init__(self, config: Optional[Dict] = None):
        """初始化检测器
        
        Args:
            config: 配置字典，如果为None则使用默认配置
        """
        self.config = config or YOLO_CONFIG
        self.model = None
        self.device = self.config.get('device', 'cuda')
        self.conf_threshold = self.config.get('confidence_threshold', 0.5)
        self.iou_threshold = self.config.get('iou_threshold', 0.45)
        self.img_size = self.config.get('img_size', 640)
        self.half = self.config.get('half', False)
        
        self._load_model()
        logger.info(f"VehicleDetector initialized on device: {self.device}, confidence: {self.conf_threshold}")
    
    def _load_model(self):
        """加载YOLOv8模型"""
        if not ULTRALYTICS_AVAILABLE:
            raise ImportError("ultralytics package is not installed. Install it with: pip install ultralytics")

        model_path = self.config.get('model_path')

        # 如果模型文件不存在，使用预训练模型
        if model_path and Path(model_path).exists():
            logger.info(f"Loading model from: {model_path}")
            self.model = YOLO(str(model_path))
        else:
            # 使用预训练的yolov8n模型（nano版本，速度快）
            logger.info("Using pretrained YOLOv8n model")
            self.model = YOLO('yolov8n.pt')

        # 自动检测设备
        device_config = self.config.get('device', 'auto')
        if device_config == 'auto':
            try:
                import torch
                if torch.cuda.is_available():
                    self.device = 'cuda'
                    self.model.to('cuda')
                    # 启用FP16加速（如果配置允许）
                    if self.half:
                        try:
                            self.model.half()
                            logger.info("FP16 acceleration enabled")
                        except Exception as fp16_err:
                            logger.warning(f"FP16 not supported, falling back: {fp16_err}")
                            self.half = False
                    logger.info("CUDA available, using GPU")
                else:
                    self.device = 'cpu'
                    self.half = False  # CPU不支持half
                    logger.info("Using CPU (no GPU available)")
            except Exception as e:
                self.device = 'cpu'
                self.half = False
                logger.warning(f"Failed to detect GPU, using CPU: {e}")
        elif device_config == 'cuda':
            try:
                import torch
                if torch.cuda.is_available():
                    self.model.to('cuda')
                    self.device = 'cuda'
                    logger.info("Model loaded on CUDA")
                else:
                    self.device = 'cpu'
                    logger.warning("CUDA requested but not available, using CPU")
            except Exception as e:
                self.device = 'cpu'
                logger.warning(f"Failed to use CUDA, using CPU: {e}")
        else:
            self.device = 'cpu'
            logger.info(f"Using device: {self.device}")
    
    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """对单帧图像进行检测
        
        Args:
            frame: 输入图像 (H, W, C) BGR格式
            
        Returns:
            检测结果列表
        """
        if frame is None or frame.size == 0:
            return []
        
        # 记录处理时间
        start_time = time.time()
        
        # 执行推理
        results = self.model(
            frame,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            imgsz=self.img_size,
            device=self.device,
            half=self.half,
            verbose=False
        )
        
        detections = []
        
        if results and len(results) > 0:
            result = results[0]
            
            # 获取检测框
            if result.boxes is not None and len(result.boxes) > 0:
                boxes = result.boxes.xyxy.cpu().numpy()
                confidences = result.boxes.conf.cpu().numpy()
                class_ids = result.boxes.cls.cpu().numpy()
                
                for box, conf, cls_id in zip(boxes, confidences, class_ids):
                    cls_id = int(cls_id)
                    
                    # 只保留车辆相关类别
                    if cls_id in self.VEHICLE_CLASSES:
                        class_name = self.VEHICLE_CLASSES[cls_id]
                        detection = DetectionResult(
                            bbox=box,
                            confidence=conf,
                            class_id=cls_id,
                            class_name=class_name
                        )
                        detections.append(detection)
        
        # 记录处理时间
        process_time = time.time() - start_time
        if len(detections) > 0:
            logger.debug(f"Detected {len(detections)} vehicles in {process_time:.3f}s")
        
        return detections
    
    def detect_batch(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """批量检测
        
        Args:
            frames: 图像列表
            
        Returns:
            检测结果列表的列表
        """
        if not frames:
            return []
        
        results = self.model(
            frames,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            imgsz=self.img_size,
            device=self.device,
            verbose=False
        )
        
        all_detections = []
        
        for result in results:
            detections = []
            if result.boxes is not None and len(result.boxes) > 0:
                boxes = result.boxes.xyxy.cpu().numpy()
                confidences = result.boxes.conf.cpu().numpy()
                class_ids = result.boxes.cls.cpu().numpy()
                
                for box, conf, cls_id in zip(boxes, confidences, class_ids):
                    cls_id = int(cls_id)
                    if cls_id in self.VEHICLE_CLASSES:
                        class_name = self.VEHICLE_CLASSES[cls_id]
                        detection = DetectionResult(
                            bbox=box,
                            confidence=conf,
                            class_id=cls_id,
                            class_name=class_name
                        )
                        detections.append(detection)
            
            all_detections.append(detections)
        
        return all_detections
    
    def draw_detections(self, frame: np.ndarray, detections: List[DetectionResult]) -> np.ndarray:
        """在图像上绘制检测结果
        
        Args:
            frame: 输入图像
            detections: 检测结果列表
            
        Returns:
            绘制了检测框的图像
        """
        output = frame.copy()
        
        colors = {
            'car': (0, 255, 0),       # 绿色
            'truck': (255, 0, 0),     # 蓝色
            'bus': (0, 165, 255),     # 橙色
            'motorcycle': (255, 0, 255),  # 紫色
        }
        
        for det in detections:
            bbox = det.bbox.astype(int)
            color = colors.get(det.class_name, (0, 255, 0))
            
            # 绘制边界框
            cv2.rectangle(output, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)
            
            # 绘制标签
            label = f"{det.class_name} {det.confidence:.2f}"
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.rectangle(output, 
                         (bbox[0], bbox[1] - label_size[1] - 7),
                         (bbox[0] + label_size[0] + 4, bbox[1]), 
                         color, -1)
            cv2.putText(output, label, (bbox[0], bbox[1] - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        return output
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            'model_path': str(self.config.get('model_path', 'yolov8n.pt')),
            'device': self.device,
            'conf_threshold': self.conf_threshold,
            'iou_threshold': self.iou_threshold,
            'img_size': self.img_size,
        }
    
    def set_confidence_threshold(self, threshold: float):
        """设置置信度阈值"""
        self.conf_threshold = threshold
    
    def set_iou_threshold(self, threshold: float):
        """设置IOU阈值"""
        self.iou_threshold = threshold


def create_detector(config: Optional[Dict] = None) -> VehicleDetector:
    """创建检测器的工厂函数"""
    return VehicleDetector(config)
