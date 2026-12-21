# Position-Based Acting As Changes

## Summary
The "Acting as" feature has been updated to show **positions (roles)** instead of real names, with an approval/decline popup when switching positions.

## Changes Made to `frontend/app.py`

### 1. New Dialog Function (Lines 174-187)
```python
@st.dialog("Approve Position Change")
def approve_position_change(user_data):
    st.write(f"Switch to position: **{get(user_data, 'role')}**?")
    st.write(f"User: {get(user_data, 'name')}")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Approve", type="primary", width="stretch", key="approve_pos"):
            if post("api/session/acting-user", {"name": get(user_data, "name")}):
                st.session_state.position_selected = True
                st.rerun()
    with col2:
        if st.button("Decline", type="secondary", width="stretch", key="decline_pos"):
            st.session_state.position_selected = False
            st.rerun()
```

**Purpose:** Shows a popup dialog when a position is selected with:
- Position name and user name
- **Approve** button (green, primary)
- **Decline** button (gray, secondary)

### 2. New Switch Position Handler (Lines 190-197)
```python
def switch_position():
    acting_users = get(data, "acting_users", [])
    selected_role = st.session_state.get("position")
    
    for user in acting_users:
        if get(user, "role") == selected_role:
            approve_position_change(user)
            break
```

**Purpose:** Triggered when the position dropdown changes. Finds the matching user and shows the approval dialog.

### 3. Updated Sidebar (Lines 200-212)
```python
with st.sidebar:
    st.header("Incident Console")
    acting_users = get(data, "acting_users", [])
    
    if acting_users:
        positions = [get(u, "role") for u in acting_users]  # Shows ROLES, not names
        current_role = get(me, "role", "")
        
        st.selectbox("Acting as", positions, key="position", on_change=switch_position,
                     index=positions.index(current_role) if current_role in positions else None)
    
    st.caption(f"{name or 'No user'}, {get(me, 'role', 'no role')}")
    st.divider()
```

**Key Changes:**
- Dropdown now shows **positions (roles)** instead of user names
- Triggers approval dialog when position is changed
- Displays current position/role in the caption

### 4. Disabled Controls When Position Selected (Lines 214-243)
```python
st.subheader("Simulation")
scens = get(data, "scenarios", [])
is_position_selected = st.session_state.get("position_selected", False)

if scens:
    pick = st.selectbox("Scenario", scens,
                        format_func=lambda s: get(s, "label", get(s, "name")),
                        disabled=is_position_selected)  # DISABLED
    if st.button("Load scenario", width="stretch", disabled=is_position_selected):  # DISABLED
        ...

if st.button("Next event", type="primary", width="stretch", disabled=is_position_selected):  # DISABLED
    ...

if st.button("Run to selected time", width="stretch", disabled=is_position_selected):  # DISABLED
    ...

if st.button("Run all", width="stretch", disabled=is_position_selected):  # DISABLED
    ...

if st.button("Reset simulation", width="stretch", disabled=is_position_selected):  # DISABLED
    ...
```

**Purpose:** All simulation controls are disabled when a position is selected, preventing accidental changes while in approval mode.

## User Flow

1. **Initial State:**
   - Dropdown shows available positions (e.g., "analyst", "manager", "director")
   - All controls enabled

2. **User Clicks Position:**
   - Approval/Decline popup appears
   - Shows: "Switch to position: **[position name]**?"
   - Shows: "User: [real name]"

3. **User Clicks "Approve":**
   - Position is switched
   - `position_selected` flag set to `True`
   - All simulation controls become **DISABLED** (grayed out)
   - Approval activities are now ready for review (Step 3)

4. **User Clicks "Decline":**
   - Popup closes
   - Position change is cancelled
   - All controls remain enabled

5. **User Reviews Approvals:**
   - In Step 3 ("Approve"), approval actions are enabled
   - User can Approve, Return, or Reject actions

## Testing Checklist

- [ ] Dropdown shows positions instead of names
- [ ] Clicking position opens approval dialog
- [ ] "Approve" button switches position and disables controls
- [ ] "Decline" button closes popup without switching
- [ ] All simulation buttons are disabled when position selected
- [ ] Step 3 (Approve) shows approval activities
- [ ] Other steps (Detect, Investigate, Report) are disabled
- [ ] Approval buttons work correctly for decisions

## Configuration
The positions come from the backend's `config.json`:
```json
{
  "users": {
    "user1": "analyst",
    "user2": "manager",
    "user3": "director"
  }
}
```

Each role becomes a selectable position in the dropdown.
