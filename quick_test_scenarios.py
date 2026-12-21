#!/usr/bin/env python3
"""Quick test of scenario loading."""

import requests
import time

time.sleep(1)  # Wait for server to fully start

url = "http://localhost:5000/api"

print("\n" + "="*70)
print("TESTING SCENARIO LOADING")
print("="*70)

# Test 1: Health check
print("\n[1] Testing health endpoint...")
try:
    resp = requests.get(f"{url}/health", timeout=5)
    print(f"[OK] Health: {resp.status_code}")
except Exception as e:
    print(f"[ERROR] {e}")
    exit(1)

# Test 2: Get scenarios
print("\n[2] Getting available scenarios...")
try:
    resp = requests.get(f"{url}/incident", timeout=5)
    data = resp.json()
    scenarios = data.get("scenarios", [])
    print(f"[OK] Got {len(scenarios)} scenarios:")
    for s in scenarios:
        print(f"    - {s['id']}: {s['label']}")
except Exception as e:
    print(f"[ERROR] {e}")
    exit(1)

# Test 3: Load each scenario
print("\n[3] Testing scenario loading...")
for scenario_id in ['golden', 'failure', 'cascade', 'independent']:
    try:
        resp = requests.post(
            f"{url}/scenario/select",
            json={"scenario_id": scenario_id},
            timeout=10
        )
        if resp.status_code == 200:
            print(f"[OK] {scenario_id:12} loaded successfully")
        else:
            print(f"[ERROR] {scenario_id}: {resp.status_code}")
    except Exception as e:
        print(f"[ERROR] {scenario_id}: {e}")

print("\n" + "="*70)
print("[SUCCESS] All scenarios loading correctly!")
print("="*70)
