"""Check the design and summarize successful warm attempts separately from failures."""
import csv
import math
import sys
from collections import Counter
from pathlib import Path

arms = ["plan", "batch", "probes", "compact"]


def percentiles(rows, field):
    values = sorted(float(r[field]) for r in rows)
    if not values:
        return "-"
    return "/".join(f"{values[math.ceil(p * len(values)) - 1]:.2f}" for p in (.5, .95))


def check(condition):
    if not condition:
        raise ValueError("invalid paired evidence")


def report(path, n):
    with path.open() as stream:
        data = list(csv.DictReader(stream))
    print(path.name, len(data))
    check(len(data) == 8 * (n + 1) * len(arms))
    for app in ("APPKIT", "HOSTED"):
        for size, change in (("8", "dense"), ("96", "dense"), ("96", "sparse"), ("320", "sparse")):
            rows = [r for r in data if (r["app"], r["size"], r["change"]) == (app, size, change)]
            for pair in range(n + 1):
                group = [r for r in rows if int(r["pair"]) == pair]
                check(sorted(r["arm"] for r in group) == sorted(arms))
                check(len({r["seed"] for r in group}) == 1)
                order = [r["arm"] for r in sorted(group, key=lambda r: int(r["order"]))]
                if pair > 1:
                    check(order == previous[::-1])
                previous = order
            print(app, size, change)
            for arm in arms:
                samples = [r for r in rows if r["arm"] == arm]
                warm = [r for r in samples if int(r["pair"]) > 0]
                good = [r for r in warm if r["status"] == "verified"]
                check(all(r["status"] in ("verified", "md_-3", "changed", "partial") for r in samples))
                if arm == "plan":
                    check(all(0 <= int(r["reused"]) <= int(r["visited"]) <= 4096 for r in samples))
                    check(all(int(r["visited"]) >= int(size) for r in good))
                print(arm, "first", samples[0]["status"], "warm", dict(Counter(r["status"] for r in warm)),
                      "ms", percentiles(good, "wall_ms"))
    for arm in arms:
        rows = [r for r in data if r["arm"] == arm]
        print(arm, dict(Counter(r["status"] for r in rows)),
              "startup_ms", percentiles([r for r in rows if r["pair"] == "0"], "startup_ms"))
        dense = [r for r in rows if r["app"] == "HOSTED" and r["size"] == "96"
                 and r["change"] == "dense" and r["status"] == "verified" and r["pair"] != "0"]
        print("SwiftUI dense 96", {k: percentiles(dense, k) for k in
              ["cpu_ms", "fixture_ms", "rss", "footprint", "peak_bytes", "bytes"]})


root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
report(root / "immediate.csv", 8)
report(root / "settled.csv", 20)
