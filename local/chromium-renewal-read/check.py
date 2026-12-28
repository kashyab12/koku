"""Audit the declared cohort offline, including pre-barrier failures."""
import json
from pathlib import Path
import sys

here=Path(__file__).resolve().parent
def audit(r):
    seed,mode,case=r['seed'],r['mode'],r['case']
    late=case.startswith('late')
    assert not r['passed'] and not r.get('ack') and not r['audits']
    assert r.get('attempt',[]) in ([],['End'])
    assert not any(e['event'] in ('keydown','keyup','input') for e in r['events'])
    assert all(int(g.split()[-2])==0 for g in r['guard'] if g.startswith('GUARD '))
    plans=r.get('plans',[])
    reads=r.get('reads',[])
    assert len(plans)<=2 and len(reads)<=2
    for p in plans:
        assert 0<p['budget']<=20000
        if 'receipt' in p:
            assert p['receipt'][0]==p['grant'][1]+1 and p['receipt'][3]==0
    assert len(r['stop'])<=1 and len(r['dispatch'])<=1
    if r['stop']:
        assert case=='same' and len(plans)==2 and r['stop']==['2 115']
        assert r['dispatch']==[-2] and plans[-1]['receipt'][1:4]==[-2,-2,0]
    if not r.get('barrier'):
        assert len(plans)<=1 and not reads and not r['stop'] and not r['dispatch']
        return 'before barrier'
    assert plans[0]['discarded'] and r['tree_match']==[True]
    binding,tree,generation=plans[0]['grant']
    discard=plans[0]['receipt']
    assert discard[1:4]==[-3,0,0] and discard[4]>generation
    prev=discard
    for i,read in enumerate(reads):
        assert 0<read['budget']<=5000
        receipt=read['receipt']
        assert receipt[0]==prev[0]+1 and receipt[2:4]==[0,0]
        if i:
            request,owner,floor,start,end=r['drift']
            assert mode=='extra' and prev[1]==-3 and floor<=start<end
            assert [request,owner,floor,end]==[prev[0],binding,discard[4],prev[4]]
            assert r['tree_bytes'][-2]==0
        prev=receipt
    assert bool(r.get('between'))==(len(reads)==2)
    assert not r['forced'] or (late and r['forced']==1)
    original=['original','Z'+seed]
    copy=['copy','Z'+seed]
    before=dict(focused=True,connected=True,active='original',visible=[original],
                guard='B'+seed,keys=[])
    kind=case.removeprefix('late') if not late or r.get('between') else 'same'
    changes={'same':{},'focus':dict(active='guard'),
             'clone':dict(active='copy',connected=False,visible=[copy]),
             'duplicate':dict(visible=[original,copy])}
    after=dict(before,**changes[kind])
    assert r['audit0']==dict(before=before,after=before if late else after)
    if r.get('between'):
        assert r['audit2']==dict(before=before,after=after)
    assert r['audit1']==after
    events=r['events']
    assert [e['seq'] for e in events]==list(range(1,len(events)+1))
    assert all(e['document'] and e['guard']=='B'+seed and e['value']=='Z'+seed
               and e['range']==[9,1,9] and not e['open'] for e in events)
    assert events[0]['same'] and events[0]['active']=='page'
    last=events[-1]
    if kind=='clone':
        assert not last['same'] and last['active']==last['current']!='page'
    else:
        assert last['same'] and last['active']==('guard' if kind=='focus' else 'page')
    if kind=='duplicate':
        assert any(e['event']=='mutation' for e in events)
    if len(plans)==2:
        assert case=='same' and reads and prev[1]==1 and prev[4]>=discard[4]
        assert plans[1]['grant']==[binding,prev[0],prev[4]]
        assert plans[1]['budget']<=plans[0]['budget'] and not plans[1].get('discarded')
    else:
        assert not r['dispatch']
    if kind!='same':
        assert prev[1]==-1 and len(reads)==1+int(late)
        assert {'clone':'eligible=1 path=0','focus':'eligible=0','duplicate':'refs=2'}[kind] in r['pins'][-1]
    return 'marker' if r['stop'] else 'RUN '+str(plans[1]['receipt'][1]) if len(plans)==2 else 'TREE '+str(prev[1])

if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]) if sys.argv[1:] else here/'results'
    rows=[json.loads(line) for line in (root/'results.jsonl').read_text().splitlines()]
    assert [[r['seed'],r['mode'],r['case']] for r in rows]==[s.split() for s in (here/'slots.txt').read_text().splitlines()]
    for r in rows:
        suffixes=['frame-0','proof'] if r.get('plans') else []
        if r.get('barrier'): suffixes.append('boundary')
        if r.get('between'): suffixes.append('between')
        for suffix in suffixes:
            assert (root/f"{r['mode']}-{r['seed']}-{suffix}.png").read_bytes().startswith(b'\x89PNG')
        print(r['seed'],r['mode'],r['case'],[x['receipt'][1] for x in r.get('reads',[])],audit(r),r.get('failure'))
    for mode in ('base','extra'):
        subset=[r for r in rows if r['mode']==mode and r['case']=='same']
        print(mode,len(subset),'unchanged',sum(bool(r['stop']) for r in subset),'markers')
    print(len(rows),'slots',sum(bool(r.get('between')) for r in rows),'between',sum(len(r.get('plans',[])) for r in rows),'RUNs, zero key events, zero task successes')
