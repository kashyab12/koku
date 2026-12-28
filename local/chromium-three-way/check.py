"""Offline replay using the two original validators, including failed slots."""
import runpy
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from stage import arms, schedule, here

assert __debug__
original = runpy.run_path('local/chromium-verification-start/check.py')
paired = original['paired']
keys = paired['KEYS']
labels = ['attempt','ack','pixel','trusted']


def extract(root,boot,line,tmp):
    src = root/f'boot{boot}'
    assert (src/'console').read_bytes().splitlines().count(b'PASS 13 controls')==1
    session = (src/'session.log').read_text().splitlines()
    expected = Path('local/chromium-verification-start/results/boot1/session.log')
    for worker in expected.read_text().splitlines()[1:3]:
        assert session.count(worker)==1
    dest,index,failed = paired['extract'](root,boot,line,tmp)
    for mode,prefix in [('base','cold'),('event','event')]:
        (dest/mode).mkdir()
        for p in dest.glob(prefix+'-*.png'):
            p.rename(dest/mode/p.name.replace(prefix+'-','cold-',1))
    return dest,index,failed


def validate(dest,mode,r):
    assert r.get('mode',r['arm'])==mode and r['app']=='chromium'
    if mode=='cua':
        # Driver construction precedes launch and frame capture. The original
        # pixel checker only handles no-frame setup failures at launch.
        if r.get('stage')=='startup':
            assert r['arm']=='cua' and not r['passed'] and r['failure']=='RuntimeError'
            assert [v[0] for v in r['steps_us']]==['startup']
            assert not any(r.get(k) for k in ('attempt','ack','events','audits','dispatch','exits','plans','reads'))
            assert not list(dest.glob('cua-'+r['seed']+'-*.png'))
            return [],'-'
        return paired['check'](dest,mode,r),'-'
    return original['validate'](dest/mode,r)


def main(root):
    counts = {a:Counter() for a in arms}
    results = defaultdict(dict)
    print('boot order slot attempts ack pixels trusted discard read renewed wake trace End_receipts first_stop outcome')
    with tempfile.TemporaryDirectory() as tmp:
        for boot,line in enumerate(schedule(),1):
            dest,index,failed = extract(root,boot,line,Path(tmp))
            for i,k in enumerate(line):
                mode,seed = k.split(':')
                order = ''.join(v[0] for v in line[i//3*3:i//3*3+3])
                c = counts[mode]
                c['scheduled']+=1
                c['slot_failed']+=k in failed
                triplet = results[order,seed]
                triplet[mode] = False
                if k not in index:
                    c['missing']+=1
                    print(boot,order,k,'missing row','slot failed' if k in failed else 'no result')
                    continue
                r = index[k]
                downs,branch = validate(dest,mode,r)
                series = [r.get('attempt',[]),r.get('ack',[]),r['audits'],downs]
                for label,values in zip(labels,series):
                    c.update(label+' '+key for key in values)
                plans = r.get('plans',[])
                renewal = [sum(bool(p.get('discarded')) for p in plans),
                           len(r.get('reads',[])),int(len(plans)==2)]
                c.update(dict(zip(['discard','read','renewed'],renewal)))
                c[branch]+=1
                c['setup']+=not series[0] and not r['passed']
                outcome = r.get('failure','complete')
                c['unknown']+='unknown' in outcome
                ok = r['passed'] and k not in failed
                c['complete']+=ok
                triplet[mode] = ok
                stop = '-' if ok else r.get('stage','slot')+'/'+(
                    'setup' if not series[0] else (keys+['after'])[len(r['audits'])])
                print(boot,order,k,*map(len,series),*renewal,branch,r.get('wake',[]),
                      [p['receipt'] for p in plans],stop,outcome,'SLOT_FAILED' if k in failed else '-')
    for mode,c in counts.items():
        print(mode,{k:c[k] for k in 'scheduled complete setup missing slot_failed unknown change timeout error discard read renewed'.split()})
        for label in labels:
            print(mode,label,*[c[label+' '+key] for key in keys])
    print('order comparator both event_only comparator_only neither')
    for other in arms[1:]:
        for order in sorted({o for o,s in results})+['all']:
            groups = defaultdict(list)
            for (o,s),r in results.items():
                if order in ('all',o):
                    groups[r['event'],r[other]].append(s)
            print(order,other,groups[1,1],groups[1,0],groups[0,1],groups[0,0])


if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else here/'results')
