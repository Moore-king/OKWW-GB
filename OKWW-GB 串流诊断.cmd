@echo off
rem ==========================================================================
rem  OKWW-GB streaming environment diagnostic (read-only).
rem  ASCII-only content on purpose: cmd.exe parses batch files with the OEM
rem  codepage, so any non-ASCII byte here would be mangled on double-click.
rem  Runs elevated like the real launcher (window enumeration depends on the
rem  integrity level); if UAC is declined it still runs non-elevated and the
rem  report itself states which context was used.
rem ==========================================================================
setlocal
cd /d "%~dp0"
fltmc >nul 2>&1
if errorlevel 1 (
    set "DIAG_SELF=%~f0"
    powershell -NoProfile -Command "Start-Process -FilePath $env:DIAG_SELF -Verb RunAs" 2>nul
    if errorlevel 1 goto RUN
    exit /b
)
:RUN
"%~dp0ok-ww\data\apps\ok-ww\python\python.exe" "%~dp0streaming_diag.py"
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo [exit code %RC%]
)
pause
exit /b %RC%
