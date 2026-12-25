@echo off
set "DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%DIR%serial_console.ps1"
echo.
pause
