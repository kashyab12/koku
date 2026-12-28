"""Offline only. Use the original detail guard, DOM and pixel checks."""
import contextlib
import io
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

assert __debug__
here=Path(__file__).resolve().parent
root=Path(sys.argv[1]) if len(sys.argv)>1 else here/'results'
guard=runpy.run_path('local/chromium-end-guard/check.py')
from audit import KEYS, load, stable, witnessed


def check(folder,row):
    mode=row['mode']
    plans=row.get('plans',[])
    reads=row.get('reads',[])
    attempts=row.get('attempt',[])
    ack=row.get('ack',[])
    traces=list(guard['guards'](row,True))
    assert len(plans)<=2 and len(reads)<=1+(mode=='extra')
    assert bool(attempts)==bool(plans)
    clean=dict(row)
    discarded=0
    for index,p in enumerate(plans):
        binding,tree,gen=p['grant']
        request,status,cause,verified,latest=p['receipt']
        assert request==tree+1 and 0<binding<tree and gen>0 and 0<p['budget']<=20000
        if index:
            assert discarded and binding==plans[0]['grant'][0]
            assert reads[-1]['receipt']==[tree,1,0,0,gen]
            assert p['budget']<=plans[0]['budget']
        if p.get('discarded'):
            assert not index and (status,cause,verified)==(-3,0,0) and latest>gen
            requested,focus,entry,compared,depth,phase,failed,emits,events=traces[0]
            assert requested==gen and focus>=gen and depth and phase=='renew'
            assert entry==compared==emits==0 and failed=='-'
            assert events and events[-1][0]<=latest
            discarded=1
            # The upstream detail checker indexes logical keys, not plans.
            clean['guard']=row['guard'][1+2*len(events):]
            assert list(guard['guards'](clean,True))==traces[1:]
        elif status==1:
            assert (cause,verified)==(0,1) and ack[0]=='End'
        else:
            assert not row['passed'] and not ack and attempts==['End']
    assert not reads or discarded
    if reads:
        previous=plans[0]['receipt']
        cap=min(5000,plans[0]['budget'])
        for i,read in enumerate(reads):
            assert 0<read['budget']<=cap
            cap=read['budget']
            receipt=read['receipt']
            assert receipt[0]==previous[0]+1
            if i:
                assert previous[1:4]==[-3,0,0]
                req,owner,floor,start,end=row['drift']
                assert [req,owner,floor,end]==[previous[0],plans[0]['grant'][0],
                                              plans[0]['receipt'][4],previous[4]]
                assert floor<=start<end
            previous=receipt
        if len(plans)==1:
            assert not row['passed'] and not ack and not row['dispatch']
    assert len(plans)<2 or reads
    assert not row['passed'] or len(plans)==1+discarded
    with contextlib.redirect_stdout(io.StringIO()):
        guard['check'](folder,clean,True)
    downs=[e['key'] for e in row['events'] if e['event']=='keydown']
    assert all(stable(e,row['seed']) and e['seq']==i and e['event']!='pagehide'
               for i,e in enumerate(row['events'],1))
    assert downs==KEYS[:len(downs)] and (not row['passed'] or witnessed(row))
    assert sum(t[2]!=0 for t in traces)==len(row['dispatch'])
    emits=sum(t[7] for t in traces)
    assert emits==2*len(downs)
    if row.get('failure','').startswith('RUN unknown'):
        assert len(attempts)==len(ack)+1 and not row['passed']
        if attempts==['End'] and downs==['End']:
            assert row['after_failure']==['initial','intact','closed']
            assert any(e['event']=='mutation' and e['value']=='A'+row['seed']
                       and e['range']==[9,99992,100000] for e in row['events'])
    return [int(row['passed']),discarded,int(bool(reads)),int(len(reads)==2),
            int(len(plans)==2),len(plans)+len(attempts[1:]),len(row['dispatch']),
            emits,len(downs),len(row['audits'])]


def audit(boot,slots,tmp):
    folder=root/f'boot{boot}'
    log=(folder/'console').read_bytes().replace(b'\r',b'').splitlines()
    for marker in [b'BOOT',b'PASS pin and proof',b'PASS plan boundaries',b'COMPLETE']:
        assert log.count(marker)==1,marker
    assert [line[5:].decode() for line in log if line.startswith(b'SLOT ')]==slots
    assert not any(line.startswith(b'SLOT_FAILED') for line in log)
    dest=tmp/str(boot)
    subprocess.run([sys.executable,'-B','local/chromium-dialog-reliability/extract.py',
                    folder/'console',dest],check=True)
    rows=load(dest)
    assert [r['mode']+':'+r['seed'] for r in rows]==slots
    for mode in totals:
        (dest/mode).mkdir()
        for frame in dest.glob(mode+'-*.png'):
            frame.rename(dest/mode/frame.name.replace(mode+'-','cold-',1))
    for row in rows:
        mode=row['mode']
        result=check(dest/mode,row)
        totals[mode].append(result)
        print(boot,row['seed'],mode,*result,row.get('failure','complete'),
              'End', [p['receipt'] for p in row.get('plans',[])],
              'TREE',[r['receipt'] for r in row.get('reads',[])],
              'cert',row.get('drift'), 'exits',row['exits'])


totals={'base':[],'extra':[]}
print('boot seed mode complete discard first_read extra_read renewed_RUN RUNs sends X_requests trusted_down audited_keys outcome')
with tempfile.TemporaryDirectory() as tmp:
    pairs=[]
    for boot,line in enumerate((here/'slots.txt').read_text().splitlines(),1):
        slots=line.split()
        for left,right in zip(slots[::2],slots[1::2]):
            a,s=left.split(':')
            b,t=right.split(':')
            assert {a,b}==set(totals) and s==t
            pairs.append((a,s))
        audit(boot,slots,Path(tmp))
    assert len(set(s for _,s in pairs))==len(pairs)==6
    for mode,rows in totals.items():
        assert len(rows)==6 and sum(a==mode for a,_ in pairs)==3
        print('total',mode,*map(sum,zip(*rows)))
