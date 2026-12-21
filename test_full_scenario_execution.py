#!/usr/bin/env python3
"""Test full scenario execution to verify no data loading issues."""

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

def test_scenario_full_execution():
    """Test full execution of each scenario."""
    base_url = "http://127.0.0.1:5000/api"
    
    print("\n" + "="*70)
    print("FULL SCENARIO EXECUTION TEST")
    print("="*70)
    
    scenarios = ['golden', 'failure', 'cascade', 'independent']
    
    for scenario_id in scenarios:
        print(f"\n[TEST] Full execution of: {scenario_id}")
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
        
        data = resp.json()
        print(f"[OK] Scenario loaded: {data.get('scenario')}")
        
        # Run all events
        event_count = 0
        incident_created = False
        
        while True:
            resp = requests.post(f"{base_url}/simulation/next", timeout=10)
            if resp.status_code != 200:
                break
            
            event_count += 1
            data = resp.json()
            if event_count % 5 == 0:
                print(f"    - Processed {event_count} events...")
            
            # Check if incident was created
            resp = requests.get(f"{base_url}/incident", timeout=10)
            incident_data = resp.json()
            if incident_data.get("incident") and not incident_created:
                incident = incident_data.get("incident")
                print(f"    - Incident created: {incident.get('id')} at event {event_count}")
                incident_created = True
        
        print(f"[OK] All {event_count} events processed")
        
        # Check final state
        resp = requests.get(f"{base_url}/incident", timeout=10)
        final_data = resp.json()
        
        incident = final_data.get("incident")
        if incident:
            print(f"[OK] Final incident: {incident.get('id')} (status: {incident.get('status')})")
            print(f"    - Evidence: {len(final_data.get('evidence', []))}")
            print(f"    - Hypotheses: {len(final_data.get('hypotheses', []))}")
            print(f"    - Approvals: {len(final_data.get('approvals', []))}")
            print(f"    - Actors: {len(final_data.get('acting_users', []))}")
        else:
            if scenario_id == 'independent':
                print(f"[WARNING] No incident (independent scenario may not create incidents)")
            else:
                print(f"[WARNING] No incident after all events - this may indicate an issue")
        
        # Reset for next scenario
        resp = requests.post(f"{base_url}/simulation/reset", timeout=10)
        if resp.status_code != 200:
            print(f"[ERROR] Failed to reset: {resp.text}")
            return False
    
    print(f"\n" + "="*70)
    print("[SUCCESS] All scenarios executed successfully!")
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
    success = test_scenario_full_execution()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
