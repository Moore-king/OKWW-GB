@echo off
chcp 65001 >nul
setlocal EnableExtensions
rem Emergency updater: run the in-app update engine directly.
rem Use this when the app itself cannot start. ASCII only (cmd mis-parses CJK).
rem Layout note: this script lives in the package root; the app dir is ok-ww\data\apps\ok-ww\.
rem Line endings MUST be CRLF: convert if git shows LF (eol=crlf in .gitattributes).
set "APPDIR=%~dp0ok-ww\data\apps\ok-ww"
fltmc >nul 2>&1
if errorlevel 1 (
    set "SELF=%~f0"
    set "SELFARGS=%*"
    powershell -NoProfile -Command "$a=$env:SELFARGS; if ($a) { Start-Process -FilePath $env:SELF -Verb RunAs -ArgumentList $a } else { Start-Process -FilePath $env:SELF -Verb RunAs }"
    exit /b
)
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONSTARTUP="
set "PYTHONUSERBASE="
set "PYTHONEXECUTABLE="
set "VIRTUAL_ENV="
set "CONDA_PREFIX="
set "CONDA_DEFAULT_ENV="
set "PYAPPIFY_APP_VERSION="
set "PYAPPIFY_APP_STARTING_VERSION="
set "PYAPPIFY_APP_JSON_PATH=%APPDIR%\app.json"
set "PYAPPIFY_PACKAGE_DIR=%APPDIR%"
set "PYAPPIFY_UPGRADEABLE=0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONNOUSERSITE=1"
set "PYTHONUNBUFFERED=1"

echo Select update source (Enter = auto: GitHub first, then CN mirror):
echo   [1] GitHub
echo   [2] CN mirror (CNB first, then AtomGit)
echo   [3] Auto
set "SRC="
set /p "SRC=Your choice (1/2/3): "
if "%SRC%"=="1" set "PYAPPIFY_UPDATE_SOURCE=github"
if "%SRC%"=="2" set "PYAPPIFY_UPDATE_SOURCE=http"

cd /d "%APPDIR%\working"
"%APPDIR%\python\python.exe" -m pyappify.package_update --run-cmd "%~dp0OKWW-GB 启动.cmd" %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo Update exited with code %RC%. If it keeps failing, download the full
    echo package from the release page and extract it OVER the old folder
    echo ^(your config.yaml, data, logs and stealth.json seed are kept^).
    pause
)
exit /b %RC%
