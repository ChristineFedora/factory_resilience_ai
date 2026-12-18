@echo off
REM Incident Platform Startup Script for Windows
REM This script starts both the backend and frontend

echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║                                                            ║
echo ║      INCIDENT PLATFORM - STARTUP SCRIPT                   ║
echo ║                                                            ║
echo ╚════════════════════════════════════════════════════════════╝
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Get the directory where this script is located
set SCRIPT_DIR=%~dp0

REM Set up the backend
echo [1/2] Starting Backend API (port 5000)...
echo.
echo To stop the backend, press CTRL+C in this window
echo.
start "Incident Platform Backend" /D "%SCRIPT_DIR%incident_platform" python api_server.py

REM Wait a moment for backend to start
timeout /t 3 /nobreak

REM Set up the frontend with BACKEND_URL
echo.
echo [2/2] Starting Frontend (port 8501)...
echo.
echo To stop the frontend, close this window or press CTRL+C
echo.
set BACKEND_URL=http://localhost:5000
cd /d "%SCRIPT_DIR%frontend"
python -m streamlit run app.py --client.showErrorDetails=true

pause
