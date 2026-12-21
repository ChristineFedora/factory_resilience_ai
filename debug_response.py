#!/usr/bin/env python3
"""Debug: Check full incident response."""

import requests
import json

BASE_URL = "http://localhost:5000"

# Reset and load
requests.post(f"{BASE_URL}/api/simulation/reset")
requests.post(f"{BASE_URL}/api/scenario/select", json={"scenario_id": "golden"})

# Run all
r = requests.post(f"{BASE_URL}/api/simulation/run-all")
print(f"run-all response: {r.json()}")

# Get full incident
r = requests.get(f"{BASE_URL}/api/incident")
data = r.json()

print(f"\nFull response keys: {data.keys()}")
print(f"\nIncident keys: {data.get('incident', {}).keys() if data.get('incident') else 'None'}")

# Pretty print the full response
print(json.dumps(data, indent=2, default=str)[:1000])
