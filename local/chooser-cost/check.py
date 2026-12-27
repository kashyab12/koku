"""Require complete balanced triples. Keep failures visible."""
from itertools import permutations
import json
from math import ceil, isfinite
import sys

ARMS = ("baseline", "fresh", "cua")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def schedule(repeats, cycles):
    for i, arms in enumerate(list(permutations(ARMS)) * repeats, 1):
        for n in cycles:
            for order, arm in enumerate(arms, 1):
                yield arm, i, order, n


def ranks(data):
    values = sorted(data)
    return "/".join(f"{values[ceil(q * len(values)) - 1]:.2f}" for q in (.5, .95))


def summarize(rows, repeats, cycles):
    require([(r["arm"], r["block"], r["order"], r["cycles"]) for r in rows]
            == list(schedule(repeats, cycles)), "incomplete or unordered schedule")
    for r in rows:
        if r["status"] != "verified":
            print("excluded triple", r)
            continue
        n = r["cycles"]
        require(r["effects"] == ["opened", "closed"] * n, "wrong effects")
        require([s for s, _ in r["steps_us"]] ==
                ["bind", "read", "open", "bind dialog", "read", "cancel"] * n, "missing step")
        require(isfinite(r["wall_ms"]) and r["wall_ms"] > 0 and
                0 < sum(t for _, t in r["steps_us"]) <= 1000 * r["wall_ms"], "bad clock")
        require(r["peak_bytes"] > 0 and r["rss_kib"] > 0, "bad memory")
        if r["arm"] != "cua":
            require(r["counts"]["run/1"] == 2 * n, "missing verification")
    for n in cycles:
        trials = [r for r in rows if r["cycles"] == n]
        good = [t for t in zip(*[trials[i::3] for i in range(3)])
                if all(r["status"] == "verified" for r in t)]
        for arm in ARMS:
            total = sum(r["status"] == "verified" and r["arm"] == arm for r in trials)
            data = [r for t in good for r in t if r["arm"] == arm]
            print(n, arm, f"{total}/{len(trials)//3}", "matched", len(data))
            if not data:
                continue
            for field in ("wall_ms", "driver_cpu_ms", "app_cpu_ms", "peak_bytes", "rss_kib",
                          "startup_ms", "load", "stale"):
                print(field, ranks(r[field] for r in data))
            for field in ("bind", "open", "bind dialog", "cancel"):
                print(field, ranks(sum(t for k, t in r["steps_us"] if k == field) / 1000
                                   for r in data))
            for field in ("wait", "probe", "run"):
                print(field, ranks(sum(v for k, v in r["counts"].items()
                                       if k.startswith(field + "/")) for r in data))


if __name__ == "__main__":
    mode, repeats, *cycles = sys.argv[1:]
    args = int(repeats), list(map(int, cycles))
    if mode == "schedule":
        for entry in schedule(*args):
            print(*entry)
    elif mode == "check":
        summarize([json.loads(line) for line in sys.stdin], *args)
    else:
        raise SystemExit(2)
