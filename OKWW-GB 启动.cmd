@echo off
rem ==========================================================================
rem  OKWW-GB 一键启动（ok-ww + stealth 框架，整包自包含）
rem
rem    OKWW-GB 启动.cmd                部署/复用影子运行时 → 检测面预检 → 启动 ok-ww
rem    OKWW-GB 启动.cmd -SkipCheck     跳过预检直接启动
rem    OKWW-GB 启动.cmd -Yes           预检有暴露项也照常启动
rem    OKWW-GB 启动.cmd -NoLaunch      只部署+预检，不启动
rem    OKWW-GB 启动.cmd -Restore       把 ok-ww 还原为原版（卸掉框架）
rem
rem  整个 OKWW-GB 目录可以整体搬到任何位置（U 盘/别的盘），不依赖桌面上的 ok-ww。
rem  必须提权：ok-ww 注入输入需要管理员。
rem ==========================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
fltmc >nul 2>&1
if errorlevel 1 (
    set "OKWWGB_SELF=%~f0"
    set "OKWWGB_ARGS=%*"
    powershell -NoProfile -WindowStyle Hidden -Command "$a=$env:OKWWGB_ARGS; if ($a) { Start-Process -FilePath $env:OKWWGB_SELF -Verb RunAs -ArgumentList $a } else { Start-Process -FilePath $env:OKWWGB_SELF -Verb RunAs }"
    exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stealth\run.ps1" %*
set "RC=%ERRORLEVEL%"
rem 与 coco-ww-GB 行为一致：收敛时停留 6 秒展示预检结果再自动关窗；失败/暴露才留窗供排查
if not "%RC%"=="0" (
    echo.
    echo [exit code %RC%]
    pause
)
if "%RC%"=="0" timeout /t 6 >nul 2>&1
exit /b %RC%