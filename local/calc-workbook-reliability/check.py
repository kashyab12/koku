"""Verify one complete evidence directory offline. Exit 1 on any noncompletion."""
import json
import re
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from book import expected, read

HERE = Path(__file__).resolve().parent


def need(condition, what):
    if not condition:
        raise ValueError(what)


def digest(data):
    return sha256(data).hexdigest()


def validate(row, source, final):
    nonce = row['nonce']
    need(re.fullmatch('N[0-9a-f]{16}', nonce), 'nonce')
    start = expected(row['layout'], nonce)
    end = expected(row['layout'], nonce, True)
    need(read(source) == start and digest(final) == row['final'], 'artifact')
    steps = row['checks']
    phases = ['initial','initial','digit','digit','commit','commit','saved','reopened']
    digit = end[0][0][0]
    actions = [digit, 'Tab', 'Control+s']
    status = row['result']
    if status == 'complete':
        need(row['stage']=='teardown' and 'error' not in row, 'teardown')
        need(row['sent']==row['receipts']==actions, 'actions')
        need(read(final)==end and source!=final, 'saved cells')
        need(len(steps)==len(phases) and len(row['frames'])==3, 'coverage')
        need(row['closed']==steps[0]['pid']!=steps[-1]['pid'], 'fresh process')
    elif status == 'unsupported':
        need(row['arm']=='mako' and row['stage']=='preflight digit' and
             row['probe'] in (-1,-2,-4) and row['error'], 'unsupported classification')
        need(not row['sent'] and not row['receipts'] and source==final, 'no effect')
        need(len(steps)==2 and len(row['frames'])==1,'initial observations')
    else:
        need(status=='failed' and row['error'], 'missing failure')
        return
    need(row['last']==steps[-1], 'last check')
    for width,height,ident in row['frames']:
        need(width>0 and height>0 and ident, 'frame')
    for i,s in enumerate(steps):
        need(s['phase']==phases[i] and s['pid']>0 and int(s['xid'],16)>0, 'identity')
        if i<7:
            need((s['pid'],s['xid'])==(steps[0]['pid'],steps[0]['xid']), 'window drift')
        need(s['focus']==(['A1'] if i<4 else ['B1']), 'focus')
        need(s['editors']==([digit] if i in (2,3) else []), 'buffer')
        need(s['values']==[v for line in (start if i<4 else end) for v,_ in line], 'live cells')
        need(s['sha']==digest(source if i<6 else final) and s['disk']==(start if i<6 else end), 'disk')


def verify(root):
    schedule = [line.split() for line in (HERE/'schedule').read_text().splitlines()]
    need({p.name for p in root.iterdir() if p.is_dir()}=={s[0] for s in schedule}, 'trial set')
    seen = set()
    totals = Counter()
    for label,layout,arm in schedule:
        p = root/label
        r = json.loads((p/'result.json').read_text())
        need([r['label'],r['layout'],r['arm']]==[label,layout,arm], 'schedule')
        need(r['nonce'] not in seen, 'reuse')
        seen.add(r['nonce'])
        validate(r,(p/'source.ods').read_bytes(),(p/'order.ods').read_bytes())
        shots = ['initial','digit','commit','saved','reopened'] if r['result']=='complete' else ['failure']
        for name in shots:
            need((p/(name+'.png')).read_bytes().startswith(b'\x89PNG\r\n\x1a\n'), 'proof')
        totals[label[0],arm,r['result']] += 1
    return totals


if __name__=='__main__':
    counts = verify(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'evidence')
    for k,v in counts.items():
        print(*k,v)
    sys.exit(int(any(k[-1]!='complete' for k in counts)))
