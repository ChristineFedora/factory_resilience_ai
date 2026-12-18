@echo off
REM Start Incident Platform - Backend API + Frontend

echo Starting Incident Platform...
echo.

REM Install dependencies if needed
echo [*] Installing/updating dependencies...
cd incident_platform
pip install -q -r requirements.txt
cd ..

echo.
echo [OK] Dependencies ready
echo.

REM Start backend API
echo [*] Starting Backend API Server on http://localhost:5000
start cmd /k "cd incident_platform && python api_server.py"

REM Wait for backend to start
timeout /t 2 /nobreak

REM Open frontend
echo [*] Opening Frontend at http://localhost:8000
start http://localhost:8000
start cmd /k "cd frontend && python -m http.server 8000"

echo.
echo [OK] Platform started
echo     Backend: http://localhost:5000/api
echo     Frontend: http://localhost:8000
echo.
pause
