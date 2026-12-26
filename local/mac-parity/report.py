"""Nearest ranks. Pair first, then take quantiles of differences."""
import csv
import math
import sys

ARMS = ("worker", "compact", "full")


def arms_for(data):
    # Historical runs also timed a patched adapter.
    if any(arm == "actions" for _, _, arm in data):
        return ("worker", "actions", "compact", "full")
    return ARMS


def check(rows):
    data = {}
    for x in rows:
        key = x["run"], x["pair"], x["arm"]
        if key in data or x["status"] != "ok":
            raise ValueError("invalid, failed or duplicate")
        if x["pair"] != "0" and x["rows"] != "40":
            raise ValueError("incomplete answer")
        data[key] = x
    arms = arms_for(data)
    expected = {(str(r), str(n), a) for r in (47, 193) for n in range(31) for a in arms}
    if data.keys() != expected:
        raise ValueError("missing")
    for run, pair, _ in expected:
        group = [data[run, pair, a] for a in arms]
        if len({x["seed"] for x in group}) != 1 or sorted(int(x["order"]) for x in group) != list(range(len(arms))):
            raise ValueError("pair mismatch")
    return data


def ranks(values):
    xs = sorted(map(float, values))
    return "/".join(f"{xs[math.ceil(len(xs)*p)-1]:.3f}" for p in (.5, .95))


def report(data):
    arms = arms_for(data)
    for a in arms:
        rows = [x for x in data.values() if x["arm"] == a]
        warm = [x for x in rows if int(x["pair"]) > 1]
        print(a)
        reads = [x for x in rows if int(x["pair"]) > 0]
        print("Line0 disabled", sum(int(x["disabled_seen"]) for x in reads), "of", len(reads))
        for n in ("1", "0"):
            print("first" if n == "1" else "idle", "ms,cpu_us",
                  [(x["total"], x["cpu_us"]) for x in rows if x["pair"] == n])
        for k in ("total", "observe", "cpu_us", "fixture_us", "bytes", "server_ax_walk"):
            if warm[0][k]:
                print(k, ranks(x[k] for x in warm))
        for k in ("rss", "footprint", "peak_sum", "executable_bytes", "allocated_bytes"):
            print("max", k, max(int(x[k]) for x in rows))
        print("disk read/write", [sum(int(x[k]) for x in rows) for k in ("disk_read","disk_write")])
    for a, b in [("actions","worker"), ("compact","worker"), ("full","worker"), ("full","compact")]:
        if a not in arms:
            continue
        for k in ["total","cpu_us","fixture_us","bytes"]:
            ds = [float(x[k])-float(data[r,n,b][k]) for (r,n,t), x in data.items()
                  if int(n) > 1 and t == a]
            print(a, "-", b, k, ranks(ds), "positive", sum(x > 0 for x in ds))


if __name__ == "__main__":
    with open(sys.argv[1]) as src:
        report(check(csv.DictReader(src)))
