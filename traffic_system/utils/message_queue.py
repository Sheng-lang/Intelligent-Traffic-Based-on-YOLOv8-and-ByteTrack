# 消息队列模块
"""基于RabbitMQ的消息队列模块"""
import json
import time
from typing import Any, Dict, Optional, Callable
import threading

try:
    import pika
    PIKA_AVAILABLE = True
except ImportError:
    PIKA_AVAILABLE = False

from ..config import MQ_CONFIG
from ..utils.logger import get_logger

logger = get_logger(__name__)


class MessageQueue:
    """消息队列类"""
    
    def __init__(self, config: Optional[Dict] = None):
        """初始化消息队列
        
        Args:
            config: 配置字典
        """
        self.config = config or MQ_CONFIG
        self.connection = None
        self.channel = None
        self.host = self.config.get('host', 'localhost')
        self.port = self.config.get('port', 5672)
        self.username = self.config.get('username', 'guest')
        self.password = self.config.get('password', 'guest')
        self.queue_name = self.config.get('queue_name', 'traffic_data')
        self.exchange = self.config.get('exchange', 'traffic_exchange')
        
        self._connected = False
        self._lock = threading.Lock()
    
    def connect(self):
        """建立连接"""
        if self._connected and self.connection and self.connection.is_open:
            return
        
        try:
            credentials = pika.PlainCredentials(self.username, self.password)
            parameters = pika.ConnectionParameters(
                host=self.host,
                port=self.port,
                credentials=credentials,
                heartbeat=600
            )
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            # 声明交换机
            self.channel.exchange_declare(
                exchange=self.exchange,
                exchange_type='topic',
                durable=True
            )
            
            # 声明队列
            self.channel.queue_declare(queue=self.queue_name, durable=True)
            
            # 绑定队列到交换机
            self.channel.queue_bind(
                queue=self.queue_name,
                exchange=self.exchange,
                routing_key='traffic.*'
            )
            
            self._connected = True
            logger.info(f"Connected to RabbitMQ at {self.host}:{self.port}")
            
        except Exception as e:
            logger.error(f"Failed to connect to RabbitMQ: {e}")
            self._connected = False
    
    def publish(self, routing_key: str, message: Dict[str, Any]):
        """发布消息
        
        Args:
            routing_key: 路由键
            message: 消息内容
        """
        if not self._connected:
            self.connect()
        
        with self._lock:
            try:
                self.channel.basic_publish(
                    exchange=self.exchange,
                    routing_key=routing_key,
                    body=json.dumps(message, ensure_ascii=False),
                    properties=pika.BasicProperties(
                        delivery_mode=2,  # 持久化
                        content_type='application/json'
                    )
                )
                logger.debug(f"Published message to {routing_key}")
                
            except Exception as e:
                logger.error(f"Failed to publish message: {e}")
                self._connected = False
    
    def subscribe(self, callback: Callable[[str, Dict], None], routing_keys: Optional[list] = None):
        """订阅消息
        
        Args:
            callback: 回调函数，接收(routing_key, message)
            routing_keys: 路由键列表
        """
        if not self._connected:
            self.connect()
        
        routing_keys = routing_keys or ['traffic.*']
        
        def on_message(channel, method, properties, body):
            try:
                message = json.loads(body)
                routing_key = method.routing_key
                callback(routing_key, message)
                channel.basic_ack(delivery_tag=method.delivery_tag)
                
            except Exception as e:
                logger.error(f"Error processing message: {e}")
                channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        
        for routing_key in routing_keys:
            self.channel.queue_bind(
                queue=self.queue_name,
                exchange=self.exchange,
                routing_key=routing_key
            )
        
        self.channel.basic_qos(prefetch_count=10)
        self.channel.basic_consume(
            queue=self.queue_name,
            on_message_callback=on_message
        )
        
        logger.info(f"Subscribed to routing keys: {routing_keys}")
        
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            self.channel.stop_consuming()
    
    def close(self):
        """关闭连接"""
        if self.connection and self.connection.is_open:
            self.connection.close()
            self._connected = False
            logger.info("Closed RabbitMQ connection")


class SimpleMessageQueue:
    """简单的内存消息队列（用于测试或无RabbitMQ环境）"""
    
    def __init__(self):
        self._queue = []
        self._subscribers = []
        self._running = False
        self._lock = threading.Lock()
    
    def publish(self, topic: str, message: Dict[str, Any]):
        """发布消息"""
        with self._lock:
            self._queue.append({
                'topic': topic,
                'message': message,
                'timestamp': time.time()
            })
    
    def subscribe(self, callback: Callable[[str, Dict], None]):
        """订阅消息"""
        self._subscribers.append(callback)
    
    def start(self):
        """启动消费者"""
        self._running = True
        thread = threading.Thread(target=self._consume, daemon=True)
        thread.start()
    
    def _consume(self):
        """消费消息"""
        while self._running:
            with self._lock:
                if self._queue:
                    item = self._queue.pop(0)
                    for callback in self._subscribers:
                        try:
                            callback(item['topic'], item['message'])
                        except Exception as e:
                            logger.error(f"Error in subscriber: {e}")
                else:
                    time.sleep(0.01)
    
    def stop(self):
        """停止消费"""
        self._running = False


def create_message_queue(use_rabbitmq: bool = True) -> MessageQueue:
    """创建消息队列实例"""
    if use_rabbitmq and PIKA_AVAILABLE:
        return MessageQueue()
    else:
        logger.warning("RabbitMQ not available, using SimpleMessageQueue")
        return SimpleMessageQueue()
