@echo off
REM 直接运行 - 不需要激活环境
REM 使用环境的 Python 完整路径

chcp 65001 >nul
title 车辆计数系统 - Web界面

echo.
echo ========================================
echo  🚗 车辆检测计数系统
echo  Web 界面启动
echo ========================================
echo.

REM 环境 Python 的完整路径
set PYTHON=D:\Anaconda\envs\car-tracking\python.exe

REM 检查 Python 是否存在
if not exist "%PYTHON%" (
    echo ❌ 错误: 找不到 Python
    echo 位置: %PYTHON%
    echo.
    echo 请确保 Anaconda 已安装在: D:\Anaconda
    pause
    exit /b 1
)

echo ✅ 找到 Python: %PYTHON%
echo.
echo 启动应用中...
echo.

REM 直接运行应用
"%PYTHON%" -m streamlit run app.py --logger.level=error

pause
