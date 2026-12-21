#!/usr/bin/env python3
"""Debug: Check counts after run-all."""

import requests
import json

BASE_URL = "http://localhost:5000"

# Reset and load
requests.post(f"{BASE_URL}/api/simulation/reset")
requests.post(f"{BASE_URL}/api/scenario/select", json={"scenario_id": "golden"})

print(f"[1] Fresh load")
r = requests.get(f"{BASE_URL}/api/incident")
data = r.json()
print(f"    Approvals: {len(data.get('approvals', []))}")
print(f"    Evidence: {len(data.get('evidence', []))}")
print(f"    Audit: {len(data.get('audit', []))}")

# Run all
print(f"\n[2] Running all events...")
r = requests.post(f"{BASE_URL}/api/simulation/run-all")
print(f"    Response: {r.json()}")

# Get incident again
r = requests.get(f"{BASE_URL}/api/incident")
data = r.json()
print(f"\n[3] After run-all")
print(f"    Status: {data.get('incident', {}).get('status')}")
print(f"    Approvals: {len(data.get('approvals', []))}")
print(f"    Evidence: {len(data.get('evidence', []))}")
print(f"    Audit: {len(data.get('audit', []))}")
print(f"    Recommendations: {len(data.get('recommendations', []))}")
