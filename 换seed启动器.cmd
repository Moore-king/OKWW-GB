@echo off
rem ==============================================================
rem  OKWW-GB seed rotator launcher: one launch = one identity.
rem  Chain: this cmd -> seed_rotator.py -> main launcher cmd.
rem  Elevation matches the main launcher (input injection needs
rem  admin). Comments are ASCII-only; all UI text lives in the
rem  python script (seed_rotator.py).
rem ==============================================================
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%~dp0ok-ww\data\apps\ok-ww\python\python.exe"
set "SCRIPT=%~dp0seed_rotator.py"
if not exist "%PY%" (
    echo [ERROR] bundled python not found:
    echo   %PY%
    pause
    exit /b 1
)
if not exist "%SCRIPT%" (
    echo [ERROR] seed_rotator.py not found next to this cmd.
    pause
    exit /b 1
)
fltmc >nul 2>&1
if errorlevel 1 (
    set "OKWWGB_SEEDSELF=%~f0"
    set "OKWWGB_SEEDARGS=%*"
    powershell -NoProfile -WindowStyle Hidden -Command "$a=$env:OKWWGB_SEEDARGS; if ($a) { Start-Process -FilePath $env:OKWWGB_SEEDSELF -Verb RunAs -ArgumentList $a } else { Start-Process -FilePath $env:OKWWGB_SEEDSELF -Verb RunAs }"
    exit /b
)
"%PY%" "%SCRIPT%" %*
exit /b %ERRORLEVEL%
