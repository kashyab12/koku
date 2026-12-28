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

def verify(log):
    tests={}
    traces=[]
    for line in log.splitlines():
        if line.startswith('TEST '):
            _,name,rc,body=line.strip().split(' ',3)
            assert name not in tests, name
            tests[name]=(rc,body)
        if line.startswith('TRACE '):
            traces.append(line)
    assert set(tests)==set(positive)|set(negative)
    for name,reason in negative.items():
        rc,body=tests[name]
        assert rc=='2' and body.endswith('BLOCK '+reason), (name,body)
    assert tests['range'][1].startswith('selection=B2:C2 explicit=2 ')
    assert tests['wrong-row'][1].startswith('selection=C2 explicit=0 ')
    misses=[]
    panel=set()
    for name,cell in positive.items():
        trace=[t for t in traces if t.startswith('TRACE '+name+' ')]
        line,=[t for t in trace if ' panel Input line ' in t]
        assert line.endswith('defunct -')
        panel.add(line.split()[2])
        assert sum(' panel Cell ' in t for t in trace)==int(name=='editing')
        rc,body=tests[name]
        if rc=='2' and body=='BLOCK generation status=-3':
            misses.append(name)
            continue
        assert rc=='0' and body.startswith('OK :'),body
        sheet='Other' if name=='other' else 'Order'
        a=4 if name in ('idle','editing','other') else 7
        mode='editing buffer=7' if name=='editing' else 'idle'
        assert body.endswith(f' Sheet {sheet} selection={cell} explicit=0 |A1={a}() |B1={2*a}(A1*2) |C1=Count() |A2=198() |B2=204(A2+6) |C2=Count() |A3=N123ab() |B3=Keep() |C3=Fixed() focus={cell} mode={mode}'), body
    assert len(panel)==1
    return misses

if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'evidence/results'
    missing=0
    for run in ['cold','warm1','warm2','warm3']:
        failures=verify((root/run).read_text())
        missing+=len(failures)
        print(run,7-len(failures),'/7 observed, 19/19 blocked, stale',failures)
    print('Total',28-missing,'/28 observed, 76/76 blocked')
    sys.exit(int(missing>0))
