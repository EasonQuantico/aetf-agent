@echo off
chcp 65001 >nul 2>&1
echo.
echo ========================================
echo   AETF-Agent - AI ETF 研究平台
echo ========================================
echo.

cd /d "%~dp0"

REM 检查 Python 环境
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 未安装或不在 PATH 中
    pause
    exit /b 1
)

REM 检查依赖
echo [INFO] 检查依赖...
python -c "import streamlit, pandas, akshare" >nul 2>&1
if errorlevel 1 (
    echo [INFO] 安装依赖...
    pip install -r requirements.txt
)

REM 启动
echo [INFO] 启动 AETF-Agent...
echo [INFO] 浏览器访问: http://localhost:8501
echo.
python run.py --frontend-only --no-browser
pause