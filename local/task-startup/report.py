"""Build the public report from the complete ordered JSONL stream."""
from collections import Counter
import json
from math import ceil
from statistics import median
import sys

APPS = ("featherpad", "pluma")
ARMS = ("cua", "mako", "ready")
TASKS = ("route", "priority")
STAGES = ("bind", "observe", "encode", "infer", "ipc", "action", "verify")
COSTS = ("runner_cpu", "model_cpu", "driver_cpu", "app_cpu",
         "driver_rss_kib", "model_rss_kib", "app_rss_kib")


def plan():
    a, b, c = ARMS
    orders = [(a,b,c), (b,c,a), (c,b,a), (a,c,b), (b,a,c), (c,a,b)]
    return [(number, app, arm) for i, number in enumerate((27, 64, 38, 93, 52, 15))
            for app in APPS for arm in orders[i]]


def valid(value):
    return type(value) is int and value >= 0


def labels(number):
    return {27: "eslb", 64: "enha", 38: "wnla", 93: "wshb", 52: "wnha", 15: "wslb"}[number]


def complete(row):
    if (row.get("passed") is not True or row.get("model") != "scripted"
            or any(not valid(row.get(k)) for k in ("model_start", "startup", "launch", "reopen", "total", "cpu", "setup_cpu", "to_launch", "first_done"))
            or [t["task"] for t in row["tasks"]] != list(TASKS)):
        return False
    if not row["total"] or not row["cpu"] or not row.get("calls"):
        return False
    code = labels(row["number"])
    for task, letters in zip(row["tasks"], (code[:2], code[2:])):
        steps = task["steps"]
        if (task["verified"] is not True or not task.get("wall") or len(steps) != 3
                or [s.get("key") for s in steps] != [*letters, "Control+s"] or
                any(not valid(task.get(k)) for k in ("wall", *COSTS))):
            return False
        for step in steps:
            if any(not valid(step.get(k)) for k in (*STAGES[1:], "reads", "observe_calls", "tree_bytes", "prompt_bytes")):
                return False
            if not step["reads"] or not step["tree_bytes"] or not step["prompt_bytes"]:
                return False
            if not valid(step.get("bind", 0)) or step["reads"] > 5:
                return False
    calls = row["calls"]
    return (calls.get("run", calls.get("press_key")) == 6
            and calls.get("tree", calls.get("get_window_state")) == sum(
                s["reads"] for t in row["tasks"] for s in t["steps"]))


def signature(row):
    return [(step["key"], step["prompt_bytes"]) for task in row["tasks"] for step in task["steps"]]


def dist(values):
    ordered = sorted(values)
    if not ordered:
        return "—"
    return f"{median(ordered):.12g} / {ordered[ceil(.95 * len(ordered)) - 1]:.12g}"


def metrics(row):
    first = row["tasks"][0]["steps"][0]
    calls = row["calls"]
    return {
        "Setup through launch": row["to_launch"],
        "Setup CPU": row["setup_cpu"],
        "First observe": first["observe"],
        "First trees (#)": first["reads"],
        "First observe calls (#)": first["observe_calls"],
        "Through first observe": row["first_done"],
        "Route": row["tasks"][0]["wall"],
        "Route driver CPU": row["tasks"][0]["driver_cpu"],
        "Priority": row["tasks"][1]["wall"],
        "Reopen": row["reopen"],
        "Total": row["total"],
        "CPU": row["cpu"],
        "Trees (#)": calls.get("tree", calls.get("get_window_state")),
        "Waits (#)": calls.get("wait", 0),
        "Driver calls (#)": sum(calls.values()),
    }


def render(rows):
    if [(r["number"], r["app"], r["arm"]) for r in rows] != plan():
        raise ValueError("missing, duplicate or reordered session")
    print("# Paired startup experiment\n")
    print("Median / nearest-rank p95, in µs except counts (#). Failure costs appear separately.\n")
    for app in APPS:
        print(f"## {app}\n")
        groups = {}
        for arm in ARMS:
            group = [r for r in rows if r["app"] == app and r["arm"] == arm]
            passed = [r for r in group if complete(r)]
            groups[arm] = passed
            print(f"- {arm} verified {len(passed)}/6")
            failed = [r for r in group if not complete(r)]
            errors = Counter((r.get("stage", "invalid"), r.get("error", "invalid")) for r in failed)
            for (stage, error), count in errors.items():
                print(f"  - {count} at {stage} ({error})")
            if failed:
                for field in ("total", "cpu", "calls"):
                    values = [r[field] for r in failed if field in r]
                    if field == "calls":
                        values = [sum(v.values()) for v in values]
                    print(f"  - Failed {field} {dist(values)}")
        print("\nAll completed first observations, including later failures.\n")
        print("| Arm | n | Observe | Trees (#) | Calls (#) | Through first observe |")
        print("|---|---:|---:|---:|---:|---:|")
        for name in ARMS:
            attempts = [r for r in rows if r["arm"] == name and r["app"] == app and "first_done" in r]
            first = [r["tasks"][0]["steps"][0] for r in attempts]
            cells = [dist(s[k] for s in first) for k in ("observe", "reads", "observe_calls")]
            cells.append(dist(r["first_done"] for r in attempts))
            print(f"| {name} | {len(first)} |", " | ".join(cells), "|")
        print("\nVerified sessions only.\n")
        print("| Interval | CUA | Stock | Ready |\n|---|---:|---:|---:|")
        columns = {arm: [metrics(r) for r in group] for arm, group in groups.items()}
        for key in next((g[0] for g in columns.values() if g), {}):
            print("|", key, "|", " | ".join(dist(m[key] for m in g) for g in columns.values()), "|")
        print()
        for base in ("mako", "cua"):
            pairs = list(zip(groups[base], groups["ready"]))
            if len(pairs) != 6 or any(signature(a) != signature(b) for a, b in pairs):
                print(f"- {base} / ready withheld")
                continue
            for metric in ("First observe", "Through first observe", "Route", "Total", "CPU"):
                values = [round(metrics(a)[metric] / metrics(b)[metric], 4) for a, b in pairs]
                print(f"- {base} / ready {metric} {dist(values)} ×")
        if app != APPS[-1]:
            print()
    return all(map(complete, rows))


if __name__ == "__main__":
    sys.exit(0 if render([json.loads(line) for line in sys.stdin]) else 1)
