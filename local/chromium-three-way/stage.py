"""Combine the original stagers. Only packaging and slot routing differ."""
import hashlib
import itertools
import subprocess
import sys
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
arms = ('event','base','cua')
matrix = Path('local/chromium-matrix')


def schedule():
    lines = [s.split() for s in (here/'slots.txt').read_text().splitlines()]
    assert len(lines)==4
    seen,orders = set(),Counter()
    for line in lines:
        assert len(line)==9
        for i in range(3):
            assert {slot.split(':')[0] for slot in line[i::3]}==set(arms)
        for i in range(0,9,3):
            order,seeds = zip(*(slot.split(':') for slot in line[i:i+3]))
            assert len(set(seeds))==1 and seeds[0] not in seen
            seen.add(seeds[0])
            orders[order]+=1
    assert orders==Counter({order:2 for order in itertools.permutations(arms)})
    return lines


def files(folder):
    return {p.relative_to(folder):p.read_bytes() for p in folder.rglob('*') if p.is_file()}


def stage(out,boot):
    assert __debug__ and 1<=boot<=4
    line = schedule()[boot-1]
    pair = out.parent/'paired'
    for kind,d in [('verification-start',out),('paired-holdout',pair)]:
        subprocess.run([sys.executable,'-B',f'local/chromium-{kind}/stage.py',d,str(1+(boot-1)%2)],check=True)
    event,paired = files(out),files(pair)
    assert event.keys()-paired.keys()==set(map(Path,['controls.cpp','engine/event.cpp','engine/test.inc']))
    assert paired.keys()-event.keys()=={Path('local/cua')/n for n in ['tasks.py','client.py','holdout.py']}
    different = {p for p in event.keys() & paired.keys() if event[p]!=paired[p]}
    assert different=={matrix/n for n in ['init.sh','session.sh','trials.sh']} | {
        Path('local/app-holdout/holdout.py'),Path('local/desktop-matrix/tasks.py')}
    for p in paired.keys()-event.keys():
        (out/p).parent.mkdir(exist_ok=True)
        (out/p).write_bytes(paired[p])
    session,trials = matrix/'session.sh',matrix/'trials.sh'
    s = paired[session]
    block = s[s.index(b'sha256sum'):s.index(b'for name in driver')]
    (out/session).write_bytes(event[session].replace(b'for name in driver',block+b'for name in driver'))
    t = paired[trials].splitlines(keepends=True)
    assert t[5].startswith(b'for pair in ')
    t[5] = ('for pair in '+' '.join(line)+'; do\n').encode()
    (out/trials).write_bytes(b''.join(t).replace(b'base) arm=cold',b'base|event) arm=cold'))
    final = files(out)
    assert final.keys()==event.keys()|paired.keys()
    assert final[session].replace(block,b'')==event[session]
    assert final[trials].replace(b'base|event)',b'base)').splitlines()[6:]==paired[trials].splitlines()[6:]
    for p,b in sorted(final.items()):
        origin = 'combined' if p in (session,trials) else 'event' if p in event else 'paired'
        if origin!='combined':
            assert b==(event if origin=='event' else paired)[p]
        print(hashlib.sha256(b).hexdigest(),origin,p)


if __name__=='__main__':
    stage(Path(sys.argv[1]),int(sys.argv[2]))
