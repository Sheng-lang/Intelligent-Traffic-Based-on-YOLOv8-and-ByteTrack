# MySQL数据库操作模块
"""MySQL数据库操作模块"""
import json
import time
from datetime import datetime
from typing import List, Dict, Optional, Any
from contextlib import contextmanager

try:
    import pymysql
    import pymysql.cursors
    PYMYSQl_AVAILABLE = True
except ImportError:
    PYMYSQl_AVAILABLE = False

try:
    from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, JSON, TIMESTAMP
    from sqlalchemy.ext.declarative import declarative_base
    from sqlalchemy.orm import sessionmaker, Session
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False

from ..config.database import DB_CONFIG, ALL_TABLES
from ..utils.logger import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self, config: Optional[Dict] = None):
        """初始化数据库连接
        
        Args:
            config: 数据库配置
        """
        self.config = config or DB_CONFIG
        self.engine = None
        self.Session = None
        self._connected = False
        
        if PYMYSQl_AVAILABLE:
            self._init_sqlalchemy()
    
    def _init_sqlalchemy(self):
        """初始化SQLAlchemy"""
        try:
            connection_string = (
                f"mysql+pymysql://{self.config['user']}:{self.config['password']}"
                f"@{self.config['host']}:{self.config['port']}/{self.config['database']}"
                f"?charset={self.config['charset']}"
            )
            
            self.engine = create_engine(
                connection_string,
                pool_size=self.config.get('pool_size', 10),
                pool_recycle=self.config.get('pool_recycle', 3600),
                echo=self.config.get('echo', False)
            )
            
            self.Session = sessionmaker(bind=self.engine)
            logger.info("Database engine initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize database engine: {e}")
    
    def connect(self) -> bool:
        """建立数据库连接"""
        if not PYMYSQl_AVAILABLE:
            logger.warning("PyMySQL not available, using direct connection")
            return False
        
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset'],
                cursorclass=pymysql.cursors.DictCursor
            )
            connection.close()
            self._connected = True
            logger.info("Database connection established")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            self._connected = False
            return False
    
    def create_tables(self) -> bool:
        """创建数据库表

        Returns:
            True 表示创建成功或已存在；False 表示失败/不可用
        """
        if not PYMYSQl_AVAILABLE:
            logger.warning("PyMySQL not available, cannot create tables")
            return False
        
        connection = None
        try:
            # 先连接到MySQL服务器（不指定数据库）
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                # 创建数据库
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self.config['database']}")
                cursor.execute(f"USE {self.config['database']}")
                
                # 创建表
                for table_sql in ALL_TABLES:
                    cursor.execute(table_sql)
            
            connection.commit()
            logger.info("Database tables created successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create tables: {e}")
            return False
            
        finally:
            if connection:
                connection.close()
    
    @contextmanager
    def get_session(self) -> Session:
        """获取数据库会话上下文"""
        if not self.Session:
            raise RuntimeError("Database session not initialized")
        
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()
    
    def insert_detection(self, data: Dict) -> Optional[int]:
        """插入检测结果"""
        if not PYMYSQl_AVAILABLE:
            return None
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = """
                INSERT INTO detections 
_id, frame_id, timestamp, object                (video_source_id, class_id, class_name, 
                 confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, area)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                
                cursor.execute(sql, (
                    data.get('video_source_id', 1),
                    data.get('frame_id', 0),
                    data.get('timestamp', datetime.now()),
                    data.get('object_id'),
                    data.get('class_id'),
                    data.get('class_name'),
                    data.get('confidence'),
                    data.get('bbox_x1'),
                    data.get('bbox_y1'),
                    data.get('bbox_x2'),
                    data.get('bbox_y2'),
                    data.get('area')
                ))
                
                connection.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Failed to insert detection: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return None
    
    def insert_track(self, data: Dict) -> Optional[int]:
        """插入轨迹数据"""
        if not PYMYSQl_AVAILABLE:
            return None
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = """
                INSERT INTO tracks 
                (video_source_id, track_id, object_class, center_x, center_y, 
                 velocity_x, velocity_y, timestamp, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                
                cursor.execute(sql, (
                    data.get('video_source_id', 1),
                    data.get('track_id'),
                    data.get('object_class'),
                    data.get('center_x'),
                    data.get('center_y'),
                    data.get('velocity_x', 0),
                    data.get('velocity_y', 0),
                    data.get('timestamp', datetime.now()),
                    data.get('is_active', 1)
                ))
                
                connection.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Failed to insert track: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return None
    
    def insert_event(self, data: Dict) -> Optional[int]:
        """插入交通事件"""
        if not PYMYSQl_AVAILABLE:
            return None
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = """
                INSERT INTO traffic_events 
                (video_source_id, event_type, severity, description, start_time,
                 end_time, duration, location_x, location_y, involved_tracks, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                
                involved_tracks = json.dumps(data.get('involved_tracks', []))
                
                cursor.execute(sql, (
                    data.get('video_source_id', 1),
                    data.get('event_type'),
                    data.get('severity'),
                    data.get('description'),
                    datetime.fromtimestamp(data.get('start_time', time.time())),
                    datetime.fromtimestamp(data.get('end_time')) if data.get('end_time') else None,
                    data.get('duration'),
                    data.get('location_x', 0),
                    data.get('location_y', 0),
                    involved_tracks,
                    data.get('status', 'active')
                ))
                
                connection.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Failed to insert event: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return None
    
    def insert_situation(self, data: Dict) -> Optional[int]:
        """插入交通态势数据"""
        if not PYMYSQl_AVAILABLE:
            return None
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = """
                INSERT INTO traffic_situations 
                (video_source_id, timestamp, vehicle_count, average_speed, 
                 flow_rate, congestion_level, lane_stats)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """
                
                lane_stats = json.dumps(data.get('lane_stats', {}))
                
                cursor.execute(sql, (
                    data.get('video_source_id', 1),
                    datetime.fromtimestamp(data.get('timestamp', time.time())),
                    data.get('vehicle_count', 0),
                    data.get('average_speed', 0),
                    data.get('flow_rate', 0),
                    data.get('congestion_level', '畅通'),
                    lane_stats
                ))
                
                connection.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Failed to insert situation: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return None
    
    def insert_alarm(self, data: Dict) -> Optional[int]:
        """插入告警记录"""
        if not PYMYSQl_AVAILABLE:
            return None
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = """
                INSERT INTO alarms 
                (video_source_id, alarm_type, level, message)
                VALUES (%s, %s, %s, %s)
                """
                
                cursor.execute(sql, (
                    data.get('video_source_id', 1),
                    data.get('alarm_type'),
                    data.get('level'),
                    data.get('message')
                ))
                
                connection.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Failed to insert alarm: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return None
    
    def get_events(self, video_source_id: Optional[int] = None, 
                   event_type: Optional[str] = None,
                   limit: int = 100) -> List[Dict]:
        """查询事件记录"""
        if not PYMYSQl_AVAILABLE:
            return []
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = "SELECT * FROM traffic_events WHERE 1=1"
                params = []
                
                if video_source_id:
                    sql += " AND video_source_id = %s"
                    params.append(video_source_id)
                
                if event_type:
                    sql += " AND event_type = %s"
                    params.append(event_type)
                
                sql += " ORDER BY start_time DESC LIMIT %s"
                params.append(limit)
                
                cursor.execute(sql, params)
                results = cursor.fetchall()
                
                return [dict(row) for row in results]
                
        except Exception as e:
            logger.error(f"Failed to get events: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return []
    
    def get_situations(self, video_source_id: int = 1,
                       start_time: Optional[datetime] = None,
                       end_time: Optional[datetime] = None,
                       limit: int = 100) -> List[Dict]:
        """查询态势数据"""
        if not PYMYSQl_AVAILABLE:
            return []
        
        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )
            
            with connection.cursor() as cursor:
                sql = "SELECT * FROM traffic_situations WHERE video_source_id = %s"
                params = [video_source_id]
                
                if start_time:
                    sql += " AND timestamp >= %s"
                    params.append(start_time)
                
                if end_time:
                    sql += " AND timestamp <= %s"
                    params.append(end_time)
                
                sql += " ORDER BY timestamp DESC LIMIT %s"
                params.append(limit)
                
                cursor.execute(sql, params)
                results = cursor.fetchall()
                
                return [dict(row) for row in results]
                
        except Exception as e:
            logger.error(f"Failed to get situations: {e}")
            
        finally:
            if connection:
                connection.close()
        
        return []

    def get_users(self) -> List[Dict]:
        """获取所有用户"""
        if not PYMYSQl_AVAILABLE:
            return []

        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )

            with connection.cursor() as cursor:
                sql = "SELECT id, username, password_hash, role, email, created_at, last_login FROM users"
                cursor.execute(sql)
                results = cursor.fetchall()

                users = []
                for row in results:
                    users.append({
                        'id': row[0],
                        'username': row[1],
                        'password_hash': row[2],
                        'role': row[3],
                        'email': row[4] if row[4] else '',
                        'created_at': row[5] if row[5] else '',
                        'last_login': row[6] if row[6] else ''
                    })
                return users

        except Exception as e:
            logger.error(f"Failed to get users: {e}")

        finally:
            if connection:
                connection.close()

        return []

    def save_user(self, username: str, password_hash: str, role: str = 'user', email: str = '') -> bool:
        """保存用户到数据库"""
        if not PYMYSQl_AVAILABLE:
            return False

        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )

            with connection.cursor() as cursor:
                sql = """
                INSERT INTO users (username, password_hash, role, email)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    password_hash = VALUES(password_hash),
                    role = VALUES(role),
                    email = VALUES(email)
                """
                cursor.execute(sql, (username, password_hash, role, email))
                connection.commit()
                return True

        except Exception as e:
            logger.error(f"Failed to save user: {e}")

        finally:
            if connection:
                connection.close()

        return False

    def delete_user(self, username: str) -> bool:
        """从数据库删除用户"""
        if not PYMYSQl_AVAILABLE:
            return False

        connection = None
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config['charset']
            )

            with connection.cursor() as cursor:
                sql = "DELETE FROM users WHERE username = %s AND id != 1"
                cursor.execute(sql, (username,))
                connection.commit()
                return cursor.rowcount > 0

        except Exception as e:
            logger.error(f"Failed to delete user: {e}")

        finally:
            if connection:
                connection.close()

        return False

    def close(self):
        """关闭连接"""
        if self.engine:
            self.engine.dispose()
            logger.info("Database connection closed")


def create_database_manager(config: Optional[Dict] = None) -> DatabaseManager:
    """创建数据库管理器的工厂函数"""
    return DatabaseManager(config)
