"""Report only audited successes and count client requests separately."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import sys

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "raw"


def lines(name):
    return (base / name).read_text().splitlines()


def rows(name):
    return csv.DictReader(lines(name))


def stats(values):
    xs = sorted(values)
    if not xs:
        return "-"
    return "/".join(f"{xs[math.ceil(q * len(xs)) - 1]:.2f}" for q in (0.5, 0.95))


assert lines("checks/passed.log") == ["hit, stale refusal, cold lookup, unchanged decoy"]
for label in ("nested-delta-modal", "nested-delta-self", "nested-delta-duplicate",
              "race-1", "race-2", "race-3"):
    result = lines(label + ".log")
    assert result[-1] == "complete" and "refused" in result[0]

for style in ("standard", "popup", "wpf"):
    timings = defaultdict(list)
    cpu = defaultdict(list)
    peak = defaultdict(list)
    print(style)
    for variant in ("legacy", "plan", "delta"):
        phases = lines(f"phases-{variant}-{style}.log")
        assert lines(f"detail-{variant}-{style}.log")[-1] == "complete"
        assert phases.count("snapshot") == 7 and phases[-4:] == ["snapshot"] * 2 + ["resolve"] * 2
        counts = []
        for index, part in enumerate("\n".join(phases[2:-4]).split("snapshot\n")):
            calls = part.splitlines()
            op = "press" if index % 2 else "edit"
            assert calls.count(op) == 1
            assert calls.count("target") == int(variant == "delta")
            split = calls.index(op)
            assert calls[:split].count("resolve") == (3 if variant == "delta" else 4)
            assert calls[split + 1:].count("resolve") >= 1
            counts.append(calls.count("resolve"))
        assert len(counts) == 4
        print(f"{variant} resolves for edit/press/edit/press {counts}, direct hits {phases.count('target')}")
        for run in (1, 2):
            tag = f"{variant}-{run}-{style}"
            log = lines(tag + ".log")
            assert log[-1] == "complete"
            if style != "wpf":
                assert "sticky cancellation" in log and "owned blocked" in log
            worker = lines(tag + "-worker.log")
            assert worker[0] == "./worker.exe exit 0" and worker[2:] == ["complete"]
            session = json.loads(worker[1])
            assert session["clicks"] == 6
            key = "worker " + variant
            for task in ("edit", "press"):
                assert len(session[task]) == 6
                timings[key, task].extend(session[task])
            cpu[key].append((session["end"][0] - session["idle"][0]) / 1e4)
            peak[key].append(session["end"][1] / 2**20)
            def adapter(row):
                return "adapter " + (variant if row["driver"] == "mako" else "cua")
            for row in rows(tag + ".csv"):
                row["task"] = row["task"].removeprefix("popup-")
                if row["task"] in ("read", "edit", "press"):
                    assert row["status"] == "ok"
                    timings[adapter(row), row["task"]].append(float(row["total_us"]) / 1000)
                else:
                    assert row["status"] in ("stale", "refused")
            for row in rows(tag + "-usage.csv"):
                cpu[adapter(row)].append(int(row["cpu_100ns"]) / 1e4)
                peak[adapter(row)].append(int(row["peak_working_set_bytes"]) / 2**20)
    print("ms p50/p95          n            read            edit           press   avg CPU ms   max MiB")
    for name in sorted(cpu):
        n = len(timings[name, "edit"])
        assert n == len(timings[name, "press"])
        print(f"{name:18} {n:3}", *(f"{stats(timings[name, task]) or '-':>15}" for task in
              ("read", "edit", "press")), f"{sum(cpu[name]) / (6 if name.endswith('cua') else 2):12.2f}",
              f"{max(peak[name]):9.2f}")
