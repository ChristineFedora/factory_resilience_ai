#!/usr/bin/env python3
"""Test: Make requests and check if logs show up."""

import requests

BASE_URL = "http://localhost:5000"

print("[1] Call /api/health")
r = requests.get(f"{BASE_URL}/api/health")
print(f"    Response: {r.json()}")

print("\n[2] Call /api/simulation/reset")
r = requests.post(f"{BASE_URL}/api/simulation/reset")
print(f"    Response: {r.json()}")

print("\n[3] Call /api/scenario/select")
r = requests.post(f"{BASE_URL}/api/scenario/select", json={"scenario_id": "golden"})
print(f"    Response: {r.json()}")

print("\nCheck server output for logs...")
input("Press Enter to continue")
