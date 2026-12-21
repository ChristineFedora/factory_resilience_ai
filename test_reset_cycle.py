#!/usr/bin/env python3
"""Test reset/reload cycle to check if statuses persist."""

import requests
import json

BASE_URL = "http://localhost:5000"

print("=== TEST: RESET CYCLE ===\n")

# CYCLE 1: Load scenario, run all events
print("[CYCLE 1]")
print("[1] Reset")
r = requests.post(f"{BASE_URL}/api/simulation/reset")
print(f"    Response: {r.json()}")

print("\n[2] Load scenario")
r = requests.post(
    f"{BASE_URL}/api/scenario/select",
    json={"scenario_id": "golden"}
)
print(f"    Response: {r.json()}")

print("\n[3] Get incident (before running events)")
r = requests.get(f"{BASE_URL}/api/incident")
incident = r.json().get('incident')
if incident:
    print(f"    Status: {incident.get('status')}")
    print(f"    Approvals: {len(r.json().get('approvals', []))}")
else:
    print(f"    No incident yet (GOOD)")

print("\n[4] Run all events")
r = requests.post(f"{BASE_URL}/api/simulation/run-all")
print(f"    Response: {r.json()}")

print("\n[5] Get incident (after running events)")
r = requests.get(f"{BASE_URL}/api/incident")
incident = r.json().get('incident')
approvals = r.json().get('approvals', [])
print(f"    Status: {incident.get('status')}")
print(f"    Approvals: {len(approvals)}")
if approvals:
    for a in approvals[:3]:
        print(f"      - {a.get('id')}: {a.get('action')} (status={a.get('status')})")

# CYCLE 2: Reset and reload
print("\n\n[CYCLE 2]")
print("[1] Reset")
r = requests.post(f"{BASE_URL}/api/simulation/reset")
print(f"    Response: {r.json()}")

print("\n[2] Load scenario")
r = requests.post(
    f"{BASE_URL}/api/scenario/select",
    json={"scenario_id": "golden"}
)
print(f"    Response: {r.json()}")

print("\n[3] Get incident (after reset+reload)")
r = requests.get(f"{BASE_URL}/api/incident")
incident = r.json().get('incident')
if incident:
    print(f"    Status: {incident.get('status')}")
    approvals = r.json().get('approvals', [])
    print(f"    Approvals: {len(approvals)}")
    if approvals:
        print(f"    [ERROR] Approvals still exist after reset!")
        for a in approvals[:3]:
            print(f"      - {a.get('id')}: {a.get('action')} (status={a.get('status')})")
else:
    print(f"    No incident (GOOD - reset worked)")

print("\n[4] Run all events again")
r = requests.post(f"{BASE_URL}/api/simulation/run-all")
print(f"    Response: {r.json()}")

print("\n[5] Get incident (after running events)")
r = requests.get(f"{BASE_URL}/api/incident")
incident = r.json().get('incident')
approvals = r.json().get('approvals', [])
print(f"    Status: {incident.get('status')}")
print(f"    Approvals: {len(approvals)}")
