"""Build the public report from the complete ordered JSONL stream."""
from collections import Counter
import json
from math import ceil
from statistics import median
import sys

APPS = ("featherpad", "pluma")
ARMS = ("cua", "mako")
TASKS = ("route", "priority")
STAGES = ("bind", "observe", "encode", "infer", "ipc", "action", "verify")
COSTS = ("runner_cpu", "model_cpu", "driver_cpu", "app_cpu",
         "driver_rss_kib", "model_rss_kib", "app_rss_kib")


def plan():
    return [(number, app, arm) for i, number in enumerate((27, 64, 38, 93, 52, 15))
            for app in APPS for arm in (ARMS if i % 2 == 0 else ARMS[::-1])]


def valid(value):
    return type(value) is int and value >= 0


def labels(number):
    return {27: "eslb", 64: "enha", 38: "wnla", 93: "wshb", 52: "wnha", 15: "wslb"}[number]


def complete(row):
    if (row.get("passed") is not True or row.get("model") != "scripted"
            or any(not valid(row.get(k)) for k in ("model_start", "startup", "launch", "reopen", "total"))
            or [t["task"] for t in row["tasks"]] != list(TASKS)):
        return False
    if not row["total"]:
        return False
    code = labels(row["number"])
    for task, letters in zip(row["tasks"], (code[:2], code[2:])):
        steps = task["steps"]
        if (task["verified"] is not True or not task.get("wall") or len(steps) != 3
                or [s.get("key") for s in steps] != [*letters, "Control+s"] or
                any(not valid(task.get(k)) for k in ("wall", *COSTS))):
            return False
        for step in steps:
            if any(not valid(step.get(k)) for k in (*STAGES[1:], "reads", "tree_bytes", "prompt_bytes")):
                return False
            if not step["reads"] or not step["tree_bytes"] or not step["prompt_bytes"]:
                return False
            if not valid(step.get("bind", 0)) or step["reads"] > 5:
                return False
    return True


def signature(row):
    return [(step["key"], step["prompt_bytes"]) for task in row["tasks"] for step in task["steps"]]


def eligible(rows, app=None):
    schedule = [entry for entry in plan() if app is None or entry[1] == app]
    return ([(r["number"], r["app"], r["arm"]) for r in rows] == schedule
            and all(map(complete, rows))
            and all(signature(a) == signature(b) for a, b in zip(rows[::2], rows[1::2])))


def distribution(values, ratio=False):
    ordered = sorted(values)
    if not ordered:
        return "—"
    pair = median(ordered), ordered[ceil(.95 * len(ordered)) - 1]
    return " / ".join(f"{round(x, 3) if ratio else x:.10g}" for x in pair)


def render(rows):
    ok = eligible(rows)
    print("# Scripted local decisions on Linux ARM64\n")
    print(f"{sum(map(complete, rows))}/{len(plan())} planned sessions fully verified. "
          "Every cell shows median / nearest-rank p95 in µs unless marked.\n")
    print("Six sessions planned per arm and app. Task wall includes binding, three decisions, "
          "three actions and independent verification. Session total adds startup, launch, "
          "reopen and cleanup. Ratios divide paired CUA time by Mako time before aggregation.\n")
    ordered = [(r["number"], r["app"], r["arm"]) for r in rows] == plan()
    for app in APPS:
        subset = [r for r in rows if r["app"] == app]
        group = [[r for r in subset if r["arm"] == arm] for arm in ARMS]
        paired = ordered and eligible(subset, app)
        print(f"## {app}\n")
        for arm, sessions in zip(ARMS, group):
            errors = Counter((r.get("stage", "invalid"), r.get("error", "invalid"))
                             for r in sessions if not complete(r))
            detail = ", ".join(f"{n} {stage} ({error})" for (stage, error), n in errors.items())
            print(f"- {arm} verified {sum(map(complete, sessions))}/6" + (f", {detail}" if detail else ""))
        if not paired:
            print("\nRatios withheld. Timing distributions below cover verified sessions only.")
            print("\n| Failed arm | Session µs | Driver CPU µs per attempted task | Driver RSS KiB |")
            print("|---|---:|---:|---:|")
            for name, sessions in zip(ARMS, group):
                failed = [r for r in sessions if not complete(r)]
                if failed:
                    totals = distribution([r["total"] for r in failed if "total" in r])
                    tasks = [t for r in failed for t in r["tasks"]]
                    cpu = distribution([t["driver_cpu"] for t in tasks if "driver_cpu" in t])
                    rss = distribution([t["driver_rss_kib"] for t in tasks if "driver_rss_kib" in t])
                    print(f"| {name} | {totals} | {cpu} | {rss} |")
        print("\n| Interval | CUA | Mako | CUA / Mako |\n|---|---:|---:|---:|")
        group = [[r for r in arm if complete(r)] if ordered else [] for arm in group]
        for interval in ("model_start", "startup", "launch", *TASKS, "reopen", "total"):
            a, b = [[r["tasks"][TASKS.index(interval)]["wall"] if interval in TASKS
                     else r[interval] for r in arm] for arm in group]
            ratio = distribution([x/y for x, y in zip(a, b)], ratio=True) if paired and interval in (*TASKS, "total") else "—"
            print(f"| {interval} | {distribution(a)} | {distribution(b)} | {ratio} |")
        for i, task in enumerate(TASKS):
            print(f"\n### {app} · {task}\n")
            print("| Stage or cost | CUA | Mako |\n|---|---:|---:|")
            for metric in (*STAGES, "reads", "tree_bytes", "prompt_bytes", *COSTS):
                cells = []
                for arm in group:
                    tasks = [r["tasks"][i] for r in arm]
                    values = ([t[metric] for t in tasks] if metric in COSTS else
                              [s.get(metric, 0) for t in tasks for s in t["steps"]])
                    cells.append(distribution(values))
                print(f"| {metric} | {cells[0]} | {cells[1]} |")
        if app != APPS[-1]:
            print()
    return ok


if __name__ == "__main__":
    sys.exit(0 if render([json.loads(line) for line in sys.stdin]) else 1)
