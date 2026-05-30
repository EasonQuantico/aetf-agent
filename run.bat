@echo off
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
echo.
echo ========================================
echo   AETF-Agent - AI ETF 研究与策略验证平台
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

REM 检查 Node.js 环境
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js 未安装或不在 PATH 中
    echo [INFO] 请安装 Node.js: https://nodejs.org/
    pause
    exit /b 1
)

REM 检查前端依赖
if not exist "frontend\node_modules" (
    echo [INFO] 安装前端依赖...
    cd frontend
    call npm install
    cd ..
)

REM 检查后端依赖
echo [INFO] 检查后端依赖...
python -c "import fastapi, pandas, akshare" >nul 2>&1
if errorlevel 1 (
    echo [INFO] 安装后端依赖...
    pip install -r requirements.txt
)

REM 启动
echo.
echo [INFO] 启动 AETF-Agent...
echo [INFO] API 后端: http://localhost:8000
echo [INFO] React 前端: http://localhost:5173
echo.
python run.py --frontend-react --api-only --no-browser
pause
