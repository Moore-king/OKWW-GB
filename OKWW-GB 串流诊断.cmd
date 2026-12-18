@echo off
rem ==========================================================================
rem  OKWW-GB 串流诊断：在本机采集 moonlight 窗口匹配环境的真实数据，
rem  结果打印到窗口并写入本目录的 串流诊断结果.txt。只读，不改任何东西。
rem  与正式启动一致使用管理员权限（窗口枚举行为与权限等级相关）。
rem ==========================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
fltmc >nul 2>&1
if errorlevel 1 (
    set "DIAG_SELF=%~f0"
    powershell -NoProfile -Command "Start-Process -FilePath $env:DIAG_SELF -Verb RunAs"
    exit /b
)
"%~dp0ok-ww\data\apps\ok-ww\python\python.exe" "%~dp0串流诊断.py"
echo.
pause
