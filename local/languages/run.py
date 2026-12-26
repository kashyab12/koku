"""Build and time the isolated macOS driver, or validate a saved run."""
import argparse
import csv
import itertools
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
LANGS = ("cpp", "rust", "swift", "blood")
TASKS = ("current", "unchanged", "cancelled")
MODES = ("batch", "single")
HEADER = "round mode task position language checked elapsed_ns".split()


def schedule():
    rng = random.Random(8192)
    cases = list(itertools.product(MODES, TASKS))
    orders = {}
    for case in cases:
        orders[case] = list(itertools.permutations(LANGS)) * 2
        rng.shuffle(orders[case])
    for r in range(48):
        rng.shuffle(cases)
        for mode, task in cases:
            for pos, lang in enumerate(orders[mode, task][r]):
                yield r, mode, task, pos, lang


def measure(path):
    commands = "".join(f"{TASKS.index(t)} {LANGS.index(l)} {MODES.index(m)}\n"
                       for _, m, t, _, l in schedule())
    with tempfile.TemporaryDirectory(dir=os.getenv("MAKO_THREAD_SCRATCH_DIR")) as tmp:
        out = Path(tmp).resolve()
        subprocess.run(["sh", "build.sh", out], cwd=HERE, check=True)
        lines = subprocess.run([out / "measure"], input=commands, stdout=subprocess.PIPE,
                               text=True, check=True).stdout.splitlines()
    rows = [(*key, *line.split(",")) for key, line in zip(schedule(), lines, strict=True)]
    with path.open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)


def validate(path):
    samples = {}
    with path.open(newline="") as f:
        rows = csv.reader(f)
        if next(rows) != HEADER:
            raise ValueError("invalid header")
        for key, row in zip(schedule(), rows, strict=True):
            if (len(row) != 7 or row[:5] != list(map(str, key)) or
                    row[5] != "50000" or int(row[6]) <= 0):
                raise ValueError(f"invalid batch at {key}")
            _, mode, task, _, lang = key
            samples.setdefault((mode, task, lang), []).append(int(row[6]) / 50000)
    return samples


def summarize(samples):
    print("ns/read  p50  p95  median paired delta vs Rust  slower rounds")
    for mode, task, lang in itertools.product(MODES, TASKS, LANGS):
        values = samples[mode, task, lang]
        ref = samples[mode, task, "rust"]
        delta = [v - r for v, r in zip(values, ref, strict=True)]
        print(mode, task, lang, f"{median(values):.2f}", f"{sorted(values)[45]:.2f}",
              f"{median(delta):+.2f}", sum(d > 0 for d in delta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", type=Path, metavar="NEW_CSV")
    parser.add_argument("--read", type=Path, default=HERE / "raw.csv")
    args = parser.parse_args()
    if args.measure:
        measure(args.measure)
    summarize(validate(args.measure or args.read))
