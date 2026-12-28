"""Offline controls. Corrupt copies in memory only."""
import ast
import copy
import tempfile
from pathlib import Path
import check


def reject(label,fn):
    try:
        fn()
    except AssertionError:
        print('PASS reject',label)
        return
    raise RuntimeError(label)


def functions(path):
    return {n.name:ast.dump(n) for n in ast.parse(path.read_text()).body
            if isinstance(n,ast.FunctionDef)}


def sources(fixture):
    left = functions(fixture/'local/desktop-matrix/tasks.py')
    right = functions(fixture/'local/cua/tasks.py')
    for name in ['chromium','orders','inspect','screen','browser_task','grab']:
        assert left[name]==right[name]
    print('PASS shared page, browser workflow and pixel oracle')


def negatives(dest,arm,row):
    assert row['passed']
    check.check(dest,arm,row)
    for field,value in [('active','memo'),('focused',False),('guard','bad'),
                        ('open',True),('range',[9,1,9]),('memo','memo'),('value','bad')]:
        bad = copy.deepcopy(row)
        bad['events'][-1][field]=value
        reject(arm+' final '+field,lambda:check.observe(bad))
    bad = copy.deepcopy(row)
    next(e for e in bad['events'] if e['event']=='keydown')['trusted']=False
    reject(arm+' untrusted',lambda:check.observe(bad))
    bad = copy.deepcopy(row)
    bad['audits'].pop()
    reject(arm+' missing audit',lambda:check.check(dest,arm,bad))
    bad = copy.deepcopy(row)
    bad['attempt'].append('Escape')
    reject(arm+' extra action',lambda:check.check(dest,arm,bad))
    if arm=='base':
        bad = copy.deepcopy(row)
        bad['reads']=[{},{}]
        reject('second renewal read',lambda:check.check(dest,arm,bad))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        tested = set()
        for boot,line in enumerate(check.slots(),1):
            dest,index,_ = check.extract(check.here/'results',boot,line,Path(tmp))
            for k,row in index.items():
                arm = k.split(':')[0]
                if arm not in tested and row['passed']:
                    negatives(dest,arm,row)
                    tested.add(arm)
        print('PASS controls on successful arms',sorted(tested))
        import subprocess
        import sys
        fixture = Path(tmp)/'fixture'
        subprocess.run([sys.executable,'-B',check.here/'stage.py',fixture,'1'],check=True)
        sources(fixture)
        frozen = Path(tmp)/'original'
        subprocess.run([sys.executable,'-B','local/chromium-renewal-workflow/stage.py',frozen,'1'],check=True)
        for path in frozen.rglob('*'):
            if path.is_file() and path.name not in ('session.sh','trials.sh'):
                assert path.read_bytes()==(fixture/path.relative_to(frozen)).read_bytes()
        print('PASS unchanged renewal files outside boot and schedule')
        for name in ['local/desktop-matrix/tasks.py','local/app-holdout/holdout.py','engine/client.py']:
            assert (Path(tmp)/'dialog'/name).read_bytes()==(fixture/'local/cua'/Path(name).name).read_bytes()
        print('PASS unchanged CUA runner files')
