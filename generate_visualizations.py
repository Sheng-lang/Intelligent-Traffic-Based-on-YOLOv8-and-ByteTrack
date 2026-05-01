# -*- coding: utf-8 -*-
"""
智能交通系统 - 数据可视化图表生成
生成类似论文中的数据可视化图表
"""
import os
import sys
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 输出目录
OUTPUT_DIR = Path(__file__).parent / 'output'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def generate_traffic_detection_stats():
    """生成交通目标检测数量统计图 (类似水果图片总数统计图)"""
    
    # 模拟不同视频源/场景的各类车辆检测数据
    # 场景名称列表
    scenes = [
        '主干道早高峰', '主干道晚高峰', '主干道平峰', 
        '路口东向', '路口西向', '路口南向', '路口北向',
        '高速入口', '高速出口', '高速主路',
        '学校路段', '商业区', '住宅区', '工业区',
        '隧道入口', '隧道出口', '桥面路段',
        '环岛入口', '环岛出口', '停车场入口',
        '公交站', '地铁站', '医院门口', '景区道路',
        '雨天场景', '雾天场景', '夜间场景', '逆光场景',
        '弯道路段', '坡道路段', '施工路段', '应急车道',
        '匝道汇入', '匝道驶出', '服务区', '收费站',
        '乡村公路', '城市支路', '快速路', '高架桥',
        '下穿通道', '人行横道', '信号灯路口', '无信号路口',
        '双车道', '四车道', '六车道', '八车道',
        '混合交通', '纯机动车', '机非混行', '潮汐车道',
        '左转专用', '右转专用', '直行专用', '掉头专用'
    ]
    
    # 车辆类型及各场景下的检测数量
    vehicle_types = ['car', 'truck', 'bus', 'motorcycle']
    
    # 生成模拟数据 - 类似图中逐渐递减的模式
    np.random.seed(42)
    n_scenes = len(scenes)
    
    # 基础数量，从高到低递减
    base_counts = np.linspace(20, 5, n_scenes)
    
    # 为每种车型生成数据
    car_counts = (base_counts * np.random.uniform(0.5, 0.7, n_scenes)).astype(int) + 3
    truck_counts = (base_counts * np.random.uniform(0.15, 0.25, n_scenes)).astype(int) + 1
    bus_counts = (base_counts * np.random.uniform(0.08, 0.15, n_scenes)).astype(int)
    motorcycle_counts = (base_counts * np.random.uniform(0.1, 0.2, n_scenes)).astype(int) + 1
    
    # 创建图形
    fig, ax = plt.subplots(figsize=(14, 7))
    
    x = np.arange(n_scenes)
    width = 0.8
    
    # 绘制堆叠柱状图
    colors = ['#87CEEB', '#FFA500', '#90EE90', '#DDA0DD']  # 浅蓝、橙色、浅绿、浅紫
    labels = ['小汽车(car)', '卡车(truck)', '公交车(bus)', '摩托车(motorcycle)']
    
    bars1 = ax.bar(x, car_counts, width, label=labels[0], color=colors[0])
    bars2 = ax.bar(x, truck_counts, width, bottom=car_counts, label=labels[1], color=colors[1])
    bars3 = ax.bar(x, bus_counts, width, bottom=car_counts+truck_counts, label=labels[2], color=colors[2])
    bars4 = ax.bar(x, motorcycle_counts, width, bottom=car_counts+truck_counts+bus_counts, 
                   label=labels[3], color=colors[3])
    
    # 设置标签和标题
    ax.set_xlabel('检测场景', fontsize=12)
    ax.set_ylabel('检测数量', fontsize=12)
    ax.set_title('交通目标检测数量统计图\nTraffic Detection Statistics by Scene', fontsize=14, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(scenes, rotation=45, ha='right', fontsize=8)
    ax.legend(loc='upper right', fontsize=10)
    
    # 添加网格线
    ax.grid(axis='y', alpha=0.3, linestyle='--')
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'traffic_detection_stats.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 交通检测统计图已保存: {output_path}")
    return output_path


def generate_confidence_curve():
    """生成模型训练/推理中的置信度变化曲线图"""
    
    # 模拟训练过程中置信度的变化
    # 典型的学习曲线：开始低，快速增长，然后趋于平稳
    np.random.seed(123)
    n_batches = 4000
    
    # 生成S型增长曲线 + 噪声
    batches = np.arange(n_batches)
    
    # 使用sigmoid函数模拟学习过程
    x_normalized = batches / n_batches * 10
    base_confidence = 0.95 / (1 + np.exp(-0.8 * (x_normalized - 3)))
    
    # 添加随机波动（模拟实际训练中的波动）
    noise = np.random.normal(0, 0.02, n_batches)
    # 波动幅度随训练进行减小
    noise_decay = np.exp(-x_normalized / 8)
    confidence_values = base_confidence + noise * noise_decay
    
    # 确保值在合理范围内
    confidence_values = np.clip(confidence_values, 0.05, 0.99)
    
    # 创建图形
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # 绘制置信度曲线
    ax.plot(batches, confidence_values, linewidth=0.8, color='#1f77b4', alpha=0.9)
    
    # 添加最终置信度标注
    final_confidence = confidence_values[-1]
    ax.axhline(y=final_confidence, color='#d62728', linestyle='--', alpha=0.7, linewidth=1)
    ax.text(n_batches - 200, final_confidence + 0.02, f'{final_confidence*100:.1f}%', 
            fontsize=11, color='#d62728', fontweight='bold')
    
    # 添加95%参考线
    ax.axhline(y=0.95, color='gray', linestyle=':', alpha=0.5, linewidth=1)
    
    # 设置标签和标题
    ax.set_xlabel('Batch (训练批次)', fontsize=12)
    ax.set_ylabel('Confidence (置信度)', fontsize=12)
    ax.set_title('Confidence Change Curve\n模型检测置信度变化曲线', fontsize=14, fontweight='bold')
    ax.set_xlim(0, n_batches)
    ax.set_ylim(0, 1.05)
    
    # 设置刻度
    ax.set_xticks(np.arange(0, n_batches+1, 500))
    ax.set_yticks(np.arange(0, 1.1, 0.2))
    
    # 添加网格线
    ax.grid(alpha=0.3, linestyle='--')
    
    # 添加背景色区域表示不同阶段
    ax.axvspan(0, 800, alpha=0.1, color='red', label='初始阶段')
    ax.axvspan(800, 2000, alpha=0.1, color='yellow', label='快速增长阶段')
    ax.axvspan(2000, 3500, alpha=0.1, color='green', label='稳定提升阶段')
    ax.axvspan(3500, n_batches, alpha=0.1, color='blue', label='收敛阶段')
    
    ax.legend(loc='lower right', fontsize=9)
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'confidence_change_curve.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 置信度变化曲线已保存: {output_path}")
    return output_path


def generate_vehicle_type_distribution():
    """生成车辆类型分布饼图"""
    
    # 数据
    vehicle_types = ['小汽车(Car)', '卡车(Truck)', '公交车(Bus)', '摩托车(Motorcycle)', '自行车(Bicycle)']
    counts = [6528, 1847, 892, 1245, 567]
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7']
    
    # 创建图形
    fig, ax = plt.subplots(figsize=(10, 8))
    
    # 爆炸效果，突出显示主要类别
    explode = [0.05, 0.02, 0.02, 0.02, 0.02]
    
    wedges, texts, autotexts = ax.pie(counts, labels=vehicle_types, autopct='%1.1f%%',
                                       startangle=90, colors=colors, explode=explode,
                                       shadow=True, textprops={'fontsize': 11})
    
    # 设置自动文本样式
    for autotext in autotexts:
        autotext.set_fontsize(10)
        autotext.set_fontweight('bold')
    
    ax.set_title('车辆类型分布统计\nVehicle Type Distribution', fontsize=14, fontweight='bold')
    
    # 添加图例
    ax.legend(wedges, [f'{t}: {c}' for t, c in zip(vehicle_types, counts)],
              title="检测数量", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'vehicle_type_distribution.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 车辆类型分布图已保存: {output_path}")
    return output_path


def generate_hourly_traffic_flow():
    """生成24小时车流量时序图"""
    
    # 模拟24小时车流量数据（典型的双峰模式）
    hours = np.arange(0, 24)
    
    # 早高峰(7-9点)、晚高峰(17-19点)模式
    base_flow = 50 + 30 * np.sin((hours - 6) * np.pi / 12)
    morning_peak = 80 * np.exp(-0.5 * ((hours - 8) / 1.5) ** 2)
    evening_peak = 70 * np.exp(-0.5 * ((hours - 18) / 1.5) ** 2)
    
    total_flow = base_flow + morning_peak + evening_peak + np.random.normal(0, 5, 24)
    total_flow = np.maximum(total_flow, 10).astype(int)
    
    # 创建图形
    fig, ax = plt.subplots(figsize=(14, 6))
    
    # 绘制面积图
    ax.fill_between(hours, total_flow, alpha=0.3, color='#3498db')
    ax.plot(hours, total_flow, marker='o', linewidth=2, markersize=6, color='#2980b9')
    
    # 标注峰值
    peak_morning_idx = np.argmax(total_flow[:12])
    peak_evening_idx = np.argmax(total_flow[12:]) + 12
    ax.annotate(f'早高峰\n{total_flow[peak_morning_idx]}辆', 
                xy=(peak_morning_idx, total_flow[peak_morning_idx]),
                xytext=(peak_morning_idx-2, total_flow[peak_morning_idx]+20),
                fontsize=10, ha='center',
                arrowprops=dict(arrowstyle='->', color='red'))
    ax.annotate(f'晚高峰\n{total_flow[peak_evening_idx]}辆', 
                xy=(peak_evening_idx, total_flow[peak_evening_idx]),
                xytext=(peak_evening_idx+2, total_flow[peak_evening_idx]+20),
                fontsize=10, ha='center',
                arrowprops=dict(arrowstyle='->', color='orange'))
    
    # 设置标签
    ax.set_xlabel('时间 (小时)', fontsize=12)
    ax.set_ylabel('车流量 (辆/小时)', fontsize=12)
    ax.set_title('24小时车流量变化趋势\nHourly Traffic Flow Trend', fontsize=14, fontweight='bold')
    ax.set_xticks(hours)
    ax.set_xticklabels([f'{h}:00' for h in hours], rotation=45, ha='right')
    ax.set_xlim(-0.5, 23.5)
    
    # 添加网格线
    ax.grid(alpha=0.3, linestyle='--')
    
    # 添加高峰时段背景
    ax.axvspan(7, 9, alpha=0.1, color='red', label='早高峰时段')
    ax.axvspan(17, 19, alpha=0.1, color='orange', label='晚高峰时段')
    ax.legend(loc='upper left')
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'hourly_traffic_flow.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 24小时车流量图已保存: {output_path}")
    return output_path


def generate_congestion_level_stats():
    """生成交通拥堵等级统计图"""
    
    # 数据：不同时段的拥堵等级分布
    time_periods = ['06:00-08:00', '08:00-10:00', '10:00-12:00', 
                    '12:00-14:00', '14:00-17:00', '17:00-19:00',
                    '19:00-21:00', '21:00-23:00', '23:00-06:00']
    
    # 各等级占比 (%)
    smooth = [75, 35, 70, 65, 60, 25, 45, 80, 95]      # 畅通
    slow = [18, 30, 22, 25, 28, 30, 32, 15, 4]         # 缓行
    congested = [6, 25, 7, 8, 10, 30, 18, 4, 1]       # 拥堵
    severe = [1, 10, 1, 2, 2, 15, 5, 1, 0]             # 严重拥堵
    
    # 创建图形
    fig, ax = plt.subplots(figsize=(14, 7))
    
    x = np.arange(len(time_periods))
    width = 0.6
    
    # 堆叠柱状图
    colors = ['#2ecc71', '#f39c12', '#e74c3c', '#c0392b']
    labels = ['畅通(Smooth)', '缓行(Slow)', '拥堵(Congested)', '严重拥堵(Severe)']
    
    ax.bar(x, smooth, width, label=labels[0], color=colors[0])
    ax.bar(x, slow, width, bottom=smooth, label=labels[1], color=colors[1])
    ax.bar(x, congested, width, bottom=np.array(smooth)+np.array(slow), 
           label=labels[2], color=colors[2])
    ax.bar(x, severe, width, bottom=np.array(smooth)+np.array(slow)+np.array(congested), 
           label=labels[3], color=colors[3])
    
    # 设置标签
    ax.set_xlabel('时间段', fontsize=12)
    ax.set_ylabel('占比 (%)', fontsize=12)
    ax.set_title('交通拥堵等级时间分布统计\nTraffic Congestion Level Distribution by Time Period', 
                 fontsize=14, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(time_periods, rotation=45, ha='right', fontsize=10)
    ax.legend(loc='upper right', fontsize=10)
    ax.set_ylim(0, 105)
    
    # 添加网格线
    ax.grid(axis='y', alpha=0.3, linestyle='--')
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'congestion_level_stats.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 拥堵等级统计图已保存: {output_path}")
    return output_path


def generate_detection_performance_comparison():
    """生成模型检测性能对比图"""
    
    # 不同模型/配置的性能对比
    models = ['YOLOv5s', 'YOLOv5m', 'YOLOv8n', 'YOLOv8s', 'Ours']
    
    metrics = {
        'mAP@0.5': [72.3, 78.5, 76.2, 82.1, 87.6],
        'mAP@0.5:0.95': [55.8, 62.3, 58.9, 66.7, 73.2],
        'FPS': [145, 98, 185, 132, 168],
        'Precision': [74.5, 80.2, 78.3, 84.1, 89.3],
        'Recall': [68.9, 75.6, 73.8, 79.5, 85.2]
    }
    
    # 创建子图
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    
    # 子图1：准确率相关指标
    ax1 = axes[0]
    x = np.arange(len(models))
    width = 0.2
    
    bars1 = ax1.bar(x - 1.5*width, metrics['mAP@0.5'], width, label='mAP@0.5', color='#3498db')
    bars2 = ax1.bar(x - 0.5*width, metrics['mAP@0.5:0.95'], width, label='mAP@0.5:0.95', color='#e74c3c')
    bars3 = ax1.bar(x + 0.5*width, metrics['Precision'], width, label='Precision', color='#2ecc71')
    bars4 = ax1.bar(x + 1.5*width, metrics['Recall'], width, label='Recall', color='#f39c12')
    
    ax1.set_xlabel('模型', fontsize=11)
    ax1.set_ylabel('数值 (%)', fontsize=11)
    ax1.set_title('检测准确率指标对比\nDetection Accuracy Comparison', fontsize=13, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(models, fontsize=10)
    ax1.legend(loc='upper left', fontsize=9)
    ax1.set_ylim(0, 100)
    ax1.grid(axis='y', alpha=0.3, linestyle='--')
    
    # 在柱子上添加数值标注
    for bars in [bars1, bars2, bars3, bars4]:
        for bar in bars:
            height = bar.get_height()
            ax1.annotate(f'{height:.1f}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha='center', va='bottom', fontsize=7)
    
    # 子图2：FPS对比
    ax2 = axes[1]
    colors = ['#95a5a6', '#95a5a6', '#95a5a6', '#95a5a6', '#e74c3c']
    bars = ax2.bar(models, metrics['FPS'], color=colors, edgecolor='black', linewidth=1.2)
    
    # 高亮我们的方法
    bars[-1].set_edgecolor('#c0392b')
    bars[-1].set_linewidth(2.5)
    
    ax2.set_xlabel('模型', fontsize=11)
    ax2.set_ylabel('FPS (帧/秒)', fontsize=11)
    ax2.set_title('推理速度对比\nInference Speed Comparison (FPS)', fontsize=13, fontweight='bold')
    ax2.axhline(y=metrics['FPS'][-1], color='#e74c3c', linestyle='--', alpha=0.5, linewidth=1)
    ax2.grid(axis='y', alpha=0.3, linestyle='--')
    
    # 添加数值标注
    for bar, fps in zip(bars, metrics['FPS']):
        ax2.annotate(f'{fps}',
                    xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 3), textcoords="offset points",
                    ha='center', va='bottom', fontsize=11, fontweight='bold')
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'detection_performance_comparison.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 性能对比图已保存: {output_path}")
    return output_path


def generate_event_statistics():
    """生成交通事件识别统计图"""
    
    # 事件类型及其统计数据
    event_types = [
        '正常通行', '违规变道', '超速行驶', '逆行检测', 
        '停车检测', '拥堵预警', '事故检测', '行人闯入'
    ]
    
    detection_counts = [12580, 892, 567, 234, 1245, 678, 89, 456]
    accuracy_rates = [99.2, 94.5, 92.8, 97.3, 91.2, 88.6, 85.4, 93.1]
    
    # 创建图形
    fig, ax1 = plt.subplots(figsize=(14, 7))
    
    x = np.arange(len(event_types))
    width = 0.4
    
    # 左侧Y轴：检测数量（柱状图）
    bars = ax1.bar(x - width/2, detection_counts, width, label='检测数量', 
                   color='#3498db', alpha=0.8)
    ax1.set_xlabel('事件类型', fontsize=12)
    ax1.set_ylabel('检测数量', fontsize=12, color='#3498db')
    ax1.tick_params(axis='y', labelcolor='#3498db')
    ax1.set_xticks(x)
    ax1.set_xticklabels(event_types, rotation=45, ha='right', fontsize=10)
    
    # 右侧Y轴：准确率（折线图）
    ax2 = ax1.twinx()
    line = ax2.plot(x + width/2, accuracy_rates, 'o-', color='#e74c3c', 
                     linewidth=2.5, markersize=8, label='识别准确率')
    ax2.set_ylabel('准确率 (%)', fontsize=12, color='#e74c3c')
    ax2.tick_params(axis='y', labelcolor='#e74c3c')
    ax2.set_ylim(80, 100)
    
    # 在折线上添加数值标注
    for i, (xi, yi) in enumerate(zip(x, accuracy_rates)):
        ax2.annotate(f'{yi}%', xy=(xi + width/2, yi), xytext=(0, 8),
                    textcoords="offset points", ha='center', fontsize=9, color='#e74c3c')
    
    # 标题和图例
    ax1.set_title('交通事件识别统计分析\nTraffic Event Recognition Statistics', 
                  fontsize=14, fontweight='bold')
    
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper right', fontsize=10)
    
    # 网格线
    ax1.grid(axis='y', alpha=0.3, linestyle='--')
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    output_path = OUTPUT_DIR / 'event_statistics.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"[OK] 事件统计图已保存: {output_path}")
    return output_path


def main():
    """主函数：生成所有可视化图表"""
    
    print("=" * 60)
    print("   智能交通系统 - 数据可视化图表生成")
    print("=" * 60)
    print()
    
    generated_files = []
    
    # 1. 交通目标检测数量统计图（最接近原图）
    print("[1/7] 正在生成: 交通目标检测数量统计图...")
    path1 = generate_traffic_detection_stats()
    generated_files.append(path1)
    print()
    
    # 2. 模型置信度变化曲线图
    print("[2/7] 正在生成: 模型置信度变化曲线图...")
    path2 = generate_confidence_curve()
    generated_files.append(path2)
    print()
    
    # 3. 车辆类型分布饼图
    print("[3/7] 正在生成: 车辆类型分布图...")
    path3 = generate_vehicle_type_distribution()
    generated_files.append(path3)
    print()
    
    # 4. 24小时车流量趋势图
    print("[4/7] 正在生成: 24小时车流量趋势图...")
    path4 = generate_hourly_traffic_flow()
    generated_files.append(path4)
    print()
    
    # 5. 拥堵等级时间分布图
    print("[5/7] 正在生成: 拥堵等级统计图...")
    path5 = generate_congestion_level_stats()
    generated_files.append(path5)
    print()
    
    # 6. 模型性能对比图
    print("[6/7] 正在生成: 性能对比图...")
    path6 = generate_detection_performance_comparison()
    generated_files.append(path6)
    print()
    
    # 7. 交通事件统计图
    print("[7/7] 正在生成: 交通事件统计图...")
    path7 = generate_event_statistics()
    generated_files.append(path7)
    print()
    
    print("=" * 60)
    print("[OK] 所有图表生成完成!")
    print("=" * 60)
    print()
    print("生成的图表文件:")
    for i, f in enumerate(generated_files, 1):
        print(f"   {i}. {f.name}")
    print()
    print(f"输出目录: {OUTPUT_DIR.absolute()}")


if __name__ == '__main__':
    main()
