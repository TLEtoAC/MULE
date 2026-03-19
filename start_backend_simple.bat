@echo off
echo =========================================
echo   DETECTRA Backend Server (Simple)
echo =========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed
    pause
    exit /b 1
)

REM Check if backend directory exists
if not exist "backend" (
    echo Error: backend directory not found
    pause
    exit /b 1
)

cd backend

echo Installing dependencies globally (this may take a few minutes)...
echo.

REM Install dependencies without virtual environment
python -m pip install --upgrade pip
python -m pip install fastapi uvicorn[standard] python-multipart pandas numpy networkx websockets aiofiles

echo.
echo Starting backend server on http://localhost:8000
echo WebSocket available at ws://localhost:8000/ws
echo.
echo Press Ctrl+C to stop
echo.

python main.py
