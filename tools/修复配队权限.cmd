@echo off
rem ==========================================================================
rem  修复配队目录权限
rem
rem  症状：configs\custom_teams 下个别队伍目录只有管理员读得到，普通权限
rem        （备份工具、搜索、复制到别的盘）会报"拒绝访问"。
rem  做法：把目录所有权收回给 Administrators，再把 ACL 重置为继承。
rem  只动 configs\custom_teams 下的一层队伍目录，不碰里面的 .py 内容。
rem ==========================================================================
setlocal
set "ROOT=%~dp0..\ok-ww\data\apps\ok-ww\working\configs\custom_teams"

fltmc >nul 2>&1
if errorlevel 1 (
    echo 需要管理员权限，正在提权……
    powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

if not exist "%ROOT%" (
    echo [x] 找不到目录：%ROOT%
    pause
    exit /b 2
)

echo 目标目录：%ROOT%
echo.
for /d %%D in ("%ROOT%\*") do (
    echo   处理 %%~nxD
    takeown /f "%%~fD" /r /d y >nul 2>&1
    icacls "%%~fD" /reset /t /c /q >nul 2>&1
)
echo.
echo [ok] 权限已重置为继承。重新双击 OKWW-GB 启动.cmd 生效。
pause
exit /b 0
