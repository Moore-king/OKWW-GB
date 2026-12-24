@echo off
rem ==========================================================================
rem  OKWW-GB launcher (self-contained, one single entry point)
rem
rem    <this cmd>                  rotate identity, then start ok-ww
rem    <this cmd> -SkipCheck       skip preflight check
rem    <this cmd> -Yes             start even if exposure items found
rem    <this cmd> -NoLaunch        rotate + deploy + preflight, no start
rem    <this cmd> -Restore         restore ok-ww to stock (no rotation)
rem
rem  Every launch rotates the machine seed first (close old shadow host,
rem  sweep old shadows, write a new seed), then stealth\run.ps1 rebuilds the
rem  shadow runtime with the new seed and starts ok-ww. One launch = one fresh
rem  neutral identity. The whole folder can be moved anywhere (USB/other drive).
rem  Must be elevated: ok-ww input injection needs admin rights.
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

rem -Restore must not rotate the identity: it removes the framework.
set "DO_ROTATE=1"
for %%A in (%*) do (
    if /I "%%~A"=="-Restore" set "DO_ROTATE=0"
)
set "OKWW_GB_ROTATE=%DO_ROTATE%"
set "OKWW_GB_ENTRY=%~dp0stealth\run.ps1"
if "%DO_ROTATE%"=="1" (
    echo.
    echo [identity] rotating seed before launch...
)
rem P1-6: one entry; script text is loaded through the env path so the child
rem command line carries neither the install path nor the launcher folder.
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([ScriptBlock]::Create([IO.File]::ReadAllText($env:OKWW_GB_ENTRY))) %*"
set "RC=%ERRORLEVEL%"
rem Same behavior as existing launcher: on clean exit stay 6s to show result;
rem on failure/exposure keep the window open for troubleshooting.
if not "%RC%"=="0" (
    echo.
    echo [exit code %RC%]
    pause
)
if "%RC%"=="0" timeout /t 6 >nul 2>&1
exit /b %RC%
