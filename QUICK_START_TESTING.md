# Quick Start - Testing Position-Based Acting As

## Run the Application

### Option 1: Use Startup Script (Easiest)
```batch
cd D:\ust\code\factory_resilience
start_all.bat
```
This opens two windows:
- Backend API (port 5000)
- Frontend (port 8501)

### Option 2: Manual Startup

**Terminal 1 - Start Backend:**
```bash
cd D:\ust\code\factory_resilience\incident_platform
python api_server.py
```

**Terminal 2 - Start Frontend:**
```bash
cd D:\ust\code\factory_resilience\frontend
set BACKEND_URL=http://localhost:5000
python -m streamlit run app.py
```

**Browser:**
- Open: http://localhost:8501

---

## Test Scenario

### 1. Initial State
✓ Sidebar shows "Acting as" dropdown with **positions** (not names)
✓ Shows available positions like: analyst, manager, director
✓ Displays current position/role below dropdown
✓ All simulation buttons are ENABLED

### 2. Click Different Position
✓ Popup appears: "Approve Position Change"
✓ Shows: "Switch to position: **[position_name]**?"
✓ Shows: "User: [real_name]"
✓ Two buttons: "Approve" (green), "Decline" (gray)

### 3A. Click "Approve"
✓ Popup closes
✓ Position in dropdown changes
✓ User info updates below dropdown
✓ ALL simulation buttons become DISABLED (grayed out):
  - Scenario selector - DISABLED
  - Load scenario button - DISABLED
  - Next event button - DISABLED
  - Run to time slider - DISABLED
  - Run to time button - DISABLED
  - Run all button - DISABLED
  - Reset simulation button - DISABLED
✓ Step 3 "Approve" is now active
✓ Approval actions show with Approve/Return/Reject buttons

### 3B. Click "Decline"
✓ Popup closes
✓ Position does NOT change (stays same as before)
✓ ALL simulation buttons remain ENABLED
✓ Return to normal workflow

### 4. Review Approvals
When in Step 3 "Approve" (after position approved):
✓ See approval actions to review
✓ Each action has three buttons:
  - Approve (green)
  - Return (gray)
  - Reject (gray)
✓ Click buttons to make decisions

---

## Expected Behavior Summary

| State | Dropdown | Position | Buttons | Step 3 |
|-------|----------|----------|---------|--------|
| Initial | Positions shown | Current role | ENABLED | DISABLED |
| Click position | Shows popup | - | ENABLED | - |
| Approve position | Updates | Changes | DISABLED | ENABLED |
| Decline position | No change | Same | ENABLED | DISABLED |

---

## Troubleshooting

### Popup doesn't appear?
- Check browser console (F12) for errors
- Verify backend is running: `http://localhost:5000/api/incident`

### Buttons disabled but shouldn't be?
- Try clicking "Decline" to reset position selection
- Check session state: `st.session_state`

### Position doesn't change after Approve?
- Check if `position_selected` is set to True
- Verify backend accepts the POST request
- Check network tab (F12 > Network)

### Backend errors?
```bash
# Check if port 5000 is in use
netstat -ano | findstr :5000

# Kill process if needed
taskkill /PID <pid> /F

# Restart backend
cd incident_platform
python api_server.py
```

---

## Code Changes Summary

**File:** `frontend/app.py`

### Added/Modified:
1. ✓ `approve_position_change()` dialog - Shows approval popup
2. ✓ `switch_position()` function - Handles position change with approval
3. ✓ Sidebar "Acting as" dropdown - Shows positions, not names
4. ✓ `position_selected` flag - Tracks if position is approved
5. ✓ `is_position_selected` variable - Disables controls when True
6. ✓ All simulation buttons have `disabled=is_position_selected`

### Not Modified:
- Backend API (`incident_platform/api_server.py`)
- Configuration (`incident_platform/config.json`)
- Approval action buttons in Step 3 (still work normally)

---

## Configuration Check

Verify your backend has users configured:

**File:** `incident_platform/config.json`
```json
{
  "users": {
    "user1": "analyst",
    "user2": "manager",
    "user3": "director"
  }
}
```

Each key-value pair becomes an option:
- Key = user name (shown in popup, not in dropdown)
- Value = position/role (shown in dropdown)

If you don't see positions in dropdown:
1. Check that `users` section exists in config
2. Verify backend is running
3. Clear browser cache (Ctrl+Shift+Delete)
4. Reload page (F5)

---

## Support

If something doesn't work:
1. Check terminal for error messages
2. Open browser console (F12)
3. Look at network requests (F12 > Network)
4. Review `frontend/app.py` lines 174-243
5. See `POSITION_ACTING_CHANGES.md` for implementation details
