# -*- coding: utf-8 -*-
"""
演示数据注入工具 - 为智能交通系统Web页面生成图表数据
运行后Web页面的4个图表区域将显示模拟数据
"""
import os
import sys
import json
import time
import random
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 演示数据存储路径
DEMO_DATA_FILE = project_root / 'traffic_system' / 'web' / 'demo_data.json'


def generate_demo_chart_data():
    """生成演示用的图表数据"""
    
    print("=" * 60)
    print("   智能交通系统 - 演示数据生成器")
    print("=" * 60)
    print()
    
    # 1. 车流量趋势数据 (最近30条)
    print("[1/4] 生成车流量趋势数据...")
    flow_trend = []
    base_time = datetime.now() - timedelta(minutes=30)
    
    # 模拟波动的车流量数据
    for i in range(30):
        t = base_time + timedelta(minutes=i)
        # 基础值 + 正弦波动 + 随机噪声
        base_flow = 45 + 20 * (i / 30)  # 逐渐增加的趋势
        wave = 10 * ((i % 6) - 3) / 3  # 周期性波动
        noise = random.uniform(-5, 5)
        flow = max(15, min(80, base_flow + wave + noise))
        
        vehicle_count = int(flow * random.uniform(0.8, 1.2))
        
        flow_trend.append({
            'timestamp': t.strftime('%Y-%m-%d %H:%M:%S'),
            'flow_rate': round(flow, 1),
            'vehicle_count': vehicle_count
        })
    
    # 2. 车型分布数据
    print("[2/4] 生成车型分布数据...")
    vehicle_types = {
        'car': random.randint(2800, 3500),
        'truck': random.randint(450, 650),
        'bus': random.randint(180, 280),
        'motorcycle': random.randint(320, 480),
        'bicycle': random.randint(120, 200)
    }
    
    # 3. 事件类型分布
    print("[3/4] 生成事件类型分布数据...")
    event_types = {
        '正常通行': random.randint(5000, 6500),
        '违规变道': random.randint(180, 300),
        '超速行驶': random.randint(100, 200),
        '逆行检测': random.randint(40, 90),
        '停车检测': random.randint(250, 400),
        '拥堵预警': random.randint(130, 220),
        '事故检测': random.randint(15, 50),
        '行人闯入': random.randint(80, 150)
    }
    
    # 4. 速度趋势数据
    print("[4/4] 生成速度趋势数据...")
    speed_trend = []
    base_time = datetime.now() - timedelta(minutes=30)
    
    for i in range(30):
        t = base_time + timedelta(minutes=i)
        # 模拟速度变化（通常在20-50km/h之间波动）
        if i < 15:
            base_speed = 25 + (i * 1.5)  # 加速阶段
        else:
            base_speed = 47.5 - ((i - 15) * 0.8)  # 减速阶段
        
        noise = random.uniform(-3, 3)
        speed = max(12, min(58, base_speed + noise))
        
        speed_trend.append({
            'timestamp': t.strftime('%Y-%m-%d %H:%M:%S'),
            'avg_speed': round(speed, 2)
        })
    
    # 组装完整数据
    demo_data = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'description': '智能交通系统演示数据',
        'flow_trend': flow_trend,
        'vehicle_types': vehicle_types,
        'event_types': event_types,
        'speed_trend': speed_trend,
        
        # 额外的实时统计数据
        'realtime_stats': {
            'total_vehicles': sum(vehicle_types.values()),
            'enter_count': random.randint(900, 1200),
            'total_events': sum(event_types.values()),
            'avg_speed': round(sum(s['avg_speed'] for s in speed_trend[-5:]) / 5, 2),
            'flow_rate': flow_trend[-1]['flow_rate'],
            'congestion_level': '缓行',
            'vehicle_types': vehicle_types,
            'processing': True,
            'fps': round(random.uniform(28, 32), 1),
            'video_fps': 30.0
        }
    }
    
    # 确保目录存在
    DEMO_DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    # 保存为JSON文件
    with open(DEMO_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(demo_data, f, ensure_ascii=False, indent=2)
    
    print()
    print(f"[OK] 演示数据已保存: {DEMO_DATA_FILE}")
    print()
    print("-" * 40)
    print("数据概览:")
    print(f"  - 车流趋势记录数: {len(flow_trend)}")
    print(f"  - 车辆检测总数:   {sum(vehicle_types.values())}")
    print(f"  - 事件检测总数:   {sum(event_types.values())}")
    print(f"  - 速度趋势记录数: {len(speed_trend)}")
    print("-" * 40)
    
    return demo_data


def patch_web_app_for_demo():
    """
    修改 web/app.py 的 /api/chart_data 接口，使其支持从demo_data.json读取数据
    这样无需运行视频分析，图表就能显示演示数据
    """
    app_py_path = project_root / 'traffic_system' / 'web' / 'app.py'
    
    print()
    print("=" * 60)
    print("   修改API接口以支持演示模式")
    print("=" * 60)
    
    with open(app_py_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 检查是否已经修改过
    if 'DEMO_MODE_PATCH' in content:
        print("[INFO] API接口已修改过，跳过。")
        return True
    
    # 定位要修改的 get_chart_data 函数
    old_code = '''@app.route('/api/chart_data')
@login_required
def get_chart_data():
    """获取图表数据"""
    if not db_manager:
        return jsonify({
            'flow_trend': [],
            'vehicle_types': {},
            'event_types': {},
            'speed_trend': []
        })

    try:'''
    
    new_code = '''@app.route('/api/chart_data')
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

    try:'''
    
    if old_code in content:
        content = content.replace(old_code, new_code)
        
        with open(app_py_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"[OK] 已修改: {app_py_path.name}")
        print("     - /api/chart_data 接口现在支持演示数据模式")
        return True
    else:
        print("[ERROR] 未找到目标代码段，可能版本不匹配")
        return False


def patch_realtime_stats_for_demo():
    """
    同样修改 /api/realtime_stats 接口支持演示数据
    """
    app_py_path = project_root / 'traffic_system' / 'web' / 'app.py'
    
    print()
    print("修改实时统计接口...")
    
    with open(app_py_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    old_code = '''@app.route('/api/realtime_stats')
@login_required
def get_realtime_stats():
    """获取实时统计数据（不依赖数据库）"""
    global processor

    stats = {'''
    
    new_code = '''@app.route('/api/realtime_stats')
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

    stats = {'''
    
    if old_code in content:
        content = content.replace(old_code, new_code)
        
        with open(app_py_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"[OK] 已修改: /api/realtime_stats 接口")
        return True
    else:
        print("[WARN] 未找到实时统计接口代码段（可能已修改或版本不同）")
        return False


def main():
    """主函数"""
    print()
    
    # 步骤1：生成演示数据
    generate_demo_chart_data()
    
    # 步骤2：修改API接口
    success1 = patch_web_app_for_demo()
    success2 = patch_realtime_stats_for_demo()
    
    print()
    print("=" * 60)
    if success1 or success2:
        print("   [OK] 演示数据配置完成!")
        print("=" * 60)
        print()
        print("下一步操作:")
        print("  1. 重启 Web 服务:")
        print("     cd e:/DATA/project/0145智能交通")
        print("     python traffic_system/web/app.py")
        print()
        print("  2. 打开浏览器访问 http://localhost:5000")
        print()
        print("  3. 登录后查看主页的4个图表区域")
        print("     - 车流量趋势")
        print("     - 车型分布")
        print("     - 速度趋势")
        print("     - 事件类型分布")
        print()
        print("注意: 如果不需要演示数据，删除以下文件即可恢复:")
        print(f"  {DEMO_DATA_FILE}")
        print("  并恢复 app.py 的备份（如有）")
    else:
        print("   [FAIL] 配置失败，请检查代码")
    print("=" * 60)


if __name__ == '__main__':
    main()
