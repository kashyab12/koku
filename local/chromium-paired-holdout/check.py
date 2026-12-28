"""Offline verification from the driver root. No live calls."""
import contextlib
import io
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

assert __debug__
here = Path(__file__).resolve().parent
dialog = Path('local/chromium-dialog-reliability')
sys.path.insert(0,str(dialog))
import audit
from audit import KEYS

# Reuse the renewal validator verbatim without launching its six-pair main.
source = Path('local/chromium-renewal-workflow/check.py')
namespace = {'__file__':str(source)}
exec(compile(source.read_text().split('\ntotals=')[0],str(source),'exec'),namespace)


def slots():
    lines = [line.split() for line in (here/'slots.txt').read_text().splitlines()]
    assert len(lines)==2
    seeds = set()
    for line in lines:
        assert len(line)==8
        first = []
        for a,b in zip(line[::2],line[1::2]):
            x,s = a.split(':')
            y,t = b.split(':')
            assert s==t and s not in seeds and {x,y}=={'base','cua'}
            first.append(x)
            seeds.add(s)
        assert first.count('base')==2
    return lines


def observe(row):
    events,seed = row['events'],row['seed']
    assert all(audit.stable(e,seed) and e['seq']==i and e['event']!='pagehide'
               for i,e in enumerate(events,1))
    downs = [e for e in events if e['event']=='keydown']
    assert [e['key'] for e in downs]==row.get('attempt',[])[:len(downs)]
    for i,e in enumerate(downs):
        assert e['trusted'] and e['focused']
        assert e['active']==e['source']==('page' if i<3 else 'memo')
        assert e['range']==([9,99992,100000] if i else [9,1,9])
        assert e['value']==(['Z'+seed,'A'+seed]+['xA'+seed]*3)[i]
        assert e['open']==(i>=3) and e['memo']==('ymemo' if i==4 else 'memo')
    if row['passed']:
        assert audit.witnessed(row)
        end = events[-1]
        assert end['focused'] and end['active']=='page' and not end['open']
        assert end['value']=='xA'+seed and end['memo']=='ymemo'
        assert end['range']==[9,99992,100000]
        assert any(e['event']=='mutation' and e['range']==end['range']
                   and e['value']=='A'+seed for e in events)
    return [e['key'] for e in downs]


def check(folder,arm,row):
    assert row['app']=='chromium'
    if arm=='base':
        assert row['arm']=='cold' and row['mode']=='base'
        namespace['check'](folder,row)
    else:
        assert row['arm']=='cua' and not row.get('plans') and not row.get('reads')
        with contextlib.redirect_stdout(io.StringIO()):
            assert audit.check(folder,row)==row['passed']
    return observe(row)


def extract(root,boot,line,tmp):
    src = root/f'boot{boot}'
    log = (src/'console').read_bytes().replace(b'\r',b'').splitlines()
    for marker in [b'BOOT',b'PASS pin and proof',b'PASS plan boundaries',b'COMPLETE']:
        assert log.count(marker)==1
    for marker in ['cua.gz: OK','smoke.py: OK']:
        assert (src/'session.log').read_text().splitlines().count(marker)==1
    assert [l[5:].decode() for l in log if l.startswith(b'SLOT ')]==line
    failed = {l.split()[1].decode() for l in log if l.startswith(b'SLOT_FAILED ')}
    assert failed<=set(line)
    dest = tmp/str(boot)
    subprocess.run([sys.executable,'-B',dialog/'extract.py',src/'console',dest],check=True)
    for file in dest.glob('base-*.png'):
        file.rename(dest/file.name.replace('base-','cold-',1))
    rows = audit.load(dest)
    index = {r.get('mode',r['arm'])+':'+r['seed']:r for r in rows}
    assert len(index)==len(rows) and list(index)==[k for k in line if k in index]
    return dest,index,failed


def main(root):
    counts = {a:Counter() for a in ['base','cua']}
    pairs = {}
    print('boot seed arm attempt ack pixel trusted_down discard read renewed_RUN first_failure key_witnessed outcome')
    with tempfile.TemporaryDirectory() as tmp:
        for boot,line in enumerate(slots(),1):
            dest,index,failed = extract(root,boot,line,Path(tmp))
            for k in line:
                arm,seed = k.split(':')
                totals = counts[arm]
                totals['scheduled']+=1
                pair = pairs.setdefault(seed,{})
                pair[arm] = False
                if k not in index:
                    print(boot,seed,arm,'missing row, failed')
                    totals['missing']+=1
                    continue
                r = index[k]
                downs = check(dest,arm,r)
                keys = [r.get('attempt',[]),r.get('ack',[]),r['audits'],downs]
                for name,values in zip(['attempt','ack','pixel','down'],keys):
                    totals.update(name+' '+v for v in values)
                renew = [sum(bool(p.get('discarded')) for p in r.get('plans',[])),
                         len(r.get('reads',[])),int(len(r.get('plans',[]))==2)]
                totals.update(dict(zip(['discard','read','renewed'],renew)))
                totals['tree_matches']+=sum(r['tree_match'])
                totals['trees']+=len(r['tree_match'])
                totals['missing']+=int(not r['events'] or not list(dest.glob(r['arm']+'-'+seed+'-frame-*.png')))
                ok = r['passed'] and k not in failed
                pair[arm] = ok
                totals['complete']+=ok
                outcome = 'slot failed' if k in failed else r.get('failure','complete')
                totals['unknown']+=int('unknown' in outcome)
                i = len(r['audits'])
                step = '-' if ok else r['stage']+'/'+(KEYS[i] if i<5 else 'after')
                print(boot,seed,arm,*map(len,keys),*renew,step,
                      '-' if ok or i==5 else KEYS[i] in downs,outcome)
    for a,c in counts.items():
        print(a, {k:c[k] for k in 'scheduled complete missing unknown discard read renewed tree_matches trees'.split()})
        for name in ['attempt','ack','pixel','down']:
            print(a,name,*[c[name+' '+key] for key in KEYS])
    for a,b in [(True,True),(True,False),(False,True),(False,False)]:
        print('base',a,'cua',b,[s for s,p in pairs.items() if (p['base'],p['cua'])==(a,b)])


if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else here/'results')
