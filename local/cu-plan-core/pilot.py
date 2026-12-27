"""Balanced paired synthetic pipe pilot. Run on Darwin or Linux."""
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
from client import RUN, TREE, Worker, condition, step, words

if not __debug__:
    raise RuntimeError("Assertions required")

clock = time.perf_counter_ns
warmup, measured = 8, 64
arms = ("reference", "planned")


def collect(binary, pair, order):
    samples = []
    start = clock()
    with Worker(binary, "unused", stderr=subprocess.PIPE) as w:
        r = w.bind(42, "pilot")
        startup = clock() - start
        assert (r.status, r.generation) == (1, 1)
        previous = ""
        for i in range(warmup + measured):
            new = "XY"[i % 2]
            body = words(1) + step(i + 1, 2, condition("textbox", "Field", previous),
                                   condition("textbox", "Field", new),
                                   role="textbox", name="Field", value=new)
            start = clock()
            r = w.call(RUN, body)
            elapsed = clock() - start
            assert (r.status, r.cause, r.verified, r.generation) == (1, 0, 1, i+2), r
            audit = w.call(TREE, words(128))
            assert (audit.status, audit.generation) == (1, i+2)
            assert json.loads(audit.data) == [dict(role="textbox", name="Field", value=new)]
            if i >= warmup:
                samples.append(elapsed)
            previous = new
        w.proc.stdin.close()
        _, status, usage = os.wait4(w.proc.pid, 0)
        w.proc.returncode = os.waitstatus_to_exitcode(status)
        assert w.proc.returncode == 0
        probes, sends = map(int, w.proc.stderr.read().split())
        assert sends == measured + warmup and probes == sends * (3 if binary.name == arms[0] else 2)
    return dict(pair=pair, order=order, arm=binary.name, startup_ns=startup, samples_ns=samples,
                probes=probes, sends=sends, cpu_ms=(usage.ru_utime+usage.ru_stime)*1000,
                peak_rss_bytes=usage.ru_maxrss*(1 if sys.platform == "darwin" else 1024),
                executable_bytes=binary.stat().st_size, run_wire_bytes=8+12+len(body)+36,
                audit_wire_bytes=8+12+4+36+len(audit.data))


def percentiles(values):
    p = statistics.quantiles(values, n=100, method="inclusive")
    return [round(p[i], 3) for i in (49, 94)]


rows = []
with open(sys.argv[2], "x") as out:
    for pair in range(12):
        for order, arm in enumerate(arms[::-1] if pair % 2 else arms, 1):
            row = collect(Path(sys.argv[1]) / arm, pair+1, order)
            print(json.dumps(row), file=out, flush=True)
            rows.append(row)
for arm in arms:
    group = [r for r in rows if r["arm"] == arm]
    print(arm, "p50 p95")
    print("run_us", percentiles([t/1000 for r in group for t in r["samples_ns"]]))
    for k in group[0]:
        if k not in ("pair", "order", "arm", "samples_ns"):
            print(k, percentiles([r[k] for r in group]))
