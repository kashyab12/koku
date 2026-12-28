"""Offline only. No access from the approval path."""
import contextlib
import importlib.util
import io
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location('guard','local/chromium-end-guard/check.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
from audit import stable, witnessed

def audit(root,r,candidate):
    trace = list(guard.guards(r,True))
    plans = r.get('plans',[])
    attempts = r.get('attempt',[])
    assert len(plans)<=2 and (candidate or not plans)
    clean = dict(r)
    skipped = 0
    for index,p in enumerate(plans):
        binding,tree,gen = p['grant']
        request,status,cause,verified,latest = p['receipt']
        assert request==tree+1 and 0<binding<tree and gen>0 and 0<p['budget']<=20000
        assert attempts[0]=='End'
        if index:
            assert skipped==1 and binding==plans[0]['grant'][0]
            assert tree==plans[0]['receipt'][0]+1 and gen>=plans[0]['receipt'][4]
            assert p['budget']<=plans[0]['budget']
        if p.get('discarded'):
            assert not index and (status,cause,verified)==(-3,0,0) and latest>gen
            requested,focus,entry,compared,depth,phase,failed,emits,events=trace[0]
            assert requested==gen and focus>=gen and depth and phase=='renew'
            assert entry==compared==emits==0 and failed=='-'
            assert events and events[-1][0]<=latest
            skipped=1
            # Upstream auditor indexes logical keys. Remove exactly the
            # independently checked discarded plan from its view only.
            clean['guard']=r['guard'][1+2*len(events):]
            assert list(guard.guards(clean,True))==trace[1:]
        elif status==1:
            assert (cause,verified)==(0,1) and r['ack'][0]=='End'
        else:
            assert not r['passed'] and len(attempts)==1
    with contextlib.redirect_stdout(io.StringIO()):
        guard.check(root,clean,True)
    downs=[e['key'] for e in r['events'] if e['event']=='keydown']
    assert all(stable(e,r['seed']) and e['seq']==i and e['event']!='pagehide'
               for i,e in enumerate(r['events'],1))
    assert downs.count('End')<=1 and (not r['passed'] or witnessed(r))
    if candidate and r['passed']:
        assert len(plans)==1+skipped
    sends=sum(t[2]!=0 for t in trace)
    assert sends==len(r['dispatch'])
    emits=sum(t[7] for t in trace)
    assert emits==2*len(downs)
    end_runs=len(plans) if candidate else int(bool(attempts))
    runs=end_runs+len(attempts[1:])
    stops=sum(t[5]=='renew' and t[2]==t[7]==0 for t in trace)
    if len(plans)==2 and plans[-1]['receipt'][1]==-3:
        assert not downs and not sends
    if r.get('failure','').startswith('RUN unknown'):
        assert len(plans)==1 and downs==['End'] and r['after_failure']==['initial','intact','closed']
    result=[int(r['passed']),end_runs,stops,skipped,runs,sends,emits,len(downs),len(r['audits'])]
    print(r['seed'],*result,r.get('failure','complete'),r['exits'])
    return result

if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'results'
    print('seed complete End_RUNs renew_stops proofs_used RUNs send_entries X_requests trusted_down audited_keys outcome exits')
    for arm in ['baseline','candidate']:
        rows=guard.load(root/arm)
        assert [r['seed'] for r in rows]==('4612 7531 8124 2649'+(' 5147 6593' if arm=='candidate' else '')).split()
        for label,group in [(arm,rows[:4]),('synthetic',rows[4:])]:
            if group:
                totals=list(map(sum,zip(*(audit(root/arm,r,arm=='candidate') for r in group))))
                print(label,*totals)
