"""Nearest ranks. Pair first, then take quantiles of differences."""
import csv
import math
import sys
from pathlib import Path

ARMS = ["before", "after", "compact", "full"]


def check(rows):
    expected = {(str(r), str(n), a) for r in (47, 193) for n in range(31) for a in ARMS}
    data = {}
    for x in rows:
        key = x["run"], x["pair"], x["arm"]
        if key not in expected or key in data or x["status"] != "ok":
            raise ValueError("invalid, failed or duplicate")
        if x["pair"] != "0":
            if x["rows"] != "40" or x["disabled_seen"] != str(int(x["arm"] != "before")):
                raise ValueError("incomplete answer")
        data[key] = x
    if data.keys() != expected:
        raise ValueError("missing")
    for run, pair, _ in expected:
        group = [data[run, pair, a] for a in ARMS]
        if len({x["seed"] for x in group}) != 1 or sorted(int(x["order"]) for x in group) != list(range(4)):
            raise ValueError("pair mismatch")
    return data


def ranks(values):
    xs = sorted(map(float, values))
    return "/".join(f"{xs[math.ceil(len(xs)*p)-1]:.3f}" for p in (.5, .95))


def report(data):
    for a in ARMS:
        rows = [x for x in data.values() if x["arm"] == a]
        warm = [x for x in rows if int(x["pair"]) > 1]
        print(a)
        for n in ("1", "0"):
            print("first" if n == "1" else "idle", "ms,cpu_us",
                  [(x["total"], x["cpu_us"]) for x in rows if x["pair"] == n])
        for k in ("total", "observe", "cpu_us", "fixture_us", "bytes", "server_ax_walk"):
            if warm[0][k]:
                print(k, ranks(x[k] for x in warm))
        for k in ("rss", "footprint", "peak_sum", "executable_bytes", "allocated_bytes"):
            print("max", k, max(int(x[k]) for x in rows))
        print("disk read/write", [sum(int(x[k]) for x in rows) for k in ("disk_read","disk_write")])
    for a, b in [("before","after"), ("compact","after"), ("full","after"), ("full","compact")]:
        for k in ["total","cpu_us","fixture_us","bytes"]:
            ds = [float(x[k])-float(data[r,n,b][k]) for (r,n,t), x in data.items()
                  if int(n) > 1 and t == a]
            print(a, "-", b, k, ranks(ds), "positive", sum(x > 0 for x in ds))


def probe_report(rows):
    expected = {(str(r), str(n), a) for r in (47, 193) for n in range(101) for a in ARMS[:2]}
    data = {}
    for x in rows:
        key = x["run"], x["pair"], x["arm"]
        if key not in expected or key in data:
            raise ValueError("unexpected probe")
        data[key] = x
    if data.keys() != expected:
        raise ValueError("incomplete probes")
    for run, pair, _ in expected:
        if {data[run, pair, a]["order"] for a in ARMS[:2]} != {"0", "1"}:
            raise ValueError("probe order")
    for k in ("total", "cpu_us", "fixture_us"):
        pairs = [(float(x[k]), float(data[r,n,"after"][k])) for (r,n,a),x in data.items()
                 if a == "before" and n != "0"]
        print("probe", k, "before", ranks(x for x,y in pairs), "after", ranks(y for x,y in pairs),
              "difference", ranks(x-y for x,y in pairs), "positive", sum(x > y for x,y in pairs))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with (root / "probes.csv").open() as src:
        probe_report(csv.DictReader(src))
    with (root / "reads.csv").open() as src:
        report(check(csv.DictReader(src)))
