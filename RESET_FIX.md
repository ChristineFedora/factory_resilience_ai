# Fix: Reset/Reload Cycle Issue

## Problem
When resetting a simulation and reloading a scenario, the status would still show as "VALIDATING" and approvals from the previous run would still be present. This indicated that reset() wasn't clearing the database properly.

## Root Cause
The Flask backend was being started from the wrong working directory. The api_server.py file uses relative path `scenarios/golden.json` to load scenario files. When started from the root directory instead of `incident_platform/`, this path couldn't be found.

## Solution
Ensure the backend is always started from the correct working directory:

### Option 1: Use the provided startup script (RECOMMENDED)
```bash
# Windows
start.bat

# macOS/Linux
./start.sh
```

### Option 2: Manual startup
```bash
# Windows
cd incident_platform
python api_server.py

# Or use the helper script from incident_platform directory:
incident_platform\run_api_server.bat
```

### Option 3: Run from anywhere
```bash
cd incident_platform
python api_server.py
```

## Verification
Run the test to verify reset/reload works correctly:
```bash
python test_reset_cycle.py
```

Expected output:
- Cycle 1: Scenario loads, runs events, creates 9 approvals
- Cycle 2: After reset, no incident found (status cleared)
- Cycle 2: Running events again creates fresh 9 approvals

All reset cycles should work correctly with no leftover data.

## Changes Made
1. Verified api_server.py works correctly when started from incident_platform/
2. Created run_api_server.bat helper script for easy startup from incident_platform directory
3. Added test_reset_cycle.py for verification
4. Removed debug logging from api_server.py

## Notes
- The start.bat and start.sh scripts already handle the working directory correctly
- If starting manually, always cd into incident_platform/ first
- The in-memory SQLite database is properly cleared by engine.reset()
- All roles, statuses, and approvals are reset correctly after a reset cycle
