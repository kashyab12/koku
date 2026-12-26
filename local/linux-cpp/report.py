"""Verify complete sessions before reporting nearest-rank latencies in µs."""
from collections import defaultdict
import json
from pathlib import Path
import sys


def percentile(values, p):
    data = sorted(values)
    return data[(len(data)*p + 99)//100 - 1]


def load(root, mode, backend, run):
    data = json.loads((root / f"{mode}-{backend}-{run}.json").read_text())
    assert (data["mode"], data["backend"], data["run"]) == (mode, backend, run)
    pairs = {}
    for row in data["rows"]:
        task, i = row["task"], row["pair"]
        driver = row["driver"]
        key = task, i, driver
        assert key not in pairs and driver in ("md", "cua")
        assert row["position"] == int((i+run) % 2 == int(driver == "cua"))
        assert 0 <= row["discarded"] <= (4 if driver == "md" and task != "capture" else 0)
        for metric in ("ns", "driver_ns", "gtk_ns", "client_ns"):
            assert row[metric] >= 0
        if task in ("disabled", "stale"):
            assert row["outcome"] == "refused"
        elif task == "capture" and backend == "wayland":
            assert row["outcome"] == "unsupported"
        elif task in ("press", "edit") and driver == "md":
            assert row["outcome"] in ("pass", "stale")
        else:
            assert row["outcome"] == "pass"
        pairs[key] = row
    expected = {(t, i, d) for t in ("capture", "read", "edit", "press", "stale", "disabled")
                for i in range(1 if t in ("stale", "disabled") else 40) for d in ("md", "cua")}
    assert pairs.keys() == expected
    return data, pairs


def summarize(root, mode, backend):
    rows = defaultdict(list)
    resources = []
    for run in range(1, 4):
        data, pairs = load(root, mode, backend, run)
        resources.append(data["memory"])
        for (task, i, d), r in pairs.items():
            if d == "md":
                rows[task].append((r, pairs[task, i, "cua"]))
    print(backend, mode, data["sizes"])
    for k in ("peak_kib", "mapped_bytes"):
        print(k, *(max(m[d][k] for m in resources) for d in ("md", "cua")))
    print("task paired/count discarded md50 md95 cua50 cua95 ratio mdCPU cuaCPU mdGTK cuaGTK mdClient cuaClient")
    for task, group in rows.items():
        paired = [(a, b) for a, b in group if a["outcome"] == b["outcome"] == "pass"]
        if not paired:
            print(task, len(group), group[0][0]["outcome"])
            continue
        med, tail, other, high = [percentile((r[i]["ns"] for r in paired), p)/1000
                                  for i in (0, 1) for p in (50, 95)]
        # Charge all attempts to successful outcomes, separately for each driver.
        costs = [round(sum(r[i][field] for r in group)/1000 /
                       sum(r[i]["outcome"] == "pass" for r in group))
                 for field in ("driver_ns", "gtk_ns", "client_ns") for i in (0, 1)]
        print(task, f"{len(paired)}/{len(group)}", sum(a["discarded"] for a, _ in group),
              *map(round, (med, tail, other, high)), round(other/med, 2), *costs)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    for backend in ("x11", "wayland"):
        for mode in ("before", "pipeline", "layout"):
            if mode != "layout" or backend == "x11":
                summarize(Path(sys.argv[1]), mode, backend)
