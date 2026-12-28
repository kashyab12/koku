"""Mutate only saved evidence. No live probes or retries."""
from pathlib import Path
from check import verify, runs, arms
import re

root=Path(__file__).parent/'results'
for group in (root,root/'solo'):
    for run in runs:
        for arm in arms:
            verify((group/run).read_text(),arm)

def reject(log):
    try:
        verify(log,'session')
    except AssertionError:
        return
    raise AssertionError('corruption accepted')

s=(root/'warm1').read_text()
for before,after in [('B1=14(A1*2)','B1=14(A2*2)'),('buffer=7','buffer=4'),
                     ('focus=C1','focus=C2'),('Sheet Other','Sheet Order'),
                     ('BLOCK MissingProperty','OK idle'),('TEST session stale','TEST session missing'),
                     ('explicit=2','explicit=0'),('BLOCK ambiguous focus','OK idle'),
                     ('BLOCK changed snapshot','OK'),('BLOCK document identity','OK')]:
    assert before in s
    reject(s.replace(before,after))
line=next(l for l in s.splitlines() if l.startswith('TEST session editing OK'))
a,b,c=map(int,re.search(r'gen=(\d+),(\d+),(\d+)',line).groups())
assert a<b==c
for changed in ['',line.replace('cached=0','cached=1'),
                line.replace(f'gen={a},{b},{c}',f'gen={a},{b},{c+1}'),
                line.replace('phase=final','phase=first')]:
    reject(s.replace(line,changed))
print('16 reader logs and 14 corruptions checked')
