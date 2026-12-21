#!/usr/bin/env python3
"""Test API endpoints for scenario loading."""

import sys
import os
import json
import time
import subprocess
import requests
from threading import Thread

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.getcwd(), 'incident_platform'))

# Import the Flask app
from incident_platform.api_server import app

def run_api_server():
    """Run Flask API server in a thread."""
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)

def test_api():
    """Test API endpoints."""
    base_url = "http://127.0.0.1:5000/api"
    
    print("\n" + "="*60)
    print("Testing API Endpoints")
    print("="*60)
    
    # Test 1: Health check
    print("\n[TEST] Health check...")
    try:
        resp = requests.get(f"{base_url}/health", timeout=5)
        print(f"[OK] Health: {resp.status_code}")
    except Exception as e:
        print(f"[ERROR] Health check failed: {e}")
        return False
    
    # Test 2: Get scenarios
    print("\n[TEST] Get scenarios...")
    try:
        resp = requests.get(f"{base_url}/incident", timeout=5)
        data = resp.json()
        scenarios = data.get("scenarios", [])
        print(f"[OK] Got {len(scenarios)} scenarios:")
        for s in scenarios:
            print(f"    - {s['id']}: {s['label']}")
        
        expected = ['golden', 'failure', 'cascade', 'independent']
        actual = [s['id'] for s in scenarios]
        if set(actual) != set(expected):
            print(f"[ERROR] Scenario mismatch!")
            print(f"    Expected: {expected}")
            print(f"    Actual: {actual}")
            return False
    except Exception as e:
        print(f"[ERROR] Failed to get scenarios: {e}")
        return False
    
    # Test 3: Select each scenario
    scenarios_to_test = ['golden', 'failure', 'cascade', 'independent']
    
    for scenario_id in scenarios_to_test:
        print(f"\n[TEST] Load scenario: {scenario_id}...")
        try:
            resp = requests.post(
                f"{base_url}/scenario/select",
                json={"scenario_id": scenario_id},
                timeout=10
            )
            if resp.status_code != 200:
                print(f"[ERROR] Failed to load {scenario_id}: {resp.status_code}")
                print(f"    Response: {resp.text}")
                return False
            
            data = resp.json()
            if not data.get("success"):
                print(f"[ERROR] API returned success=False: {data.get('error')}")
                return False
            
            print(f"[OK] Loaded {scenario_id}")
            
            # Test 4: Get incident after loading
            print(f"[TEST] Get incident after loading {scenario_id}...")
            resp = requests.get(f"{base_url}/incident", timeout=5)
            incident_data = resp.json()
            
            incident = incident_data.get("incident")
            if incident:
                print(f"[OK] Incident loaded: {incident.get('id')} (status: {incident.get('status')})")
            else:
                print(f"[WARNING] No incident yet (not auto-triggered)")
            
        except Exception as e:
            print(f"[ERROR] Exception testing {scenario_id}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    print("\n" + "="*60)
    print("[SUCCESS] All API tests passed!")
    print("="*60)
    return True

def main():
    # Start API server in background thread
    print("Starting API server...")
    api_thread = Thread(target=run_api_server, daemon=True)
    api_thread.start()
    
    # Wait for server to start
    time.sleep(2)
    
    # Run tests
    success = test_api()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
