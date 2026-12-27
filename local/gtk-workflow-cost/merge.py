"""Replace the entire buttons experiment while retaining the other tasks."""
import json
from pathlib import Path
import sys

base, buttons = (list(map(json.loads, Path(p).read_text().splitlines())) for p in sys.argv[1:])
def key(r):
    return r["task"], r["session"], r["pair"], r["arm"], r["order"]

if [key(r) for r in base if r["task"] == "buttons"] != [key(r) for r in buttons]:
    raise ValueError("mismatched schedule")
updates = iter(buttons)
for row in base:
    print(json.dumps(next(updates) if row["task"] == "buttons" else row))
