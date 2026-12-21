#!/usr/bin/env python3
"""Test that scenarios process events correctly one at a time."""

import requests
import json

BASE_URL = "http://localhost:5000"

def reset():
    """Reset simulation."""
    r = requests.post(f"{BASE_URL}/api/simulation/reset")
    print(f"[1] Reset: OK")

def load_scenario(scenario_id="golden"):
    """Load a scenario."""
    r = requests.post(
        f"{BASE_URL}/api/scenario/select",
        json={"scenario_id": scenario_id}
    )
    print(f"[2] Load scenario {scenario_id}: OK")

def get_incident():
    """Get current incident."""
    r = requests.get(f"{BASE_URL}/api/incident")
    return r.json().get("incident")

def next_event():
    """Process next event."""
    r = requests.post(f"{BASE_URL}/api/simulation/next")
    result = r.json()
    return result

if __name__ == "__main__":
    try:
        # 1. Reset
        reset()
        
        # 2. Load scenario
        load_scenario("golden")
        
        # 3. Check initial state
        inc = get_incident()
        print(f"[3] Fresh load: status={inc.get('status')}, approvals={len(inc.get('approvals', []))}")
        
        # 4. Process first event
        result = next_event()
        print(f"[4] After first event: {result}")
        
        # 5. Check state after first event
        inc = get_incident()
        print(f"[5] After first event: status={inc.get('status')}, approvals={len(inc.get('approvals', []))}, evidence={len(inc.get('evidence', []))}")
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
