#!/usr/bin/env python3
"""Start server and save logs to file."""

import subprocess
import time
import sys

# Start server and redirect output to file
proc = subprocess.Popen(
    [sys.executable, 'incident_platform/api_server.py'],
    stdout=open('server_full.log', 'w'),
    stderr=subprocess.STDOUT,
    cwd='D:\\ust\\code\\factory_resilience'
)

print(f"Server started with PID {proc.pid}")
print("Logs will be saved to server_full.log")

# Wait for server to start
time.sleep(2)

# Run test
print("\nRunning test...")
subprocess.run([sys.executable, 'test_detailed.py'], cwd='D:\\ust\\code\\factory_resilience')

# Wait a bit for logs to flush
time.sleep(1)

# Check logs
print("\n=== Server logs (last 50 lines) ===")
with open('D:\\ust\\code\\factory_resilience\\server_full.log', 'r') as f:
    lines = f.readlines()
    for line in lines[-50:]:
        if '[select_scenario]' in line or '[get_incident]' in line or '[reset]' in line:
            print(line.rstrip())

# Stop server
proc.terminate()
print("\nServer stopped")
