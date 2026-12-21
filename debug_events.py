#!/usr/bin/env python3
"""Debug: Check if events are being loaded."""

import requests
import json

BASE_URL = "http://localhost:5000"

# Reset and load
requests.post(f"{BASE_URL}/api/simulation/reset")
requests.post(f"{BASE_URL}/api/scenario/select", json={"scenario_id": "golden"})

# Try to trigger event processing with debug
import sys
sys.path.insert(0, 'D:\\ust\\code\\factory_resilience')

from incident_platform import api_server

# Check the global state
print(f"_scenario_events length: {len(api_server._scenario_events)}")
print(f"_event_index: {api_server._event_index}")

if api_server._scenario_events:
    print(f"First event: {api_server._scenario_events[0]}")
    print(f"Number of propose events: {len([e for e in api_server._scenario_events if e.get('kind') == 'propose'])}")
