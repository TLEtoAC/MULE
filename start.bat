@echo off
:: ============================================================
::  DETECTRA — Full Stack Launcher (Windows)
::  Starts all 6 services + sets up SAR venv if needed.
:: ============================================================
setlocal EnableDelayedExpansion

set ROOT=%~dp0
if "%ROOT:~-1%"=="\" set ROOT=%ROOT:~0,-1%

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║        DETECTRA — Full Stack Launcher            ║
echo  ╚══════════════════════════════════════════════════╝
echo.

:: ── Create log directory ─────────────────────────────────────
if not exist "%ROOT%\.logs" mkdir "%ROOT%\.logs"

:: ── Copy bank logos ───────────────────────────────────────────
set LOGO_SRC=%ROOT%\web\src\features\banks\bank_section\logo banks
set LOGO_DST=%ROOT%\web\src\features\banks\bank_section\bank-web\public\assets\logos
if not exist "%LOGO_DST%" mkdir "%LOGO_DST%"
copy /Y "%LOGO_SRC%\sbi logo.jpg"                  "%LOGO_DST%\sbi.jpg"   >nul 2>&1
copy /Y "%LOGO_SRC%\HDFC-Bank-logo.jpg"            "%LOGO_DST%\hdfc.jpg"  >nul 2>&1
copy /Y "%LOGO_SRC%\axis bank logo.jpg"            "%LOGO_DST%\axis.jpg"  >nul 2>&1
copy /Y "%LOGO_SRC%\pnb logo.jpg"                  "%LOGO_DST%\pnb.jpg"   >nul 2>&1
copy /Y "%LOGO_SRC%\bank-of-maharashtra logo.jpg"  "%LOGO_DST%\bom.jpg"   >nul 2>&1
echo [LOGOS] Bank logos copied.

:: ── Detect Python (prefer project venv) ──────────────────────
set PYTHON=python
if exist "%ROOT%\venv\Scripts\python.exe" (
    set PYTHON=%ROOT%\venv\Scripts\python.exe
    echo [PYTHON] Using project venv: %PYTHON%
) else (
    echo [PYTHON] Using system python
)

:: ── SAR setup ─────────────────────────────────────────────────
:: ragv3.py now uses Groq via stdlib urllib — no separate venv needed.
:: It will use the same Python as the main backend.
echo [SAR] SAR uses Groq (same key as backend/.env) — no extra setup needed.

:: ── Check GROQ_API_KEY in SAR/.env ───────────────────────────
findstr /C:"GROQ_API_KEY=gsk_" "%ROOT%\SAR\.env" >nul 2>&1
if errorlevel 1 (
    echo [SAR] WARNING: GROQ_API_KEY not found in SAR\.env
    echo [SAR] Copy your key from backend\.env into SAR\.env
)

:: ────────────────────────────────────────────────────────────
::  BACKENDS
:: ────────────────────────────────────────────────────────────

echo [1/6] Starting Main Backend (port 5001)...
start "DETECTRA | Main Backend :5001" /D "%ROOT%\backend" cmd /k ""%PYTHON%" server.py"

echo [2/6] Starting Bank Backend (port 5002)...
start "DETECTRA | Bank Backend :5002" /D "%ROOT%\web\src\features\banks\bank_section\backend" cmd /k ""%PYTHON%" server.py"

echo [3/6] Starting RBI Backend (port 5003)...
start "DETECTRA | RBI Backend :5003" /D "%ROOT%\web\src\features\rbi\rbi_section\backend" cmd /k ""%PYTHON%" server.py"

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
echo  All 6 services launched.
echo.
echo    Main Website   -^>  http://localhost:5173
echo    Bank Portal    -^>  http://localhost:5175
echo    RBI Portal     -^>  http://localhost:5174
echo    Main Backend   -^>  http://localhost:5001/api/health
echo    Bank Backend   -^>  http://localhost:5002/api/auth/banks
echo    RBI Backend    -^>  http://localhost:5003/api/health
echo.
echo  Upload ^& Analyze: http://localhost:5173/#analysis
echo  SAR Intel:         http://localhost:5173/#sar
echo.
echo  NOTE: First upload will run the full pipeline (5-10 min).
echo  NOTE: SAR uses Groq — key is in backend\.env and SAR\.env
echo.
pause
