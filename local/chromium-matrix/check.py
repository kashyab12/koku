"""Reject incomplete trials and report costs only on matched completions."""
import json
from statistics import median
import sys

AUDITS = [["initial", "intact", "closed"]] + [
    ["edited", "intact", note] for note in ("closed", "memo", "ymemo", "closed")]
ORDER = [(arm, app, seed) for arm, seed in (
    ("cua", "4172"), ("mako", "4172"), ("mako", "8236"), ("cua", "8236"))
    for app in ("chromium", "electron")]


def summary(rows):
    if [(r["arm"], r["app"], r["seed"]) for r in rows] != ORDER:
        raise ValueError("missing or reordered trials")
    result = {}
    for app in ("chromium", "electron"):
        trials = [r for r in rows if r["app"] == app]
        for r in trials:
            if type(r["passed"]) is not bool:
                raise ValueError("invalid outcome")
            if r["passed"] and (r["audits"] != AUDITS or r["last"] != AUDITS[-1]
                                or "failure" in r or "after_failure" in r
                                or len(r["tree_match"]) != 4
                                or any(type(v) is not bool for v in r["tree_match"])
                                or not 0 < r["workflow_us"] <= r["total_us"]
                                or [s for s, _ in r["steps_us"]] != [
                                    "startup", "launch", "initial", "bind", "read", "x", "audit", "read",
                                    "Enter", "audit", "read", "y", "audit", "read", "Escape", "audit"]):
                raise ValueError("incomplete verification")
        counts = {arm: sum(r["passed"] for r in trials if r["arm"] == arm)
                  for arm in ("cua", "mako")}
        if all(r["passed"] for r in trials):
            for key in ("workflow_us", "total_us"):
                cua, mako = [median(r[key] for r in trials if r["arm"] == arm)
                             for arm in ("cua", "mako")]
                counts[key + "_cua_over_mako"] = cua / mako
        result[app] = counts
    return result


if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    print(json.dumps(summary(rows), indent=2))
    sys.exit(int(not all(r["passed"] for r in rows)))
