import csv
import math
import sys
from collections import defaultdict
from statistics import mean

from collect import cases, header


def quantile(data, q=0.50):
    return sorted(data)[math.ceil(q*len(data))-1]


def parse(file):
    reader = csv.DictReader(file)
    if reader.fieldnames != header.split(","):
        raise ValueError("unexpected schema")
    expected = set()
    rows = list(reader)
    standard = ("cpu", "resident", "upload")
    paths = ("cpu", "texture", "shared") if any(r["path"] == "texture" for r in rows) else standard
    for w, h, d, run, _, mode, rounds in cases(0):
        for i in range(1, rounds+1):
            for path in paths if mode == "warm" else (paths[standard.index(mode)],):
                expected.add(("warm" if mode == "warm" else "cold", w, h, d, run, i, path))
    groups = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        w, h, d, run, pair = (int(row[k]) for k in header.split(",")[:5])
        phase, path = row["phase"], row["path"]
        expected.remove((phase, w, h, d, run, pair, path))
        count = ((w+31)//32)*((h+31)//32)
        changed = {0: 0, 10: (count+9)//10, 100: count}[d]
        metrics = {k: float(row[k]) for k in header.split(",")[7:-2]}
        if (row["status"] != "ok" or int(row["changed"]) != changed or
                any(not math.isfinite(x) or (k != "gpu_us" and x < 0)
                    for k, x in metrics.items()) or (path != "cpu" and metrics["wall_us"] == 0) or
                (metrics["gpu_us"] != -1 if path == "cpu" else metrics["gpu_us"] <= 0)):
            raise ValueError("failed or invalid attempt")
        groups[phase, w, h, d][run, pair][path] = metrics
    if expected:
        raise ValueError("incomplete matrix")
    return groups


def report(file):
    for (phase, w, h, d), group in parse(file).items():
        for path in sorted(next(iter(group.values()))):
            def values(key):
                return [p[path][key] for p in group.values()]

            ratios = [1] if path == "cpu" else [p["cpu"]["wall_us"]/p[path]["wall_us"] for p in group.values()]
            wall = values("wall_us")
            gpu = values("gpu_us")
            line = [phase, w, h, d, path, len(wall), quantile(wall), quantile(wall, .95),
                    quantile(ratios), quantile(ratios, .95), mean(values("cpu_us")),
                    quantile(values("cycles")), quantile(gpu), quantile(gpu, .95),
                    quantile(values("transfer_submit_us")), quantile(values("sync_us")),
                    max(values("peak_bytes")), max(values("buffer_bytes"))]
            print(*[round(x, 3) if isinstance(x, float) else x for x in line])


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(name)
        print("phase w h density path n wall50 wall95 speed50 speed95 cpuMean cycles50 gpu50 gpu95 transfer50 sync50 peakBytes bufferBytes")
        with open(name, newline="") as file:
            report(file)
