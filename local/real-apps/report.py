"""Nearest rank percentiles. Keep incomplete pairs out of comparisons."""
import json
from math import ceil
import sys

from paired import ARMS, TASKS, schedule


def percentiles(values):
    if not values:
        return None
    return [round(sorted(values)[ceil(len(values) * p) - 1], 1) for p in (.5, .95)]


def report(rows):
    pairs = len(rows) // (6 * len(TASKS))
    matrix = [(r["pair"], r["reverse"], r["task"], r["arm"]) for r in rows]
    if pairs < 2 or matrix != list(schedule(pairs)):
        raise ValueError("incomplete or reordered matrix")
    failed = set()
    for r in rows:
        alt = r["pair"] % 2
        expected = {
            "edit": ["edited", "saved", "reopened"],
            "calc": ["8", "83", "8", "89"] if alt else ["7", "72", "7", "76"],
            "buttons": ["9", "8", "72"] if alt else ["7", "6", "42"],
            "dialog": ["opened", "closed"],
        }[r["task"]]
        if not r["passed"]:
            failed.add((r["task"], r["pair"], r["reverse"]))
        elif r.get("error") or r["effects"] != expected:
            raise ValueError("unproven effect")
    for task in TASKS:
        for arm in ARMS:
            cell = [r for r in rows if r["task"] == task and r["arm"] == arm]
            subset = [r for r in cell if (task, r["pair"], r["reverse"]) not in failed]
            yield dict(task=task, arm=arm, passed=sum(r["passed"] for r in cell),
                       trials=len(cell), matched=len(subset),
                       calls_ms=percentiles([sum(t for _, t in r["steps_us"]) / 1000 for r in subset]),
                       reads_ms=percentiles([sum(t for k, t in r["steps_us"] if k == "read") / 1000
                                             for r in subset]),
                       driver_cpu_ms=percentiles([r["driver_cpu_ms"] for r in subset]),
                       app_cpu_ms=percentiles([r["app_cpu_ms"] for r in subset]))


if __name__ == "__main__":
    data = [json.loads(line) for line in sys.stdin]
    for result in report(data):
        print(json.dumps(result))
    if not all(row["passed"] for row in data):
        raise SystemExit(1)
