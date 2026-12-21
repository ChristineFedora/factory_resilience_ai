# UI Flow Guide - Position-Based Acting As

## Before: Original Implementation
```
Sidebar:
┌─────────────────────────┐
│ Acting as:              │
│ ┌───────────────────────┤
│ │ analyst              │  (Real name shown)
│ │ manager              │
│ │ director             │
│ └───────────────────────┘
│                         │
│ No confirmation needed  │
│ All controls enabled    │
└─────────────────────────┘
```

## After: New Implementation

### Step 1: User Sees Position Options
```
Sidebar:
┌─────────────────────────┐
│ Acting as:              │
│ ┌───────────────────────┤
│ │ analyst              │  (Position/Role shown)
│ │ manager              │
│ │ director             │
│ └───────────────────────┘
│                         │
│ Analyst, analyst role   │  (Current position shown)
├─────────────────────────┤
│ ✓ Scenario dropdown     │  (ENABLED)
│ ✓ Load scenario button  │  (ENABLED)
│ ✓ Next event button     │  (ENABLED)
│ ✓ Run to time slider    │  (ENABLED)
│ ✓ Run all button        │  (ENABLED)
│ ✓ Reset simulation      │  (ENABLED)
└─────────────────────────┘
```

### Step 2: User Clicks Different Position
When user selects "manager" from dropdown:

```
┌──────────────────────────────────┐
│  Approve Position Change         │
├──────────────────────────────────┤
│                                  │
│  Switch to position: manager?    │
│  User: user2                     │
│                                  │
│  ┌────────────┐  ┌────────────┐ │
│  │ ✓ Approve  │  │ ✗ Decline  │ │
│  └────────────┘  └────────────┘ │
│                                  │
└──────────────────────────────────┘
```

### Step 3A: User Clicks "Approve"
After approval:

```
Sidebar:
┌─────────────────────────┐
│ Acting as:              │
│ ┌───────────────────────┤
│ │ manager (selected)   │  (New position)
│ │ analyst              │
│ │ director             │
│ └───────────────────────┘
│                         │
│ user2, manager role     │  (Updated info)
├─────────────────────────┤
│ ✗ Scenario dropdown     │  (DISABLED - grayed out)
│ ✗ Load scenario button  │  (DISABLED - grayed out)
│ ✗ Next event button     │  (DISABLED - grayed out)
│ ✗ Run to time slider    │  (DISABLED - grayed out)
│ ✗ Run all button        │  (DISABLED - grayed out)
│ ✗ Reset simulation      │  (DISABLED - grayed out)
└─────────────────────────┘

Main Area (Step 3: Approve) - NOW ENABLED:
┌────────────────────────────────────────┐
│ Recommendation:                        │
│ ┌──────────────────────────────────┐  │
│ │ [PENDING]                        │  │
│ │ Take immediate corrective action │  │
│ └──────────────────────────────────┘  │
│                                        │
│ Actions:                               │
│ ┌──────────────────────────────────┐  │
│ │ Restart failed service [AWAITING]│  │
│ │ Detail: Restart the web server.. │  │
│ │ Manager, v2, Needs: manager      │  │
│ │                                  │  │
│ │ [✓ Approve] [⟲ Return] [✗ Reject]│ │
│ └──────────────────────────────────┘  │
│                                        │
│ ┌──────────────────────────────────┐  │
│ │ Scale up database tier [AWAITING]│  │
│ │ Detail: Increase database..      │  │
│ │ Manager, v1, Needs: manager      │  │
│ │                                  │  │
│ │ [✓ Approve] [⟲ Return] [✗ Reject]│ │
│ └──────────────────────────────────┘  │
└────────────────────────────────────────┘
```

### Step 3B: User Clicks "Decline"
Popup closes, position NOT changed:

```
Sidebar:
┌─────────────────────────┐
│ Acting as:              │
│ ┌───────────────────────┤
│ │ analyst (stays)      │  (Original position)
│ │ manager              │
│ │ director             │
│ └───────────────────────┘
│                         │
│ Analyst, analyst role   │  (Unchanged)
├─────────────────────────┤
│ ✓ Scenario dropdown     │  (ENABLED - still)
│ ✓ Load scenario button  │  (ENABLED - still)
│ ✓ Next event button     │  (ENABLED - still)
│ ✓ Run to time slider    │  (ENABLED - still)
│ ✓ Run all button        │  (ENABLED - still)
│ ✓ Reset simulation      │  (ENABLED - still)
└─────────────────────────┘
```

## Key Features

### ✓ Approve Button (Green)
- Switches to the selected position
- Sets `position_selected = True`
- Disables all simulation controls
- Enables approval actions in Step 3

### ✗ Decline Button (Gray)
- Cancels position change
- Keeps current position
- Keeps all controls enabled
- Returns to normal workflow

### Disabled Controls When Position Selected
When a position is approved:
- Scenario selector - DISABLED
- Load scenario button - DISABLED
- Next event button - DISABLED
- Run to time slider - DISABLED
- Run to time button - DISABLED
- Run all button - DISABLED
- Reset simulation button - DISABLED

### Approval Activities
In Step 3 "Approve" (when position_selected = True):
- Each approval action has three buttons:
  - ✓ Approve (green, primary)
  - ⟲ Return (secondary - send back for revision)
  - ✗ Reject (secondary - decline)

## Code Implementation Details

### Session State Variables
- `st.session_state.position` - Currently selected position/role
- `st.session_state.position_selected` - True when position is approved, False otherwise

### Backend Interaction
- POST `/api/session/acting-user` with `{"name": "user_name"}`
- Returns success/failure which sets `position_selected` flag

### Dialog Function
```python
@st.dialog("Approve Position Change")
def approve_position_change(user_data):
    # Shows position and user name
    # Has Approve/Decline buttons
```

### Position Switch Handler
```python
def switch_position():
    # Finds the user with selected role
    # Shows approval dialog
    # Waits for user decision
```

## Testing Instructions

1. **Start the application:**
   ```bash
   cd frontend
   python -m streamlit run app.py
   ```

2. **In the sidebar, see positions (not names):**
   - Verify dropdown shows roles: "analyst", "manager", "director"
   - NOT real names

3. **Click a different position:**
   - Popup should appear
   - Shows position name and user name
   - Has Approve and Decline buttons

4. **Click Approve:**
   - Popup closes
   - Position changes
   - Simulation controls become disabled (grayed out)
   - Step 3 becomes active for approvals

5. **Review approvals:**
   - In Step 3, see approval actions
   - Can Approve, Return, or Reject each action

6. **Click Decline (from another position):**
   - Popup closes without changing position
   - All controls stay enabled
   - Return to Step 1 or other steps

## Configuration
Positions are defined in `incident_platform/config.json`:
```json
{
  "users": {
    "user1": "analyst",
    "user2": "manager",
    "user3": "director"
  }
}
```

Each user can have one role, and all users with different roles appear in the dropdown.
