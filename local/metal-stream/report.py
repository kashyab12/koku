"""Summarize complete --pairs output. Fail closed on truncated runs."""
import csv
from collections import defaultdict
from math import ceil
from statistics import median
import sys


def report(source):
    rows = csv.reader(source)
    values = defaultdict(list)
    for run, mode in enumerate(('stream', 'shot', 'shot', 'stream', 'stream', 'shot')):
        assert next(rows) == ['mode', 'test', 'round', 'wall_us', 'cpu_us', 'rss_kib']
        repeated = 'latest' if mode == 'stream' else 'unchanged'
        tests = [('first', 1), ('transition', 40), (repeated, 40)]
        if mode == 'stream':
            tests.append(('idle', 1))
        for test, count in tests:
            walls = []
            for index in range(count):
                name, case, n, wall, cpu, rss = next(rows)
                assert (name, case, n) == (mode, test, str(index))
                values[mode, test].append((float(wall), int(cpu), int(rss)))
                walls.append(float(wall))
            if test == 'transition':
                print(f'run {run+1} {mode} transition p50 {median(walls):.1f} us')
    assert not list(rows)
    print('mode case n wall_p50_us wall_p95_us cpu_p50_us rss_max_sample_kib')
    for (mode, test), samples in values.items():
        wall, cpu, rss = zip(*samples)
        p95 = sorted(wall)[ceil(.95 * len(wall)) - 1]
        print(mode, test, len(samples), round(median(wall), 2), p95, median(cpu), max(rss))


if __name__ == '__main__':
    report(sys.stdin)
