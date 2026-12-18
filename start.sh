#!/bin/bash
# Start Incident Platform - Backend API + Frontend (macOS/Linux)

echo "Starting Incident Platform..."
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 not found"
    echo "Install Python 3: https://www.python.org/downloads/"
    exit 1
fi

# Install dependencies
echo "[*] Installing dependencies..."
cd incident_platform
pip3 install -q -r requirements.txt 2>/dev/null || pip install -q -r requirements.txt 2>/dev/null
cd ..

echo "[OK] Dependencies ready"
echo ""

# Start backend
echo "[*] Starting Backend API Server on http://localhost:5000"
cd incident_platform
python3 api_server.py > /tmp/backend.log 2>&1 &
BACKEND_PID=$!
cd ..

# Wait for backend
sleep 2

# Check if backend is running
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    echo "[ERROR] Backend failed to start"
    cat /tmp/backend.log
    exit 1
fi

echo "[OK] Backend started (PID: $BACKEND_PID)"
echo ""

# Start frontend
echo "[*] Starting Frontend on http://localhost:8000"
cd frontend
python3 -m http.server 8000 > /tmp/frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

sleep 1

echo "[OK] Frontend started (PID: $FRONTEND_PID)"
echo ""

# Open browser
if command -v open &> /dev/null; then
    open "http://localhost:8000" 2>/dev/null &
elif command -v xdg-open &> /dev/null; then
    xdg-open "http://localhost:8000" 2>/dev/null &
fi

echo "════════════════════════════════════════════════════════════"
echo "Platform Started Successfully"
echo "════════════════════════════════════════════════════════════"
echo ""
echo "Backend API: http://localhost:5000/api"
echo "Frontend:    http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop"
echo ""

# Wait for signals
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Platform stopped'; exit 0" SIGINT SIGTERM

wait $BACKEND_PID $FRONTEND_PID
