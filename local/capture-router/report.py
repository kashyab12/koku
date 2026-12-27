"""Check the paired run shape and summarize the verified comparisons."""
import csv
import statistics
import sys

rows = list(csv.DictReader(sys.stdin))
if len(rows) != 384:
    raise SystemExit("Expected 192 pairs")
print("density variant pairs p50_us p95_us median_cpu_us metal_calls")
for density in ("0", "10", "100"):
    for variant in ("cpu", "router"):
        group = [r for r in rows if (r["density"], r["variant"]) == (density, variant)]
        if len(group) != 64:
            raise SystemExit("Incomplete group")
        for i, row in enumerate(group):
            if int(row["round"]) != i or int(row["order"]) != (i + (variant == "router")) % 2:
                raise SystemExit("Unbalanced trial order")
            if row["path"] not in ("cpu", "metal") or (variant == "cpu" and row["path"] != "cpu"):
                raise SystemExit("Unexpected backend")
        us = sorted(float(r["us"]) for r in group)
        print(density, variant, len(group), round(statistics.median(us), 3), us[60],
              statistics.median(int(r["cpu_us"]) for r in group),
              sum(r["path"] == "metal" for r in group))
print("peak RSS bytes", max(int(r["peak_rss_bytes"]) for r in rows))
print("Metal setup us", rows[0]["setup_us"])
