"""Validate the run matrix and summarize each workflow separately."""
import json
from collections import Counter
from sys import stdin


def summarize(rows):
    expected = Counter((arm, task) for arm in ("cua", "mako", "mako", "cua")
                       for task in ("edit", "calc", "dialog", "buttons"))
    if Counter((r["arm"], r["task"]) for r in rows) != expected:
        raise ValueError("incomplete run matrix")
    summary = []
    for arm, task in sorted(expected):
        pair = [r for r in rows if (r["arm"], r["task"]) == (arm, task)]
        for r in pair:
            if r["passed"] and (r.get("error") or r["effects"] != {
                    "edit": ["edited", "saved", "reopened"],
                    "calc": ["7", "72", "7", "76"],
                    "buttons": ["7", "6", "42"],
                    "dialog": ["opened", "closed"]}[task]):
                raise ValueError("missing evidence")
        summary.append(dict(arm=arm, task=task, passed=sum(r["passed"] for r in pair),
                            driver_cpu_ms=[r["driver_cpu_ms"] for r in pair],
                            app_cpu_ms=[r["app_cpu_ms"] for r in pair],
                            operation_ms=[round(sum(t for _, t in r["steps_us"]) / 1000, 1)
                                          for r in pair]))
    return summary


if __name__ == "__main__":
    reports = summarize([json.loads(line) for line in stdin])
    for report in reports:
        print(json.dumps(report))
    if any(report["passed"] < 2 for report in reports):
        raise SystemExit(1)
