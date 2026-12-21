#!/usr/bin/env python3
"""Test the full workflow via API."""

import requests
import json

url = "http://localhost:5000/api"

print("\n" + "="*70)
print("FULL WORKFLOW TEST")
print("="*70)

# Step 1: Get scenarios
print("\n[1] Getting scenarios...")
resp = requests.get(f"{url}/incident", timeout=5)
data = resp.json()
scenarios = data.get("scenarios", [])
print(f"[OK] Got {len(scenarios)} scenarios")

# Step 2: Load golden scenario
print("\n[2] Loading golden scenario...")
resp = requests.post(
    f"{url}/scenario/select",
    json={"scenario_id": "golden"},
    timeout=10
)
print(f"[OK] Scenario loaded")

# Step 3: Check incident before running
print("\n[3] Checking incident BEFORE running events...")
resp = requests.get(f"{url}/incident", timeout=5)
data = resp.json()
incident = data.get("incident")
print(f"Incident: {incident}")

# Step 4: RUN ALL EVENTS
print("\n[4] Running ALL events...")
resp = requests.post(f"{url}/simulation/run-all", timeout=30)
print(f"Response: {resp.status_code}")
print(f"Data: {resp.json()}")

# Step 5: Check incident AFTER running
print("\n[5] Checking incident AFTER running events...")
resp = requests.get(f"{url}/incident", timeout=5)
data = resp.json()
incident = data.get("incident")

if incident:
    print(f"\n[SUCCESS] Incident CREATED!")
    print(f"ID: {incident.get('id')}")
    print(f"Status: {incident.get('status')}")
    print(f"Evidence: {len(data.get('evidence', []))}")
    print(f"Hypotheses: {len(data.get('hypotheses', []))}")
    print(f"Approvals: {len(data.get('approvals', []))}")
    print(f"Acting users: {data.get('acting_users', [])}")
else:
    print("\n[ERROR] No incident found!")
    
print("\n" + "="*70)
