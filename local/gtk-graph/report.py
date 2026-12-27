"""Validate complete paired runs. Print nearest-rank median and p95."""
from itertools import permutations
import json
from math import ceil
import sys

rows = [json.loads(line) for line in sys.stdin]
arms = ("fresh", "graph", "cua")
tasks = {"chooser": ["opened", "closed"], "editor": ["a", "ab", "abc", "abcd"]}
assert rows and len(rows) % 36 == 0
assert [(r["block"], r["arm"], r["order"], r["task"]) for r in rows] == [
    (b, arm, i, t) for b, group in enumerate(permutations(arms), 1)
    for i, arm in enumerate(group, 1) for t in tasks] * (len(rows) // 36)
for index, r in enumerate(rows):
    r["block"] += 6 * (index // 36)
    if r["status"] != "verified":
        print("failed", r)
        continue
    assert r["effects"] == tasks[r["task"]]
    if r["arm"] != "cua":
        assert r["counts"]["run/1"] == len(r["effects"])
    assert 0 < sum(x[1] for x in r["steps_us"]) <= 1000 * r["wall_ms"]
    r["cancel_ms"] = dict(r["steps_us"]).get("cancel", 0) / 1000
    r["peak_mib"] = r["peak_bytes"] / 1048576
    r["rss_mib"] = r["rss_kib"] / 1024


def ranks(values):
    return "/".join(f"{sorted(values)[ceil(q * len(values))-1]:.2f}" for q in (.5, .95))


for t in tasks:
    subset = [r for r in rows if r["task"] == t]
    failed = {r["block"] for r in subset if r["status"] != "verified"}
    metrics = ["wall_ms", "driver_cpu_ms", "app_cpu_ms", "startup_ms", "peak_mib", "rss_mib"]
    if t == "chooser":
        metrics.append("cancel_ms")
    print(t, "matched", *metrics)
    for arm in arms:
        group = [r for r in subset if r["arm"] == arm and r["block"] not in failed]
        print(arm, len(group), *(ranks([r[m] for r in group]) for m in metrics))
