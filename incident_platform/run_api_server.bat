@echo off
REM Start API Server from the correct working directory
cd /d "%~dp0"
python api_server.py
pause
