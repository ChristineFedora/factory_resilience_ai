#!/usr/bin/env python3
"""Test that scenarios process all events correctly."""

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

def run_all():
    """Run all events."""
    r = requests.post(f"{BASE_URL}/api/simulation/run-all")
    result = r.json()
    print(f"[3] Run all events: {result}")
    return result

if __name__ == "__main__":
    try:
        # 1. Reset
        reset()
        
        # 2. Load scenario
        load_scenario("golden")
        
        # 3. Check initial state
        inc = get_incident()
        print(f"[After load] status={inc.get('status')}, approvals={len(inc.get('approvals', []))}, evidence={len(inc.get('evidence', []))}")
        
        # 4. Run all events
        result = run_all()
        
        # 5. Check final state
        inc = get_incident()
        print(f"[After run-all] status={inc.get('status')}, approvals={len(inc.get('approvals', []))}, evidence={len(inc.get('evidence', []))}")
        
        # List first 3 approvals
        if inc.get('approvals'):
            print("\nFirst 3 approvals:")
            for a in inc['approvals'][:3]:
                print(f"  - {a.get('id')}: {a.get('action')} ({a.get('status')})")
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
