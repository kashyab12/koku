"""Check a complete run in planned order. Include failures, never compute a speedup."""
from collections import Counter
import json
import math
import sys

PLAN = [(arm, app, seed) for arm, seed in (
    ("cua", "4172"), ("mako", "4172"), ("mako", "8236"), ("cua", "8236"))
    for app in ("vscode", "firefox")]
KEYS = {"vscode": ["x", "Control+s"], "firefox": ["End", "x", "Enter", "y", "Escape"]}


def costs(rows):
    def nearest(samples):
        values = sorted(samples)
        return [values[math.ceil(p * len(values))-1] for p in (.5, .95)]

    out = {"n": len(rows)}
    if not rows:
        return out
    for field in ("total_us", "workflow_us", "driver_cpu_ms", "rss_start_kib", "rss_end_kib"):
        if all(field in r for r in rows):
            out[field] = nearest(r[field] for r in rows)
    out["tree_bytes"] = nearest(sum(r["tree_bytes"]) for r in rows)
    for stage in ("startup", "launch", "read"):
        samples = [sum(t for name, t in r["steps_us"] if name == stage) for r in rows]
        if all(samples):
            out[stage+"_us"] = nearest(samples)
    return out


def summary(rows, diagnostic=False):
    plan = [item for item in PLAN if item[0] == "mako"] if diagnostic else PLAN
    if ([(r["arm"], r["app"], r["seed"]) for r in rows] != plan
            or any(r.get("diagnostic", False) is not diagnostic for r in rows)):
        raise ValueError("missing, duplicate or reordered trial")
    for r in rows:
        keys = KEYS[r["app"]]
        if r["passed"] is False and r.get("failure"):
            continue
        if (r["passed"] is not True or "failure" in r or r["audits"] != keys
                or len(r["tree_match"]) != len(keys) or len(r["tree_bytes"]) < len(keys)
                or any(n not in r for n in ("total_us", "workflow_us", "driver_cpu_ms",
                                             "rss_start_kib", "rss_end_kib"))
                or [k for k, _ in r["steps_us"] if k in keys] != keys):
            raise ValueError("unverified trial")
        if r["app"] == "firefox":
            if r["last"] != ["edited", "intact", "closed"]:
                raise ValueError("bad final frame")
        elif r["disk"] != ["edited", True]:
            raise ValueError("bad final files")
    out = {}
    for app in KEYS:
        for arm in ("cua", "mako"):
            group = [r for r in rows if (r["app"], r["arm"]) == (app, arm)]
            if not group:
                continue
            failed = [r for r in group if not r["passed"]]
            out[app+" "+arm] = {
                "passed": costs([r for r in group if r["passed"]]),
                "failed": costs(failed),
                "errors": Counter(r["failure"] for r in failed),
            }
    return out


if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    print(json.dumps(summary(rows, sys.argv[1:] == ["--diagnostic"]), indent=2))
    sys.exit(int(any(not r["passed"] for r in rows)))
