"""Offline evidence checks. Run with python3 -B from driver root."""
import json
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, 'local/desktop-matrix')
from tasks import inspect

KEYS = ['End', 'x', 'Enter', 'y', 'Escape']
PLAN = 'control:5021 mako:3614 cua:3614 cua:7928 mako:7928 cua:5643 mako:5643 mako:9285 cua:9285'.split()
STATES = [('first','closed'), ('initial','closed'), ('edited','closed'),
          ('edited','memo'), ('edited','ymemo'), ('edited','closed')]


def stable(e, seed):
    return (e['seed'] == seed and e['document'] and e['decoy'] and e['guard'] == 'B'+seed
            and e['review'] and e['connected'] and e['same'] and e['current'] == 'page'
            and e['active'] != 'guard' and e['modal'] == (['review'] if e['open'] else []))


def witnessed(row):
    events, seed = row['events'], row['seed']
    if not events or events[0]['event'] != 'start' or not all(
            stable(e, seed) and e['seq'] == i and e['event'] != 'pagehide'
            for i,e in enumerate(events, 1)):
        return False
    downs = [e for e in events if e['event'] == 'keydown']
    if [e['key'] for e in downs] != KEYS:
        return False
    edited = 'xA'+seed
    for i,e in enumerate(downs):
        who = 'page' if i < 3 else 'memo'
        if not (e['trusted'] and e['focused'] and e['source'] == e['active'] == who
                and e['value'] == (['Z'+seed,'A'+seed]+[edited]*3)[i]
                and e['range'] == ([9,99992,100000] if i else [9,1,9])
                and e['memo'] == ('ymemo' if i == 4 else 'memo') and e['open'] == (i>=3)):
            return False
    _, x, enter, y, esc = [e['seq'] for e in downs]
    def seen(start, stop, kind, who, note):
        return any(e['event'] == kind and e['trusted'] and e['focused']
                   and e['active'] == e['source'] == who and e['open'] == (who == 'memo')
                   and e['value'] == edited and e['memo'] == note for e in events[start:stop])
    return ([e['source'] for e in events if e['event']=='input'] == ['page','memo']
            and seen(x, enter-1, 'input','page','memo')
            and seen(enter, y-1, 'focusin','memo','memo')
            and seen(y, esc-1, 'input','memo','ymemo')
            and seen(esc, None, 'focusin','page','ymemo'))


def control(row):
    assert row['passed'] and not row['dispatch'] and not row.get('attempt')
    focus = [e for e in row['events'] if e['event']=='focusin']
    guard, original, modal, nested, back, returned, clone = focus[-7:]
    assert guard['active']=='guard' and original['active']==returned['active']=='page'
    assert modal['active']==back['active']=='memo' and len(nested['modal'])==2
    assert stable(returned,row['seed']) and not returned['open']
    assert not clone['same'] and not clone['connected'] and clone['active']==clone['current']
    assert clone['current'].startswith('other') and not stable(clone,row['seed'])
    print('Control guard, nested modal, return, clone', [e['active'] for e in focus])


def check(root, row):
    arm, seed = row['arm'], row['seed']
    prefix = arm+'-'+seed+'-'
    attempts, ack, audits = row.get('attempt',[]), row.get('ack',[]), row['audits']
    assert attempts == KEYS[:len(attempts)] and ack == attempts[:len(ack)] and audits == ack[:len(audits)]
    assert len(attempts)-len(audits) <= 1
    frames = sorted(root.glob(prefix+'frame-*.png'))
    if row.get('stage') == 'launch':
        assert not row['passed'] and row['failure']=='window unavailable'
        assert not attempts and not frames and not row['dispatch'] and not row['exits']
        assert not row['events'] and not (root/(prefix+'proof.png')).exists()
        print(arm,seed,'window unavailable, no attempt or observation')
        return False
    assert len(frames)==len(audits)+1
    for i,frame in enumerate(frames):
        assert frame.name == prefix+f'frame-{i}.png'
        value, modal = STATES[i]
        assert inspect(Image.open(frame).convert('RGB')) == [value,'intact',modal]
    proof = Image.open(root/(prefix+'proof.png')).convert('RGB')
    if row['passed']:
        assert audits == KEYS and 'failure' not in row
        assert inspect(proof)==['edited','intact','ymemo']
    else:
        assert 'failure' in row and inspect(proof)==row['after_failure']
    if arm=='mako':
        assert row['dispatch'][:len(ack)]==[1]*len(ack)
        assert len(row['dispatch'])<=len(attempts) and row['exits'][:len(ack)]==[108]*len(ack)
    else:
        assert not row['dispatch'] and not row['exits']
    downs = [e['key'] for e in row['events'] if e['event']=='keydown']
    guard = bool(row['events']) and all(e['decoy'] and e['guard']=='B'+seed for e in row['events'])
    dom = witnessed(row)
    if 'details' in row:
        print('adapter, checked, elapsed ms', row['details'])
    print(arm,seed,'attempt' ,len(attempts),'dispatch',row['dispatch'],'exit',row['exits'],
          'ack',len(ack),'audits',len(audits),'keys',downs,'guard',guard,'DOM',dom,
          row.get('failure','complete'),row.get('after_failure',''))
    return row['passed'] and dom


def load(root):
    return [json.loads(line) for line in (root/'results.jsonl').read_text().splitlines()]


if __name__ == '__main__':
    assert __debug__
    root = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'results'
    rows = load(root)
    assert [r['arm']+':'+r['seed'] for r in rows]==PLAN
    control(rows[0])
    for arm in ['mako','cua']:
        print(arm,'joint',sum(check(root,r) for r in rows if r['arm']==arm),'/ 4')

    trace = root.parent/'trace'
    extra = load(trace)
    assert [r['seed'] for r in extra]==['6432','2719','8157']
    for row in extra:
        assert row['arm']=='mako'
        check(trace,row)
