"""Validate all planned pairs, fixture checks and worker observations."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import sys
from statistics import mean

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "raw"

def lines(name):
    return (base / name).read_text().splitlines()

def stats(xs):
    return "/".join(f"{sorted(xs)[math.ceil(len(xs)*q)-1]:.2f}" for q in (.5, .95)) if xs else "-"

def rows(path):
    return list(csv.DictReader(lines(path)))

assert lines("checks/passed.log") == ["hit, stale refusal, cold lookup, unchanged decoy"]
for case in ["nested-action-" + i for i in ("modal", "duplicate", "self")] + [
        f"race-{i}" for i in range(1, 6)]:
    result = lines(case + ".log")
    assert result[-1] == "complete" and "refused" in result[0]

for style in ("standard", "wpf"):
    print(style, "ms p50/p95, mean CPU ms/session, max peak MiB, bytes/session")
    print(f"{'build':16} {'n/task':>6} {'read':>16} {'edit':>16} {'press':>16} {'startup':>14} {'CPU':>8} {'peak':>7} {'pipe':>6}")
    for variant in ("legacy", "delta", "action"):
        values = defaultdict(list)
        wpf = style == "wpf"
        n = 4 if wpf and variant == "legacy" else 20
        for run in (11,12,13):
            tag = f"{variant}-{run}-{style}"
            log = lines(tag + ".log")
            assert log[-1] == "complete"
            if not wpf:
                for case in ("disabled", "replacement", "duplicate", "disabled-root", "hidden",
                             "read-only", "exact probes", "bounds", "sticky cancellation", "owned blocked"):
                    assert any(x.startswith(case) for x in log)
            for driver, entry in zip(("mako","cua"),log):
                values[driver,"startup"].append(float(entry.split()[-1]))
            samples = iter(rows(tag + ".csv"))
            for task in ["read","edit","press"] + ([] if wpf else ["stale","minimized"]):
                status = {"stale":"stale","minimized":"refused"}.get(task,"ok")
                for pair in range(n if status == "ok" else 4):
                    for order in (1,2):
                        row = next(samples)
                        driver = "mako" if (order + pair) % 2 == 0 else "cua"
                        assert [row[k] for k in ("task","pair","order","driver","run")] == [
                            task,str(pair),str(order),driver,str(run)]
                        expected = "stale" if task == "minimized" and driver == "mako" else status
                        assert row["status"] == expected
                        if status == "ok":
                            values[driver,task].append(float(row["total_us"])/1000)
            assert next(samples, None) is None
            usage = rows(tag+"-usage.csv")
            for driver in ("cua","mako"):
                group = [row for row in usage if row["driver"] == driver]
                values[driver,"cpu"].append(sum(int(r["cpu_100ns"]) for r in group)/10000)
                values[driver,"peak"].append(max(int(r["peak_working_set_bytes"]) for r in group))
            if (base / (tag+"-worker.failure")).exists():
                print(tag, "worker failed, outcome unknown for 12 planned steps")
                assert not (base / (tag+"-worker.log")).exists()
                continue
            log = lines(tag+"-worker.log")
            assert log[-1] == "complete" and log[0].endswith("exit 0")
            w = json.loads(log[1])
            assert w["changes"] == 12 and w["clicks"] == 6
            for task in ("edit","press"):
                assert len(w[task]) == 6
                values["worker",task].extend(w[task])
            values["worker","startup"].append(w["launch"])
            values["worker","cpu"].append((w["end"][0]-w["idle"][0])/10000)
            values["worker","peak"].append(w["end"][1])
            values["worker","bytes"].append(w["pipeBytes"])
        for arm in ("mako","cua","worker"):
            print(f"{variant+' '+arm:16} {len(values[arm,'edit']):6}",
                  *(f"{stats(values[arm,key]):>16}" for key in ("read","edit","press")),
                  f"{stats(values[arm,'startup']):>14} {mean(values[arm,'cpu']):8.2f}",
                  f"{max(values[arm,'peak'])/2**20:7.2f}",
                  f"{max(values[arm,'bytes'], default='-'):>6}")
    for variant in ("legacy","delta","action"):
        detail = lines(f"detail-{variant}-{style}.log")
        assert detail[-1] == "complete"
        steps = [json.loads(line) for line in detail if line.startswith('{"found"')]
        assert len(steps) == 4
        traces = "\n".join(lines(f"phases-{variant}-{style}.log")).split("snapshot\n")[2:6]
        for i, trace in enumerate(traces):
            task = "press" if i % 2 else "edit"
            calls = trace.splitlines()
            assert calls.count(task) == 1 and calls.count("target") == int(variant != "legacy")
            split = calls.index(task)
            assert calls[:split].count("resolve") == {"legacy":4,"delta":3,"action":2}[variant]
            assert calls[split+1:].count("resolve") >= 1
            steps[i].update({k:float(v) for k,v in (line.split() for line in calls if " " in line)})
        for i,task in enumerate(("edit","press")):
            group = steps[i::2]
            keys = ("found","authorityPre","initialPost","dispatch","verify","audit")
            print(variant, task, "resolves", [t.count("resolve") for t in traces[i::2]],
                  *(f"{k}={mean(s[k] for s in group):.3f}" for k in keys))

for style in ("standard","wpf"):
    print(style, "40-step worker sessions", "ms p50/p95")
    for arm in ("delta","fused","action"):
        values = defaultdict(list)
        for run in (21,22,23):
            log = lines(f"{arm}-{run}-{style}-worker.log")
            assert log[-1] == "complete" and log[0].endswith("exit 0")
            w = json.loads(log[1])
            assert w["changes"] == 40 and w["clicks"] == 20
            for task in ("edit","press"):
                assert len(w[task]) == 20
                values[task].extend(w[task])
            values["startup"].append(w["launch"])
            values["cpu"].append((w["end"][0]-w["idle"][0])/10000)
            values["peak"].append(w["end"][1])
            values["bytes"].append(w["pipeBytes"])
        print(f"{arm:8} n/task={len(values['edit'])}",
              *(f"{task}={stats(values[task])}" for task in ("edit","press","startup")),
              f"cpu={mean(values['cpu']):.2f} peak={max(values['peak'])/2**20:.2f} bytes={max(values['bytes'])}")
