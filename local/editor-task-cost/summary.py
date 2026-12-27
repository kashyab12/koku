"""Validate ordered attempts and compare identical, verified endpoints."""
from collections import Counter
import json
from pathlib import Path
import sys

from plan import APPS, ARMS, plan

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "task-startup"))
import report as stock


def complete(row):
    if not stock.complete(row):
        return False
    if row["arm"] != "cua":
        if row["receipts"] != [[1, 0, 1]] * 6 or not row["pipe_bytes"]:
            return False
    return True


def metrics(row):
    result = stock.metrics(row)
    steps = [s for task in row["tasks"] for s in task["steps"]]
    result.update({
        "Policy startup": row["model_start"],
        "Driver startup": row["startup"],
        "Editor launch": row["launch"],
        "Driver RSS (KiB)": max(t["driver_rss_kib"] for t in row["tasks"]),
        "Driver CPU": sum(t["driver_cpu"] for t in row["tasks"]),
        "Tree (bytes)": sum(s["tree_bytes"] for s in steps),
        "Prompt (bytes)": sum(s["prompt_bytes"] for s in steps),
        "Tool pipe (bytes)": row.get("pipe_bytes"),
        "Fifth observe": steps[4]["observe"],
        "Fifth action": steps[4]["action"],
    })
    for stage in stock.STAGES:
        result[stage] = sum(s.get(stage, 0) for s in steps)
    return result


def validate_schedule(rows):
    # Earlier single-burst evidence predates the explicit mode field.
    modes = {r.get("mode", "single") for r in rows}
    if modes not in ({"measure"}, {"single"}):
        raise ValueError("attempt schedule mode mismatch")
    if [(r["block"], r["number"], r["app"], r["arm"]) for r in rows] != list(plan()):
        raise ValueError("attempt schedule mismatch")
    return modes.pop()


def render(rows):
    validate_schedule(rows)
    print("# Verified editor sessions\n")
    print("Median / nearest-rank p95 in µs unless noted. Ratios above one favor client.\n")
    for app in APPS:
        print(f"## {app}\n")
        groups = {}
        for arm in ARMS:
            trials = [r for r in rows if r["app"] == app and r["arm"] == arm]
            passed = groups[arm] = {(r["block"], r["number"]): r for r in trials if complete(r)}
            print(f"- {arm} verified {len(passed)}/{len(trials)}")
            failures = [r for r in trials if not complete(r)]
            errors = Counter((r.get("stage"), sum(len(t["steps"]) for t in r["tasks"]),
                              r.get("error")) for r in failures)
            for (stage, step, error), count in errors.items():
                print(f"  - {count} at {stage}, step {step} ({error})")
            if failures:
                for key in ("total", "cpu"):
                    print(f"  - Failed {key} {stock.dist(r[key] for r in failures if key in r)}")
            done = [r for r in trials if "first_done" in r]
            print(f"  - Through first observation, including later failures ({len(done)}) "
                  + stock.dist(r["first_done"] for r in done))
        print("\nVerified sessions only.\n")
        print("| Metric | CUA | Stock | Client |\n|---|---:|---:|---:|")
        cols = [[metrics(r) for r in group.values()] for group in groups.values()]
        for field in next((col[0] for col in cols if col), {}):
            print("|", field, "|", " | ".join(
                stock.dist(r[field] for r in col if r[field] is not None) for col in cols), "|")
        print()
        for base in ("cua", "mako"):
            a, b = groups[base], groups["client"]
            pairs = sorted(a.keys() & b.keys())
            if not pairs:
                print(f"- {base} / client withheld (no verified pairs)")
                continue
            if any(stock.signature(a[k]) != stock.signature(b[k]) for k in pairs):
                raise ValueError("different decisions")
            for key in ("first_done", "total", "cpu"):
                ratio = stock.dist(round(a[k][key] / b[k][key], 4) for k in pairs)
                print(f"- {base} / client {key} ({len(pairs)} matched pairs) {ratio} ×")
        if app != APPS[-1]:
            print()
    return all(map(complete, rows))


if __name__ == "__main__":
    sys.exit(0 if render([json.loads(line) for line in sys.stdin]) else 1)
