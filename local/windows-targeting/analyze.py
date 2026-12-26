"""Validate the session matrix, then print matched latency and resource summaries."""
import csv
import math
import sys
from pathlib import Path
from statistics import mean, median

root = Path(sys.argv[1] if len(sys.argv) > 1 else "raw")
if not __debug__:
    raise RuntimeError("Enable assertions")


def rows(name):
    with (root / name).open(newline="") as stream:
        return list(csv.reader(stream))[1:]


def latency(times):
    if not times:
        return "-"
    return "%.2f/%.2f" % (median(times), sorted(times)[math.ceil(.95 * len(times)) - 1])


drivers = ["mako", "cua"]
tasks = ["read", "edit", "press", "stale", "minimized"]
print("shape build task pairs first_ms warm_ms warm_prepared_ms cpu_ms/op peak_MiB")
for shape in ("standard", "popup"):
    for build in ("base", "fixed", "snapshot"):
        times, cpu, peak = {}, {}, {}
        for run in range(1, 4):
            prefix = f"{build}-{run}-{shape}"
            logs = (root / (prefix + ".log")).read_text().splitlines()
            assert logs[-1] == "complete"
            if build != "base":
                offset = 5
                if shape == "popup":
                    assert logs[5] == "modal-frame -1"
                    offset = 6
                assert logs[offset:-1] == ["disabled -1", "replacement -3", "disabled-root -1",
                                      "duplicate -1", "owned blocked"]
            samples = rows(prefix + ".csv")
            usage = rows(prefix + "-usage.csv")
            assert len(samples) == 136 and len(usage) == 10
            for task in tasks:
                for driver in drivers:
                    what, who, ticks, memory = usage.pop(0)
                    assert (what, who) == (task, driver) and int(ticks) >= 0 and int(memory) > 0
                    key = task, driver
                    cpu.setdefault(key, []).append(int(ticks) / 10000)
                    peak.setdefault(key, []).append(int(memory) / 2**20)
                for n in range(4 if task in tasks[3:] else 20):
                    for driver in (drivers if n % 2 else reversed(drivers)):
                        os, label, session, pair, who, status, total, prep = samples.pop(0)
                        assert os == "windows" and who == driver and int(pair) == n and int(session) == run
                        assert label == ("popup-" if shape == "popup" else "") + task
                        expected = "ok"
                        if task in tasks[3:]:
                            expected = "refused" if task == "minimized" and who == "cua" else "stale"
                        elif build == "base" and shape == "popup" and task != "read" and who == "mako":
                            expected = "refused"
                        assert status == expected, (prefix, task, n, who, status)
                        assert 0 < float(total) < math.inf
                        assert (prep == "") if task == "read" else (0 < float(prep) < float(total))
                        if status == "ok":
                            times[task, run, n, who] = float(total)/1000, float(prep or 0)/1000
        for task in tasks[:3]:
            pairs = [(r, n) for r in range(1, 4) for n in range(20)
                     if all((task, r, n, d) in times for d in drivers)]
            print(shape, build, task, len(pairs), end=" ")
            for driver in drivers:
                first = [times[task, r, n, driver][0] for r, n in pairs if n == 0]
                warm = [times[task, r, n, driver] for r, n in pairs if n]
                key = task, driver
                print(driver, latency(first), latency([t for t, _ in warm]),
                      latency([t-p for t, p in warm if p]),
                      "%.2f %.2f" % (mean(cpu[key])/20, max(peak[key])), end=" ")
            print()
