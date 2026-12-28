"""Check all outcomes offline, including partial workflows."""
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, 'local/chromium-dialog-reliability')
from audit import load, inspect, stable, witnessed, STATES, KEYS

PLAN = 'cold:3467 early:3467 early:6218 cold:6218 wrong:7342 cancel:8631'.split()
PHASES = ['transport', 'locate', 'subscribe', 'top', 'xbind']


def check(root, row):
    arm, seed = row['arm'], row['seed']
    prefix = arm+'-'+seed+'-'
    spans = row['spans']
    assert len(row['counts']) == 1 and len(spans) == min(row['counts'][0],512)
    phases = {n:d for n,t,d,r in spans if n in PHASES}
    assert all(d >= 0 for n,t,d,r in spans)
    steps = dict(row['steps_us'])
    print(arm,seed,row.get('failure',row.get('negative','complete')),
          'total',row['total_us'],'startup',steps['startup'],'launch',steps['launch'],
          'bind',steps.get('bind'), 'startup+bind',steps['startup']+steps.get('bind',0),
          'launch checks',row.get('launch_checks'))
    print(' phases',phases,'details',row['details'],'recorded',len(spans),'of',*row['counts'])
    attempt, ack = row.get('attempt',[]),row.get('ack',[])
    assert attempt == KEYS[:len(attempt)] and ack == attempt[:len(ack)]
    assert row['audits'] == ack[:len(row['audits'])] and len(attempt)-len(row['audits']) <= 1
    assert row['dispatch'][:len(ack)] == [1]*len(ack)
    assert len(row['dispatch']) <= len(attempt) and row['exits'][:len(ack)] == [108]*len(ack)
    events = row['events']
    downs = [e['key'] for e in events if e['event']=='keydown']
    assert downs == attempt[:len(downs)] and len(ack) <= len(downs)
    print(' attempts',attempt,'sends',row['dispatch'],'exits',row['exits'],'acks',ack,
          'keydown',downs,'DOM complete',witnessed(row))
    frames = sorted(root.glob(prefix+'frame-*.png'))
    if row['stage']=='launch':
        assert not attempt and not frames and not row['passed'] and 'bind' not in steps
        return
    assert row['launch_checks']['desk'] == 1
    assert events and all(stable(e,seed) for e in events)
    assert len(frames) == len(row['audits'])+1
    for i,frame in enumerate(frames):
        value,modal = STATES[i]
        assert inspect(Image.open(frame).convert('RGB')) == [value,'intact',modal]
    proof = inspect(Image.open(root/(prefix+'proof.png')).convert('RGB'))
    assert proof[1]=='intact'
    if arm in ('wrong','cancel'):
        assert not attempt and row['passed'] and proof==['first','intact','closed']
        assert row['negative']==[0 if arm=='wrong' else -5,0,0]
    elif row['passed']:
        assert row['audits']==KEYS and witnessed(row) and proof==['edited','intact','ymemo']
    else:
        assert proof==row['after_failure']
        if row['failure'].startswith('RUN unknown'):
            assert len(attempt)==len(ack)+1
    if arm!='cancel':
        assert [n for n,t,d,r in spans if n in PHASES]==PHASES[:len(phases)]
        assert phases['transport'] <= steps['bind' if arm=='cold' else 'startup']
        if 'top' in phases:
            assert sum(n=='RegisterEvent' and r==1 for n,t,d,r in spans)==2
        name,raw,checked,elapsed = row['details'][0].split()
        assert name=='open'
        if int(checked)!=1:
            assert not attempt
        if attempt:
            assert int(raw)==int(checked)==1 and list(phases)==PHASES


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'results'
    rows=load(root)
    assert [r['arm']+':'+r['seed'] for r in rows]==PLAN
    for row in rows:
        check(root,row)
