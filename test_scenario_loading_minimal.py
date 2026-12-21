#!/usr/bin/env python3
"""Minimal test of scenario loading without full event processing."""

import sys
import os
import json
import time
import requests
from threading import Thread

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.getcwd(), 'incident_platform'))

from incident_platform.api_server import app

def run_api_server():
    """Run Flask API server in a thread."""
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)

def test_scenarios_load():
    """Test that all scenarios load without errors."""
    base_url = "http://127.0.0.1:5000/api"
    
    print("\n" + "="*70)
    print("MINIMAL SCENARIO LOADING TEST")
    print("="*70)
    
    scenarios = [
        {'id': 'golden', 'name': 'Golden Path'},
        {'id': 'failure', 'name': 'Component Failure'},
        {'id': 'cascade', 'name': 'Cascade Failure'},
        {'id': 'independent', 'name': 'Independent Failure'}
    ]
    
    # Test 1: Get scenarios list
    print("\n[TEST 1] Get scenarios list")
    try:
        resp = requests.get(f"{base_url}/incident", timeout=10)
        data = resp.json()
        returned_scenarios = data.get("scenarios", [])
        print(f"[OK] Got {len(returned_scenarios)} scenarios")
        
        returned_ids = {s['id'] for s in returned_scenarios}
        expected_ids = {s['id'] for s in scenarios}
        
        if returned_ids == expected_ids:
            print(f"[OK] All expected scenarios present: {sorted(returned_ids)}")
        else:
            print(f"[ERROR] Scenario mismatch!")
            print(f"  Expected: {expected_ids}")
            print(f"  Got: {returned_ids}")
            return False
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
        return False
    
    # Test 2: Load each scenario
    print("\n[TEST 2] Load each scenario")
    for scenario in scenarios:
        scenario_id = scenario['id']
        print(f"\n  Testing: {scenario['name']} ({scenario_id})")
        
        try:
            resp = requests.post(
                f"{base_url}/scenario/select",
                json={"scenario_id": scenario_id},
                timeout=10
            )
            
            if resp.status_code != 200:
                print(f"  [ERROR] Failed to load: {resp.status_code}")
                print(f"    Response: {resp.text}")
                return False
            
            data = resp.json()
            if not data.get("success"):
                print(f"  [ERROR] API returned success=False")
                print(f"    Error: {data.get('error')}")
                return False
            
            print(f"  [OK] Scenario loaded successfully")
            
            # Test 3: Verify scenario is loaded in database
            resp = requests.get(f"{base_url}/incident", timeout=10)
            incident_data = resp.json()
            
            # Check that we got proper response (empty incident is OK, just means no incident created yet)
            if 'incident' in incident_data:
                print(f"  [OK] Response structure valid")
            else:
                print(f"  [ERROR] Invalid response structure")
                return False
            
        except Exception as e:
            print(f"  [ERROR] Exception: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    print(f"\n" + "="*70)
    print("[SUCCESS] All scenarios load correctly!")
    print("="*70)
    return True

def main():
    # Start API server in background thread
    print("Starting API server...")
    api_thread = Thread(target=run_api_server, daemon=True)
    api_thread.start()
    
    # Wait for server to start
    time.sleep(2)
    
    # Run tests
    success = test_scenarios_load()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
