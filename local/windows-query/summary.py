"""Validate all expected sessions and summarize nearest-rank percentiles."""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O")
raw = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("raw")
tasks = {"read": 20, "edit": 20, "press": 20, "stale": 4, "minimized": 4}


def collect(name, style, run, values):
    prefix = f"{name}-{run}-{style}"
    log = (raw / f"{prefix}.log").read_text().splitlines()
    assert log[-1] == "complete"
    wpf = style == "wpf"
    expected = {"read": 4, "edit": 4, "press": 4} if wpf else tasks
    required = [] if wpf else ["hidden", "disabled", "replacement", "disabled-root", "duplicate"]
    if style == "popup":
        required.append("modal-frame")
    for case in required:
        assert any(f"{case} {code}" in log for code in (-1, -3))
    if not wpf:
        assert "exact probes" in log
        assert "bounds" in log and "read-only" in log
        assert "sticky cancellation" in log and "owned blocked" in log

    with (raw / f"{prefix}.csv").open() as f:
        rows = iter(csv.DictReader(f))
        for task, count in expected.items():
            for pair in range(count):
                for side in (("mako", "cua") if pair % 2 else ("cua", "mako")):
                    row = next(rows)
                    label = ("popup-" if style == "popup" else "") + task
                    assert row["task"] == label and row["driver"] == side
                    assert int(row["run"]) == run and int(row["pair"]) == pair
                    if task in ("minimized", "stale"):
                        refusal = side == "cua" and task == "minimized"
                        assert row["status"] == ("refused" if refusal else "stale")
                        continue
                    assert row["status"] == "ok"
                    total = float(row["total_us"]) / 1000
                    assert math.isfinite(total) and total > 0
                    column = name if side == "mako" else "cua"
                    values[task, column].append(total)
                    if task != "read":
                        prepared = float(row["prepare_us"]) / 1000
                        assert 0 < prepared < total
                        values[task + " after lookup", column].append(total - prepared)
        assert next(rows, None) is None

    with (raw / f"{prefix}-usage.csv").open() as f:
        rows = list(csv.DictReader(f))
    for side in ("mako", "cua"):
        usage = [r for r in rows if r["driver"] == side]
        assert [r["task"] for r in usage] == list(expected)
        column = name if side == "mako" else "cua"
        values["adapter CPU ms", column].append(sum(int(r["cpu_100ns"]) for r in usage) / 10000)
        peak = max(int(r["peak_working_set_bytes"]) for r in usage)
        values["adapter peak MiB", column].append(peak / 2**20)

    if not wpf:
        collect_worker(prefix, name, values)


def collect_worker(prefix, name, values):
    log = (raw / f"{prefix}-worker.log").read_text().splitlines()
    assert log[0] == "./worker.exe exit 0" and log[2:] == ["complete"]
    worker = json.loads(log[1])
    assert worker["clicks"] == 6
    for task in ("edit", "press"):
        times = worker[task]
        assert len(times) == 6 and all(math.isfinite(x) and x > 0 for x in times)
        values["worker " + task, name].extend(times)
    values["worker launch", name].append(worker["launch"])
    values["worker CPU ms", name].append((worker["end"][0] - worker["idle"][0]) / 10000)
    values["worker peak MiB", name].append(worker["end"][1] / 2**20)


def percentiles(xs):
    if not xs:
        return "-"
    xs = sorted(xs)
    return "/".join(f"{xs[math.ceil(p * len(xs)) - 1]:.2f}" for p in (0.5, 0.95))


variants = ("legacy", "batch", "subtree", "focus", "plan")
for style in ("standard", "popup", "wpf"):
    values = defaultdict(list)
    for name in variants:
        if style == "wpf":
            collect(name, style, 2, values)
            collect_worker(f"{name}-1-wpf", name, values)
        else:
            for run in (1, 2):
                collect(name, style, run, values)
    print(f"{style:20}", *(f"{name:>16}" for name in (*variants, "cua")))
    for task in dict.fromkeys(task for task, _ in values):
        print(f"{task:20}", *(f"{percentiles(values[task, name]):>16}"
                              for name in (*variants, "cua")))

for case, label in enumerate(("disabled", "duplicate", "replacement"), 1):
    assert (raw / f"race-{case}.log").read_text().splitlines() == [label + " refused", "complete"]
for variant in ("batch", "plan"):
    for mode in ("duplicate", "modal", "self"):
        assert (raw / f"nested-{variant}-{mode}.log").read_text().splitlines() == [
            mode + " refused", "complete"]
    for style in ("standard", "popup", "wpf"):
        tag = f"{variant}-{style}"
        lines = (raw / f"detail-{tag}.log").read_text().splitlines()
        assert len(lines) == 7 and lines[4] == "./worker.exe exit 0" and lines[-1] == "complete"
        assert json.loads(lines[5])["clicks"] == 2
        costs = defaultdict(list)
        for line in lines[:4]:
            for key, value in json.loads(line).items():
                costs[key].append(value)
        # Each dispatch is followed by verification, then two initial
        # probes for the next action (the last pair checks already-met).
        groups = [[]]
        for line in (raw / f"phases-{tag}.log").read_text().splitlines():
            key, value = line.split()
            costs[key].append(float(value))
            if key == "probe":
                groups[-1].append(float(value))
            if key in ("edit", "press"):
                groups.append([])
        assert len(groups) == 5 and len(groups[0]) == 2
        for group in groups[1:]:
            assert len(group) >= 3
            costs["verify probes"].append(sum(group[:-2]))
        assert len(costs["edit"]) == len(costs["press"]) == 2
        assert len(costs["root"]) == len(costs["find"]) == len(costs["hit"])
        costs["resolution"] = [sum(parts) for parts in zip(costs["root"], costs["find"], costs["hit"])]
        print(tag, "phase count p50/p95 ms")
        for label, times in costs.items():
            print(f"{label:15} {len(times):3} {percentiles(times)}")
