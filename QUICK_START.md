# QUICK START - GET RUNNING IN 2 MINUTES

## Easiest: One-Click Startup

### Windows
Just **double-click this file**:
```
D:\ust\code\factory_resilience\start_all.bat
```

This will:
1. ✓ Start backend (port 5000)
2. ✓ Start frontend (port 8501)
3. ✓ Set environment variables
4. ✓ Open two monitoring windows

**Then open in browser**: http://localhost:8501

---

## Manual Setup (if .bat doesn't work)

### Terminal 1: Backend (port 5000)
```powershell
cd D:\ust\code\factory_resilience\incident_platform
python api_server.py
```

Expected output:
```
Running on http://127.0.0.1:5000
Press CTRL+C to quit
```

### Terminal 2: Frontend (port 8501)
```powershell
# Set environment variable
$env:BACKEND_URL="http://localhost:5000"

# Start frontend
cd D:\ust\code\factory_resilience\frontend
python -m streamlit run app.py
```

Expected output:
```
You can now view your Streamlit app in your browser.
Local URL: http://localhost:8501
```

### Browser
Open: **http://localhost:8501**

---

## Using the Application

### 1. Load a Scenario
- Look for **"Scenario"** dropdown in left sidebar
- Select **"Golden Path"**
- Click **"Load scenario"**
- Wait 1-2 seconds

### 2. Review Incident (Step 1: Detect)
- Incident ID: **INC-1**
- Status: **CLOSED**
- Evidence count: **7 records**
- View hypotheses and metrics

### 3. Investigate Evidence (Step 2: Investigate)
- Scroll down to see evidence table
- 7 evidence records from scenario:
  - Vibration readings
  - Temperature readings
  - Reject rates
  - Missing inspections
  - Coolant faults
  - Batch holds

### 4. Review Actions (Step 3: Approve)
- Proposed remediation actions
- Approval workflow
- Decision tracking

### 5. View Report (Step 4: Report)
- Final incident report
- Audit trail with timestamps
- Filter events by type
- Download audit CSV

---

## Troubleshooting

### "BACKEND_URL is not set"
- Make sure backend is running (Terminal 1)
- Verify: `curl http://localhost:5000/api/health`
- Try: `$env:BACKEND_URL="http://localhost:5000"`
- Restart Streamlit

### Backend not responding
```powershell
# Check if port 5000 is in use
netstat -ano | findstr :5000

# If yes, kill the process
taskkill /PID <PID> /F

# Then restart
cd incident_platform && python api_server.py
```

### Port 8501 already in use
Streamlit will automatically use 8502, 8503, etc.
Check the terminal for the actual port:
```
Local URL: http://localhost:8503
```

---

## Commands

| Task | Command |
|------|---------|
| Start All | `start_all.bat` or `start.bat` |
| Backend Only | `cd incident_platform && python api_server.py` |
| Frontend Only | `cd frontend && python -m streamlit run app.py` |
| Run Tests | `python final_validation.py` |
| Check Backend | `curl http://localhost:5000/api/health` |

---

## Default Ports

- **Backend**: http://localhost:5000
- **Frontend**: http://localhost:8501 (or 8502, 8503...)
- **Health Check**: http://localhost:5000/api/health

---

## For More Information

- **README.md** - Full documentation
- **STARTUP_GUIDE.txt** - Detailed guide
- **BACKEND_URL_FIX.md** - If environment variable issues
- **LLM_PROVIDER_ANALYSIS.md** - LLM testing results
- **INTEGRATION_SUMMARY.md** - Architecture details

---

## Status

✓ All 12 integration tests passing
✓ Golden scenario tested and working
✓ 7 evidence records extracted
✓ All endpoints functional
✓ Frontend and backend fully integrated

**Ready to use!**
