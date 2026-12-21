#!/usr/bin/env python3
import json
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

scenarios = ['golden', 'failure', 'cascade', 'independent']

for scenario_id in scenarios:
    with open(f'scenarios/{scenario_id}.json') as f:
        data = json.load(f)
        events = data.get('events', [])
        print(f"\n{scenario_id.upper()} ({len(events)} events):")
        for i, e in enumerate(events[:5]):
            print(f"  {i+1}. {e.get('kind')} at t={e.get('t')}")
        if len(events) > 5:
            print(f"  ... and {len(events)-5} more")
