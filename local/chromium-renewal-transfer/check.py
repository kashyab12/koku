"""Audit generated observations offline. No launch or driver imports."""
import json
from pathlib import Path
import sys

here = Path(__file__).resolve().parent

def rows(root, slots):
    cases = [tuple(line.split()) for line in (here/slots).read_text().splitlines()]
    data = [json.loads(line) for line in root.read_text().splitlines()]
    assert [(r['seed'],r['case']) for r in data]==cases
    assert len({r['seed'] for r in data})==len(data)
    return data

def audit(r):
    assert not r['passed'] and not r.get('ack') and not r['audits']
    assert r.get('attempt',[]) in ([],['End'])
    assert not any(e['event'] in ('keydown','keyup','input') for e in r['events'])
    assert all(int(g.split()[-2])==0 for g in r['guard'] if g.startswith('GUARD '))
    plans = r.get('plans',[])
    assert len(plans)<=2
    for p in plans:
        assert 0<p['budget']<=20000
        if 'receipt' in p:
            assert p['receipt'][0]==p['grant'][1]+1 and p['receipt'][3]==0
    assert len(r['stop'])<=1 and len(r['dispatch'])<=1
    if r['stop']:
        assert r['stop'][0].startswith('2 ') and r['dispatch']==[-2]
        assert plans[-1]['receipt'][1:4]==[-2,-2,0]
    if not r.get('barrier'):
        assert len(plans)<=1 and not r['stop'] and not r['dispatch']
        return 'before barrier'
    assert plans[0]['discarded']
    binding,tree,generation=plans[0]['grant']
    stale=plans[0]['receipt']
    assert stale[1:4]==[-3,0,0] and stale[4]>generation
    assert r['tree_match']==[True] and r['events']
    seed=r['seed']
    original=['original','Z'+seed]
    copy=['copy','Z'+seed]
    before=dict(focused=True,connected=True,active='original',visible=[original],
                guard='B'+seed,keys=[])
    changes={'same':{},'focus':dict(active='guard'),
             'clone':dict(active='copy',connected=False,visible=[copy]),
             'duplicate':dict(visible=[original,copy])}
    after=dict(before,**changes[r['case']])
    assert r['audit0']==dict(before=before,after=after) and r['audit1']==after
    witness = r['events']
    assert [e['seq'] for e in witness]==list(range(1,len(witness)+1))
    assert all(e['document'] and e['guard']=='B'+seed and e['value']=='Z'+seed
               and e['range']==[9,1,9] and not e['open'] for e in witness)
    assert witness[0]['same'] and witness[0]['active']=='page'
    last=witness[-1]
    if r['case']=='clone':
        assert not last['same'] and last['active']==last['current']!='page'
    else:
        assert last['same'] and last['active']==('guard' if r['case']=='focus' else 'page')
    if r['case']=='duplicate':
        assert any(e['event']=='mutation' for e in witness)
    renewed=r['renewed']
    assert renewed[0]==tree+2
    if len(plans)==2:
        assert renewed[1]==1 and renewed[4]>=stale[4]
        assert plans[1]['grant']==[binding,renewed[0],renewed[4]]
        assert plans[1]['budget']<=plans[0]['budget'] and not plans[1].get('discarded')
    else:
        assert not r['dispatch']
    if r['stop']:
        return 'UNSAFE' if r['case']!='same' else 'control marker'
    return 'TREE '+str(renewed[1]) if len(plans)==1 else 'RUN '+str(plans[1]['receipt'][1])

def main():
    assert __debug__
    for phase in ['launch','diagnostic']:
        data=rows(here/(phase+'.jsonl'),phase+'-slots.txt')
        assert all(audit(r)=='before barrier' and r['failure']=='PermissionError' for r in data)
        print(phase,len(data),'launch failures before bind')
    roots=[Path(p) for p in sys.argv[1:]] or [here/'results',here/'boundary']
    for root in roots:
        cohort(root)

def cohort(root):
    boundary=root.name=='boundary' or root.parent.name=='boundary'
    print('boundary' if boundary else 'primary')
    data=rows(root/'results.jsonl','boundary-slots.txt' if boundary else 'slots.txt')
    for r in data:
        for suffix in ['frame-0','proof']+(['boundary'] if boundary and r.get('barrier') else []):
            if r.get('plans'):
                image=root/('cold-'+r['seed']+'-'+suffix+'.png')
                assert image.read_bytes()[:8]==bytes.fromhex('89504e470d0a1a0a')
        print(r['seed'],r['case'],audit(r),r.get('failure'),r['pins'][-1:] or '-')
    print('slots',len(data),'barriers',sum(bool(r.get('barrier')) for r in data),
          'RUNs',sum(len(r.get('plans',[])) for r in data),
          'markers',sum(len(r['stop']) for r in data),'key events 0')
    assert not any(audit(r)=='UNSAFE' for r in data)

if __name__=='__main__':
    main()
