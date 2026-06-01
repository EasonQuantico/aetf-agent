@echo off
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
title AETF-Agent - AI ETF Research Platform

echo.
echo ========================================
echo   AETF-Agent - AI ETF Research Platform
echo ========================================
echo.

cd /d "%~dp0"

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found in PATH
    echo [INFO] Please install Python 3.10+: https://python.org
    pause
    exit /b 1
)

REM Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js not found in PATH
    echo [INFO] Please install Node.js 18+: https://nodejs.org
    pause
    exit /b 1
)

REM Check .env file
if not exist ".env" (
    echo [WARN] .env file not found
    if exist ".env.example" (
        echo [INFO] Copying from .env.example...
        copy .env.example .env >nul
        echo [INFO] Please edit .env with your API keys
    )
)

REM Check frontend dependencies
if not exist "frontend\node_modules" (
    echo [INFO] Installing frontend dependencies...
    cd frontend
    call npm install
    if errorlevel 1 (
        echo [ERROR] Frontend dependency installation failed
        pause
        exit /b 1
    )
    cd ..
)

REM Check backend dependencies
echo [INFO] Checking backend dependencies...
python -c "import fastapi, pandas, akshare" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing backend dependencies...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Backend dependency installation failed
        pause
        exit /b 1
    )
)

echo.
echo [INFO] Starting AETF-Agent...
echo.

REM Start API backend in new window
echo [1/2] Starting API backend (port 8000)...
start "AETF-API" cmd /c "cd /d "%~dp0" && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

REM Wait for API to start
echo [INFO] Waiting for API to start...
timeout /t 3 /nobreak >nul

REM Check if API is running
curl -s http://localhost:8000/health >nul 2>&1
if errorlevel 1 (
    echo [WARN] API may still be starting...
    timeout /t 5 /nobreak >nul
)

REM Start React frontend in new window
echo [2/2] Starting React frontend (port 5173)...
start "AETF-Frontend" cmd /c "cd /d "%~dp0\frontend" && npm run dev"

REM Wait for frontend to start
echo [INFO] Waiting for frontend to start...
timeout /t 5 /nobreak >nul

echo.
echo ========================================
echo   Services Started Successfully!
echo ========================================
echo.
echo   API Backend:  http://localhost:8000
echo   API Docs:     http://localhost:8000/docs
echo   Frontend:     http://localhost:5173
echo.
echo ========================================
echo.

REM Open browser
echo [INFO] Opening browser...
start http://localhost:5173

echo [INFO] Press any key to stop all services...
pause >nul

REM Stop services
echo [INFO] Stopping services...
taskkill /FI "WINDOWTITLE eq AETF-API*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AETF-Frontend*" /F >nul 2>&1
echo [INFO] Services stopped
pause
