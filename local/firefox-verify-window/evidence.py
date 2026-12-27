"""Index the archived rows and boundaries between probe returns. Never run input."""
import json
from pathlib import Path
import re
import sys

base = Path(__file__).resolve().parent.with_name('firefox-reliability-set')
sys.path.insert(0, str(base))
from check import load, require


def interval(lines, start, end):
    """Describe only the printed interval. No assumption about probe entry."""
    gen = int(lines[start].split()[2])
    events = lines[start + 1:end]
    require(len(events) % 2 == 0, 'missing event line')
    paths = []
    for prop, event in zip(events[::2], events[1::2]):
        match = re.fullmatch(
            r'OBS property sender=(\S+) bound=\1 path=/org/a11y/atspi/accessible/(\d+) '
            r'detail=accessible-parent gen=(\d+)->(\d+) tree=\d+ chain=0 sealed=1 sent=1 outside=0',
            prop)
        require(match and event == 'OBS event PropertyChange other', 'unexpected event')
        require(tuple(map(int, match.groups()[2:])) == (gen, gen + 1), 'generation gap')
        paths.append(int(match[2]))
        gen += 1
    require(gen == int(lines[end].split()[2]), 'missing tail')
    return paths


def actions(lines, row):
    starts = [i for i, line in enumerate(lines) if line.startswith('OBS final key=')]
    keys = [lines[i].split()[2][4:] for i in starts]
    require(keys == [k for k, _ in row['steps_us'] if k in ('End', 'x', 'Enter', 'y', 'Escape')],
            'unexpected final check')
    require(sum(line.startswith('OBS dispatch ') for line in lines) == len(keys), 'dispatch count')
    for key, start, end in zip(keys, starts, starts[1:] + [len(lines)]):
        block = lines[start:end]
        sends = [i for i, line in enumerate(block) if line.startswith('OBS dispatch ')]
        require(len(sends) == 1, 'dispatch per key')
        status = int(block[sends[0]].split()[-1])
        indices = [i for i, line in enumerate(block) if re.fullmatch(r'OBS probe \d+ 1 -?\d+', line)]
        probes = [list(map(int, block[i].split()[2::2])) for i in indices]
        entry = dict(key=key, dispatch_status=status, post_probes=probes)
        if status == -3:
            require(not probes and 'read=-3' in block[0] and 'phase=send' in '\n'.join(block),
                    'unexpected refusal')
        else:
            require(status == 1 and len(probes) == 2 and probes[0][1] == 1, 'probe sequence')
            if probes[-1][1] == -3:
                require(row['failure'] == 'RUN unknown, cause stale, verified 0'
                        and key == row['stage'], 'unknown mismatch')
                entry['parent_events_between_returns'] = interval(block, *indices)
            else:
                require(probes[-1][1] == 1 and key in row['audits'], 'missing audit')
        yield entry


if __name__ == '__main__':
    root = base / 'results'
    rows = iter(load(root))
    for guest in (0, 1):
        trace = (root / f'{guest}.txt').read_text()
        for number, block in enumerate(trace.split('OBS fresh ')[1:], 1):
            row = next(rows)
            out = dict(guest=guest, line=number, arm=row['arm'], seed=row['seed'],
                       audits=row['audits'], outcome=row.get('failure', 'passed'))
            if row['arm'] == 'mako':
                out['actions'] = list(actions(block.splitlines(), row))
            print(json.dumps(out))
