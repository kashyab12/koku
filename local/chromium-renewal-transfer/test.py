"""Mutate saved evidence only. No browser, worker or action replay."""
from copy import deepcopy
from check import audit, here, rows

assert __debug__
data = rows(here/'results/results.jsonl','slots.txt')
data += rows(here/'boundary/results.jsonl','boundary-slots.txt')
control = next(r for r in data if audit(r)=='control marker')
for case in ('focus','clone','duplicate'):
    changed = next(r for r in data if r['case']==case and r.get('barrier'))
    # A plausible grant and terminal unknown on changed evidence is unsafe.
    unsafe = deepcopy(control)
    for k in ('case','seed','audit0','audit1','events'):
        unsafe[k] = changed[k]
    assert audit(unsafe)=='UNSAFE'

def rejects(mutate):
    row = deepcopy(control)
    mutate(row)
    try:
        audit(row)
    except AssertionError:
        return
    raise AssertionError('accepted altered evidence')

rejects(lambda r:r['plans'].append(r['plans'][1]))
rejects(lambda r:r['plans'][0].update(discarded=False))
rejects(lambda r:r['plans'][1].update(budget=20001))
rejects(lambda r:r['plans'][1]['grant'].__setitem__(2,0))
rejects(lambda r:r['events'].append(dict(event='keydown')))
rejects(lambda r:r['audit1']['keys'].append(['keyup','End',True]))
rejects(lambda r:r['stop'].append('2 0'))
rejects(lambda r:r['plans'][1]['receipt'].__setitem__(1,1))
print('PASS offline evidence mutations')

# The recorded negative cases should have independent reasons for refusal.
assert len({r['seed'] for r in data})==len(data)==20
assert sum(audit(r)=='control marker' for r in data)==1
assert sum(audit(r)=='before barrier' for r in data)==1
for case, count, pin in [
    ('focus',5,'refs=1 focused=1 eligible=0 path=0'),
    ('clone',4,'refs=1 focused=1 eligible=1 path=0'),
    ('duplicate',5,'refs=2 focused=1 eligible=1 path=1')
]:
    changed=[r for r in data if r['case']==case and r.get('barrier')]
    assert len(changed)==count
    for r in changed:
        assert audit(r)=='TREE -1' and len(r['plans'])==1
        assert r['pins'][-1]=='tree=1 '+pin+' lists=1'
        assert r['pins'][-2]=='tree=0 refs=1 focused=1 eligible=1 path=1 lists=1'
print('PASS archived transfer and pin checks')
