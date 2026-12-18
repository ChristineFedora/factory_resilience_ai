#!/usr/bin/env python
import sys
import importlib

# Force reload
if 'api_server' in sys.modules:
    del sys.modules['api_server']

# Read the source file
with open('api_server.py', 'r') as f:
    content = f.read()
    if 'No incident open' in content:
        print("[ERROR] 'No incident open' found in api_server.py")
    else:
        print("[OK] 'No incident open' NOT in api_server.py")
    
    if '/api/test' in content:
        print("[OK] '/api/test' route found in api_server.py")
    else:
        print("[ERROR] '/api/test' route NOT in api_server.py")

# Check what routes are defined
import api_server
print("\nDefined routes:")
for rule in api_server.app.url_map.iter_rules():
    if '/api' in str(rule):
        print(f"  {rule}")
