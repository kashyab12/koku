"""Check the plan before summarizing. Export only warm attempts to the paired gate."""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

ARMS = ("compact", "full", "batch", "tree", "probes")


def quantile(rows, key, p):
    values = sorted(float(r[key]) for r in rows)
    return values[math.ceil(len(values) * p / 100) - 1]


def ranks(rows, key):
    return "/".join(f"{quantile(rows, key, p):.3f}" for p in (50, 95)) if rows else "—"


def index(rows, sessions, rounds):
    groups = {}
    for r in rows:
        case = r["app"], int(r["size"]), r["change"]
        pair = int(r["session"]), int(r["pair"])
        arms = groups.setdefault(case, {}).setdefault(pair, {})
        if r["arm"] in arms or r["status"] not in ("verified", "md_-3", "changed"):
            raise ValueError("duplicate or unexpected result")
        arms[r["arm"]] = r
    if set(groups) != {(app, n, change) for app in ("APPKIT", "HOSTED")
                       for n, change in ((8, "dense"), (96, "dense"), (96, "sparse"))}:
        raise ValueError("missing fixture")
    for pairs in groups.values():
        if set(pairs) != {(s + 1, i) for s in range(sessions) for i in range(rounds + 1)}:
            raise ValueError("missing pair")
        for (s, i), arms in pairs.items():
            if (set(arms) != set(ARMS) or len({r["seed"] for r in arms.values()}) != 1 or
                    {int(r["order"]) for r in arms.values()} != set(range(1, 6))):
                raise ValueError("unmatched arms")
            for arm, row in arms.items():
                if i >= 2 and int(row["order"]) + int(pairs[s, i - 1][arm]["order"]) != 6:
                    raise ValueError("order")
                if bool(row["startup_ms"]) != (i == 0) or float(row["wall_ms"]) <= 0:
                    raise ValueError("missing metric")
    return groups


def export(groups, out):
    for case, pairs in groups.items():
        for (s, i), arms in pairs.items():
            if not i:
                continue
            for mode in ("compact", "full"):
                for arm in (mode, "batch"):
                    r = arms[arm]
                    other = arms[mode if arm == "batch" else "batch"]
                    entry = dict(v=1, session=f"s{s}", pair=i, task="mac-%s-%s-%s-%s" % (*case, mode),
                                 arm="mako" if arm == "batch" else "cua",
                                 order=1 if int(r["order"]) < int(other["order"]) else 2,
                                 status="verified" if r["status"] == "verified" else "failed",
                                 wall_ms=float(r["wall_ms"]), cpu_ms=float(r["cpu_ms"]),
                                 peak_bytes=int(r["peak_bytes"]), bytes=int(r["bytes"]))
                    print(json.dumps(entry), file=out)


def report(groups):
    for case, pairs in groups.items():
        print(*case)
        warm = [a for (_, i), a in pairs.items() if i]
        for arm in ARMS:
            first = [a[arm] for (_, i), a in pairs.items() if not i]
            rows = [a[arm] for a in warm]
            good = [r for r in rows if r["status"] == "verified"]
            print(arm, "cold", dict(Counter(r["status"] for r in first)),
                  ranks([r for r in first if r["status"] == "verified"], "wall_ms"),
                  "startup", ranks(first, "startup_ms"), "warm", dict(Counter(r["status"] for r in rows)),
                  *(f"{key}={ranks(good, key)}" for key in ("wall_ms", "cpu_ms", "fixture_ms", "bytes")),
                  "max_peak", max(int(r["peak_bytes"]) for r in rows))
            if arm != "batch":
                matched = [a for a in warm if a[arm]["status"] == a["batch"]["status"] == "verified"]
                if matched:
                    print("matched", len(matched), "vs batch", *(ranks([a[k] for a in matched], "wall_ms")
                          for k in (arm, "batch")), "rank ratios",
                          *(round(quantile([a[arm] for a in matched], "wall_ms", p) /
                                  quantile([a["batch"] for a in matched], "wall_ms", p), 2) for p in (50, 95)))


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for file, sessions, rounds in (("immediate.csv", 1, 3), ("reads.csv", 3, 24)):
        with (folder / file).open() as stream:
            groups = index(csv.DictReader(stream), sessions, rounds)
        print(file)
        report(groups)
    if len(sys.argv) == 3:
        with open(sys.argv[2], "x") as out:
            export(groups, out)
