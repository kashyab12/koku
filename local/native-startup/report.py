import csv
import sys
from statistics import median


def summarize(rows):
    arms = ("worker", "pin", "night")
    if len(rows) != 36 or any(row["status"] != "ok" for row in rows):
        raise ValueError("Require 36 successful launches")
    for pair in range(1, 13):
        group = [row for row in rows if int(row["pair"]) == pair]
        if (sorted(row["arm"] for row in group) != sorted(arms)
                or sorted(row["order"] for row in group) != ["0", "1", "2"]
                or len({row["seed"] for row in group}) != 1):
            raise ValueError("Unpaired")
    for arm in arms:
        group = [r for r in rows if r["arm"] == arm]
        worker = {r["pair"]: float(r["verified"]) for r in rows if r["arm"] == "worker"}
        ratios = [float(r["verified"]) / worker[r["pair"]] for r in group]
        print(arm, "first launch", group[0]["verified"], "median paired ratio",
              round(median(ratios), 2), "slower than worker", sum(x > 1 for x in ratios))
        print(arm, "median max")
        for field in list(group[0])[5:]:
            values = [float(r[field]) for r in group if r[field]]
            if not values and field in ("socket", "init") and arm == "worker":
                continue
            if len(values) != (3 if field.startswith("idle") else 12):
                raise ValueError(field)
            print(field, round(median(values), 4), round(max(values), 4))


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        summarize(list(csv.DictReader(f)))
