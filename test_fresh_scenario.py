#!/usr/bin/env python
"""Test fresh scenario loading."""
import requests

BASE_URL = "http://localhost:5000"

print("Testing scenario loading with new code")
print("=" * 60)

# Reset
print("[1] Reset")
requests.post(f"{BASE_URL}/api/simulation/reset")

# Check after reset
inc0 = requests.get(f"{BASE_URL}/api/incident").json()
print(f"After reset - Incident: {inc0.get('incident')}")

# Load golden scenario
print("\n[2] Load golden scenario")
scenarios = inc0.get("scenarios", [])
golden = [s for s in scenarios if s.get('id') == 'golden'][0]
resp = requests.post(f"{BASE_URL}/api/scenario/select", json={"scenario_id": golden.get('id')})
print(f"Load response: {resp.json().get('success')}")

# Check after loading
print("\n[3] After loading (BEFORE running any events)")
inc1 = requests.get(f"{BASE_URL}/api/incident").json()
print(f"Incident: {inc1.get('incident')}")
print(f"Status: {inc1.get('incident', {}).get('status') if inc1.get('incident') else 'None'}")
print(f"Evidence: {len(inc1.get('evidence', []))}")
print(f"Approvals: {len(inc1.get('approvals', []))}")

if inc1.get('incident') is None:
    print("\n[OK] Scenario starts fresh with no incident - GOOD!")
elif len(inc1.get('approvals', [])) == 0:
    print("\n[PARTIAL] Incident exists but no approvals - acceptable")
else:
    print(f"\n[FAIL] Incident already has {len(inc1.get('approvals', []))} approvals - BAD!")
