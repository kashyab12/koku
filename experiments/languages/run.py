"""Collect or summarize one balanced run. All builds stay in a temporary folder."""
import csv
import itertools
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LANGUAGES = ('cpp', 'rust', 'swift', 'blood')
CHECKS = {
    'guard': (250000, 1302950000),
    'success': (250000, 3086250000),
    'appkit': (10000, 123450000),
    'lookup': (4096, 21195776),
    'sparse': (16, 36),
    'dense': (16, 3240),
}
FIELDS = 'round position language case iterations elapsed_ns check peak_rss_bytes'.split()


def rounds():
    # Each language occupies every slot equally for each frame order.
    orders = list(itertools.permutations(LANGUAGES))
    random.Random(8192).shuffle(orders)
    for order in orders:
        yield order
        yield order[::-1]


def collect(folder, path):
    subprocess.run(['sh', HERE / 'build.sh', folder], check=True)
    with path.open('x', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(FIELDS)
        for i, order in enumerate(rounds()):
            for pos, lang in enumerate(order):
                output = subprocess.check_output([folder / lang, str(i % 2)], text=True)
                for result in csv.reader(output.splitlines()):
                    writer.writerow([i, pos, lang, *result])


def percentile(values, p):
    return sorted(values)[math.ceil(p * len(values)) - 1]


def summarize(path):
    samples = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            key = int(row['round']), row['language'], row['case']
            if key in samples:
                raise ValueError(f'duplicate {key}')
            samples[key] = row
    times = {(lang, case): [] for lang in LANGUAGES for case in CHECKS}
    rss = {lang: [] for lang in LANGUAGES}
    for i, order in enumerate(rounds()):
        for pos, lang in enumerate(order):
            peak = 0
            for case, expected in CHECKS.items():
                row = samples.pop((i, lang, case))
                n = int(row['iterations'])
                ns = int(row['elapsed_ns'])
                if (int(row['position']) != pos or (n, int(row['check'])) != expected
                        or ns <= 0 or int(row['peak_rss_bytes']) <= 0):
                    raise ValueError(row)
                times[lang, case].append(ns / n)
                peak = max(peak, int(row['peak_rss_bytes']))
            rss[lang].append(peak / 2**20)
    if samples:
        raise ValueError('unexpected rows')
    print('| Batch mean, p50 / p95 | C++ | Rust | Swift | Blood |')
    print('|---|---:|---:|---:|---:|')
    for case in [*CHECKS, 'RSS']:
        unit, scale = ('MiB', 1) if case == 'RSS' else (
            ('ms', 1e6) if case in ('sparse', 'dense') else ('ns', 1))
        cells = []
        for lang in LANGUAGES:
            values = rss[lang] if case == 'RSS' else times[lang, case]
            cells.append(' / '.join(f'{percentile(values, p)/scale:.3f}' for p in (.50, .95)))
        print(f'| {case} ({unit}) | ' + ' | '.join(cells) + ' |')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        summarize(HERE / 'raw.csv')
    elif len(sys.argv) == 2:
        target = Path(sys.argv[1])
        with tempfile.TemporaryDirectory(dir=os.getenv('MAKO_THREAD_SCRATCH_DIR')) as tmp:
            collect(Path(tmp).resolve(), target)
        summarize(target)
    else:
        sys.exit('Usage: python3 run.py [new-results.csv]')
