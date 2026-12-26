"""Validate every pair and compute nearest-rank latencies over matched successes."""
import csv
import math
from collections import Counter
from pathlib import Path

for group, files in [('standard', ['standard1', 'standard2', 'standard3']), ('popup', ['popup'])]:
    pairs = {task: [] for task in ('read', 'edit', 'press')}
    for file in files:
        with Path(file + '.csv').open() as source:
            rows = list(csv.DictReader(source))
        assert len(rows) == 360
        for task, attempts in pairs.items():
            for i in range(60):
                pair = [r for r in rows if r['task'] == task and int(r['pair']) == i]
                assert [r['position'] for r in pair] == ['0', '1']
                assert [r['driver'] for r in pair] == (['md','cua'] if i%2 else ['cua','md'])
                for r in pair:
                    assert r['outcome'] in ('ok', 'stale', 'refused')
                    assert int(r['total_ns']) > 0
                    if task != 'read':
                        assert 0 < int(r['prepared_ns']) <= int(r['total_ns'])
                    else:
                        assert not r['prepared_ns']
                attempts.append({r['driver']: r for r in pair})
    for task, attempts in pairs.items():
        successes = [p for p in attempts if all(r['outcome']=='ok' for r in p.values())]
        print(group, task, len(successes), 'matched pairs')
        for driver in ['md','cua']:
            print(driver, dict(Counter(p[driver]['outcome'] for p in attempts)))
            if successes:
                for metric in ['total_ns', 'prepared_ns']:
                    times = sorted(int(p[driver][metric]) for p in successes if p[driver][metric])
                    if times:
                        print(metric, *(round(times[math.ceil(q*len(times))-1]/1e6, 3)
                                        for q in [.5, .95]))
