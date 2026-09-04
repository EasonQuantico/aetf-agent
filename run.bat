@echo off
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
echo.
echo ========================================
echo   AETF-Agent - AI ETF 研究与策略验证平台
echo ========================================
echo.

cd /d "%~dp0"

REM 清除代理环境变量，防止代理拦截 localhost 请求
echo [INFO] 清除代理环境变量...
set "http_proxy="
set "https_proxy="
set "HTTP_PROXY="
set "HTTPS_PROXY="
set "all_proxy="
set "ALL_PROXY="
set "NO_PROXY=localhost,127.0.0.1,0.0.0.0"
set "no_proxy=localhost,127.0.0.1,0.0.0.0"
echo [OK] 代理环境变量已清除

REM 检查 Python 环境
echo [INFO] 检查 Python 环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 未安装或不在 PATH 中
    echo [INFO] 请安装 Python 3.10+: https://www.python.org/
    pause
    exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do echo [OK] Python %%i

REM 检查 Node.js 环境
echo [INFO] 检查 Node.js 环境...
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js 未安装或不在 PATH 中
    echo [INFO] 请安装 Node.js: https://nodejs.org/
    pause
    exit /b 1
)
for /f %%i in ('node --version') do echo [OK] Node.js %%i

REM 检查前端依赖
echo [INFO] 检查前端依赖...
if not exist "frontend\node_modules" (
    echo [INFO] 首次运行，安装前端依赖...
    cd frontend
    call npm install
    if errorlevel 1 (
        echo [ERROR] 前端依赖安装失败
        cd ..
        pause
        exit /b 1
    )
    cd ..
    echo [OK] 前端依赖安装完成
) else (
    echo [OK] 前端依赖已安装
)

REM 检查后端依赖
echo [INFO] 检查后端依赖...
python -c "import fastapi, pandas, akshare" >nul 2>&1
if errorlevel 1 (
    echo [INFO] 安装后端依赖...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] 后端依赖安装失败
        pause
        exit /b 1
    )
    echo [OK] 后端依赖安装完成
) else (
    echo [OK] 后端依赖已安装
)

REM 检查 .env 配置
if not exist ".env" (
    echo [WARN] .env 配置文件不存在
    if exist ".env.example" (
        copy .env.example .env >nul
        echo [INFO] 已从 .env.example 创建 .env 文件
        echo [INFO] 请编辑 .env 文件配置 LLM API Key（可选）
    )
)

echo.
echo ========================================
echo   启动服务
echo ========================================
echo.
echo [INFO] 正在启动 AETF-Agent...
echo.
echo [INFO] 服务地址:
echo   - API 后端:   http://localhost:8000
echo   - API 文档:   http://localhost:8000/docs
echo   - React 前端: http://localhost:5173
echo.
echo [INFO] 启动后将自动打开浏览器...
echo [INFO] 后端日志输出到 logs/api.log
echo [INFO] 按 Ctrl+C 可停止所有服务
echo.

REM 启动服务并打开浏览器
python run.py --frontend-react --api-only

pause
