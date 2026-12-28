"""Run offline from the pinned driver root with Pillow."""
import importlib.util
from pathlib import Path
import sys

base = Path('local/chromium-bind-reliability/check.py')
spec = importlib.util.spec_from_file_location('binding',base)
binding = importlib.util.module_from_spec(spec)
spec.loader.exec_module(binding)
from audit import KEYS, witnessed, load

plans = {'first':'3467 6218 3705 5826', 'detail':'4612 7531 8124 2649'}


def guards(row, detail):
    entries = iter(row['guard'])
    for line in entries:
        tag, request, focus, entry, compared, depth, phase, failure, emits, count = line.split()
        assert tag=='GUARD'
        request, focus, entry, compared, depth, emits, count = map(
            int,(request,focus,entry,compared,depth,emits,count))
        changes = []
        for _ in range(min(count,16)):
            tag, gen, when, signal, name, flag, distance = next(entries).split()
            assert tag=='CHANGE' and -1<=int(distance)<depth
            assert int(gen)>request
            source = ''
            if detail:
                source = next(entries)
                assert source.startswith('SOURCE ') and len(source.split())==6
            changes.append((int(gen),when,signal,name,int(flag),int(distance),source))
        yield request, focus, entry, compared, depth, phase, failure, emits, changes


def check(root,row,detail):
    assert row['arm']=='cold' and row['app']=='chromium'
    binding.check(root,row)
    traces = list(guards(row,detail))
    downs = [e for e in row['events'] if e['event']=='keydown']
    sent_count=len(row['dispatch'])
    assert sent_count <= len(traces) <= len(row.get('attempt',[]))
    if len(traces)>sent_count:
        assert detail and len(traces)==sent_count+1 and not row['passed']
        assert traces[-1][2]==traces[-1][7]==0
    assert len(downs)<=sent_count
    for i,e in enumerate(downs):
        seed=row['seed']
        assert e['trusted'] and e['focused'] and e['active']==e['source']==('page' if i<3 else 'memo')
        assert e['range']==([9,99992,100000] if i else [9,1,9])
        assert e['value']==(['Z'+seed,'A'+seed]+['xA'+seed]*3)[i]
    for i,(request,focus,entry,compared,depth,phase,failure,emits,changes) in enumerate(traces):
        assert request
        if i>=sent_count:
            print(' ',KEYS[i],'stopped before send',phase,changes)
            continue
        assert depth and focus>=request
        sent=row['dispatch'][i]
        print(' ',KEYS[i],request,focus,entry,compared,depth,phase,failure,emits,
              [c for c in changes if c[1]!='verify'])
        if sent==1:
            assert emits==2 and failure=='-' and request==focus==entry==compared
        if sent==-3:
            assert emits==0 and failure=='generation' and compared>request
            assert len(downs)==i and row['exits'][-1]==151 and i==len(row['attempt'])-1
            assert changes and changes[0][0]==request+1 and changes[0][1]!='verify'
        if i<len(downs):
            assert emits>0
    if row['passed']:
        assert witnessed(row) and len(traces)==5
    if row.get('failure','').startswith('RUN unknown'):
        assert len(row.get('ack',[]))+1==len(row['attempt'])
        assert not row['passed']


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'results'
    for name,plan in plans.items():
        rows=load(root/name)
        assert [r['seed'] for r in rows]==plan.split()
        for row in rows:
            check(root/name,row,name=='detail')
