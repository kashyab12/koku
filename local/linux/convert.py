"""Require all six tasks and paired attempts in every private session."""
import csv
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1])
columns = "platform task run pair driver status total_us prepare_us".split()
statuses = {"pass": "ok", "surface_identity_unproven": "unsupported",
            "unsupported": "unsupported", "stale": "stale", "refused": "refused"}
tasks = dict(capture=40, read=40, edit=40, press=40, stale=1, disabled=1)
evidence = []
for mode in ("before", "stable", "serial"):
    rows = []
    for platform in ("x11", "wayland"):
        discarded = 0
        for run in range(1, 4):
            source = folder / f"{mode}-{platform}-{run}.jsonl"
            lines = iter(source.read_text().splitlines())
            for task, count in tasks.items():
                for pair in range(count):
                    for i in range(2):
                        row = json.loads(next(lines))
                        driver = ("md", "cua")[(pair + i) % 2]
                        assert (row["task"], row["pair"], row["position"], row["driver"]) == (
                            task, pair, i, driver)
                        if row.get("discarded"):
                            discarded += row["discarded"]
                            evidence.append([mode, platform, task, run, pair, row["discarded"]])
                        status = statuses[row["outcome"]]
                        expected = {"disabled": "refused", "stale": "stale",
                                    "capture": "unsupported" if platform == "wayland" else "ok"}
                        if not (driver == "md" and task in ("edit", "press") and status == "stale"):
                            assert status == expected.get(task, "ok")
                        total = row.get("total_us", "")
                        lookup = row.get("prepare_us") or ""
                        if status == "ok":
                            assert bool(lookup) == (task in ("edit", "press"))
                            assert total > 0 and (not lookup or 0 < lookup < total)
                        rows.append([platform, task, run, pair, "mako" if driver == "md" else "cua",
                                     status, total, lookup])
            assert next(lines, None) is None
        print(mode, platform, discarded, "discarded observations")
    filename = "samples" if mode == "stable" else mode
    with (folder / f"{filename}.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)

with (folder / "discarded.csv").open("w", newline="") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["mode", "platform", "task", "run", "pair", "discarded"])
    writer.writerows(evidence)
