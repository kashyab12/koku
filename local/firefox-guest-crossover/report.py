"""Verify the unmodified serial extracts before matching within a boot."""
from hashlib import sha256
import json
import re

from crossover import here, schedule
import audit
import check
from check import require, KEYS


def key(g, r):
    return (g, r['arm'], r['seed'])


def index(g, rows, trace):
    slots = [(g, a, s) for a, s in schedule(g)]
    require([key(g, r) for r in rows] == slots and len(set(slots)) == len(slots), 'row order')
    blocks = trace.split('OBS fresh ')[1:]
    require(len(blocks) == len(rows), 'trace count')
    out = {}
    for slot, row, block in zip(slots, rows, blocks, strict=True):
        _, arm, seed = slot
        require(block.startswith(f'{arm}:{seed} workflow\n'), 'trace order')
        info = audit.join({'audits': []} | row, block)
        sent = [k for k, _ in row['steps_us'] if k in KEYS]
        require(sent == KEYS[:len(sent)], 'repeated or skipped key')
        require(info['down'] == sent[:len(info['down'])], 'DOM key outside attempted prefix')
        scopes = re.findall(r'^OBS scope (\w+) (True|False) (.+)$', block, re.M)
        paths = [(k, ids.split()[0]) for k, again, ids in scopes if again == 'False']
        if arm == 'mako':
            order = ['End','x','Enter','opened','y','Escape','returned']
            require([k for k, _ in paths] == order[:len(paths)], 'scope order')
            expected = {k: ids for k, again, ids in scopes if again == 'False'}
            require(all(expected.get(k) == ids for k, _, ids in scopes), 'scope mismatch')
            for k in sent:
                require(any(t == k and again == 'True' for t, again, _ in scopes), 'missing recheck')
            require(not row['passed'] or len(paths) == len(order), 'missing return')
        else:
            require(not scopes and 'OBS enter ' not in block, 'unexpected scope')
        info.update(guest=g, position=1+len(out)%2, stage=row.get('stage'),
                    sent_steps=sent, tree_match=row.get('tree_match'), scope=paths,
                    pixel=row.get('last' if row['passed'] else 'after_failure'),
                    discarded=re.findall(r'^OBS discarded (\w+) ', block, re.M),
                    trace_sha256=sha256(block.encode()).hexdigest(),
                    row_sha256=sha256(json.dumps(row, sort_keys=True).encode()).hexdigest())
        out[slot] = info
    return out


def match(data, guest):
    pairs = {}
    for arm, seed in schedule(guest):
        if seed not in pairs:
            winners = [a for a in ('mako', 'cua') if data[guest, a, seed]['passed']]
            pairs[seed] = ('both' if len(winners) == 2 else winners[0] if winners else 'neither')
    return pairs


def load(root):
    check.schedule = schedule
    rows = check.load(root)
    data = {}
    for g in range(2):
        size = len(schedule(g))
        data.update(index(g, rows[:size], (root/f'{g}.txt').read_text()))
        rows = rows[size:]
    require(not rows and len(data) == 16, 'incomplete crossover')
    return data


def summary(data):
    for g in range(2):
        print('guest', g, match(data, g))
        for arm in ('mako', 'cua'):
            group = [r for (guest, a, _), r in data.items() if guest == g and a == arm]
            for position in (1, 2):
                part = [r for r in group if r['position'] == position]
                print(arm, position, sum(r['passed'] for r in part), '/', len(part),
                      'completed', [r['seed'] for r in part if r['passed']])
                for k in KEYS:
                    print(k, sum(k in r['audits'] for r in part), '/',
                          sum(k in r['sent_steps'] for r in part), 'audited / reached key step')
    for r in data.values():
        print(json.dumps(r, sort_keys=True))


if __name__ == '__main__':
    import sys
    from pathlib import Path
    summary(load(Path(sys.argv[1]) if len(sys.argv) > 1 else here/'results'))
