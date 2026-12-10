@echo off
rem MCWW shadow fix v1.5 (ASCII only).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0apply_fix.ps1" %*
if errorlevel 1 pause
exit /b %ERRORLEVEL%