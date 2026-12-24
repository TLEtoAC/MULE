@echo off
setlocal EnableExtensions
title DETECTRA launcher
cd /d "%~dp0"

echo.
echo  ============================================
echo    DETECTRA - starting backend and frontend
echo  ============================================
echo.

rem ---------- 1. Find Python (project .venv first, then py launcher, then python) ----------
set "PYEXE="
if exist ".venv\Scripts\python.exe" set "PYEXE=%CD%\.venv\Scripts\python.exe"
if not defined PYEXE (
  where py >nul 2>nul && for /f "delims=" %%i in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
)
if not defined PYEXE (
  where python >nul 2>nul && for /f "delims=" %%i in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
)
if not defined PYEXE (
  echo  [error] Python was not found. Install Python 3.10+ from https://www.python.org/downloads/
  echo          and tick "Add python.exe to PATH" during setup.
  goto :fail
)

rem ---------- 2. Python packages and SAR key ----------
echo  [1/4] Checking Python packages...
"%PYEXE%" tools\setup_check.py
if errorlevel 1 goto :fail
echo.

rem ---------- 3. Node.js and frontend packages ----------
echo  [2/4] Checking Node.js...
where npm >nul 2>nul
if errorlevel 1 (
  echo  [error] Node.js was not found. Install the LTS version from https://nodejs.org/
  goto :fail
)
if not exist "web\node_modules\vite" (
  echo  Installing frontend packages, this can take a few minutes...
  pushd web
  call npm ci --no-audit --no-fund
  if errorlevel 1 ( popd & echo  [error] npm install failed. & goto :fail )
  popd
) else (
  echo   [ok] Frontend packages are installed
)
echo.

rem ---------- 4. Backend on port 5001 ----------
echo  [3/4] Starting backend on http://localhost:5001 ...
netstat -ano | findstr /r /c:":5001 .*LISTENING" >nul
if not errorlevel 1 (
  echo   [ok] Backend is already running
) else (
  start "DETECTRA backend" /d "%CD%" cmd /k ""%PYEXE%" backend\server.py"
)
call :wait "http://127.0.0.1:5001/health" 90 backend
if errorlevel 1 goto :fail
echo.

rem ---------- 5. Frontend on port 5173 ----------
echo  [4/4] Starting frontend on http://localhost:5173 ...
netstat -ano | findstr /r /c:":5173 .*LISTENING" >nul
if not errorlevel 1 (
  echo   [ok] Frontend is already running
) else (
  start "DETECTRA frontend" /d "%CD%\web" cmd /k "npm run dev -- --port 5173 --strictPort"
)
call :wait "http://localhost:5173/" 90 frontend
if errorlevel 1 goto :fail

if not defined DETECTRA_NO_BROWSER start "" "http://localhost:5173/"

echo.
echo  ============================================
echo    DETECTRA is running
echo  ============================================
echo    Website : http://localhost:5173/
echo    Backend : http://localhost:5001/health
echo.
echo    The login screen uses Windows Hello (PIN, fingerprint or face).
echo    Safety hub: use the "Safety hub NEW" button in the top bar.
echo    To stop: close the two DETECTRA windows, or run stop.bat
echo.
if not defined DETECTRA_NO_PROMPT pause
exit /b 0

rem ---------- helper: wait until a URL answers ----------
:wait
set /a "_left=%~2"
:wait_loop
curl -s -o nul -m 2 "%~1" >nul 2>nul
if not errorlevel 1 (
  echo   [ok] %~3 is ready
  exit /b 0
)
set /a "_left-=2"
if %_left% LEQ 0 (
  echo  [error] The %~3 did not start. Check the "DETECTRA %~3" window for the error.
  exit /b 1
)
ping -n 3 127.0.0.1 >nul
goto :wait_loop

:fail
echo.
echo  Startup stopped. Fix the problem above and run start.bat again.
if not defined DETECTRA_NO_PROMPT pause
exit /b 1
