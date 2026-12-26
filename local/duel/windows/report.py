"""Validate complete balanced batches before comparing paired observations."""
import json
import math
import random
import sys
from pathlib import Path
from statistics import median


def check(ok, why):
    if not ok:
        raise ValueError(why)


def load(folder):
    batches = []
    info = None
    for batch in (2, 3):
        path = folder / f"batch{batch}.jsonl"
        header, *rows = map(json.loads, path.read_text().splitlines())
        check(header.pop("batch") == batch and len(rows) == 28, "incomplete batch")
        check(info is None or info == header, "environment mismatch")
        info = header
        pairs = []
        for i in range(14):
            pair = {}
            for index in range(2):
                row = rows[2*i + index]
                lang = ("zig", "cpp")[(batch + i + index) % 2]
                check((row["pair"], row["lang"], row["order"]) == (i, lang, index),
                      "pair/order mismatch")
                check("failure" not in row and "error" not in row, f"failed sample {row}")
                check(row["checks"] == [-3, -1] and row["clicks"] == 3, "audit mismatch")
                check(0 < row["open"] < row["launch"] < math.inf, "startup")
                counters = [row[k] for k in ("idle", "afterRead", "end")]
                for cpu, peak, current in counters:
                    check(cpu >= 0 and peak >= current > 0, "usage")
                for a, b in zip(counters, counters[1:]):
                    check(a[0] <= b[0] and a[1] <= b[1], "counter reversal")
                for key, n in (("readMs", 6), ("edit", 3), ("press", 3)):
                    times = row[key]
                    check(len(times) == n and all(0 < t < math.inf for t in times), key)
                pair[lang] = row
            pairs.append(pair)
        batches.append(pairs)
    return info, batches


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def ratios(groups):
    # Resample process pairs within each batch, keeping all repetitions together.
    rng = random.Random(26300)
    observed = [median(sum(group, [])) for group in groups]
    estimates = []
    for _ in range(4000):
        draw = [v for group in groups for pair in rng.choices(group, k=len(group)) for v in pair]
        estimates.append(median(draw))
    estimates.sort()
    return observed, estimates[99], estimates[3899]


def report(folder):
    info, batches = load(folder)
    print(info["os"], info["node"], "bytes", info["sizes"])
    print("Per worker: 28 launches, 168 warm reads, 84 edits, 84 presses, 56 negative checks.")
    print("No measured failures. See README for the separate aborted first attempt.")
    print("Metric                 n   C++ p50/p95    Zig p50/p95   Zig/C++ median [95%]   batches")
    fields = {
        "Open ms": lambda r: [r["open"]],
        "Launch ms": lambda r: [r["launch"]],
        "Warm tree ms": lambda r: r["readMs"],
        "Edit ms": lambda r: r["edit"],
        "Press ms": lambda r: r["press"],
        "CPU total ms": lambda r: [r["end"][0] / 10000],
        "Idle MiB": lambda r: [r["idle"][2] / 2**20],
        "Peak MiB": lambda r: [r["end"][1] / 2**20],
    }
    for title, get in fields.items():
        cpp, zig, groups = [], [], []
        for batch in batches:
            group = []
            for pair in batch:
                c, z = get(pair["cpp"]), get(pair["zig"])
                cpp.extend(c)
                zig.extend(z)
                group.append([b/a for a, b in zip(c, z) if a > 0])
            groups.append(group)
        def fmt(data):
            return f"{median(data):6.2f}/{p95(data):6.2f}"
        line = f"{title:20} {len(cpp):3}  {fmt(cpp)}  {fmt(zig)}"
        if min(cpp) > 0:
            (a, b), lo, hi = ratios(groups)
            ratio = median([z/c for c, z in zip(cpp, zig)])
            line += f"    {ratio:.3f} [{lo:.3f},{hi:.3f}]  {a:.3f} {b:.3f}"
        print(line)
    for lang in ("cpp", "zig"):
        rows = [p[lang] for batch in batches for p in batch]
        values = [sum(r[k][0] for r in rows) / 10000 for k in ("idle", "afterRead", "end")]
        print(f"{lang} aggregate CPU ms: launch {values[0]:.2f}, reads {values[1]-values[0]:.2f}, "
              f"actions {values[2]-values[1]:.2f}, total {values[2]:.2f}")


if __name__ == "__main__":
    report(Path(sys.argv[1]))
