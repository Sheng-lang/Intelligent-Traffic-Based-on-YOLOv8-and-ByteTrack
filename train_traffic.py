"""
YOLOv8 交通目标检测模型训练脚本
用于微调YOLOv8模型以适应特定交通场景

使用方法:
    1. 准备数据集（参考下面的数据集准备说明）
    2. 修改 DATA_CONFIG 中的路径
    3. 运行: python train_traffic.py
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# ==================== 配置 ====================

# 数据集配置 - 请根据实际情况修改
DATA_CONFIG = {
    # 数据集根目录
    'data_root': './dataset/traffic',

    # 训练集和验证集路径
    'train': 'images/train',    # 训练图片目录
    'val': 'images/val',        # 验证图片目录

    # 类别配置（必须与标注时的类别ID一致）
    'names': {
        0: 'car',        # 轿车
        1: 'truck',      # 卡车
        2: 'bus',        # 公交车
        3: 'motorcycle', # 摩托车
        4: 'bicycle',    # 自行车
        5: 'person',    # 行人（可选）
    },
    'nc': 6,  # 类别数量

    # 训练参数
    'img_size': 640,     # 输入图像尺寸
    'batch': 16,         # 批次大小（根据显存调整，16GB显存建议16）
    'epochs': 100,       # 训练轮数
    'device': '0',       # 训练设备 '0'=GPU0, 'cpu'=CPU, ''=自动选择

    # 输出路径
    'project': './runs/train',
    'name': 'traffic_yolov8',
}

# 预训练模型路径（如果为空则从网络下载）
PRETRAINED_MODEL = 'yolov8n.pt'  # 可选: yolov8n.pt, yolov8s.pt, yolov8m.pt


def prepare_dataset():
    """
    数据集准备说明

    目录结构应如下：
    dataset/traffic/
    ├── images/
    │   ├── train/          # 训练图片 (如 0001.jpg, 0002.jpg)
    │   │   ├── 0001.jpg
    │   │   ├── 0002.jpg
    │   │   └── ...
    │   └── val/            # 验证图片
    │       ├── 1001.jpg
    │       └── ...
    ├── labels/
    │   ├── train/          # 训练标注 (与图片一一对应)
    │   │   ├── 0001.txt    # 每张图片对应的标注文件
    │   │   └── ...
    │   └── val/            # 验证标注
    │       └── ...
    └── traffic.yaml         # 配置文件

    标注格式 (YOLO TXT格式，每行一个目标):
    class_id x_center y_center width height
    - 所有数值都是相对于图像尺寸的归一化值 (0-1)
    - 例如: "0 0.500000 0.423148 0.314815 0.711111"

    标注示例:
    0 0.500000 0.423148 0.314815 0.711111  <- car, 中心(50%,42%), 宽31%, 高71%
    2 0.250000 0.650000 0.180000 0.250000  <- bus, 中心(25%,65%), 宽18%, 高25%
    """
    print("=" * 60)
    print("数据集准备说明")
    print("=" * 60)
    print("""
请按以下结构准备数据集：

dataset/traffic/
├── images/
│   ├── train/          # 训练图片
│   └── val/            # 验证图片
├── labels/
│   ├── train/          # 训练标注 (.txt)
│   └── val/            # 验证标注 (.txt)
└── traffic.yaml        # 配置文件

标注格式 (YOLO TXT):
    class_id x_center y_center width height
    - 归一化值 0-1
    - 例如: "0 0.5 0.4 0.3 0.7"

推荐标注工具:
    - LabelImg: pip install labelImg && labelImg
    - Labelme: pip install labelme && labelme
    """)


def create_yaml_config():
    """创建YOLO数据集配置文件"""
    config_content = f"""
# 交通数据集配置
# 使用此文件进行YOLOv8训练

# 数据集根目录（相对于此文件的路径）
path: {DATA_CONFIG['data_root']}

# 训练集和验证集图片目录
train: images/train
val: images/val

# 类别数量
nc: {DATA_CONFIG['nc']}

# 类别名称（必须与标注时的class_id对应）
names:
"""
    for idx, name in DATA_CONFIG['names'].items():
        config_content += f"  {idx}: {name}\n"

    # 写入配置文件
    config_path = Path(DATA_CONFIG['data_root']) / 'traffic.yaml'
    config_path.parent.mkdir(parents=True, exist_ok=True)

    with open(config_path, 'w', encoding='utf-8') as f:
        f.write(config_content.strip())

    print(f"数据集配置文件已创建: {config_path}")
    return str(config_path)


def check_environment():
    """检查训练环境"""
    print("=" * 60)
    print("检查训练环境...")
    print("=" * 60)

    # 检查Python版本
    print(f"Python版本: {sys.version}")

    # 检查ultralytics
    try:
        from ultralytics import YOLO
        print(f"Ultralytics已安装 ✓")
    except ImportError:
        print("错误: ultralytics未安装")
        print("请运行: pip install ultralytics")
        return False

    # 检查PyTorch和CUDA
    try:
        import torch
        print(f"PyTorch版本: {torch.__version__}")
        cuda_available = torch.cuda.is_available()
        print(f"CUDA可用: {'是 ✓' if cuda_available else '否 ✗'}")
        if cuda_available:
            print(f"CUDA版本: {torch.version.cuda}")
            print(f"GPU数量: {torch.cuda.device_count()}")
            print(f"当前GPU: {torch.cuda.get_device_name(0)}")
    except ImportError:
        print("警告: PyTorch未安装或有问题")

    # 检查OpenCV
    try:
        import cv2
        print(f"OpenCV版本: {cv2.__version__}")
    except ImportError:
        print("警告: OpenCV未安装")

    return True


def train_model():
    """训练YOLOv8模型"""
    print("=" * 60)
    print("开始训练YOLOv8交通目标检测模型")
    print("=" * 60)

    try:
        from ultralytics import YOLO
    except ImportError:
        print("错误: 请先安装ultralytics")
        print("运行: pip install ultralytics")
        return None

    # 加载预训练模型
    print(f"\n加载预训练模型: {PRETRAINED_MODEL}")
    model = YOLO(PRETRAINED_MODEL)

    # 获取数据集配置文件
    yaml_path = create_yaml_config()

    # 开始训练
    print("\n" + "=" * 60)
    print("训练参数:")
    print(f"  - 数据集配置: {yaml_path}")
    print(f"  - 图像尺寸: {DATA_CONFIG['img_size']}")
    print(f"  - 批次大小: {DATA_CONFIG['batch']}")
    print(f"  - 训练轮数: {DATA_CONFIG['epochs']}")
    print(f"  - 训练设备: {DATA_CONFIG['device']}")
    print(f"  - 输出目录: {DATA_CONFIG['project']}/{DATA_CONFIG['name']}")
    print("=" * 60 + "\n")

    # 执行训练
    results = model.train(
        data=yaml_path,                    # 数据集配置
        epochs=DATA_CONFIG['epochs'],       # 训练轮数
        imgsz=DATA_CONFIG['img_size'],      # 输入图像尺寸
        batch=DATA_CONFIG['batch'],         # 批次大小
        device=DATA_CONFIG['device'],       # 训练设备
        project=DATA_CONFIG['project'],     # 输出项目目录
        name=DATA_CONFIG['name'],           # 实验名称
        exist_ok=True,                      # 允许覆盖已有结果
        verbose=True,                       # 详细输出

        # 数据增强（可选）
        # augmentation=True,
        # hsv_h=0.015, hsv_s=0.7, hsv_v=0.4,  # 色调、饱和度、亮度
        # degrees=10, translate=0.1, scale=0.5,  # 旋转、平移、缩放
        # flipud=0.0, fliplr=0.5,              # 上下翻转、左右翻转

        # 早停策略
        # patience=50,                         # 50轮无改进则停止

        # 学习率
        # lr0=0.01, lrf=0.01,                  # 初始学习率、最终学习率
        # momentum=0.937, weight_decay=0.0005,  # 动量、权重衰减
    )

    # 打印训练结果
    print("\n" + "=" * 60)
    print("训练完成!")
    print("=" * 60)
    print(f"最佳模型路径: {results.save_dir}/weights/best.pt")
    print(f"最后模型路径: {results.save_dir}/weights/last.pt")

    # 返回训练结果
    return results


def validate_model(model_path=None):
    """验证模型性能"""
    if model_path is None:
        # 使用默认的最佳模型
        model_path = f"{DATA_CONFIG['project']}/{DATA_CONFIG['name']}/weights/best.pt"

    if not Path(model_path).exists():
        print(f"模型文件不存在: {model_path}")
        return None

    print("=" * 60)
    print("验证模型性能...")
    print("=" * 60)

    try:
        from ultralytics import YOLO
        model = YOLO(model_path)

        # 获取验证集配置
        yaml_path = Path(DATA_CONFIG['data_root']) / 'traffic.yaml'
        if yaml_path.exists():
            data = str(yaml_path)
        else:
            data = None

        # 在验证集上评估
        results = model.val(
            data=data,
            split='val',
            verbose=True
        )

        print("\n验证结果:")
        print(f"  - mAP50: {results.box.map50:.4f}")
        print(f"  - mAP50-95: {results.box.map:.4f}")

        return results

    except Exception as e:
        print(f"验证失败: {e}")
        return None


def export_model(model_path=None, format='onnx'):
    """导出模型为其他格式"""
    if model_path is None:
        model_path = f"{DATA_CONFIG['project']}/{DATA_CONFIG['name']}/weights/best.pt"

    if not Path(model_path).exists():
        print(f"模型文件不存在: {model_path}")
        return

    print("=" * 60)
    print(f"导出模型为 {format} 格式...")
    print("=" * 60)

    try:
        from ultralytics import YOLO
        model = YOLO(model_path)

        # 导出模型
        # 支持格式: pt, onnx, torchscript, tensorrt, coreml, saved_model, pb, tflite, edgetpu, tfjs
        export_path = model.export(format=format)

        print(f"模型已导出: {export_path}")
        return export_path

    except Exception as e:
        print(f"导出失败: {e}")
        return None


def test_model(model_path=None, test_image=None):
    """测试模型预测"""
    if model_path is None:
        model_path = f"{DATA_CONFIG['project']}/{DATA_CONFIG['name']}/weights/best.pt"

    if not Path(model_path).exists():
        print(f"模型文件不存在: {model_path}")
        return

    import cv2

    try:
        from ultralytics import YOLO
        model = YOLO(model_path)

        if test_image is None:
            # 查找测试图片
            test_dir = Path(DATA_CONFIG['data_root']) / 'images' / 'val'
            if test_dir.exists():
                images = list(test_dir.glob('*.jpg')) + list(test_dir.glob('*.png'))
                if images:
                    test_image = str(images[0])

        if test_image is None or not Path(test_image).exists():
            print("未找到测试图片")
            return

        print(f"测试图片: {test_image}")

        # 读取图片
        img = cv2.imread(test_image)

        # 执行预测
        results = model(img, conf=0.5, iou=0.45)

        # 打印结果
        print(f"\n检测到 {len(results[0].boxes)} 个目标:")
        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            cls_name = DATA_CONFIG['names'].get(cls_id, f'class_{cls_id}')
            print(f"  - {cls_name}: 置信度 {conf:.2f}")

        # 保存带标注的图片
        annotated = results[0].plot()
        output_path = Path(test_image).parent / 'result.jpg'
        cv2.imwrite(str(output_path), annotated)
        print(f"\n带标注图片已保存: {output_path}")

    except Exception as e:
        print(f"测试失败: {e}")


def main():
    """主函数"""
    print("=" * 60)
    print("YOLOv8 交通目标检测模型训练脚本")
    print("=" * 60)

    # 解析命令行参数
    import argparse
    parser = argparse.ArgumentParser(description='YOLOv8交通检测模型训练')
    parser.add_argument('--check', action='store_true', help='仅检查环境')
    parser.add_argument('--prepare', action='store_true', help='显示数据集准备说明')
    parser.add_argument('--train', action='store_true', help='开始训练')
    parser.add_argument('--validate', action='store_true', help='验证模型')
    parser.add_argument('--export', choices=['pt', 'onnx', 'torchscript', 'tensorrt'], help='导出模型')
    parser.add_argument('--test', action='store_true', help='测试模型')
    parser.add_argument('--model', type=str, help='指定模型路径')
    parser.add_argument('--image', type=str, help='测试图片路径')
    parser.add_argument('--epochs', type=int, help='训练轮数')
    parser.add_argument('--batch', type=int, help='批次大小')
    parser.add_argument('--device', type=str, default='0', help='训练设备')

    args = parser.parse_args()

    # 更新配置
    if args.epochs:
        DATA_CONFIG['epochs'] = args.epochs
    if args.batch:
        DATA_CONFIG['batch'] = args.batch
    if args.device:
        DATA_CONFIG['device'] = args.device

    # 根据参数执行不同操作
    if args.check:
        check_environment()

    elif args.prepare:
        prepare_dataset()

    elif args.train:
        if not check_environment():
            return
        train_model()

    elif args.validate:
        validate_model(args.model)

    elif args.export:
        export_model(args.model, args.export)

    elif args.test:
        test_model(args.model, args.image)

    else:
        # 默认显示帮助信息
        print("\n使用方式:")
        print("  python train_traffic.py --check        # 检查训练环境")
        print("  python train_traffic.py --prepare      # 查看数据集准备说明")
        print("  python train_traffic.py --train        # 开始训练")
        print("  python train_traffic.py --validate     # 验证模型")
        print("  python train_traffic.py --export onnx  # 导出模型")
        print("  python train_traffic.py --test         # 测试模型")
        print("\n示例:")
        print("  python train_traffic.py --train --epochs 50 --batch 16")
        print("  python train_traffic.py --test --model runs/train/traffic_yolov8/weights/best.pt")


if __name__ == '__main__':
    main()
