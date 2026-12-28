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

for src in [here]:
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

import base64,gzip,datetime
for boot,line in enumerate((here/'slots.txt').read_text().splitlines(),1):
    log=here/f'results/boot{boot}/console'
    traces=probes(log)
    for part in log.read_text().split('\nSLOT ')[1:]:
        slot=part.splitlines()[0]
        print(slot)
        entries=traces[slot]
        if not any(k=='spawn' for _,k,*_ in entries):
            continue
        spawn=next(s for s in entries if s[1]=='spawn')
        epoch=int(re.search('epoch_us=([0-9]+)',spawn[-1])[1])
        start=datetime.datetime.fromtimestamp(epoch/1e6,datetime.UTC)
        for s in part.splitlines():
            if s.startswith('ROLE '):
                print(int(s.split()[1])-spawn[0],*s.split()[2:5])
            if s.startswith('TRACE '):
                print(s)
        if '\nLOG_GZIP\n' not in part:
            print('No log')
            continue
        payload=part.split('\nLOG_GZIP\n')[1].split('\nENDLOG')[0]
        raw=gzip.decompress(base64.b64decode(''.join(payload.split()),validate=True))
        if len(sys.argv)>1 and sys.argv[1]!='--archive':
            with (Path(sys.argv[1])/(slot.replace(':','-')+'.log')).open('xb') as f:
                f.write(raw)
        row=json.loads(next(s for s in part.splitlines() if s.startswith('{')))
        roles={}
        for s in part.splitlines():
            if s.startswith("ROLE ") and " seen " in s:
                role=s.split()[4].split('=')[-1]
                if role in ('network.mojom.NetworkService','storage.mojom.StorageService','renderer'):
                    roles[int(s.split()[3])]=role
        stops=[]
        events=[]
        renderers=set()
        files=[]
        contexts=[]
        restart=[]
        for s in raw.decode(errors='replace').splitlines():
            m=re.match(r'\[(\d+):\d+:(\d+/\d+\.\d+):',s)
            if not m:
                continue
            pid=int(m[1])
            stamp=datetime.datetime.strptime(str(start.year)+m[2],'%Y%m%d/%H%M%S.%f').replace(tzinfo=datetime.UTC)
            ms=round((stamp-start).total_seconds()*1000)
            if 'FW1_' in s and 'INFO:CONSOLE:' in s:
                encoded=s.split('FW1_')[1].split('"')[0]
                e=json.loads(base64.b64decode(encoded+'==='))
                events.append(e)
                print(ms,'DOM',e['seq'],e['event'])
                continue
            if 'Terminating current process after 15 seconds with no connection' in s:
                stops.append(roles.get(pid))
            elif 'sandbox for process type: renderer' in s:
                renderers.add(pid)
            elif 'FileURLLoader::Start:' in s and 'orders.html' in s:
                files.append(ms)
            elif 'Created context:' in s:
                contexts.append(pid)
            elif 'Network service crashed or was terminated' in s:
                restart.append(ms)
            elif 'URL to scan:' not in s and 'FATAL:' not in s:
                continue
            print(ms,roles.get(pid,'-'),s[:420])
        assert events==row['events']
        if '--archive' in sys.argv:
            assert len(files)==1 and len(renderers)==2
            assert all(roles.get(pid)=='renderer' for pid in renderers)
            assert row['stage'] not in ('startup','bind')
            if row.get('failure')=='window unavailable':
                assert sorted(stops)==['network.mojom.NetworkService','storage.mojom.StorageService']
                assert len(restart)==1 and not contexts and not events
                assert not row.get('attempt') and 'bind' not in dict(row['steps_us'])
                assert all(list(roles.values()).count(role)==2 for role in stops)
                titles=[v for _,k,_,v,_ in entries if k=='window' and '_NET_WM_NAME' in v]
                assert titles and all(f'PID(CARDINAL) = {spawn[2]} ' in v and '/orders.html"' in v for v in titles)
            else:
                assert not stops and not restart and contexts and set(contexts)<=renderers
                assert [e['event'] for e in events[:2]]==['start','pageshow']
