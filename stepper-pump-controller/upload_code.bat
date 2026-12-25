@echo off
set "DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%DIR%upload_to_uno.ps1"
echo.
pause
