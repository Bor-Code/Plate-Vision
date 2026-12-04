@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run_local.ps1" -Mode api %*
if errorlevel 1 (
    echo.
    pause
    exit /b %errorlevel%
)
