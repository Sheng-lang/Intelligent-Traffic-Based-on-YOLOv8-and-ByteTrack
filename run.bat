@echo off
chcp 65001 >nul 2>&1
REM 智能交通分析平台 - 启动脚本

echo ========================================
echo 智能交通分析平台
echo ========================================
echo.

REM 检查Python环境
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found, please install Python 3.8+
    pause
    exit /b 1
)

REM 安装依赖
echo [1/3] Installing dependencies...
pip install -r requirements.txt

REM 创建必要目录
echo [2/3] Creating directories...
if not exist "logs" mkdir logs
if not exist "uploads" mkdir uploads
if not exist "weights" mkdir weights
if not exist "output" mkdir output

REM 启动系统
echo [3/3] Ready...
echo.
echo Please select mode:
echo   1. Start Web Server
echo   2. Process Video
echo   3. Process Images
echo   4. Use Camera
echo   0. Exit
echo.

set /p choice=Enter option (0-4):

if "%choice%"=="1" (
    echo Starting Web Server...
    python -m traffic_system.web.app
    goto end
)

if "%choice%"=="2" (
    set /p video_path=Enter video path:
    echo Processing: %video_path%
    python main.py --video "%video_path%"
    goto end
)

if "%choice%"=="3" (
    set /p folder_path=Enter image folder path:
    echo Processing: %folder_path%
    python main.py --folder "%folder_path%"
    goto end
)

if "%choice%"=="4" (
    echo Starting Camera...
    python main.py --camera
    goto end
)

if "%choice%"=="0" (
    goto end
)

echo Invalid option
pause
exit /b 1

:end
pause
