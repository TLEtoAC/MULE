@echo off
echo =========================================
echo   DETECTRA Backend Server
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

REM Check if dependencies are installed
python -c "import fastapi, uvicorn, pandas, numpy, networkx, websockets, aiofiles" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    python -m pip install fastapi uvicorn python-multipart pandas numpy networkx websockets aiofiles --user
)

echo.
echo Starting backend server on http://localhost:8000
echo WebSocket available at ws://localhost:8000/ws
echo.
echo Press Ctrl+C to stop
echo.

python main.py
