#!/usr/bin/env python3
"""Check what incident data the API is returning."""

import requests
import json

url = "http://localhost:5000/api"

print("\n" + "="*70)
print("CHECKING INCIDENT DATA")
print("="*70)

# Step 1: Get current incident state
print("\n[1] Getting current incident state...")
try:
    resp = requests.get(f"{url}/incident", timeout=5)
    data = resp.json()
    
    incident = data.get("incident")
    print(f"\nIncident data: {json.dumps(incident, indent=2)}")
    print(f"\nStatus: {incident.get('status') if incident else 'No incident'}")
    print(f"Approval count: {len(data.get('approvals', []))}")
    print(f"Evidence count: {len(data.get('evidence', []))}")
    
except Exception as e:
    print(f"[ERROR] {e}")
    exit(1)

# Step 2: Load a scenario
print("\n[2] Loading golden scenario...")
try:
    resp = requests.post(
        f"{url}/scenario/select",
        json={"scenario_id": "golden"},
        timeout=10
    )
    print(f"Response: {resp.status_code} - {resp.json()}")
except Exception as e:
    print(f"[ERROR] {e}")

# Step 3: Check incident again
print("\n[3] Getting incident after scenario load...")
try:
    resp = requests.get(f"{url}/incident", timeout=5)
    data = resp.json()
    
    incident = data.get("incident")
    print(f"\nIncident data: {json.dumps(incident, indent=2)}")
    print(f"\nStatus: {incident.get('status') if incident else 'No incident yet'}")
    print(f"Approval count: {len(data.get('approvals', []))}")
    print(f"Evidence count: {len(data.get('evidence', []))}")
    
except Exception as e:
    print(f"[ERROR] {e}")

# Step 4: Run all events
print("\n[4] Running all events...")
try:
    resp = requests.post(
        f"{url}/simulation/run-all",
        timeout=30
    )
    print(f"Response: {resp.status_code}")
    result = resp.json()
    print(f"Events processed: {result.get('events_processed', 'N/A')}")
except Exception as e:
    print(f"[ERROR] {e}")

# Step 5: Check incident with data
print("\n[5] Getting incident after running events...")
try:
    resp = requests.get(f"{url}/incident", timeout=5)
    data = resp.json()
    
    incident = data.get("incident")
    print(f"\nIncident data:")
    for key in ['id', 'status', 'created', 'asset', 'description']:
        print(f"  {key}: {incident.get(key) if incident else 'N/A'}")
    
    print(f"\nApprovals: {len(data.get('approvals', []))}")
    if data.get('approvals'):
        for app in data.get('approvals', [])[:2]:
            print(f"  - {app.get('id')}: {app.get('status')}")
    
    print(f"\nEvidence: {len(data.get('evidence', []))}")
    if data.get('evidence'):
        for evt in data.get('evidence', [])[:2]:
            print(f"  - {evt.get('label')}: {evt.get('value')[:50]}")
    
    print(f"\nActing users: {data.get('acting_users', [])}")
    
except Exception as e:
    print(f"[ERROR] {e}")

print("\n" + "="*70)
