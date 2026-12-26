"""Summarize complete matched rounds. All elapsed numbers are milliseconds."""
import csv
import sys
from collections import defaultdict
from statistics import median

ARMS = ("worker", "full", "compact", "direct")


def report(rows):
    groups = defaultdict(dict)
    for row in rows:
        key = (row["task"], row["run"], row["pair"])
        group = groups[key]
        if row["status"] != "ok" or row["arm"] in group:
            raise ValueError("failed or duplicate observation")
        group[row["arm"]] = row
    # Only the historical CSV includes the patched adapter.
    arms = ARMS + (("batch",) if any("batch" in g for g in groups.values()) else ())
    if not groups or any(set(g) != set(arms) or len({r["seed"] for r in g.values()}) != 1
                         for g in groups.values()):
        raise ValueError("missing or mismatched observations")
    for task in sorted({k[0] for k in groups}):
        pairs = [g for k, g in groups.items() if k[0] == task]
        print(task, len(pairs), "pairs")
        for arm in arms:
            sample = [g[arm] for g in pairs]
            values = {key: round(median(float(r[key]) for r in sample), 4)
                      for key in ("total", "tree", "received_bytes", "json_decode",
                                  "rpc_inclusive", "server_total", "server_ax_walk", "oracle")
                      if all(r[key] for r in sample)}
            print(arm, values)
        for a, b in (("full", "worker"), ("compact", "worker"), ("full", "compact"),
                     ("worker", "direct"), ("worker", "batch")):
            if b not in arms:
                continue
            ratios = [float(g[a]["total"]) / float(g[b]["total"]) for g in pairs]
            print(f"{a}/{b} {median(ratios):.3f}x, {sum(x > 1 for x in ratios)} above 1")


if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        report(csv.DictReader(source))
