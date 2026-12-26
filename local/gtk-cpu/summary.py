"""Check every pair, report wall percentiles and charge all attempts to completions."""
from collections import Counter
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "linux-cpp"))
from report import load, percentile


def trace(path):
    calls = []
    current = None
    for line in path.read_text().splitlines():
        if line == "BEGIN":
            assert current is None
            current = Counter()
        elif line.startswith("END "):
            assert current is not None and current["DoAction"] == int(line == "END pass")
            calls.append(current)
            current = None
        elif current is not None:
            current[line.split()[1]] += 1
    assert current is None and len(calls) == 4
    print(path.name, [(sum(c.values()), dict(c)) for c in calls])


def costs(driver, rows, idle=False):
    fields = ["driver", "gtk", "client", "bus"] + (["idle"] if idle else [])
    ok = [r["ns"] for r in rows if r["outcome"] == "pass"]
    assert all(r[k+"_ns"] >= 0 for r in rows for k in fields)
    totals = [sum(r[k+"_ns"] for r in rows)/len(ok) for k in fields]
    times = [percentile(ok, p) for p in (50, 95)]
    print(driver, len(ok), sum(r["discarded"] for r in rows),
          *(round(t/1e6, 3) for t in times + totals + [sum(totals)]))


def paired(root, display):
    groups = {"before": [], "candidate": []}
    for run in range(1, 4):
        rows = json.loads((root / f"paired-{display}-{run}.json").read_text())
        assert len(rows) == 120
        for index, r in enumerate(rows):
            pair, pos = divmod(index, 2)
            before = (pair+run+pos) % 2
            assert r["driver"] == ("before" if before else "candidate")
            assert (r["task"], r["pair"], r["position"]) == ("press", pair, pos)
            assert r["outcome"] in ("pass", "stale") and 0 <= r["discarded"] <= 4
            groups[r["driver"]].append(r)
    print(display, "paired success/180 discarded wall50 wall95 worker gtk client buses idle CPU (ms)")
    for driver, rows in groups.items():
        costs(driver, rows, idle=True)


def summarize(root, mode, display):
    pairs = [load(root, mode, display, run)[1] for run in range(1, 4)]
    print(display, mode, "driver success/120 discarded wall50 wall95 worker gtk client buses CPU (ms)")
    for driver in ("md", "cua"):
        rows = [p["press", i, driver] for p in pairs for i in range(40)]
        costs(driver, rows)
    print("Mako edit outcomes", Counter(p["edit", i, "md"]["outcome"] for p in pairs for i in range(40)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    root = Path(sys.argv[1])
    for mode in ("before", "candidate"):
        trace(root / (mode + ".trace"))
        for display in ("x11", "wayland"):
            summarize(root, mode, display)
    for display in ("x11", "wayland"):
        paired(root, display)
    print("Additional Weston sessions with label layout enabled")
    paired(root / "layout", "wayland")
    summarize(root / "layout", "candidate", "wayland")
