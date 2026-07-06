@echo off
REM 直接运行 - 不需要激活环境
REM 使用环境的 Python 完整路径

chcp 65001 >nul
title 打包应用为 EXE

echo.
echo ========================================
echo  📦 应用打包工具
echo  正在打包车辆计数系统...
echo ========================================
echo.

REM 环境 Python 的完整路径
set PYTHON=D:\Anaconda\envs\car-tracking\python.exe

REM 检查 Python 是否存在
if not exist "%PYTHON%" (
    echo ❌ 错误: 找不到 Python
    echo 位置: %PYTHON%
    pause
    exit /b 1
)

echo ✅ 找到 Python: %PYTHON%

REM 检查 PyInstaller
echo.
echo 检查 PyInstaller...
"%PYTHON%" -c "import PyInstaller" >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在安装 PyInstaller...
    "%PYTHON%" -m pip install PyInstaller -q
    if %errorlevel% neq 0 (
        echo ❌ PyInstaller 安装失败
        pause
        exit /b 1
    )
)

echo ✅ PyInstaller 已就绪

echo.
echo 选择要打包的应用:
echo.
echo 1. Web应用 (Streamlit)
echo 2. 桌面应用 (PyQt5)
echo 3. 原始脚本 (main.py)
echo.

set /p choice="请输入选择 (1/2/3): "

if "%choice%"=="1" (
    echo.
    echo 正在打包 Streamlit 应用...
    "%PYTHON%" -m PyInstaller --onefile ^
        --windowed ^
        --distpath dist ^
        -n "车辆计数系统-Web版" ^
        app.py
    
    if %errorlevel% equ 0 (
        echo.
        echo ✅ 打包成功！
        echo 应用位置: dist\车辆计数系统-Web版.exe
    ) else (
        echo ❌ 打包失败
    )
) else if "%choice%"=="2" (
    echo.
    echo 正在打包 PyQt5 应用...
    "%PYTHON%" -m PyInstaller --onefile ^
        --windowed ^
        --distpath dist ^
        -n "车辆计数系统-桌面版" ^
        app_pyqt5.py
    
    if %errorlevel% equ 0 (
        echo.
        echo ✅ 打包成功！
        echo 应用位置: dist\车辆计数系统-桌面版.exe
    ) else (
        echo ❌ 打包失败
    )
) else if "%choice%"=="3" (
    echo.
    echo 正在打包原始脚本...
    "%PYTHON%" -m PyInstaller --onefile ^
        --windowed ^
        --distpath dist ^
        -n "车辆计数系统-原始版" ^
        main.py
    
    if %errorlevel% equ 0 (
        echo.
        echo ✅ 打包成功！
        echo 应用位置: dist\车辆计数系统-原始版.exe
    ) else (
        echo ❌ 打包失败
    )
) else (
    echo ❌ 无效选择
)

echo.
pause
