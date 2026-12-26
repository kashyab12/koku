"""Validate pairing before calculating nearest ranks in milliseconds."""
import csv
import math
import sys
from pathlib import Path

ARMS = ("base", "rich", "values", "compact", "full")
CASES = ("flat8", "flat40", "grouped40", "grouped96")


def ranks(values):
    data = sorted(values)
    return "/".join(f"{data[math.ceil(p * len(data)) - 1]:.3f}" for p in (.5, .95))


def report(rows):
    keys = [(run, pair) for run in (47, 193) for pair in range(31)]
    data = {}
    for row in rows:
        key = (row["layout"] + row["size"], int(row["run"]), int(row["pair"]), row["arm"])
        if key in data:
            raise ValueError("duplicate")
        data[key] = row
    if data.keys() != {(case, r, i, a) for case in CASES for r, i in keys for a in ARMS}:
        raise ValueError("incomplete")
    print("| Layout | Reader | Total | Observe | Driver CPU | Fixture CPU |")
    print("|---|---|---|---|---|---|")
    for case in CASES:
        for r, i in keys:
            group = [data[case, r, i, arm] for arm in ARMS]
            if sorted(int(x["order"]) for x in group) != list(range(len(ARMS))) or len(
                    {x["seed"] for x in group}) != 1:
                raise ValueError("unpaired")
        for arm in ARMS:
            warm = [data[case, r, i, arm] for r, i in keys if i]
            stats = [ranks(float(x[k]) / (1000 if k.endswith("_us") else 1) for x in warm)
                     for k in ("total", "observe", "cpu_us", "fixture_us")]
            print("|", " | ".join([case, arm, *stats]), "|")
    for case in CASES:
        for arm in ("rich", "values"):
            pairs = [(data[case, r, i, "base"], data[case, r, i, arm]) for r, i in keys if i]
            delta = [float(a["total"]) - float(b["total"]) for a, b in pairs]
            print(case, arm, "wins", sum(x > 0 for x in delta), "paired savings", ranks(delta))


if __name__ == "__main__":
    with Path(sys.argv[1]).open() as stream:
        report(csv.DictReader(stream))
