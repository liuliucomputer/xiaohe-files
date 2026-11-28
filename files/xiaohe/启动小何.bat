@echo off
setlocal
chcp 65001 >nul
title Xiaohe Dev
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found:
    echo %~dp0.venv
    pause
    exit /b 1
)

".venv\Scripts\python.exe" "scripts\launch_chat.py" %*
set "exit_code=%errorlevel%"

if not "%exit_code%"=="0" (
    echo.
    echo [ERROR] Xiaohe exited with code %exit_code%.
    pause
)

exit /b %exit_code%
