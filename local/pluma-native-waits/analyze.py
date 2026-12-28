from pathlib import Path
from collections import Counter
from statistics import median
import subprocess
r=Path('results')
rows=[line.split() for line in (r/'order').read_text().splitlines()]
expected=[[n,arm,keys] for n,keys,*arms in map(str.split,open('plan')) for arm in arms]
expected+=[[n,arm,k] for arm in ['native','direct'] for n,k in [('18','x'),('57','zq')]]+[['79','cua','z']]
assert expected==rows
status=[line.split() for line in (r/'status').read_text().splitlines()]
assert len(rows)==len(status)
verify=Path('verify.sh').read_text().split('while read -r n arm keys; do')[1].split('done <')[0]
labels='initial quiet change tree refresh read bind close run audit residual total'.split()
ok={}
print('id status stale',*labels,'(ms)')
for (n,arm,keys),(name,rc) in zip(rows,status):
    assert name==n+'-'+arm
    log=(r/(name+'.log')).read_text().splitlines()
    buckets=Counter()
    last=0
    stale=0
    for line in log:
        if line.startswith('TREE -3 '): stale+=1
        if line.startswith('span '):
            _,part,x,y=line.split()
            x,y=int(x),int(y)
            assert last<=x<=y and part in labels[:-2]
            buckets[part]+=y-x
            last=y
        if line.startswith(('task_ns ','partial_ns ')):
            total=int(line.split()[1])
            assert last<=total
            buckets['residual']=total-sum(buckets.values())
            buckets['total']=total
    if rc=='0':
        subprocess.run(['sh','-ec','r=results;n=$1;arm=$2;keys=$3;'+verify,'sh',n,arm,keys],check=True,stdout=subprocess.DEVNULL)
        assert sum(l.startswith('span audit ') for l in log)==2*len(keys)
        assert sum(l.startswith('span run ') for l in log)==len(keys)
        assert sum(l.startswith('span refresh ') for l in log)==stale
        assert 'task_us '+str(buckets['total']//1000) in log
        ok[n,arm]=buckets
    else:
        print([l for l in log if l.startswith(('stage','RUN','TREE','CUA'))][-4:], [l for l in (r/(name+'.err')).read_text().splitlines() if l.startswith('STOP')])
    print(name,rc,stale,*['%.3f'%(buckets[k]/1e6) for k in labels])
arms=['native','direct','cua']
ids=[x.split()[0] for x in open('plan')]
matched=[n for n in ids if all((n,a) in ok for a in arms)]
print('matched',matched)
for a in arms:
    for group,ns in [('complete',[n for n in ids if (n,a) in ok]),('matched',matched)]:
        if not ns: continue
        print(a,group,len(ns),'mean',*['%.3f'%(sum(ok[n,a][k] for n in ns)/len(ns)/1e6) for k in labels],'median total',median(ok[n,a]['total'] for n in ns)/1e6)
