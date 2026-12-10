@echo off
chcp 65001 >nul
rem Hang dump helper. Double-click, approve UAC, wait for Notepad.
setlocal
cd /d "%~dp0"
fltmc >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
set "PY=%~dp0..\ok-ww\data\apps\ok-ww\python\python.exe"
"%PY%" "%~dp0dump_hang.py" %*
echo.
pause
