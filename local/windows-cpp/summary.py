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
    required = ["disabled", "replacement", "disabled-root", "duplicate"]
    if style == "popup":
        required.append("modal-frame")
    for case in required:
        assert any(f"{case} {code}" in log for code in (-1, -3))
    assert "sticky cancellation" in log and "owned blocked" in log

    with (raw / f"{prefix}.csv").open() as f:
        rows = iter(csv.DictReader(f))
        for task, count in tasks.items():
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
        assert [r["task"] for r in usage] == list(tasks)
        column = name if side == "mako" else "cua"
        values["adapter CPU ms", column].append(sum(int(r["cpu_100ns"]) for r in usage) / 10000)
        peak = max(int(r["peak_working_set_bytes"]) for r in usage)
        values["adapter peak MiB", column].append(peak / 2**20)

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


for style in ("standard", "popup"):
    values = defaultdict(list)
    for run in (1, 2):
        for name in ("legacy", "modern"):
            collect(name, style, run, values)
    print(f"{style:20} {'legacy':>16} {'modern':>16} {'cua':>16}")
    for task in dict.fromkeys(task for task, _ in values):
        print(f"{task:20}", *(f"{percentiles(values[task, name]):>16}"
                              for name in ("legacy", "modern", "cua")))
