# Incident Console - Web Application Documentation

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Getting Started](#getting-started)
4. [Application Flow](#application-flow)
5. [Main Pages](#main-pages)
6. [Features](#features)
7. [Position-Based Acting As](#position-based-acting-as)
8. [Data Flow](#data-flow)
9. [Configuration](#configuration)
10. [Troubleshooting](#troubleshooting)

---

## Overview

The **Incident Console** is a web-based incident management and analysis platform designed to help teams detect, investigate, approve, and report on critical incidents. It uses simulation to test incident response workflows with AI-driven recommendations.

### Key Capabilities
- **Real-time incident detection and analysis**
- **Dependency graph visualization**
- **Evidence-based decision making**
- **Multi-role approval workflows**
- **Comprehensive audit trails**
- **Impact assessment and ledger tracking**

### Technology Stack
- **Frontend:** Streamlit (Python web framework)
- **Backend:** Flask REST API
- **Database:** SQLite
- **Visualization:** Graphviz (dependency graphs)
- **AI:** Machine learning models for incident analysis

### Browser Compatibility
- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)
- Mobile browsers (responsive)

---

## Architecture

### System Components

```
┌─────────────────────────────────────────────────────────────┐
│                     Web Browser                             │
│              (Streamlit Frontend - Port 8501)                │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP Requests
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    Backend API                              │
│            (Flask Server - Port 5000)                       │
│                                                             │
│  ├─ Incident Management                                    │
│  ├─ Simulation Engine                                      │
│  ├─ AI Analysis & Recommendations                          │
│  ├─ Approval Workflow                                      │
│  ├─ Audit Logging                                          │
│  └─ Report Generation                                      │
└──────────────────────────┬──────────────────────────────────┘
                           │ Database Queries
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                   SQLite Database                           │
│                                                             │
│  ├─ Incidents                                              │
│  ├─ Approvals                                              │
│  ├─ Audit Logs                                             │
│  ├─ Simulation State                                       │
│  └─ Recommendations                                        │
└─────────────────────────────────────────────────────────────┘
```

### Data Flow Diagram

```
User Interaction
       │
       ▼
┌──────────────────┐
│  Frontend UI     │  (Streamlit App)
│  - Sidebar       │
│  - Main Area     │
│  - Dialogs       │
└────────┬─────────┘
         │ POST/GET Requests
         ▼
┌──────────────────┐
│  REST API        │  (Backend Flask)
│  - /api/incident │
│  - /api/scenario │
│  - /api/approval │
│  - /api/simulation
└────────┬─────────┘
         │ Query/Update
         ▼
┌──────────────────┐
│  SQLite DB       │
│  Stores & Returns│
│  Incident Data   │
└──────────────────┘
```

---

## Getting Started

### Installation & Setup

#### Step 1: Prerequisites
- Python 3.8+ installed
- Git installed
- Port 5000 and 8501 available

#### Step 2: Clone Repository
```bash
git clone https://github.com/ChristineFedora/factory_resilience_ai.git
cd factory_resilience
```

#### Step 3: Install Dependencies
```bash
# Backend dependencies
cd incident_platform
pip install -r requirements.txt

# Frontend dependencies
cd ../frontend
pip install streamlit requests pandas
```

#### Step 4: Configuration
Edit `incident_platform/config.json`:
```json
{
  "users": {
    "john_analyst": "analyst",
    "jane_manager": "manager",
    "bob_director": "director"
  },
  "approvals": {
    "restart_service": ["manager", "director"],
    "scale_database": ["director"]
  }
}
```

#### Step 5: Start Application
```bash
# Option A: Use startup script (Windows)
start_all.bat

# Option B: Manual startup
# Terminal 1 - Backend
cd incident_platform
python api_server.py

# Terminal 2 - Frontend
cd frontend
set BACKEND_URL=http://localhost:5000
python -m streamlit run app.py
```

#### Step 6: Access Application
Open browser: **http://localhost:8501**

---

## Application Flow

### Overall Workflow

```
┌─────────────┐
│   START     │
│   Load App  │
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────┐
│ Step 1: DETECT                  │
│ ├─ Incident Overview            │
│ ├─ Status & Severity            │
│ ├─ Likely Hypotheses            │
│ └─ Hypothesis Bands             │
└──────┬──────────────────────────┘
       │ Click "Review Pending Decision(s)"
       │ or "Next step"
       ▼
┌─────────────────────────────────┐
│ Step 2: INVESTIGATE             │
│ ├─ Dependency Graph             │
│ ├─ Evidence Records             │
│ ├─ Impact Ledger                │
│ └─ Ledger Segments              │
└──────┬──────────────────────────┘
       │ Click "Next step"
       ▼
┌─────────────────────────────────┐
│ Step 3: APPROVE                 │
│ ├─ AI Recommendation            │
│ ├─ Approval Actions             │
│ ├─ Approve Button               │
│ ├─ Return Button                │
│ └─ Reject Button                │
└──────┬──────────────────────────┘
       │ All decisions approved
       │ or "Next step"
       ▼
┌─────────────────────────────────┐
│ Step 4: REPORT                  │
│ ├─ Incident Report              │
│ ├─ Report Fields                │
│ ├─ Audit Trail                  │
│ └─ Download Option              │
└──────┬──────────────────────────┘
       │
       ▼
┌──────────────┐
│   COMPLETE   │
│   Incident   │
└──────────────┘
```

### Simulation Progression

```
┌─────────────────────┐
│ Load Scenario       │
│ (or start default)  │
└────────┬────────────┘
         │
         ▼
┌──────────────────────────────────┐
│ Initial State                    │
│ ├─ Incident ID generated         │
│ ├─ Status: OPEN                  │
│ ├─ Hypotheses loaded             │
│ └─ No approvals yet              │
└────────┬─────────────────────────┘
         │ Click "Next event"
         ▼
┌──────────────────────────────────┐
│ Event 1 Fires                    │
│ ├─ Updates incident status       │
│ ├─ AI analyzes impact            │
│ ├─ Generates recommendations     │
│ ├─ Creates approval actions      │
│ └─ Populates evidence            │
└────────┬─────────────────────────┘
         │ Click "Next event" again
         ▼
┌──────────────────────────────────┐
│ Event 2 Fires                    │
│ ├─ Further updates               │
│ ├─ More evidence added           │
│ ├─ Dependency graph grows        │
│ └─ Ledger segments update        │
└────────┬─────────────────────────┘
         │ ... Continue events ...
         │ or "Run all" to auto-complete
         ▼
┌──────────────────────────────────┐
│ All Decisions Made               │
│ ├─ Approvals complete            │
│ ├─ Actions recorded              │
│ ├─ Audit trail logged            │
│ └─ Report ready                  │
└──────────────────────────────────┘
```

---

## Main Pages

### Page 1: DETECT (Step 1)

**Purpose:** Understand what happened and how serious it is

**Components:**

1. **Incident Header**
   - Incident ID
   - Current Status (Open, Closed, Escalated)
   - Delivery Status
   - Number of reopens
   - Simulated time

2. **Metrics Cards**
   - Key statistics about the incident
   - Severity indicators
   - Impact measurements

3. **Likely Causes**
   - List of hypotheses
   - Hypothesis bands (severity levels)
   - Descriptions of each hypothesis

4. **Guardrail Message** (if applicable)
   - Safety warnings
   - Constraint notifications

**User Actions:**
- Read overview information
- Review hypotheses
- Click "Review pending decision(s)" if awaiting approval
- Click "Next step" to investigate

---

### Page 2: INVESTIGATE (Step 2)

**Purpose:** Check the evidence behind the likely causes

**Components:**

1. **Dependency Map**
   - Visual graph of system dependencies
   - Shows relationships between services/components
   - Highlights affected nodes
   - Generated from `graph.nodes` and `graph.edges` OR displayed as image

2. **Evidence**
   - Table of evidence records
   - Each row shows:
     - What was observed
     - When it occurred
     - Severity/impact
     - Related systems

3. **Impact Ledger**
   - Cards showing key metrics:
     - Customer impact
     - Service degradation
     - Resource utilization
   
4. **Ledger Segments**
   - Bar chart showing impact across segments
   - Examples: By service, by region, by customer
   - Visualizes distribution of impact

**Data Population:**
- Dependency graph appears after events fire (shows system topology)
- Evidence records populate as incidents occur
- Ledger cards show aggregated metrics
- Segments show breakdown by category

**User Actions:**
- Review dependency relationships
- Examine evidence records
- Analyze impact distribution
- Click "Next step" to approve actions

---

### Page 3: APPROVE (Step 2)

**Purpose:** Decide on the proposed actions

**Components:**

1. **AI Recommendation** (Left Column)
   - Current AI Status badge
   - Recommended posture
   - List of recommended actions
   - Reasoning or notes

2. **Approval Actions** (Right Column)
   - Each action card shows:
     - Action title
     - Current status (Awaiting, Approved, Rejected, etc.)
     - Detailed description
     - Required role
     - Who approved it (if approved)
     - Version number

3. **Action Buttons** (For each action)
   - **Approve** (Green) - Accept the recommended action
   - **Return** (Gray) - Send back for revision
   - **Reject** (Gray) - Decline the action

**Blocked Actions:**
- Actions you can't approve show:
  - Gray "disabled" appearance
  - Reason why (e.g., "Requires director role")
  - Your current role

**User Workflow:**
1. Read AI recommendation
2. Review each proposed action
3. Click Approve/Return/Reject for each
4. Can only approve if you have required role
5. Click "Next step" when ready

---

### Page 4: REPORT (Step 4)

**Purpose:** Review the record and share it

**Components:**

1. **Incident Report**
   - Formal report generated by backend
   - Report status badge
   - Each field shows:
     - Label (what the field represents)
     - Value (the content)

2. **Audit Trail** (Expandable section)
   - Complete history of all actions taken
   - Shows chronologically:
     - What happened
     - Who did it
     - When it occurred
     - Type of event (Approve, Return, Reject, etc.)

3. **Filter Options**
   - Dropdown to filter by event type
   - Shows only selected event types

4. **Download Option**
   - Export audit trail as CSV
   - For sharing or external tools

**User Actions:**
- Read the final report
- Review what was approved/rejected/returned
- Examine the audit trail
- Download for records
- Share with stakeholders

---

## Features

### Sidebar Controls

#### Acting As (Position-Based)
- Shows available positions (analyst, manager, director)
- Click to switch roles
- Approval/decline popup appears
- Switching changes approval permissions

#### User Info Display
- Current user name
- Current role/position

#### Simulation Controls
- **Load Scenario:** Select and load a test scenario
- **Next Event:** Process one event in the simulation
- **Run to Time:** Fast-forward to specific point
- **Run All:** Auto-complete remaining events
- **Reset Simulation:** Start over from beginning

#### Progress Indicator
- Shows which step you're on
- Visual progress bar (25%, 50%, 75%, 100%)
- Help text for current step

---

### Step Navigation

```
┌─────────────────────────────────────────┐
│ [1. Detect] [2. Investigate] [3. Approve] [4. Report] │
├─────────────────────────────────────────┤
│ Current Step Progress: ████░░░░░░░░░░░  │  25%
│ Help: "See what happened..."            │
├─────────────────────────────────────────┤
│ [◀ Back]                   [Next step ▶] │
└─────────────────────────────────────────┘
```

**Features:**
- Click any step to jump to it
- Back/Next buttons to navigate sequentially
- Current step highlighted
- Help text changes per step
- Progress bar shows completion

---

### Status Badges

Color-coded status indicators:

| Status | Color | Meaning |
|--------|-------|---------|
| OPEN | Blue | Incident is active |
| CLOSED | Green | Incident resolved |
| PENDING | Yellow | Awaiting action |
| APPROVED | Green | Action approved |
| REJECTED | Red | Action declined |
| RETURNED | Yellow | Needs revision |
| ESCALATED | Red | Critical incident |

---

### Approval Workflow

```
┌──────────────────────────────────┐
│ AI Recommendation Generated      │
└──────────────────┬───────────────┘
                   │
                   ▼
┌──────────────────────────────────┐
│ Approval Actions Created         │
│ Status: AWAITING_APPROVAL        │
└──────────────────┬───────────────┘
                   │
         ┌─────────┼─────────┐
         ▼         ▼         ▼
    ┌────────┐ ┌──────┐ ┌───────┐
    │ APPROVE│ │RETURN│ │REJECT │
    └───┬────┘ └───┬──┘ └───┬───┘
        │          │        │
        ▼          ▼        ▼
    ┌────────┐ ┌──────┐ ┌───────┐
    │APPROVED│ │PENDING│ │REJECTED│
    │        │ │(revise)│ │        │
    └────────┘ └──────┘ └───────┘
```

**Approval Requirements:**
- Role-based: Different actions require different roles
- Example: "Restart service" might require "manager" role
- Example: "Escalate to executive" requires "director" role
- Shows required role in action details
- Action disabled if you lack required role

---

## Position-Based Acting As

### How It Works

The "Acting as" feature lets team members switch between roles to simulate different approval workflows.

### User Flow

1. **Select Position**
   - Click dropdown under "Acting as"
   - See positions: analyst, manager, director
   - Click desired position

2. **Approve Position Change**
   - Popup appears asking for confirmation
   - Shows: "Switch to position: [position_name]?"
   - Shows: "User: [real_name]"
   - Has "Approve" (green) and "Decline" (gray) buttons

3. **After Approval**
   - Position changes in dropdown
   - All simulation controls disable (grayed out)
   - You can now review approval actions in Step 3
   - Approval permissions change to match new role

4. **Decline Position Change**
   - Popup closes
   - Position does NOT change
   - All controls stay enabled
   - Return to previous workflow

### Disabled Controls When Position Approved
- Scenario selector
- Load scenario button
- Next event button
- Run to time slider
- Run all button
- Reset simulation button

**Purpose:** Prevents accidentally running more simulation events while focused on approval decisions.

---

## Data Flow

### Request/Response Cycle

#### 1. Load Incident Data
```
Frontend Request:
  GET /api/incident

Backend Response:
{
  "incident": {
    "id": "INC-2024-001",
    "status": "OPEN",
    "escalated": false,
    "reopened_count": 0,
    "simulated_time": "2024-01-15T10:30:00"
  },
  "current_user": {
    "name": "john_analyst",
    "role": "analyst"
  },
  "acting_users": [
    {"name": "john_analyst", "role": "analyst"},
    {"name": "jane_manager", "role": "manager"},
    {"name": "bob_director", "role": "director"}
  ],
  "approvals": [...],
  "evidence": [...],
  "graph": {...},
  "ledger": {...},
  "hypotheses": [...],
  ...
}
```

#### 2. Run Next Event
```
Frontend Request:
  POST /api/simulation/next
  Body: {}

Backend Response:
{
  "success": true,
  "incident": {
    // Updated incident data
  },
  "approvals": [
    // New approval actions may be added
  ],
  "evidence": [
    // New evidence records
  ]
}
```

#### 3. Switch Position
```
Frontend Request:
  POST /api/session/acting-user
  Body: {"name": "jane_manager"}

Backend Response:
{
  "success": true,
  "current_user": {
    "name": "jane_manager",
    "role": "manager"
  },
  "approvals": [
    // Actions filtered based on manager role
  ]
}
```

#### 4. Approve Action
```
Frontend Request:
  POST /approvals/{action_id}/approve
  Body: {}

Backend Response:
{
  "success": true,
  "approval": {
    "id": "...",
    "status": "APPROVED",
    "approved_by": "jane_manager",
    "timestamp": "2024-01-15T10:35:00"
  }
}
```

---

## Configuration

### Configuration File Structure

**File:** `incident_platform/config.json`

```json
{
  "users": {
    "john_analyst": "analyst",
    "jane_manager": "manager",
    "bob_director": "director"
  },
  "approvals": {
    "restart_service": ["manager", "director"],
    "scale_database": ["director"],
    "notify_customer": ["analyst", "manager", "director"]
  },
  "scenarios": [
    {
      "id": "scenario_1",
      "name": "Database Outage",
      "label": "Database Outage (Critical)"
    },
    {
      "id": "scenario_2",
      "name": "Service Degradation",
      "label": "Service Degradation (High)"
    }
  ]
}
```

### Configuration Sections

#### Users
- Key: Internal user identifier
- Value: Position/role name
- Used for: Acting as dropdown, approval permissions

#### Approvals
- Key: Action type name
- Value: List of roles that can approve
- Used for: Filtering which users can approve which actions
- Example: Only directors can approve "escalate" action

#### Scenarios
- Predefined incident scenarios
- Each has: id, name, label
- Used in: "Load scenario" dropdown

---

## Troubleshooting

### Common Issues

#### 1. Backend Not Running
**Error Message:**
```
Could not load the incident.
Backend unreachable at http://localhost:5000.
```

**Solution:**
```bash
cd incident_platform
python api_server.py
```

**Expected Output:**
```
Running on http://127.0.0.1:5000
Press CTRL+C to quit
```

---

#### 2. Frontend Can't Connect to Backend
**Error Message:**
```
Backend refused connection at http://localhost:5000:5000
```

**Solution:**
- Verify BACKEND_URL is set correctly
- Check firewall isn't blocking port 5000
- Restart both backend and frontend

```bash
# Set correct backend URL
set BACKEND_URL=http://localhost:5000

# Then start frontend
cd frontend
python -m streamlit run app.py
```

---

#### 3. Port 5000 Already In Use
**Error Message:**
```
Address already in use
```

**Solution:**
```bash
# Find process using port 5000
netstat -ano | findstr :5000

# Kill the process
taskkill /PID <process_id> /F

# Restart backend
python incident_platform/api_server.py
```

---

#### 4. Dropdown Shows Real Names Instead of Positions
**Problem:** "Acting as" shows "John Doe" instead of "analyst"

**Solution:**
1. Check `config.json` has user-role mappings
2. Verify roles are properly defined:
   ```json
   "users": {
     "john_doe": "analyst"
   }
   ```
3. Clear browser cache (Ctrl+Shift+Delete)
4. Restart backend
5. Reload page (F5)

---

#### 5. Approval Actions Don't Show
**Problem:** Step 3 is empty, no actions to approve

**Solution:**
1. Run simulation events (click "Next event")
2. Backend needs to generate approval actions
3. Check that approvals are configured in `config.json`
4. Verify your current role can approve something
5. Check browser console (F12) for errors

---

#### 6. Can't Approve Action
**Problem:** Approve button is disabled (grayed out)

**Solutions:**
- Check your current role in sidebar
- Verify this action requires a different role
- Switch to correct position using "Acting as"
- Check "Required role" shown in action details

---

#### 7. Browser Shows Blank Page
**Problem:** Page doesn't load or shows just sidebar

**Solutions:**
1. Check browser console (F12) for errors
2. Try hard refresh (Ctrl+Shift+R)
3. Clear cache (Ctrl+Shift+Delete)
4. Try different browser
5. Check backend is running and responsive

---

### Debug Mode

#### Enable Detailed Errors
Add to `frontend/app.py`:
```python
st.set_page_config(..., layout="wide")
# Error details will show on page
```

#### Check Backend Logs
Terminal where backend is running shows:
- Request received
- Database queries
- Errors or warnings
- API responses

#### Browser Developer Tools
Press **F12** to open:
1. **Console Tab:** Shows JavaScript errors
2. **Network Tab:** Shows API requests/responses
3. **Application Tab:** Shows session storage

#### Test Backend Directly
```bash
# In PowerShell or cmd
curl http://localhost:5000/api/incident

# Should return JSON with incident data
```

---

## User Workflows

### Workflow 1: Review an Incident

**Goal:** Understand what happened and make approval decisions

**Steps:**
1. Open application
2. Read incident overview (Step 1 - Detect)
   - See incident ID and status
   - Review likely causes
3. Investigate (Step 2 - Investigate)
   - Look at dependency graph
   - Review evidence
   - Check impact ledger
4. Approve actions (Step 3 - Approve)
   - Switch to appropriate role if needed
   - Review each proposed action
   - Click Approve, Return, or Reject
5. Generate report (Step 4 - Report)
   - Review final incident report
   - Check audit trail
   - Download if needed

**Time:** ~10-15 minutes per incident

---

### Workflow 2: Run a Simulation

**Goal:** Test incident response procedures

**Steps:**
1. Open application
2. Load a scenario (Sidebar - "Load scenario")
   - Choose scenario from dropdown
   - Click "Load scenario" button
3. Run events one by one:
   - Click "Next event" button
   - Review changes in incident data
   - See new evidence/approvals appear
   - Repeat until satisfied
4. OR run all events:
   - Click "Run all" button
   - Simulation completes automatically
5. Review final state
   - Go through all 4 steps
   - Check audit trail
   - Download report

**Time:** ~20-30 minutes for full simulation

---

### Workflow 3: Test Multi-Role Approval

**Goal:** Verify approval workflow works for different roles

**Steps:**
1. Load scenario
2. Run simulation until approvals are created
3. Go to Step 3 - Approve
4. As analyst:
   - Approve actions you can approve
   - See which actions require manager/director
5. Switch position to manager:
   - Click "Acting as" dropdown
   - Select "manager"
   - Click "Approve" in popup
6. As manager:
   - Approve additional actions
   - See different set of available actions
7. Switch to director if needed
8. Verify all approvals complete
9. Check report and audit trail

**Time:** ~15-20 minutes

---

## Support & Help

### Documentation Files
- `README.md` - Main project documentation
- `QUICK_START_TESTING.md` - Testing guide
- `IMPLEMENTATION_README.md` - Feature details
- `VISUAL_DIAGRAM.txt` - Diagrams and flows

### Getting Help
1. Check documentation files
2. Look at troubleshooting section
3. Check browser console (F12)
4. Review backend logs
5. Test with curl command

### Contact
For issues or questions, refer to project repository or contact development team.

---

## Conclusion

The Incident Console is a comprehensive platform for managing and simulating incident response workflows. It provides:

- ✅ Clear incident visualization
- ✅ Evidence-based decision making
- ✅ Multi-role approval workflows
- ✅ Comprehensive audit trails
- ✅ AI-driven recommendations
- ✅ Impact tracking and reporting

By following this documentation, you should be able to:
- Install and run the application
- Navigate all 4 steps
- Understand the approval workflow
- Use position-based role switching
- Complete incident simulations
- Generate reports and audit trails

For questions or issues, refer to the troubleshooting section or project documentation.

---

**Document Version:** 1.0  
**Last Updated:** December 21, 2024  
**Application Version:** 1.0.129  
**Status:** Production Ready ✅
