"""A ratio requires four fully verified trials of the same workflow."""
import json
import statistics
import sys

APPS = ("writer", "jedit", "notes")
ORDER = [(arm, app) for arm in ("cua", "mako", "mako", "cua") for app in APPS]
ACTIONS = ["stale", "edit", "save"]
STEPS = ["startup", "launch"] + [stage for action in ACTIONS for stage in
         ("observe " + action, action, "audit " + action)] + ["reopen"]


def complete(row):
    steps = row["steps_us"]
    return (row["passed"] is True and "error" not in row
            and row["effects"] == ACTIONS + ["reopen"]
            and row["decoy_intact"] is True and row["target_after"] == "edited"
            and len(row["observations"]) == len(ACTIONS)
            and all(o["text_visible"] is True and type(o["nodes"]) is int and o["nodes"] > 0
                    for o in row["observations"])
            and [name for name, _ in steps] == STEPS
            and all(type(us) is int and us > 0 for _, us in steps)
            and type(row["total_us"]) is int and type(row["workflow_us"]) is int
            and row["workflow_us"] >= sum(us for _, us in steps[2:-1])
            and row["total_us"] >= row["workflow_us"] + sum(steps[i][1] for i in (0, 1, -1)))


def report(rows, apps=APPS):
    order = [pair for pair in ORDER if pair[1] in apps]
    batches, remainder = divmod(len(rows), len(order))
    if not batches or remainder or [(r["arm"], r["app"]) for r in rows] != order * batches:
        raise ValueError("expected complete ordered batches")
    ok = True
    for app in apps:
        trials = [r for r in rows if r["app"] == app]
        for r in trials:
            print(app, r["arm"], "verified" if complete(r) else "incomplete",
                  r.get("stage"), r.get("error", ""), r.get("workflow_us"), r["total_us"])
        if not all(map(complete, trials)):
            ok = False
            continue
        for field in ("workflow_us", "total_us"):
            cua, mako = (statistics.median(r[field] for r in trials if r["arm"] == arm)
                         for arm in ("cua", "mako"))
            print(f"{app} {field} median CUA {cua:g}, Mako {mako:g}, CUA/Mako {cua/mako:.3f}x")
    return ok


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["writer"]):
        raise SystemExit("usage: check.py [writer]")
    apps = ("writer",) if sys.argv[1:] else APPS
    sys.exit(0 if report([json.loads(line) for line in sys.stdin], apps) else 1)
