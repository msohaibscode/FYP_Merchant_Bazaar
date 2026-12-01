@echo off
title Merchant Bazaar Backend Server (Port 8000)
cd /d "%~dp0backend"
echo ========================================================
echo   Starting Merchant Bazaar FastAPI Backend on Port 8000
echo ========================================================
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
if %errorlevel% neq 0 (
    echo.
    echo Backend crashed or failed to start.
    pause
)

