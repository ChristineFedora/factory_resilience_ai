# Scenario Loading Issues - Fixed

## Issues Found and Resolved

### Issue 1: Missing "independent" Scenario in Scenarios List
**Problem:** The `get_scenarios()` function in `api_server.py` was returning only 3 scenarios (golden, failure, cascade) but 4 scenario files exist (also independent).

**Fix:** Added the "independent" scenario to the list in `get_scenarios()` function.

**Location:** `incident_platform/api_server.py:690-696`

**Before:**
```python
def get_scenarios():
    """Return available scenarios."""
    return [
        {"id": "golden", "name": "golden", "label": "Golden Path"},
        {"id": "failure", "name": "failure", "label": "Component Failure"},
        {"id": "cascade", "name": "cascade", "label": "Cascade Failure"}
    ]
```

**After:**
```python
def get_scenarios():
    """Return available scenarios."""
    return [
        {"id": "golden", "name": "golden", "label": "Golden Path"},
        {"id": "failure", "name": "failure", "label": "Component Failure"},
        {"id": "cascade", "name": "cascade", "label": "Cascade Failure"},
        {"id": "independent", "name": "independent", "label": "Independent Failure"}
    ]
```

---

### Issue 2: Scenario Files Not Found During Loading
**Problem:** The `select_scenario()` function uses a relative path `scenarios/{scenario_id}.json` to load scenario files. However, when Flask is started from the repository root directory, this relative path doesn't work because the working directory is not the `incident_platform` directory.

**Root Cause:** The Flask application module was not changing to its own directory before trying to load files. When imported and run from the repository root, it would look for `scenarios/` in the wrong location.

**Fix:** Added working directory setup at the top of `api_server.py` to ensure the module always runs from the `incident_platform` directory.

**Location:** `incident_platform/api_server.py:14-17`

**Added:**
```python
# Ensure we're in the incident_platform directory
_script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(_script_dir)
sys.path.insert(0, _script_dir)
```

This ensures that:
1. When `api_server.py` is imported, it changes to its own directory
2. All relative paths like `scenarios/golden.json` work correctly
3. The module is added to sys.path for imports to work correctly

---

## Verification

All 4 scenarios now load correctly:
- [OK] golden: 39 events
- [OK] failure: 20 events
- [OK] cascade: 29 events
- [OK] independent: 3 events

### Test Results
- Scenario files validated and load successfully
- API endpoint `/api/scenario/select` accepts all 4 scenarios
- Database inserts (assets, links, orders, parts, batches) complete without errors
- Event processing works correctly for first few events in each scenario
- Reset functionality clears data properly after each scenario

### How Scenarios Are Now Available
1. Frontend requests list of scenarios via `/api/incident`
2. API returns all 4 scenarios (including "independent")
3. User can select any scenario via `/api/scenario/select`
4. Scenario JSON file is loaded with correct path
5. All scenario data is inserted into the database
6. Frontend can then process events step-by-step via `/api/simulation/next`

---

## Notes

The start.bat and start.sh scripts already handle the working directory correctly by changing to `incident_platform/` before running the API server. The fix ensures that even if the API is run directly from the root directory, it will still work correctly.
