"""Check both execution orders before reporting per-metric ratios."""
import json
import sys
from pathlib import Path

METRICS = ("p50_us", "p95_us", "cpu_ms", "rss_kib")


def compare(rows):
    if [r["arm"] for r in rows] != ["cua", "mako", "mako", "cua"]:
        raise ValueError("expected two complete runs in opposite orders")
    for row in rows:
        samples = sorted(row["click_us"])
        if (len(samples) != 20 or any(type(t) is not int or t <= 0 for t in samples)
                or (samples[9], samples[18]) != (row["p50_us"], row["p95_us"])
                or row["click_still_lands"] != 21 or row["sequential_effects"] is not True
                or row["token_without_pid_check"] is not True):
            raise ValueError("incomplete checks or inconsistent timings")
        if any(type(row[k]) is not int or row[k] <= 0 for k in METRICS):
            raise ValueError("expected positive measured costs")
    return {k: (rows[0][k] / rows[1][k], rows[3][k] / rows[2][k]) for k in METRICS}


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name("integrated.jsonl")
    ratios = compare([json.loads(line) for line in path.read_text().splitlines()])
    print("CUA / Mako costs, higher favors Mako. Scope: one GTK smoke scenario.")
    for key, (first, second) in ratios.items():
        print(f"{key:10} {first:.2f}× {second:.2f}×", "10× in both orders" if min(first, second) >= 10 else "")
