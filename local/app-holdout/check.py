"""Validate full runs. A failed arm disqualifies the entire app from timing ratios."""
import json
import statistics
import sys

APPS = ("featherpad", "pluma")
ORDER = [(arm, app) for arm in ("cua", "mako", "mako", "cua") for app in APPS]
EXPECTED = ["refused stale", "edit", "undo", "redo", "save", "reopen"]


def complete(row):
    names = ["startup", "launch", "bind", "read", "stale"]
    for action in EXPECTED[1:-1]:
        if action != "edit" and row["arm"] == "mako":
            names.append("rebind")
        names.extend(("read", action))
    names.append("reopen")
    return (row["passed"] is True and "error" not in row and row["effects"] == EXPECTED
            and row["decoy_intact"] is True and row["target_after"] == row["editor_after"] == "edited"
            and [name for name, _ in row["steps_us"]] == names
            and all(type(us) is int and us > 0 for _, us in row["steps_us"])
            and row["total_us"] >= sum(us for _, us in row["steps_us"])
            and row["total_us"] >= row["workflow_us"] > 0
            and min(row[k] for k in ("driver_cpu_ms", "app_cpu_ms", "children_cpu_us")) >= 0)


def report(rows):
    if [(r["arm"], r["app"]) for r in rows] != ORDER:
        raise ValueError("expected two ordered trials per arm and app")
    success = True
    for app in APPS:
        trials = [r for r in rows if r["app"] == app]
        failed = [r for r in trials if not complete(r)]
        if failed:
            success = False
            for r in failed:
                print(app, r["arm"], r.get("stage"), r.get("error", "incomplete evidence"))
            continue
        for field in ("workflow_us", "total_us"):
            cua, mako = (statistics.median(r[field] for r in trials if r["arm"] == arm)
                         for arm in ("cua", "mako"))
            print(f"{app} {field} median CUA {cua:g}, Mako {mako:g}, CUA/Mako {cua/mako:.3f}x")
    return success


if __name__ == "__main__":
    sys.exit(0 if report([json.loads(line) for line in sys.stdin]) else 1)
