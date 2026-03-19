@echo off
echo =========================================
echo   DETECTRA Frontend
echo =========================================
echo.

REM Check if Node.js is installed
node --version >nul 2>&1
if errorlevel 1 (
    echo Error: Node.js is not installed
    pause
    exit /b 1
)

REM Check if frontend directory exists
if not exist "frontend" (
    echo Error: frontend directory not found
    pause
    exit /b 1
)

cd frontend

REM Check if node_modules exists
if not exist "node_modules" (
    echo Installing dependencies...
    call npm install
)

echo.
echo Starting frontend on http://localhost:3000
echo.
echo Press Ctrl+C to stop
echo.

call npm run dev
