@echo off
chcp 65001 >nul
setlocal
rem Emergency updater: run the in-app update engine directly.
rem Use this when the app itself cannot start. ASCII only (cmd mis-parses CJK).
fltmc >nul 2>&1
if errorlevel 1 (
    set "SELF=%~f0"
    powershell -NoProfile -Command "Start-Process -FilePath $env:SELF -Verb RunAs"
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
set "PYAPPIFY_APP_JSON_PATH=%~dp0data\apps\ok-ww\app.json"
set "PYAPPIFY_PACKAGE_DIR=%~dp0"
set "PYAPPIFY_UPGRADEABLE=0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONNOUSERSITE=1"
cd /d "%~dp0data\apps\ok-ww\working"
"%~dp0python\python.exe" -m pyappify.package_update --yes
if errorlevel 1 pause
