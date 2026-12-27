"""Reject incomplete schedules. Include only complete matches in percentiles."""
import json
from math import ceil
import sys

EFFECTS = {"calc": ["7", "72", "7", "76"], "buttons": ["7", "7", "6", "42"],
           "dialog": ["opened", "closed"], "edit": ["edited", "saved", "reopened"]}
LABELS = {"calc": ["7", "2", "<-", "6"], "buttons": ["7", "*", "6", "="]}
ARMS = ("mako", "cua")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def validate(row):
    task = row["task"]
    require(row["effects"] == EFFECTS[task], "wrong endpoint")
    if task in LABELS:
        require(row["events"] == [[[name, 1], [name, 0]] for name in LABELS[task]],
                "incomplete cycle")
        require(row["releases"] == [27] * 4, "missing release")
    require(row["wall_ms"] > 0 and row["bytes"] > 0, "missing metrics")
    require(sum(t for _, t in row["steps_us"]) <= 1000 * row["wall_ms"], "partial clock")


def summarize(rows, sessions, pairs):
    expected = [(task, f"s{s}", p, arm, i)
                for s in range(1, sessions + 1) for p in range(1, pairs + 1)
                for task in EFFECTS
                for i, arm in enumerate(ARMS if (p + s) % 2 == 0 else reversed(ARMS), 1)]
    require(expected == [(r["task"], r["session"], r["pair"], r["arm"], r["order"])
                         for r in rows], "wrong schedule")
    for r in rows:
        if r["status"] == "verified":
            validate(r)
        else:
            print("excluded pair", r["task"], r["session"], r["pair"], r["arm"],
                  r["status"], r.get("error", ""))
    for task in EFFECTS:
        trials = [r for r in rows if r["task"] == task]
        good = [pair for pair in zip(trials[::2], trials[1::2])
                if all(r["status"] == "verified" for r in pair)]
        for arm in ARMS:
            verified = sum(r["status"] == "verified" and r["arm"] == arm for r in trials)
            data = [r for pair in good for r in pair if r["arm"] == arm]
            print(task, arm, f"{verified}/{sessions*pairs}", "matched", len(data))
            if not data:
                continue
            def ranks(values):
                values = sorted(values)
                return "/".join(f"{values[ceil(q * len(values)) - 1]:.2f}" for q in (.5, .95))
            for name in ("wall_ms", "cpu_ms", "app_cpu_ms", "peak_bytes", "bytes", "startup_ms", "stale"):
                print(name, ranks(r[name] for r in data))
            for name in dict.fromkeys(label for r in data for label, _ in r["steps_us"]):
                print(name, ranks(sum(t for label, t in r["steps_us"] if label == name) / 1000
                                  for r in data))


if __name__ == "__main__":
    summarize([json.loads(line) for line in sys.stdin], *map(int, sys.argv[1:]))
