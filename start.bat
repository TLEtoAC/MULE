@echo off
:: ============================================================
::  DETECTRA — Full Stack Launcher (Windows)
::  Opens each service in its own titled terminal window.
::  Close this window or press Ctrl+C to stop the launcher.
:: ============================================================

setlocal EnableDelayedExpansion

set ROOT=%~dp0
:: Strip trailing backslash
if "%ROOT:~-1%"=="\" set ROOT=%ROOT:~0,-1%

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║        DETECTRA — Full Stack Launcher            ║
echo  ╚══════════════════════════════════════════════════╝
echo.

:: ── Create log directory ─────────────────────────────────────
if not exist "%ROOT%\.logs" mkdir "%ROOT%\.logs"

:: ── Copy bank logos into bank-web public folder ───────────────
set LOGO_SRC=%ROOT%\web\src\features\banks\bank_section\logo banks
set LOGO_DST=%ROOT%\web\src\features\banks\bank_section\bank-web\public\assets\logos
if not exist "%LOGO_DST%" mkdir "%LOGO_DST%"
copy /Y "%LOGO_SRC%\sbi logo.jpg"                  "%LOGO_DST%\sbi.jpg"   >nul 2>&1
copy /Y "%LOGO_SRC%\HDFC-Bank-logo.jpg"            "%LOGO_DST%\hdfc.jpg"  >nul 2>&1
copy /Y "%LOGO_SRC%\axis bank logo.jpg"            "%LOGO_DST%\axis.jpg"  >nul 2>&1
copy /Y "%LOGO_SRC%\pnb logo.jpg"                  "%LOGO_DST%\pnb.jpg"   >nul 2>&1
copy /Y "%LOGO_SRC%\bank-of-maharashtra logo.jpg"  "%LOGO_DST%\bom.jpg"   >nul 2>&1
echo [LOGOS] Bank logos copied to public/assets/logos/

:: ── Detect Python ────────────────────────────────────────────
set PYTHON=python
if exist "%ROOT%\venv\Scripts\python.exe" (
    set PYTHON=%ROOT%\venv\Scripts\python.exe
)

:: ────────────────────────────────────────────────────────────
::  BACKENDS
:: ────────────────────────────────────────────────────────────

echo [1/6] Starting Main Backend (port 5001)...
start "DETECTRA | Main Backend :5001" /D "%ROOT%\backend" cmd /k "%PYTHON% server.py"

echo [2/6] Starting Bank Backend (port 5002)...
start "DETECTRA | Bank Backend :5002" /D "%ROOT%\web\src\features\banks\bank_section\backend" cmd /k "%PYTHON% server.py"

echo [3/6] Starting RBI Backend (port 5003)...
start "DETECTRA | RBI Backend :5003" /D "%ROOT%\web\src\features\rbi\rbi_section\backend" cmd /k "%PYTHON% server.py"

:: ────────────────────────────────────────────────────────────
::  FRONTENDS
:: ────────────────────────────────────────────────────────────

echo [4/6] Starting Main Web (port 5173)...
start "DETECTRA | Main Web :5173" /D "%ROOT%\web" cmd /k "npm run dev"

echo [5/6] Starting Bank Web (port 5175)...
start "DETECTRA | Bank Web :5175" /D "%ROOT%\web\src\features\banks\bank_section\bank-web" cmd /k "npm run dev"

echo [6/6] Starting RBI Web (port 5174)...
start "DETECTRA | RBI Web :5174" /D "%ROOT%\web\src\features\rbi\rbi_section\rbi-web" cmd /k "npm run dev"

:: ────────────────────────────────────────────────────────────
::  Summary
:: ────────────────────────────────────────────────────────────
echo.
echo  All 6 services launched in separate windows.
echo.
echo    Main Website   -^>  http://localhost:5173
echo    Bank Portal    -^>  http://localhost:5175  (embedded in main)
echo    RBI Portal     -^>  http://localhost:5174  (embedded in main)
echo    Main Backend   -^>  http://localhost:5001/api/health
echo    Bank Backend   -^>  http://localhost:5002/api/auth/banks
echo    RBI Backend    -^>  http://localhost:5003/api/health
echo.
echo  Each service runs in its own titled CMD window.
echo  Close those windows individually to stop each service.
echo.
pause
