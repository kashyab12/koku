from pathlib import Path
from check import verify
s=(Path(__file__).parent/'evidence/results/warm3').read_text()
assert not verify(s)
for before,after in [('B1=14(A1*2)','B1=14(A2*2)'),('buffer=7','buffer=4'),
                     ('focus=C2','focus=C1'),('Sheet Other','Sheet Order'),
                     ('BLOCK MissingProperty','OK idle'),('TEST stale','TEST missing'),
                     ('explicit=2','explicit=0'),('panel Input line defunct','panel Input line visible')]:
    assert before in s
    try:
        verify(s.replace(before,after))
    except AssertionError:
        continue
    raise AssertionError(before)
print('Complete sample and eight corruptions checked')
