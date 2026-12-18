# BACKEND_URL Not Set - Fix Guide

## Problem
When running the Streamlit frontend, you see:
```
Could not load the incident. BACKEND_URL is not set.
Check BACKEND_URL and that the backend is running.
```

## Solution (Choose One)

### Option 1: Use the Startup Script (EASIEST)
```bash
# Just double-click this file:
D:\ust\code\factory_resilience\start_all.bat
```
✓ Automatically starts backend on port 5000
✓ Automatically starts frontend on port 8501
✓ Sets BACKEND_URL automatically
✓ Opens two windows for easy monitoring

### Option 2: Set Environment Variable Before Running
```bash
# PowerShell
$env:BACKEND_URL="http://localhost:5000"
cd D:\ust\code\factory_resilience\frontend
python -m streamlit run app.py

# Or CMD
set BACKEND_URL=http://localhost:5000
cd D:\ust\code\factory_resilience\frontend
python -m streamlit run app.py
```

### Option 3: Create .env File in Frontend Directory
Create: `D:\ust\code\factory_resilience\frontend\.env`
```
BACKEND_URL=http://localhost:5000
BACKEND_TOKEN=
```

The app will now:
1. Try environment variable
2. Try .streamlit/secrets.toml
3. Try .env file (via python-dotenv)
4. Fall back to default http://localhost:5000

### Option 4: Manually Configure
The app now reads from multiple sources:
- `D:\ust\code\factory_resilience\frontend\.streamlit\secrets.toml` ✓ Created
- Environment variable `BACKEND_URL`
- `.env` file (via python-dotenv)

## Verify It's Working

After starting the app, you should see:
```
http://localhost:8501

You can now view your Streamlit app in your browser.
```

Then in the browser, you should see:
- "Incident Console" title
- "Simulation" section in sidebar with "Load scenario" button
- Status showing "No incident loaded" (this is normal)

## Common Issues

### Still shows "BACKEND_URL is not set"
1. Make sure backend is running: `curl http://localhost:5000/api/health`
2. Check the BACKEND_URL value: Should be `http://localhost:5000` (no trailing slash)
3. Restart Streamlit after setting environment variables
4. Try using `start_all.bat` script instead

### "Could not connect to backend"
1. Check backend is running on port 5000
2. Try: `curl http://localhost:5000/api/health`
3. If port 5000 is in use: `netstat -ano | findstr :5000`
4. Kill process: `taskkill /PID <PID> /F`
5. Restart backend: `python api_server.py`

### Port 8501 already in use
Streamlit will automatically use port 8502, 8503, etc.
Check the console output for the actual port:
```
Local URL: http://localhost:8503
```

## Recommended Setup

```bash
# Terminal 1: Start Backend
cd D:\ust\code\factory_resilience\incident_platform
python api_server.py

# Terminal 2: Start Frontend (with environment variable)
$env:BACKEND_URL="http://localhost:5000"
cd D:\ust\code\factory_resilience\frontend
python -m streamlit run app.py

# Browser: Open the URL shown in terminal 2 (usually http://localhost:8501)
```

## Files That Were Updated

- `frontend/app.py` - Now loads environment variables from multiple sources
- `frontend/.streamlit/secrets.toml` - Configuration file created
- `start_all.bat` - Startup script created (easiest way to run)

## Next Steps

After fixing BACKEND_URL:

1. Load a scenario:
   - Click "Load scenario" dropdown
   - Select "Golden Path"
   - Click "Load scenario"

2. Wait 1-2 seconds for incident to load

3. Click tabs to review:
   - **Detect**: Overview and hypotheses
   - **Investigate**: Evidence and dependencies
   - **Approve**: Approval workflow
   - **Report**: Final report and audit trail

## Testing

Run this to verify everything works:
```bash
cd D:\ust\code\factory_resilience
python final_validation.py
```

Expected output:
```
============================================================
  ALL TESTS PASSED - APPLICATION READY FOR USE
============================================================
```

---

If you still have issues, see:
- `README.md` - Full documentation
- `STARTUP_GUIDE.txt` - Detailed guide
- `INTEGRATION_SUMMARY.md` - Architecture details
