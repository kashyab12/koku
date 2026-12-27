"""Only compare complete, independently verified trials."""
from collections import defaultdict
import json
from math import ceil
import sys

EFFECTS = {"calc": ["7", "72", "7", "76"], "changed": ["3", "39", "3", "35"],
           "keys": ["3", "39", "3", "35"], "buttons": ["7", "6", "42"],
           "dialog": ["opened", "closed"], "cancel": ["opened", "closed"], "edit": ["edited", "saved", "reopened"],
           "pluma": ["refused stale", "edit", "undo", "redo", "save", "reopen"]}


def summarize(rows, repeats):
    cells = defaultdict(list)
    seen = set()
    for r in rows:
        key = r["task"], r["arm"], r["trial"]
        if key in seen:
            raise ValueError("duplicate trial")
        seen.add(key)
        if r["passed"]:
            if r.get("error") or r["effects"] != EFFECTS[r["task"]]:
                raise ValueError("incomplete effect checks")
            if r["task"] == "pluma" and not r["decoy_intact"]:
                raise ValueError("decoy changed")
        cells[key[:2]].append(r)
    arms = ("before", "delta", "cua")
    if seen != {(t, a, i + 1) for t in EFFECTS for a in arms for i in range(repeats)}:
        raise ValueError("incomplete matrix")
    for task in EFFECTS:
        for arm in arms:
            passed = [r for r in cells[task, arm] if r["passed"]]
            def percentiles(values):
                values = sorted(values)
                return [round(values[ceil(p * len(values)) - 1], 2)
                        for p in (.50, .95)] if values else None
            def total(r):
                return sum(us for op, us in r["steps_us"]
                           if op not in ("startup", "launch", "reopen")) / 1000
            yield dict(task=task, arm=arm, successes=len(passed), trials=repeats,
                       operations_ms=percentiles(map(total, passed)),
                       idle_ms=[r["idle_driver_ms"] for r in passed if "idle_driver_ms" in r],
                       driver_ms=percentiles(r["driver_cpu_ms"] for r in passed))


if __name__ == "__main__":
    for line in summarize([json.loads(line) for line in sys.stdin], int(sys.argv[1])):
        print(json.dumps(line))
