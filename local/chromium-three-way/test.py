"""Restage offline and compare with launch manifests, then damage evidence in memory."""
import ast
import copy
import subprocess
import sys
import tempfile
from pathlib import Path
import check

assert __debug__
here = check.here
root = Path(sys.argv[1]) if len(sys.argv)>1 else here/'results'


def functions(path):
    return {n.name:ast.dump(n) for n in ast.parse(path.read_text()).body
            if isinstance(n,ast.FunctionDef)}


def sources(fixture):
    left = functions(fixture/'local/desktop-matrix/tasks.py')
    right = functions(fixture/'local/cua/tasks.py')
    for name in ['chromium','orders','inspect','screen','browser_task','grab']:
        assert left[name]==right[name]
    print('PASS shared page, browser workflow and pixel oracle')


def reject(mode,dest,row,label,mutate):
    bad = copy.deepcopy(row)
    mutate(bad)
    try:
        check.validate(dest,mode,bad)
    except AssertionError:
        print('PASS reject',mode,label)
        return
    raise AssertionError(label)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    verified = set()
    for boot,line in enumerate(check.schedule(),1):
        d = tmp/f'stage{boot}'
        d.mkdir()
        out = d/'fixture'
        data = subprocess.check_output([sys.executable,'-B',here/'stage.py',out,str(boot)])
        assert data==(root/f'boot{boot}/stage.txt').read_bytes()
        sources(out)
        m = Path('local/chromium-matrix')
        assert (out/m/'init.sh').read_bytes().count(b'./controls')==1
        s = (out/m/'session.sh').read_text()
        assert '-nic none' in s and '-display none' in s
        assert s.count('sha256sum -c')==1 and 'cua-driver 0.86.1-nightly.20261225.51723782266' in s
        t = (out/m/'trials.sh').read_text()
        assert t.splitlines()[5]=='for pair in '+' '.join(line)+'; do'
        assert 'base|event) arm=cold; runner=desktop-matrix' in t and 'cua) arm=cua; runner=cua' in t
        print('PASS staged hashes and routing',boot)
        if verified==set(check.arms):
            continue
        dest,index,_ = check.extract(root,boot,line,tmp)
        for mode in check.arms:
            if mode in verified:
                continue
            r = next((v for k,v in index.items() if k.startswith(mode+':') and v['passed']),None)
            if r is None:
                continue
            check.validate(dest,mode,r)
            verified.add(mode)
            for key in check.keys:
                reject(mode,dest,r,'untrusted '+key,
                       lambda x:next(e for e in x['events'] if e['event']=='keydown' and e['key']==key).update(trusted=False))
            reject(mode,dest,r,'missing audit',lambda x:x['audits'].pop())
            reject(mode,dest,r,'guard',lambda x:x['events'][-1].update(guard='changed'))
            reject(mode,dest,r,'lost focus',lambda x:x['events'][-1].update(focused=False))
            reject(mode,dest,r,'extra read',lambda x:x.update(reads=[{},{}]))
            if mode=='event':
                floor = r['wake'][0].split()[0]
                reject(mode,dest,r,'dispatch alone',lambda x:x.update(wake=[f'{floor} 1 {floor}']))
            folder = dest if mode=='cua' else dest/mode
            frames = sorted(folder.glob(r['arm']+'-'+r['seed']+'-frame-*.png'))
            frames[5].write_bytes(frames[4].read_bytes())
            reject(mode,dest,r,'modal still open in last frame',lambda x:None)
    assert verified==set(check.arms)
