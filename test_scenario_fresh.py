#!/usr/bin/env python3
"""Test that scenarios load without automatic event processing."""

import requests
import json
import time

BASE_URL = "http://localhost:5000"

def reset():
    """Reset simulation."""
    r = requests.post(f"{BASE_URL}/api/simulation/reset")
    print(f"[1] Reset: {r.json()}")
    return r.json()

def load_scenario(scenario_id="golden"):
    """Load a scenario."""
    r = requests.post(
        f"{BASE_URL}/api/scenario/select",
        json={"scenario_id": scenario_id}
    )
    print(f"[2] Load scenario {scenario_id}: {r.json()}")
    return r.json()

def get_incident():
    """Get current incident."""
    r = requests.get(f"{BASE_URL}/api/incident")
    inc = r.json().get("incident")
    if inc:
        print(f"[3] Incident after load:")
        print(f"    Status: {inc.get('status')}")
        print(f"    Evidence count: {len(inc.get('evidence', []))}")
        print(f"    Approvals count: {len(inc.get('approvals', []))}")
        return inc
    else:
        print(f"[3] No incident loaded")
        return None

if __name__ == "__main__":
    try:
        # 1. Reset
        reset()
        time.sleep(1)
        
        # 2. Load scenario
        result = load_scenario("golden")
        if not result.get("success"):
            print(f"ERROR: Failed to load scenario: {result}")
            exit(1)
        
        # 3. Check incident
        inc = get_incident()
        
        if inc is None:
            print("\n[PASS] No incident loaded (fresh state)")
        elif inc.get("status") != "VALIDATING":
            print(f"\n[PASS] Status is {inc.get('status')} (not VALIDATING)")
        else:
            approvals = len(inc.get('approvals', []))
            if approvals == 0:
                print(f"\n[PASS] Status is VALIDATING but with 0 approvals (fresh state)")
            else:
                print(f"\n[FAIL] Status is VALIDATING with {approvals} approvals")
            
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
