# Flask Web应用
"""Flask Web应用主文件"""
import os
import json
import time
from flask import Flask, render_template, jsonify, request, Response, send_from_directory, redirect, url_for, flash
from flask_socketio import SocketIO, emit
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from threading import Thread
import queue
import cv2
import numpy as np
from pathlib import Path

# 添加项目根目录到路径
import sys
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from traffic_system.config import WEB_CONFIG
from traffic_system.models import VehicleDetector, ByteTracker
from traffic_system.core import VideoProcessor, EventRecognitionEngine, TrafficAnalyzer
from traffic_system.data import DatabaseManager
from traffic_system.utils import get_logger

# 配置Flask
app = Flask(__name__)
app.config['SECRET_KEY'] = WEB_CONFIG.get('secret_key', 'traffic-system-secret')
app.config['UPLOAD_FOLDER'] = str(WEB_CONFIG.get('upload_folder', project_root / 'uploads'))
app.config['MAX_CONTENT_LENGTH'] = WEB_CONFIG.get('max_content_length', 500 * 1024 * 1024)

# 初始化Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# 初始化SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 初始化日志
logger = get_logger(__name__)

# 全局变量
detector = None
tracker = None
processor = None
db_manager = None
current_frame = None
frame_lock = None  # 帧锁，在init_system中初始化
frame_queue = queue.Queue(maxsize=10)
processing_thread = None
is_processing = False

# 用户类 (Flask-Login需要)
class User(UserMixin):
    def __init__(self, id, username, role='user'):
        self.id = id
        self.username = username
        self.role = role
    
    def is_admin(self):
        return self.role == 'admin'

# 用户数据缓存
users = {}
user_ids = {}

@login_manager.user_loader
def load_user(user_id):
    return user_ids.get(int(user_id))

# 确保上传目录存在
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def init_system():
    """初始化系统组件"""
    global detector, tracker, processor, db_manager, frame_lock
    
    # 初始化帧锁
    import threading
    frame_lock = threading.Lock()
    
    try:
        # 初始化检测器
        detector = VehicleDetector()
        logger.info("Detector initialized")
        
        # 初始化跟踪器
        tracker = ByteTracker()
        logger.info("Tracker initialized")
        
        # 初始化事件引擎
        event_engine = EventRecognitionEngine()
        
        # 初始化态势分析器
        analyzer = TrafficAnalyzer()
        
        # 初始化视频处理器
        processor = VideoProcessor(
            detector=detector,
            tracker=tracker,
            event_engine=event_engine,
            analyzer=analyzer
        )
        
        # 设置回调
        processor.set_event_callback(on_event_detected)
        processor.set_situation_callback(on_situation_updated)
        processor.set_frame_callback(on_frame_updated)
        
        logger.info("VideoProcessor initialized")
        
        # 初始化数据库
        try:
            db_manager = DatabaseManager()
            tables_ok = db_manager.create_tables()
            connected_ok = db_manager.connect() if tables_ok else False
            if not connected_ok:
                logger.warning("Database not available, disabling DB writes")
                db_manager = None
            else:
                logger.info("Database initialized")
        except Exception as e:
            logger.warning(f"Database initialization failed: {e}")
            db_manager = None

        # 加载用户数据
        load_users()

        return True
        
    except Exception as e:
        logger.error(f"System initialization failed: {e}")
        return False


def on_event_detected(events):
    """事件检测回调"""
    for event in events:
        if event.is_active:
            # 发送事件到Web前端
            socketio.emit('traffic_event', event.to_dict())
            
            # 保存到数据库
            if db_manager:
                db_manager.insert_event(event.to_dict())
            
            logger.info(f"Event detected: {event.event_type.value}")


def on_situation_updated(situation):
    """态势更新回调"""
    logger.info(f"Situation updated: vehicles={situation.vehicle_count}, speed={situation.average_speed}, flow={situation.flow_rate}")
    try:
        socketio.emit('traffic_situation', situation.to_dict())
        logger.info(f"Socket emit success: {situation.to_dict()}")
    except Exception as e:
        logger.error(f"Socket emit error: {e}")
    
    # 保存到数据库
    if db_manager:
        db_manager.insert_situation(situation.to_dict())


def on_frame_updated(frame):
    """视频帧更新回调，用于Web端实时显示"""
    global current_frame, frame_lock
    if frame_lock:
        with frame_lock:
            current_frame = frame
    else:
        current_frame = frame


# ==================== 用户认证 ====================

def load_users():
    """从数据库加载用户数据"""
    global users, user_ids
    if db_manager:
        try:
            # 优先尝试从数据库获取用户
            db_users = db_manager.get_users()
            if db_users:
                for u in db_users:
                    user = User(id=u['id'], username=u['username'], role=u['role'])
                    users[u['username']] = {'password': u['password_hash'], 'user': user}
                    user_ids[u['id']] = user
                logger.info(f"Loaded {len(users)} users from database")
                return
            # 如果数据库为空，创建默认管理员
            create_default_admin()
        except Exception as e:
            logger.warning(f"Failed to load users from database: {e}")
            create_default_admin()
    else:
        create_default_admin()


def create_default_admin():
    """创建默认管理员账户"""
    global users, user_ids
    admin_user = User(id=1, username='admin', role='admin')
    admin_password = generate_password_hash('admin123')
    users['admin'] = {'password': admin_password, 'user': admin_user}
    user_ids[1] = admin_user

    # 保存到数据库
    if db_manager:
        try:
            db_manager.save_user('admin', admin_password, 'admin', '')
            logger.info("Saved admin user to database")
        except Exception as e:
            logger.warning(f"Failed to save admin user: {e}")

    logger.info("Created default admin user: admin / admin123")


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        user_data = users.get(username)
        if user_data and check_password_hash(user_data['password'], password):
            login_user(user_data['user'])
            flash('登录成功！', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('用户名或密码错误', 'error')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if username in users:
            flash('用户名已存在', 'error')
        else:
            user_id = len(user_ids) + 1
            new_user = User(id=user_id, username=username, role='user')
            password_hash = generate_password_hash(password)
            users[username] = {'password': password_hash, 'user': new_user}
            user_ids[user_id] = new_user

            # 保存到数据库
            if db_manager:
                try:
                    db_manager.save_user(username, password_hash, 'user', '')
                except Exception as e:
                    logger.warning(f"Failed to save user: {e}")

            flash('注册成功，请登录', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')


def admin_required(f):
    """管理员权限装饰器"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login', next=request.url))
        if not current_user.is_admin():
            flash('需要管理员权限', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


# ==================== 路由定义 ====================

@app.route('/')
@login_required
def index():
    """主页"""
    return render_template('index.html')


@app.route('/tech_stack')
@login_required
def tech_stack():
    """技术栈说明页面"""
    return render_template('tech_stack.html')


@app.route('/monitor')
@login_required
def monitor():
    """监控页面 - 重定向到主页"""
    return render_template('index.html', _anchor='monitor')


@app.route('/statistics')
@login_required
def statistics():
    """统计页面 - 重定向到主页"""
    return render_template('index.html', _anchor='statistics')


@app.route('/events')
@login_required
def events():
    """事件页面 - 重定向到主页"""
    return render_template('index.html', _anchor='events')


@app.route('/settings')
@login_required
def settings():
    """设置页面 - 重定向到主页"""
    return render_template('index.html', _anchor='settings')


@app.route('/admin')
@login_required
@admin_required
def admin():
    """管理员页面 - 重定向到主页"""
    return render_template('index.html', _anchor='admin')


# ==================== 管理员API ====================

@app.route('/api/admin/users')
@login_required
@admin_required
def get_admin_users():
    """获取所有用户列表"""
    global users
    user_list = []
    for username, data in users.items():
        user_list.append({
            'id': data['user'].id,
            'username': data['user'].username,
            'role': data['user'].role,
            'email': '',
            'created_at': '',
            'last_login': ''
        })
    return jsonify({'users': user_list})


@app.route('/api/admin/delete_user', methods=['POST'])
@login_required
@admin_required
def delete_user():
    """删除用户"""
    global users, user_ids
    data = request.get_json()
    user_id = data.get('user_id')

    if user_id == 1:
        return jsonify({'success': False, 'error': '不能删除管理员'})

    user = user_ids.get(user_id)
    if user:
        username = user.username

        # 从内存中删除
        del users[username]
        del user_ids[user_id]

        # 从数据库中删除
        if db_manager:
            try:
                db_manager.delete_user(username)
            except Exception as e:
                logger.warning(f"Failed to delete user from database: {e}")

        return jsonify({'success': True})
    return jsonify({'success': False, 'error': '用户不存在'})


# ==================== API接口 ====================

@app.route('/api/status')
@login_required
def get_status():
    """获取系统状态"""
    global is_processing, processor
    
    status = {
        'initialized': detector is not None,
        'processing': is_processing,
        'fps': processor.fps if processor else 0,
        'frame_count': processor.frame_count if processor else 0
    }
    
    if processor:
        stats = processor.tracker.get_tracking_stats()
        status.update(stats)
    
    return jsonify(status)


@app.route('/api/upload_video', methods=['POST'])
@login_required
def upload_video():
    """上传视频"""
    if 'video' not in request.files:
        return jsonify({'error': 'No video file provided'}), 400
    
    video_file = request.files['video']
    if video_file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    
    filename = secure_filename(video_file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    video_file.save(filepath)
    
    return jsonify({
        'success': True,
        'filepath': filepath,
        'filename': filename,
        'url': f"/uploads/{filename}"
    })


@app.route('/api/upload_image', methods=['POST'])
@login_required
def upload_image():
    """上传图片进行检测"""
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    image_file = request.files['image']
    if image_file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    
    # 支持的图片格式
    allowed_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
    ext = os.path.splitext(image_file.filename)[1].lower()
    
    if ext not in allowed_extensions:
        return jsonify({'error': f'Unsupported image format. Allowed: {allowed_extensions}'}), 400
    
    filename = secure_filename(image_file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    image_file.save(filepath)
    
    return jsonify({
        'success': True,
        'filepath': filepath,
        'filename': filename
    })


@app.route('/api/detect_image', methods=['POST'])
@login_required
def detect_image():
    """对图片进行检测"""
    global detector
    
    if detector is None:
        return jsonify({'error': 'Detector not initialized'}), 500
    
    # 支持从文件路径或base64读取
    data = request.get_json()
    image_path = data.get('image_path')
    image_base64 = data.get('image_base64')
    
    if not image_path and not image_base64:
        return jsonify({'error': 'No image provided'}), 400
    
    try:
        import base64
        import numpy as np
        
        if image_base64:
            # 从base64解码图片
            img_bytes = base64.b64decode(image_base64)
            nparr = np.frombuffer(img_bytes, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        else:
            # 从文件路径读取图片
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_path) if not os.path.isabs(image_path) else image_path
            image = cv2.imread(image_path)
        
        if image is None:
            return jsonify({'error': 'Failed to decode image'}), 400
        
        # 执行检测
        detections = detector.detect(image)
        
        # 绘制检测结果
        output_image = detector.draw_detections(image, detections)
        
        # 编码结果图片为base64
        _, buffer = cv2.imencode('.jpg', output_image)
        output_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # 统计各类别数量
        class_counts = {}
        for det in detections:
            class_counts[det.class_name] = class_counts.get(det.class_name, 0) + 1
        
        result = {
            'success': True,
            'detections': [det.to_dict() for det in detections],
            'detection_count': len(detections),
            'class_counts': class_counts,
            'output_image': output_base64,
            'image_shape': image.shape
        }
        
        # 保存检测结果图片
        if image_path and os.path.exists(image_path):
            result_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'results')
            os.makedirs(result_dir, exist_ok=True)
            result_filename = f"result_{os.path.basename(image_path)}"
            result_path = os.path.join(result_dir, result_filename)
            cv2.imwrite(result_path, output_image)
            result['result_path'] = f"/uploads/results/{result_filename}"
        
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"Image detection error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/detect_image_upload', methods=['POST'])
@login_required
def detect_image_upload():
    """上传图片并直接进行检测（一步完成）"""
    global detector
    
    if detector is None:
        return jsonify({'error': 'Detector not initialized'}), 500
    
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    image_file = request.files['image']
    if image_file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    
    # 支持的图片格式
    allowed_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
    ext = os.path.splitext(image_file.filename)[1].lower()
    
    if ext not in allowed_extensions:
        return jsonify({'error': f'Unsupported image format. Allowed: {allowed_extensions}'}), 400
    
    try:
        import base64
        import numpy as np
        from io import BytesIO
        
        # 读取图片内容
        img_bytes = image_file.read()
        nparr = np.frombuffer(img_bytes, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is None:
            return jsonify({'error': 'Failed to decode image'}), 400
        
        # 执行检测
        detections = detector.detect(image)
        
        # 绘制检测结果
        output_image = detector.draw_detections(image, detections)
        
        # 编码结果图片为base64
        _, buffer = cv2.imencode('.jpg', output_image)
        output_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # 统计各类别数量
        class_counts = {}
        for det in detections:
            class_counts[det.class_name] = class_counts.get(det.class_name, 0) + 1
        
        result = {
            'success': True,
            'filename': image_file.filename,
            'detections': [det.to_dict() for det in detections],
            'detection_count': len(detections),
            'class_counts': class_counts,
            'output_image': output_base64,
            'image_shape': list(image.shape)
        }
        
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"Image detection error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/start_processing', methods=['POST'])
@login_required
def start_processing():
    """开始处理视频"""
    global is_processing, processing_thread
    
    data = request.get_json()
    source = data.get('source', '')
    source_type = data.get('type', 'file')  # file, camera, rtsp
    
    if is_processing:
        return jsonify({'error': 'Already processing'}), 400
    
    is_processing = True
    
    def process_video():
        global is_processing
        try:
            if source_type == 'file':
                processor.process_video(
                    video_path=source,
                    show_preview=False,
                    save_result=False
                )
            elif source_type == 'camera':
                processor.process_video(
                    video_path=0,
                    show_preview=False
                )
        except Exception as e:
            logger.error(f"Processing error: {e}")
        finally:
            is_processing = False
    
    processing_thread = Thread(target=process_video, daemon=True)
    processing_thread.start()
    
    return jsonify({'success': True, 'message': 'Processing started'})


@app.route('/api/stop_processing', methods=['POST'])
@login_required
def stop_processing():
    """停止处理"""
    global is_processing, processor
    
    if processor:
        processor.stop()
    
    is_processing = False
    
    return jsonify({'success': True})


@app.route('/api/reset', methods=['POST'])
@login_required
def reset_system():
    """重置系统"""
    global processor, is_processing
    
    is_processing = False
    
    if processor:
        processor.reset()
    
    return jsonify({'success': True})


@app.route('/api/events')
@login_required
def get_events():
    """获取事件列表"""
    if not db_manager:
        return jsonify({'events': []})
    
    limit = request.args.get('limit', 100, type=int)
    events = db_manager.get_events(limit=limit)
    
    return jsonify({'events': events})


@app.route('/api/situations')
@login_required
def get_situations():
    """获取态势数据"""
    if not db_manager:
        return jsonify({'situations': []})

    limit = request.args.get('limit', 100, type=int)
    situations = db_manager.get_situations(limit=limit)

    return jsonify({'situations': situations})


@app.route('/api/chart_data')
@login_required
def get_chart_data():
    """获取图表数据"""
    # DEMO_MODE_PATCH: 支持演示模式 - 从文件读取预生成的演示数据
    try:
        import json as _json
        from pathlib import Path as _Path
        _demo_file = _Path(__file__).parent / 'demo_data.json'
        if _demo_file.exists():
            with open(_demo_file, 'r', encoding='utf-8') as _f:
                _demo_data = _json.load(_f)
            return jsonify({
                'flow_trend': _demo_data.get('flow_trend', []),
                'vehicle_types': _demo_data.get('vehicle_types', {}),
                'event_types': _demo_data.get('event_types', {}),
                'speed_trend': _demo_data.get('speed_trend', [])
            })
    except Exception:
        pass
    # END DEMO_MODE_PATCH
    
    if not db_manager:
        return jsonify({
            'flow_trend': [],
            'vehicle_types': {},
            'event_types': {},
            'speed_trend': []
        })

    try:
        # 获取最近的态势数据用于趋势图
        situations = db_manager.get_situations(limit=60)

        flow_trend = []
        speed_trend = []
        vehicle_types_total = {}
        event_types_total = {}

        for s in situations:
            if isinstance(s, dict):
                flow_trend.append({
                    'timestamp': str(s.get('timestamp', '')),
                    'flow_rate': s.get('flow_rate', 0),
                    'vehicle_count': s.get('vehicle_count', 0)
                })
                speed_trend.append({
                    'timestamp': str(s.get('timestamp', '')),
                    'avg_speed': s.get('average_speed', 0)
                })
                # 合并车型统计
                vt = s.get('vehicle_types', {})
                for k, v in vt.items():
                    vehicle_types_total[k] = vehicle_types_total.get(k, 0) + v

        # 获取事件统计
        events = db_manager.get_events(limit=1000)
        for e in events:
            if isinstance(e, dict):
                et = e.get('event_type', 'unknown')
                event_types_total[et] = event_types_total.get(et, 0) + 1

        return jsonify({
            'flow_trend': flow_trend[-30:],  # 最近30条
            'vehicle_types': vehicle_types_total,
            'event_types': event_types_total,
            'speed_trend': speed_trend[-30:]
        })

    except Exception as e:
        logger.error(f"Chart data error: {e}")
        return jsonify({
            'flow_trend': [],
            'vehicle_types': {},
            'event_types': {},
            'speed_trend': []
        })


@app.route('/api/realtime_stats')
@login_required
def get_realtime_stats():
    """获取实时统计数据（不依赖数据库）"""
    global processor
    
    # DEMO_MODE_PATCH: 支持演示模式
    try:
        import json as _json
        from pathlib import Path as _Path
        _demo_file = _Path(__file__).parent / 'demo_data.json'
        if _demo_file.exists():
            with open(_demo_file, 'r', encoding='utf-8') as _f:
                _demo_data = _json.load(_f)
            _stats = _demo_data.get('realtime_stats', {})
            if _stats:
                return jsonify(_stats)
    except Exception:
        pass
    # END DEMO_MODE_PATCH

    stats = {
        'total_vehicles': 0,
        'enter_count': 0,
        'total_events': 0,
        'avg_speed': 0,
        'flow_rate': 0,
        'congestion_level': '未知',
        'vehicle_types': {},
        'lane_stats': {},
        'vehicle_count': 0,
        'processing': is_processing,
        'fps': processor.fps if processor and hasattr(processor, 'fps') else 0,
        'video_fps': processor.video_fps if processor and hasattr(processor, 'video_fps') else 0
    }

    if processor:
        if processor.analyzer:
            analyzer = processor.analyzer
            situation = analyzer.get_current_situation()

            if situation:
                stats['vehicle_count'] = situation.vehicle_count
                stats['total_vehicles'] = analyzer.total_vehicles
                stats['enter_count'] = analyzer.enter_count
                stats['avg_speed'] = round(situation.average_speed, 2)
                stats['flow_rate'] = situation.flow_rate
                stats['congestion_level'] = situation.congestion_level
                stats['vehicle_types'] = situation.vehicle_types
                stats['lane_stats'] = situation.lane_stats

        if processor.event_engine:
            event_stats = processor.event_engine.get_event_statistics()
            stats['total_events'] = event_stats.get('total_events', 0)
            stats['active_events'] = event_stats.get('active_events', 0)
            stats['event_types'] = event_stats.get('event_types', {})

    return jsonify(stats)


@app.route('/api/detector/config', methods=['GET', 'POST'])
@login_required
def detector_config():
    """检测器配置"""
    global detector
    
    if request.method == 'GET':
        if detector:
            return jsonify(detector.get_model_info())
        return jsonify({})
    
    if request.method == 'POST':
        data = request.get_json()
        
        if 'confidence' in data and detector:
            detector.set_confidence_threshold(data['confidence'])
        
        if 'iou' in data and detector:
            detector.set_iou_threshold(data['iou'])
        
        return jsonify({'success': True})


# ==================== 视频流接口 ====================

# 视频流配置 - 高清流畅平衡
STREAM_QUALITY = 82  # JPEG 质量 (1-100) - 高清画质
STREAM_MAX_WIDTH = 1280  # 最大宽度 - 高清分辨率
FRAME_CACHE_SIZE = 2  # 帧缓存大小

def resize_frame_if_needed(frame):
    """调整帧大小以提高传输效率"""
    if frame is None:
        return None
    h, w = frame.shape[:2]
    if w > STREAM_MAX_WIDTH:
        scale = STREAM_MAX_WIDTH / w
        new_w = int(w * scale)
        new_h = int(h * scale)
        return cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return frame


def generate_frames():
    """生成视频流 - 线程安全优化版本"""
    global current_frame, processor, frame_lock
    frame_count = 0
    last_frame_time = 0

    while True:
        try:
            # 线程安全地获取当前帧
            frame_to_send = None
            if frame_lock:
                with frame_lock:
                    if current_frame is not None:
                        frame_to_send = current_frame.copy()
            else:
                if current_frame is not None:
                    frame_to_send = current_frame.copy()

            if frame_to_send is not None:
                # 动态获取当前视频的帧率
                target_fps = 20  # 降低目标帧率以提升流畅度
                if processor and hasattr(processor, 'video_fps') and processor.video_fps > 0:
                    target_fps = min(processor.video_fps, 25)

                # 计算帧间隔时间
                frame_interval = 1.0 / target_fps
                current_time = time.time()
                elapsed = current_time - last_frame_time

                # 只有经过足够时间才发送新帧
                if elapsed >= frame_interval:
                    # 调整帧大小
                    resized_frame = resize_frame_if_needed(frame_to_send)

                    # 编码帧为JPEG
                    ret, buffer = cv2.imencode('.jpg', resized_frame,
                        [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n'
                               b'Content-Length: ' + str(len(frame_bytes)).encode() + b'\r\n\r\n' +
                               frame_bytes + b'\r\n')
                        last_frame_time = current_time
                        frame_count += 1
                    # 释放内存
                    del resized_frame
                    del frame_to_send
                else:
                    time.sleep(0.003)
                    del frame_to_send
            else:
                time.sleep(0.03)
        except GeneratorExit:
            # 客户端断开连接
            logger.info("Video stream client disconnected")
            break
        except Exception as e:
            logger.error(f"Frame encoding error: {e}")
            time.sleep(0.05)
            continue


@app.route('/api/video_stream')
@login_required
def video_stream():
    """视频流接口"""
    return Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={
            'X-Accel-Buffering': 'no',  # 禁用nginx缓冲
            'Cache-Control': 'no-cache, no-store, must-revalidate',
            'Pragma': 'no-cache',
            'Expires': '0'
        }
    )


# ==================== 静态文件 ====================

@app.route('/static/<path:filename>')
def serve_static(filename):
    """静态文件服务"""
    return send_from_directory(app.static_folder, filename)


@app.route('/uploads/<path:filename>')
def serve_uploads(filename):
    """上传文件服务"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ==================== 错误处理 ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500


# ==================== 主程序 ====================

def create_app():
    """创建Flask应用"""
    init_system()
    return app


if __name__ == '__main__':
    # 初始化系统
    init_system()
    
    # 启动Flask应用
    host = WEB_CONFIG.get('host', '0.0.0.0')
    port = WEB_CONFIG.get('port', 5000)
    
    logger.info(f"Starting web server on {host}:{port}")
    
    # 关闭debug模式的重载器，避免视频流断连
    socketio.run(
        app,
        host=host,
        port=port,
        debug=False,          # 关闭debug避免watchdog干扰视频流
        allow_unsafe_werkzeug=True,
        use_reloader=False     # 禁用文件监视重载
    )
