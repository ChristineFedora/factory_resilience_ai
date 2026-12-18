import json, os

def load(path=None):
    path = path or os.path.join(os.path.dirname(__file__), "..", "config", "default.json")
    with open(path) as f:
        return json.load(f)
