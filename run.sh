#!/bin/bash
# 智能交通分析平台 - 启动脚本

echo "========================================"
echo "智能交通分析平台"
echo "========================================"
echo ""

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未找到Python，请先安装Python 3.8+"
    exit 1
fi

# 检查pip
if ! command -v pip &> /dev/null; then
    echo "[错误] 未找到pip"
    exit 1
fi

# 安装依赖
echo "[1/3] 安装依赖包..."
pip install -r requirements.txt

# 创建必要目录
echo "[2/3] 创建目录结构..."
mkdir -p logs uploads weights output

# 启动系统
echo "[3/3] 启动系统..."
echo ""
echo "请选择运行模式:"
echo "  1. 启动Web服务"
echo "  2. 处理视频文件"
echo "  3. 处理图片文件夹"
echo "  4. 使用摄像头"
echo "  0. 退出"
echo ""

read -p "请输入选项 (0-4): " choice

case $choice in
    1)
        echo "启动Web服务..."
        python3 -m traffic_system.web.app
        ;;
    2)
        read -p "请输入视频文件路径: " video_path
        echo "处理视频: $video_path"
        python3 main.py --video "$video_path"
        ;;
    3)
        read -p "请输入图片文件夹路径: " folder_path
        echo "处理文件夹: $folder_path"
        python3 main.py --folder "$folder_path"
        ;;
    4)
        echo "启动摄像头..."
        python3 main.py --camera
        ;;
    0)
        echo "退出"
        ;;
    *)
        echo "无效选项"
        ;;
esac
