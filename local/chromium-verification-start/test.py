"""Offline staging invariants and corruptions of successful observations."""
import copy
import subprocess
import sys
import tempfile
from pathlib import Path
import check

here=check.here
def stage(script,out):
    subprocess.run([sys.executable,'-B',script,out,'1'],check=True)

def sources(tmp):
    original=tmp/'original'
    fixture=tmp/'fixture'
    stage('local/chromium-renewal-workflow/stage.py',original)
    stage(here/'stage.py',fixture)
    for p in original.rglob('*'):
        if not p.is_file(): continue
        name=str(p.relative_to(original))
        if name in ['local/chromium-matrix/'+s+'.sh' for s in ('session','init','trials')]:
            continue
        data=(fixture/name).read_bytes()
        if name=='local/app-holdout/holdout.py':
            data=data.replace(b'Worker("./"+os.environ["MODE"]+"/worker",',b'Worker("./out/worker",')
        if name=='local/desktop-matrix/tasks.py':
            data=b''.join(l for l in data.splitlines(True) if not l.startswith(b'    row["wake"] ='))
        assert data==p.read_bytes(),name
    src=fixture/'engine/worker.cpp'
    event=fixture/'engine/event.cpp'
    diff=subprocess.run(['diff','-u','-L','engine/worker.cpp','-L','engine/event.cpp',src,event],capture_output=True)
    assert diff.returncode==1 and diff.stdout==(here/'worker.patch').read_bytes()
    assert (fixture/'engine/test.inc').read_text()==event.read_text().split('int32_t execute(')[0]+'}'
    print('PASS base, page, oracle, native files, candidate patch and control source')

def negative(dest,row,name,change):
    bad=copy.deepcopy(row)
    change(bad)
    try:
        check.validate(dest,bad)
    except AssertionError:
        print('PASS reject',row['mode'],name)
        return
    raise RuntimeError(name)

with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    sources(tmp)
    line=(here/'slots.txt').read_text().splitlines()[0].split()
    dest,index,_=check.extract(here/'results',1,line,tmp)
    for mode in ('base','event'):
        row=next(r for r in index.values() if r['mode']==mode and r['passed'])
        folder=dest/mode
        check.validate(folder,row)
        for name,change in [
            ('missing audit',lambda r:r['audits'].pop()),
            ('duplicate send',lambda r:r['dispatch'].append(1)),
            ('guard corruption',lambda r:r['events'][-1].update(guard='bad')),
            ('lost focus',lambda r:r['events'][-1].update(focused=False)),
            ('untrusted',lambda r:next(e for e in r['events'] if e['event']=='keydown').update(trusted=False)),
            ('second read',lambda r:r.update(reads=[{},{}])),
            ('wrong wake count',lambda r:r.update(wake=[] if mode=='event' else ['4 1 6']))]:
            negative(folder,row,name,change)
        if mode=='event':
            floor=int(row['wake'][0].split()[0])
            negative(folder,row,'dispatch alone',lambda r:r.update(wake=[f'{floor} 1 {floor}']))
            negative(folder,row,'incorrect floor',lambda r:r.update(wake=['1 1 6']))
