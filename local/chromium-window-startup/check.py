"""From the driver root with assertions and Pillow. No guest or live calls."""
import json, runpy, sys, tempfile, shlex, re
from pathlib import Path
from collections import Counter

assert __debug__
here=Path(__file__).resolve().parent
orig=Path('local/chromium-three-way')
sys.path.insert(0,str(orig))
oracle=runpy.run_path(str(orig/'check.py'))

def probes(log):
    groups={}
    for s in log.read_text().splitlines():
        if s.startswith('SLOT '):
            key=s.split()[1]
            groups[key]=[]
        if s.startswith('PROBE '):
            parts=shlex.split(s)
            assert 'display=:' in s and 'shmKiB=' in s
            groups[key].append((int(parts[1]),parts[2],int(parts[3]),parts[4],s))
    return groups

def inspect(samples,row):
    ts=[s[0] for s in samples]
    phases=[s[1] for s in samples]
    assert ts==sorted(ts) and phases[0]=='startup'
    if row.get('stage')=='startup':
        assert phases==['startup','failed']
        return
    assert phases[:3]==['startup','driver','spawn']
    pid=samples[2][2]
    assert all(p==pid for _,k,p,_,_ in samples if k in ['window','ready','launch_failed','exit'])
    if row.get('stage')=='launch':
        assert 'ready' not in phases and 'launch_failed' in phases
        if row.get('failure')=='window unavailable':
            assert 'exit' not in phases and dict(row['steps_us'])['launch']>=120000000
    else:
        n=phases.index('ready')
        _,k,_,detail,_=samples[n-1]
        assert k=='window' and f'PID(CARDINAL) = {pid} ' in detail
        assert 'UTF8_STRING) = "Order desk' in detail
    print('  ',[ (t-ts[2],k,v) for t,k,_,v,_ in samples if k in ['window','exit','ready','launch_failed','failed'] ])
    for field in ['mem','tmpKiB','shmKiB','oom']:
        values=[int(re.search(r' '+field+r'=\s*(-?\d+)',s[-1])[1]) for s in samples]
        print(field,min(values),max(values),end=' ')
    print()

for src in [orig,here]:
    counts=Counter()
    with tempfile.TemporaryDirectory() as tmp:
        for boot,s in enumerate((src/'slots.txt').read_text().splitlines(),1):
            slots=s.split()
            root=src/'results'
            dest,index,failed=oracle['extract'](root,boot,slots,Path(tmp))
            if src==here:
                traces=probes(root/f'boot{boot}/console')
                assert list(traces)==slots
            for key in slots:
                if key not in index:
                    counts['missing']+=1
                    print(boot,key,'missing')
                    continue
                row=index[key]
                downs,_=oracle['validate'](dest,key.split(':')[0],row)
                result='slot_failed' if key in failed else row.get('failure','complete')
                counts[result]+=1
                print(boot,key,result,dict(row['steps_us']).get('launch'),row.get('launch_checks'),len(downs))
                if src==here:
                    inspect(traces[key],row)
    print(src.name,dict(counts))

# Retrospective evidence checks for this archive only.
if '--archive' in sys.argv:
    old=here/'abandoned'
    abandoned=(old/'results/boot1/console').read_text().splitlines()
    assert [l.split()[1] for l in abandoned if l.startswith('SLOT_FAILED ')]==(old/'slots.txt').read_text().splitlines()[0].split()
    assert not any(l.startswith(('PROBE ','{','PNG ')) for l in abandoned)
    assert not (old/'results/boot2').exists()
    for boot in [1,2]:
        path=here/f'results/boot{boot}/console'
        traces=probes(path)
        for part in path.read_text().split('\nSLOT ')[1:]:
            key=part.splitlines()[0]
            row=json.loads(next(l for l in part.splitlines() if l.startswith('{')))
            samples=traces[key]
            timeout=row.get('failure')=='window unavailable'
            restart=part.count('Network service crashed or was terminated')
            assert restart==int(timeout)
            if timeout:
                pid=samples[2][2]
                titles=[v for _,k,_,v,_ in samples if k=='window' and '_NET_WM_NAME' in v]
                assert titles and all(f'PID(CARDINAL) = {pid} ' in v and '/orders.html"' in v for v in titles)
                assert not row.get('attempt') and not row['events']
                assert 'bind' not in dict(row['steps_us'])
            print(key,'restart messages',restart)
