"""Offline assertions only. Never consumed by the observer or fixture."""
from pathlib import Path
import sys

positive = dict(idle='A1',editing='A1',commit='B1',first='C1',second='C2',home='A1',other='A1')
negative = {f'invalid{i}':'invalid or unsupported address' for i in range(9)}
negative.update(defunct='injected defunct status=-1',duplicate='ambiguous focus',
                stale='generation status=-3',missing='MissingProperty',
                interleave='interleaved generation status=-3',range='selection',
                dialog='bind status=-1')
negative.update({'wrong-uri':'document','wrong-row':'selection','wrong-sheet':'sheet'})

import re
negative.update({'no-sheet':'explicit sheet','replacement':'document identity','mismatch':'changed snapshot'})
runs=['cold','warm1','warm2','warm3']
arms=['session','fresh']

def verify(log,arm):
    tests={}
    last=None
    identity=None
    for line in log.splitlines():
        if not line.startswith('TEST '+arm+' '): continue
        _,_,name,body=line.split(' ',3)
        assert name not in tests
        body,sep,meta=body.partition(' ; ')
        if not sep:
            assert arm=='fresh' and name=='dialog' and body=='BLOCK bind status=-1'
            tests[name]=('blocked',0,0)
            continue
        rc,phase,gen,cached,us=re.fullmatch(r'rc=(\d) phase=(\w+) gen=([\d,]+) cached=(\d) us=(\d+)',meta).groups()
        prev,start,end=map(int,gen.split(','))
        assert prev<=start<=end
        if arm=='session':
            assert prev>=1 and (last is None or prev==last)
            last=end
        else:
            assert prev>=1 and cached=='0'
        if start!=prev: assert cached=='0'
        if name in negative:
            reason=negative[name]
            if name=='dialog': reason='foreground status=-1'
            assert rc=='2' and body.endswith('BLOCK '+reason),(name,body)
            if name=='interleave': assert end>start
            if name=='range': assert body.startswith('selection=B2:C2 explicit=2 ')
            if name=='wrong-row': assert body.startswith('selection=C2 explicit=0 ')
            result='blocked'
        elif rc=='2':
            assert body in ('BLOCK generation status=-3','BLOCK final guard status=-3','BLOCK foreground status=-3'),(name,body)
            result='stale'
        else:
            assert rc=='0' and phase=='final' and start==end and int(us)<5000000
            assert body.startswith('OK :')
            binding=body.split()[1:4]
            if identity is None: identity=binding
            assert identity==binding
            sheet='Other' if name=='other' else 'Order'
            cell='A1' if name=='same' else positive[name]
            a=4 if name in ('idle','editing','other','same') else 7
            mode='editing buffer=7' if name=='editing' else 'idle'
            assert body.endswith(f' Sheet {sheet} selection={cell} explicit=0 |A1={a}() |B1={2*a}(A1*2) |C1=Count() |A2=198() |B2=204(A2+6) |C2=Count() |A3=N123ab() |B3=Keep() |C3=Fixed() focus={cell} mode={mode}'), body
            result='ok'
        tests[name]=(result,start-(prev if arm=="session" and len(tests)>0 else 1),end-start)
    assert set(tests)==set(positive)|set(negative)|{'same'}
    return tests

if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'results'
    missing=0
    for arm in arms:
        series=[verify((root/run).read_text(),arm) for run in runs]
        print(arm,'stage, ok/4, requests with pre-read increments, with in-read increments, outcomes')
        for stage in [*positive,'same','interleave','dialog']:
            rows=[r[stage] for r in series]
            print(stage,sum(r[0]=='ok' for r in rows),sum(r[1]>0 for r in rows),sum(r[2]>0 for r in rows),*[r[0] for r in rows])
        hits=sum(r[n][0]=='ok' for r in series for n in positive)
        print(arm,hits,'/28 observed,',4*len(negative),'expected blocks')
        missing+=32-hits-sum(r['same'][0]=='ok' for r in series)
    sys.exit(int(missing>0))
