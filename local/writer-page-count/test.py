"""Offline evidence checks for this generated Voyage subset only."""
from copy import deepcopy
from hashlib import sha256
from itertools import accumulate, groupby
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

root = Path(__file__).parent/'results'
# Visually classified crops. An unfamiliar frame needs human review.
labels = {
    '0c5e1289ad459bfbb3d43bfbb450e06569986af4af9c42643a901320c94a9982': None,
    '48a18107ebb7e30aef01592c4759758f3924a356d6baa76e73b16bb44f323971': None,
    '0f2b69da8c89cadd86be081b3d22eefc3ff5f248d793305f5a4ae9da40902424': 2,
    '7fb36af39cb1d2a975921fad60fb151c6d31432c6983ca80e010dbcea6075ae6': 3,
}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def inspect(folder, row):
    data = (folder/'voyage.fodt').read_bytes()
    need(sha256(data).hexdigest() == row['source'], 'source')
    body, soft = [], []
    for p in ET.fromstring(data).iter('{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p'):
        value = p.text
        for child in p:
            if child.tag.endswith('}s'):
                value += ' '
            else:
                need(child.tag.endswith('}soft-page-break'), 'unexpected')
                soft.append(sum(map(len, body))+len(value))
            value += child.tail or ''
        body.append(value)
    need(list(map(len, body)) == [5393, 470] and body[1].endswith(row['nonce']), 'body')
    need(soft == row['xml'] == ([] if row['mode'] == 'plain' else [2806, 5588]), 'XML')
    pdf = (folder/'voyage.pdf').read_bytes()
    need(len(re.findall(rb'/Type\s*/Page\b', pdf)) == row['pdf'] == 3 and
         re.findall(rb'/Count\s+(\d+)', pdf) == [b'3'], 'PDF')
    by_name = {}
    for digest, name in row['frames'].items():
        need(re.fullmatch(r'[0-9]+\.png', name) and name not in by_name and
             sha256((folder/name).read_bytes()).hexdigest() == digest and digest in labels, 'crop')
        by_name[name] = labels[digest]
    return by_name


def assess(row, crops):
    mode = row['mode']
    e = row['events']
    need(e == sorted(e, key=lambda item: item[0]) and e[-1][1] == 'end', 'chronology')
    frames = [(t, crops[v]) for t, k, v in e if k == 'frame']
    capture = [(k, v if k == 'begin' else None) for _, k, v in e if k in ('frame', 'begin')]
    need(capture == [pair for i in range(61) for pair in [('begin', i), ('frame', None)]], 'coverage')
    starts = [t for t, k, v in e if k == 'begin']
    changes = [t for t, k, v in e if k == 'event' and v in ('OnLayoutFinished', 'OnPageCountChange')]
    queries = [(t, k, v) for t, k, v in e if k in ('query', 'at', 'uno')]
    if mode == 'passive':
        need(not any(k == 'event' for _, k, _ in e), 'listener')
    else:
        need(any(v == 'OnLayoutFinished' for _, _, v in e) and
             any(v == 'OnPageCountChange' for _, _, v in e), 'layout evidence')
    if mode in ('listen', 'passive'):
        need(not queries, 'baseline contaminated')
    else:
        order = ['uno', 'at'] if mode == 'uno' else ['at', 'uno']
        need([(k, v if k == 'query' else None) for _, k, v in queries] ==
             [item for kind in order*2 for item in [('query', kind), (kind, None)]], 'sequence')
        need(queries[3][0] < starts[-2] and queries[4][0] >= frames[-1][0], 'bracket')
        for _, k, value in queries:
            if k == 'uno':
                need(value == row['pdf'], 'controller')
            if k == 'at':
                pages, flow = value
                ends = list(accumulate(flow))
                need(pages == row['pdf'] and all(n > 0 for n in flow) and
                     ends[-1] == 5863 and 5393 in ends, 'flow')
                internal = [x for x in ends[:-1] if x != 5393]
                need(len(internal) == pages-1 and internal == [2806, 5588] and
                     (mode == 'plain' or internal == row['xml']), 'offsets')
    # Invalidate prior crops on each event. Only use whole acquisition intervals.
    need(starts[-2] > max(changes, default=0) and
         all(n == row['pdf'] for _, n in frames[-2:]), 'unresolved display')
    return [(n, len(list(g))) for n, g in groupby(n for _, n in frames)]


def main():
    rows = {}
    for mode in ('passive', 'listen', 'uno', 'at', 'plain'):
        folder = root/mode
        row = json.loads((folder/'result.json').read_text())
        need(row['mode'] == mode, 'arm')
        crops = inspect(folder, row)
        rows[mode] = row, crops
        print(mode, assess(row, crops))
    need(len({r['nonce'] for r, _ in rows.values()}) == 5, 'freshness')

    def replace_last(e, kind, value):
        next(item for item in reversed(e) if item[1] == kind)[2] = value

    def late(e):
        e.insert(-1, [e[-1][0], 'event', 'OnPageCountChange'])

    def overlap(e):
        last_early_read = next(item for item in e if item[1] == 'uno')
        e.remove(last_early_read)
        i = next(i for i, item in enumerate(e) if item[1:] == ['begin', 59])
        last_early_read[0] = e[i][0]
        e.insert(i+1, last_early_read)

    def contaminate(e):
        e.insert(-1, [e[-1][0], 'query', 'uno'])

    two = next(name for name, n in rows['at'][1].items() if n == 2)
    cases = [
        ('at', lambda r: replace_last(r['events'], 'frame', two)),
        ('at', lambda r: replace_last(r['events'], 'uno', 2)),
        ('at', lambda r: replace_last(r['events'], 'at', [2, [2806, 2587, 195, 275]])),
        ('at', lambda r: replace_last(r['events'], 'at', [3, [2805, 2588, 195, 275]])),
        ('at', lambda r: r.update(xml=[2806, 5589])),
        ('at', lambda r: r.update(pdf=2)),
        ('at', lambda r: overlap(r['events'])),
        ('at', lambda r: late(r['events'])),
        ('passive', lambda r: contaminate(r['events'])),
        ('listen', lambda r: contaminate(r['events'])),
        ('uno', lambda r: r['events'].remove(next(x for x in r['events'] if x[1] == 'uno'))),
    ]
    for i, (mode, mutate) in enumerate(cases):
        changed = deepcopy(rows[mode][0])
        mutate(changed)
        try:
            assess(changed, inspect(root/mode, changed))
        except ValueError:
            continue
        raise AssertionError(i)
    print(len(cases), 'conflicts rejected')


if __name__ == '__main__':
    main()
