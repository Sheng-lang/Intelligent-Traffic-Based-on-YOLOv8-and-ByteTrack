# 智能交通分析平台

基于YOLOv8与ByteTrack的智能交通分析平台，实现车辆检测、跟踪、交通事件识别等功能。

## 环境要求

- Python 3.8+
- CUDA 11.8+ (GPU支持)
- MySQL 8.0+

## 安装依赖

```bash
pip install -r requirements.txt
```

## 项目结构

```
traffic_system/
├── config/                 # 配置文件
│   ├── __init__.py
│   ├── config.py          # 系统配置
│   └── database.py        # 数据库配置
├── models/                # 模型模块
│   ├── __init__.py
│   ├── detector.py        # YOLOv8检测器
│   └── tracker.py         # ByteTrack跟踪器
├── core/                  # 核心处理模块
│   ├── __init__.py
│   ├── video_processor.py # 视频流处理
│   ├── event_recognition.py # 交通事件识别
│   └── traffic_analyzer.py  # 交通态势分析
├── data/                  # 数据管理
│   ├── __init__.py
│   ├── database.py        # MySQL数据库操作
│   └── storage.py         # 数据存储
├── api/                   # API接口
│   ├── __init__.py
│   ├── routes.py          # 路由定义
│   └── services.py        # 服务接口
├── web/                   # Web前端
│   ├── app.py            # Flask应用
│   ├── static/           # 静态资源
│   └── templates/        # HTML模板
├── utils/                 # 工具模块
│   ├── __init__.py
│   ├── logger.py         # 日志工具
│   └── message_queue.py  # 消息队列
├── main.py               # 主程序入口
└── requirements.txt      # 依赖列表
```

## 功能模块

### 1. 感知与理解模块
- 视频流接入与解码
- YOLOv8车辆检测
- ByteTrack多目标跟踪
- 交通事件智能识别

### 2. 决策与控制模块
- 多源数据融合
- 交通态势分析
- 实时告警机制

### 3. 数据管理与服务
- MySQL关系型数据库
- 元数据管理
- 统一数据服务接口

### 4. 人机交互与可视化
- 实时监控看板
- 交通态势可视化
- 系统管理功能

## 使用方法

1. 配置数据库连接
2. 启动消息队列服务
3. 运行主程序: `python main.py`
4. 访问Web界面: `http://localhost:5000`

## 配置说明

在 `config/config.py` 中修改:
- 模型路径
- 视频源配置
- 告警阈值
- 数据库连接信息
