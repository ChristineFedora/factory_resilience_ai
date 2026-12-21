#!/usr/bin/env python3
"""Comprehensive scenario loading test."""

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

def test_scenario_workflow():
    """Test complete scenario workflow."""
    base_url = "http://127.0.0.1:5000/api"
    
    print("\n" + "="*70)
    print("COMPREHENSIVE SCENARIO LOADING TEST")
    print("="*70)
    
    scenarios = ['golden', 'failure', 'cascade', 'independent']
    
    for scenario_id in scenarios:
        print(f"\n[TEST] Scenario: {scenario_id}")
        print("-" * 70)
        
        # Load scenario
        resp = requests.post(
            f"{base_url}/scenario/select",
            json={"scenario_id": scenario_id},
            timeout=10
        )
        if resp.status_code != 200:
            print(f"[ERROR] Failed to load scenario: {resp.text}")
            return False
        
        print(f"[OK] Scenario loaded")
        
        # Process first event
        resp = requests.post(f"{base_url}/simulation/next", timeout=10)
        if resp.status_code != 200:
            print(f"[WARNING] Failed to process first event: {resp.text}")
        else:
            data = resp.json()
            print(f"[OK] First event processed: {data}")
        
        # Get incident data
        resp = requests.get(f"{base_url}/incident", timeout=10)
        data = resp.json()
        
        incident = data.get("incident")
        if incident:
            print(f"[OK] Incident created: {incident.get('id')} (status: {incident.get('status')})")
            print(f"    - Evidence count: {len(data.get('evidence', []))}")
            print(f"    - Hypotheses count: {len(data.get('hypotheses', []))}")
            print(f"    - Approvals count: {len(data.get('approvals', []))}")
        else:
            print(f"[WARNING] No incident yet")
        
        # Test reset
        resp = requests.post(f"{base_url}/simulation/reset", timeout=10)
        if resp.status_code == 200:
            print(f"[OK] Reset successful")
        else:
            print(f"[ERROR] Reset failed: {resp.text}")
            return False
        
        # Verify reset cleared data
        resp = requests.get(f"{base_url}/incident", timeout=10)
        data = resp.json()
        if data.get("incident") is None:
            print(f"[OK] Incident cleared after reset")
        else:
            print(f"[ERROR] Incident still exists after reset!")
            return False
    
    print(f"\n" + "="*70)
    print("[SUCCESS] All scenarios tested successfully!")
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
    success = test_scenario_workflow()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
