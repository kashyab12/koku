"""Compact the disposable runs or recompute the comparison from the published CSV."""
import csv
import json
import math
import sys
from pathlib import Path

columns = "backend round task pair position driver outcome total_us prepare_us audit_us".split()
backends = ("x11", "wayland")
tasks = ("read", "edit", "press", "capture")
drivers = ("md", "cua")
if len(sys.argv) == 2:
    folder = Path(sys.argv[1])
    with (folder / "samples.csv").open("w") as file:
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for backend in backends:
            for run in range(1, 4):
                for line in (folder / f"{backend}-{run}.jsonl").read_text().splitlines():
                    writer.writerow(dict(backend=backend, round=run, **json.loads(line)))
else:
    folder = Path(__file__).parent

with (folder / "samples.csv").open() as file:
    rows = list(csv.DictReader(file))
assert len(rows) == 1920


def stats(values):
    values = sorted(values)
    return " / ".join(f"{values[math.ceil(len(values)*q)-1]/1000:.3f}" for q in (.5, .95))


print("| Session | Task | Mako / CUA passes | Matched | Mako ms | CUA ms | Mako prepared ms | CUA prepared ms |")
print("|---|---|---:|---:|---:|---:|---:|---:|")
for backend in backends:
    for task in tasks:
        pairs = {}
        for row in rows:
            if row["backend"] == backend and row["task"] == task:
                pair = pairs.setdefault((row["round"], row["pair"]), {})
                assert row["driver"] == drivers[(int(row["pair"]) + int(row["position"])) % 2]
                assert row["driver"] not in pair
                pair[row["driver"]] = row
        assert len(pairs) == 120 and all(set(p) == set(drivers) for p in pairs.values())
        passes = [sum(p[d]["outcome"] == "pass" for p in pairs.values()) for d in drivers]
        matched = [p for p in pairs.values() if all(r["outcome"] == "pass" for r in p.values())]
        times = []
        for prepared in (False, True):
            for d in drivers:
                if not matched or (prepared and task not in ("edit", "press")):
                    times.append("—")
                else:
                    times.append(stats(int(p[d]["total_us"]) - prepared * int(p[d]["prepare_us"])
                                       for p in matched))
        print(f"| {backend} | {task} | {passes[0]} / {passes[1]} | {len(matched)} | "
              + " | ".join(times) + " |")
