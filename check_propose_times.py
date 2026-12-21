#!/usr/bin/env python3
import json

s = json.load(open('D:\\ust\\code\\factory_resilience\\incident_platform\\scenarios\\golden.json'))
propose_events = [e for e in s['events'] if e.get('kind') == 'propose']
print(f'First propose event at t={propose_events[0]["t"]}')

# Count approvals at different times
print(f'\nAll propose events:')
for e in propose_events:
    print(f'  t={e["t"]}: {e["data"]}')
