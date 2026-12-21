#!/usr/bin/env python3
"""Detailed test with logging."""

import requests
import json

BASE_URL = "http://localhost:5000"

print("=== TEST SEQUENCE ===\n")

print("[1] Call /api/simulation/reset")
r = requests.post(f"{BASE_URL}/api/simulation/reset")
print(f"    Response: {r.json()}")

print("\n[2] Call /api/scenario/select with golden")
r = requests.post(
    f"{BASE_URL}/api/scenario/select",
    json={"scenario_id": "golden"}
)
print(f"    Response: {r.json()}")

print("\n[3] Call /api/incident (FIRST time after scenario load)")
r = requests.get(f"{BASE_URL}/api/incident")
data = r.json()
incident = data.get('incident')
approvals = data.get('approvals', [])
evidence = data.get('evidence', [])
print(f"    Incident ID: {incident.get('id') if incident else 'None'}")
print(f"    Status: {incident.get('status') if incident else 'None'}")
print(f"    Approvals count: {len(approvals)}")
print(f"    Evidence count: {len(evidence)}")

if approvals:
    print(f"\n    Approvals:")
    for a in approvals[:3]:
        print(f"      - {a.get('id')}: {a.get('action')} (status={a.get('status')})")

if approvals:
    print("\n    [ERROR] Approvals exist right after scenario load!")
    print("    This means events are being processed automatically somewhere.")
    print("    Stopping test here to avoid confusion.")
else:
    print("\n    [OK] No approvals right after scenario load. Continuing...")
    
    print("\n[4] Call /api/simulation/run-all to process all events")
    r = requests.post(f"{BASE_URL}/api/simulation/run-all")
    print(f"    Response: {r.json()}")
    
    print("\n[5] Call /api/incident (AFTER processing all events)")
    r = requests.get(f"{BASE_URL}/api/incident")
    data = r.json()
    incident = data.get('incident')
    approvals = data.get('approvals', [])
    print(f"    Incident ID: {incident.get('id') if incident else 'None'}")
    print(f"    Approvals count: {len(approvals)}")
