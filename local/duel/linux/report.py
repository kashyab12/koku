"""Validate complete sessions before aggregating any measurement."""
import json
from pathlib import Path
from random import Random
from statistics import median, quantiles
import sys

METRICS = ["bind_ns", "first_ns", "warm_ns", "edit_ns", "press_ns", "cpu_us", "idle_kib", "peak_kib"]


def validate(rows, backend, run):
    if len(rows) != 26:
        raise ValueError("Expected 13 pairs including warmup")
    pairs = []
    count = 0
    for i, r in enumerate(rows):
        pair, pos = divmod(i, 2)
        lang = ("zig", "cpp")[(pair+run+pos) % 2]
        if len(r["discarded"]) != 6 or any(n not in range(5) for n in r["discarded"]):
            raise ValueError("Missing tree evidence")
        edit = r["edit"][0] == 1
        press = r["press"][0] == 1
        value = ("edit" if edit else "read") + f"-{i+1:03}"
        expected = dict(backend=backend, run=run, pair=pair, serial=i+1, lang=lang,
                        clicks=count+press, value=value, ok=True,
                        stale=[-3, 0, 0, value, count],
                        edit=[1 if edit else -3, 0, int(edit), value, count],
                        press=[1 if press else -3, 0, int(press), value, count+press])
        count += press
        if any(r.get(k) != v for k, v in expected.items()):
            raise ValueError(f"Invalid outcome or order at {backend} {run} {i}")
        if len(r["warm_ns"]) != 3 or r["peak_kib"] < r["idle_kib"] or r["first_ns"] <= r["bind_ns"]:
            raise ValueError("Invalid timings or memory")
        for k in METRICS:
            if any(type(v) is not int or v <= 0 for v in values(r, k)):
                raise ValueError(k)
        if pos and pair:
            pairs.append((r, rows[i-1]) if lang == "cpp" else (rows[i-1], r))
    return pairs


def values(row, k):
    return row[k] if k == "warm_ns" else [row[k]]


def matched(pair, k):
    if k in ("edit_ns", "press_ns"):
        return all(r[k[:-3]][0] == 1 for r in pair)
    return True


def ratios(pairs, k):
    return [[x/y for x, y in zip(values(c, k), values(z, k))] for c, z in pairs if matched((c, z), k)]


def interval(groups):
    # Sample whole process pairs within runs. Warm calls on one worker are correlated.
    rand = Random(47)
    estimates = []
    for _ in range(4000):
        estimates.append(median(x for group in groups for block in rand.choices(group, k=len(group))
                                for x in block))
    q = quantiles(estimates, n=40, method="inclusive")
    return q[0], q[-1]


def report(root):
    sessions = {}
    for b in ("x11", "wayland"):
        sessions[b] = []
        for run in (1, 2):
            lines = (root / f"{b}-{run}.jsonl").read_text().splitlines()
            sessions[b].append(validate([json.loads(s) for s in lines], b, run))
    for b, runs in sessions.items():
        print(f"\n### {b}\n")
        for index, lang in enumerate(("C++", "Zig")):
            rows = [pair[index] for run in runs for pair in run]
            print(f"{lang} verified {sum(r['edit'][0]==1 for r in rows)}/24 edits and "
                  f"{sum(r['press'][0]==1 for r in rows)}/24 presses. "
                  f"Discarded {sum(sum(r['discarded']) for r in rows)} stale trees.\n")
        print("| Metric | Pairs | C++ p50 / p95 | Zig p50 / p95 | Median C++ / Zig | 95% interval | Run 1 / 2 medians |")
        print("|---|---:|---:|---:|---:|---:|---:|")
        for k in METRICS:
            groups = [ratios(run, k) for run in runs]
            if not all(groups):
                print(f"| {k} | insufficient pairs |")
                continue
            by_run = [median(x for block in g for x in block) for g in groups]
            pooled = [x for g in groups for block in g for x in block]
            lo, hi = interval(groups)
            label, unit = k.split("_")
            scale = {"ns": 1e6, "us": 1e3, "kib": 1024}[unit]
            label += " MiB" if unit == "kib" else " ms"
            stats = []
            for lang in (0, 1):
                data = [x/scale for run in runs for p in run if matched(p, k) for x in values(p[lang], k)]
                p95 = quantiles(data, n=100, method="inclusive")[94]
                stats.append(f"{median(data):.3f} / {p95:.3f}")
            print(f"| {label} | {len(pooled)} | {stats[0]} | {stats[1]} | {median(pooled):.3f} "
                  f"| {lo:.3f}–{hi:.3f} | {by_run[0]:.3f} / {by_run[1]:.3f} |")


if __name__ == "__main__":
    report(Path(sys.argv[1]))
