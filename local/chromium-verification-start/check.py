"""Replay the original independent page, pixels and worker audits for both arms."""
import runpy
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

assert __debug__
here=Path(__file__).resolve().parent
paired=runpy.run_path('local/chromium-paired-holdout/check.py')
audit=paired['audit']

def validate(folder,row):
    mode=row['mode']
    assert mode in ('base','event') and row['arm']=='cold'
    paired['namespace']['check'](folder,row)
    downs=paired['observe'](row)
    sent=row['dispatch']
    wakes=row['wake']
    assert len(wakes)==int(mode=='event' and bool(sent) and sent[0]==1)
    branch='-'
    if wakes:
        floor,status,latest=map(int,wakes[0].split())
        assert floor==row['plans'][-1]['grant'][2]+1
        if status==1:
            assert floor<latest<=row['plans'][-1]['receipt'][4]
            guards=paired['namespace']['guard']['guards']
            changes=next(g[-1] for g in guards(row,True) if g[2])
            assert any(c[0]<=latest and c[0]>floor and c[1]=='verify' for c in changes)
            branch='change'
        else:
            assert latest==floor-1 and status<0
            branch='timeout' if status==-6 else 'error'
    return downs,branch

def extract(root,boot,line,tmp):
    src=root/f'boot{boot}'
    log=(src/'console').read_bytes().replace(b'\r',b'').splitlines()
    for marker in [b'BOOT',b'PASS pin and proof',b'PASS plan boundaries',b'PASS 13 controls',b'COMPLETE']:
        assert log.count(marker)==1,marker
    assert [l[5:].decode() for l in log if l.startswith(b'SLOT ')]==line
    failed={l.split()[1].decode() for l in log if l.startswith(b'SLOT_FAILED ')}
    dest=tmp/str(boot)
    subprocess.run([sys.executable,'-B',paired['dialog']/'extract.py',src/'console',dest],check=True)
    for mode in ['base','event']:
        (dest/mode).mkdir()
        for f in dest.glob(mode+'-*.png'):
            f.rename(dest/mode/f.name.replace(mode+'-','cold-',1))
    rows=audit.load(dest)
    index={r['mode']+':'+r['seed']:r for r in rows}
    assert len(index)==len(rows) and list(index)==[k for k in line if k in index]
    return dest,index,failed

def main(root):
    counts={a:Counter() for a in ['base','event']}
    pairs={}
    print('boot slot attempts ack pixels downs branch wake End_receipts dispatch exits outcome')
    with tempfile.TemporaryDirectory() as tmp:
        lines=(here/'slots.txt').read_text().splitlines()
        assert len(lines)==2
        for boot,raw in enumerate(lines,1):
            line=raw.split()
            assert len(line)==8 and sum(k.startswith('base:') for k in line[::2])==2
            for a,b in zip(line[::2],line[1::2]):
                x,s=a.split(':')
                y,t=b.split(':')
                assert s==t and s not in pairs and {x,y}==set(counts)
                pairs[s]={}
            dest,index,failed=extract(root,boot,line,Path(tmp))
            for k in line:
                mode,seed=k.split(':')
                c=counts[mode]
                pairs[seed][mode]=False
                if k not in index:
                    c['missing']+=1
                    print(boot,k,'missing')
                    continue
                r=index[k]
                downs,branch=validate(dest/mode,r)
                c[branch]+=1
                ok=r['passed'] and k not in failed
                pairs[seed][mode]=ok
                c['complete']+=ok
                c['reads']+=len(r.get('reads',[]))
                c['renewed']+=len(r.get('plans',[]))==2
                keys=[r.get('attempt',[]),r.get('ack',[]),r['audits'],downs]
                for name,values in zip(['attempt','ack','pixel','down'],keys):
                    c.update(name+' '+v for v in values)
                print(boot,k,*map(len,keys),branch,r['wake'],[p['receipt'] for p in r.get('plans',[])],
                      r['dispatch'],r['exits'],'slot failed' if k in failed else r.get('failure','complete'))
    for a,c in counts.items():
        print(a,{k:c[k] for k in 'complete missing change timeout error reads renewed'.split()})
        for name in ['attempt','ack','pixel','down']:
            print(a,name,*[c[name+' '+key] for key in audit.KEYS])
    for a,b in [(True,True),(True,False),(False,True),(False,False)]:
        print('base',a,'event',b,[s for s,p in pairs.items() if (p['base'],p['event'])==(a,b)])

if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else here/'results')
