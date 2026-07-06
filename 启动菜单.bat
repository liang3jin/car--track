@echo off
chcp 65001 >nul
title 车辆计数系统 - 启动菜单

:menu
cls
echo.
echo ========================================
echo  🚗 车辆检测计数系统
echo      启动菜单
echo ========================================
echo.
echo 选择运行方式:
echo.
echo  1. 🌐 Web 界面 (推荐新手)
echo     - 浏览器访问
echo     - 最简单易用
echo.
echo  2. 🖥️  桌面应用 (专业版)
echo     - 独立窗口
echo     - 功能完整
echo.
echo  3. 📊 原始脚本 (main.py)
echo     - OpenCV 窗口
echo     - 最小依赖
echo.
echo  4. 📦 打包为 EXE
echo     - 生成独立可执行文件
echo     - 可在其他电脑运行
echo.
echo  0. 退出
echo.

set /p choice="请输入选择 (0-4): "

if "%choice%"=="1" goto web
if "%choice%"=="2" goto desktop
if "%choice%"=="3" goto main
if "%choice%"=="4" goto package
if "%choice%"=="0" goto exit
echo ❌ 无效选择
timeout /t 2 >nul
goto menu

:web
echo.
echo 正在启动 Web 界面...
echo.
set PYTHON=D:\Anaconda\envs\car-tracking\python.exe
"%PYTHON%" -m streamlit run app.py --logger.level=error
goto menu

:desktop
echo.
echo 正在启动桌面应用...
echo.
set PYTHON=D:\Anaconda\envs\car-tracking\python.exe
"%PYTHON%" app_pyqt5.py
goto menu

:main
echo.
echo 正在启动原始脚本...
echo.
set PYTHON=D:\Anaconda\envs\car-tracking\python.exe
"%PYTHON%" main.py
goto menu

:package
echo.
echo 正在启动打包工具...
echo.
call 打包为EXE_无激活.bat
goto menu

:exit
echo.
echo 👋 再见！
echo.
exit /b 0
