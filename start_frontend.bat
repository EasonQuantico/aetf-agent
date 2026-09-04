@echo off
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
echo.
echo ========================================
echo   AETF-Agent - 启动 React 前端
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

echo.
echo [INFO] 启动 React 前端...
echo [INFO] 前端地址: http://localhost:5173
echo [INFO] 按 Ctrl+C 可停止前端服务
echo.

REM 启动前端
cd frontend
npm run dev

pause
