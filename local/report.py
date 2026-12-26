"""Compare verified pairs without mixing tasks, devices or unavailable features."""
import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

FIELDS = "platform task run pair driver status total_us prepare_us".split()
STATUSES = {"ok", "unsupported", "error", "stale", "refused"}


def read(paths):
    tasks = defaultdict(lambda: defaultdict(dict))
    for path in paths:
        with path.open(newline="") as stream:
            rows = csv.DictReader(stream)
            if rows.fieldnames != FIELDS:
                raise ValueError(f"{path} has an unexpected header")
            for row in rows:
                where = f"{path} line {rows.line_num}"
                if None in row or None in row.values() or not row["task"].strip():
                    raise ValueError(where)
                driver, status = row["driver"], row["status"]
                platform = row["platform"]
                if platform not in {"macos", "windows", "x11", "wayland"}:
                    raise ValueError(where)
                key = (int(row["run"]), int(row["pair"]))
                pair = tasks[platform, row["task"]][key]
                if driver not in {"mako", "cua"} or driver in pair or status not in STATUSES:
                    raise ValueError(where)
                total = float(row["total_us"] or 0)
                prep = float(row["prepare_us"] or 0)
                if not (math.isfinite(total) and 0 <= prep <= total) or (status == "ok" and not total):
                    raise ValueError(where)
                pair[driver] = (status, total)
            if rows.line_num == 1:
                raise ValueError(f"{path} has no measurements")
    for task, pairs in tasks.items():
        for key, pair in pairs.items():
            if len(pair) != 2:
                raise ValueError(f"missing driver for {task} {key}")
    return tasks


def latency(values):
    if not values:
        return "—"
    values = sorted(values)
    return " / ".join(f"{values[math.ceil(len(values)*q)-1]/1000:.3f}" for q in (.5, .95))


def summarize(pairs):
    times = [[], []]
    passes = [0, 0]
    ratios = defaultdict(list)
    unavailable = True
    for (run, _), pair in pairs.items():
        for i, driver in enumerate(("mako", "cua")):
            status = pair[driver][0]
            passes[i] += status == "ok"
            unavailable &= status == "unsupported"
        if pair["mako"][0] == pair["cua"][0] == "ok":
            m, c = pair["mako"][1], pair["cua"][1]
            times[0].append(m)
            times[1].append(c)
            ratios[run].append(c / m)
    if unavailable:
        verdict = "unsupported"
    elif min(passes) < len(pairs):
        verdict = "incomplete"
    elif len(ratios) < 2 or min(map(len, ratios.values())) < 20:
        verdict = "limited"
    elif all(statistics.median(r) >= 10 for r in ratios.values()):
        verdict = "10×"
    else:
        verdict = "below 10×"
    return verdict, passes, times, ratios


def expected_status(platform, task):
    if task == "stale" and platform in {"windows", "x11", "wayland"}:
        return ("stale", "stale")
    if task == "disabled" and platform in {"x11", "wayland"}:
        return ("refused", "refused")
    if platform == "windows" and task == "minimized":
        return ("stale", "refused")
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    paths = args.files or sorted(Path(__file__).parent.glob("*/samples.csv"))
    if not paths:
        parser.error("provide paired CSV files")
    try:
        tasks = read(paths)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    controls = []
    print("| Platform/task | Mako OK | CUA OK | Pairs OK | Mako ms p50/p95 | CUA ms p50/p95 | Paired median by run | Target |")
    print("|---|---:|---:|---:|---:|---:|---|---|")
    for (platform, task), pairs in sorted(tasks.items()):
        expected = expected_status(platform, task)
        if expected:
            counts = [sum(pair[d][0] == status for pair in pairs.values())
                      for d, status in zip(("mako", "cua"), expected)]
            controls.append((platform, task, expected, counts, len(pairs)))
            continue
        verdict, passes, times, ratios = summarize(pairs)
        speed = ", ".join(f"{run}={statistics.median(r):.2f}×" for run, r in sorted(ratios.items()))
        print(f"| {platform} {task} | {passes[0]}/{len(pairs)} | {passes[1]}/{len(pairs)} "
              f"| {len(times[0])} | {latency(times[0])} | {latency(times[1])} | {speed or '—'} | {verdict} |")

    if controls:
        print("\n| Negative control | Expected Mako / CUA | Mako correct | CUA correct |")
        print("|---|---|---:|---:|")
        for platform, task, expected, counts, n in controls:
            print(f"| {platform} {task} | {' / '.join(expected)} | {counts[0]}/{n} | {counts[1]}/{n} |")
        if any(min(counts) < n for _, _, _, counts, n in controls):
            raise SystemExit("Unexpected negative control outcome")


if __name__ == "__main__":
    main()
