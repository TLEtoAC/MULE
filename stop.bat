@echo off
setlocal EnableExtensions
echo Stopping DETECTRA...
for %%p in (5001 5173) do (
  for /f "tokens=5" %%i in ('netstat -ano ^| findstr /r /c:":%%p .*LISTENING"') do (
    taskkill /pid %%i /t /f >nul 2>nul && echo   stopped process on port %%p
  )
)
taskkill /fi "WINDOWTITLE eq DETECTRA backend*" /t /f >nul 2>nul
taskkill /fi "WINDOWTITLE eq DETECTRA frontend*" /t /f >nul 2>nul
echo Done.
