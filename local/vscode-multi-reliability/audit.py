import json, re, sys
from pathlib import Path
from verify import profiles, grant, page, digest, same, check, trace_check, images, name

schedule = ['normal','normal','disconnect']*2
predicates = {'frame','focused','editor','group','selection','tabs','live','snapshot',
              'epoch','liveA','liveB','diskA','diskB','deadline'}

def validate_log(row,stop):
    epoch = 0
    issued = None
    completed = 0
    for i, e in enumerate(row['timeline'],1):
        assert e['seq']==i
        kind,detail = e['kind'],e['detail']
        if kind=='invalidate':
            assert e['id'] is None and e['start'] is None
            if isinstance(detail,list):
                assert len(detail)==5 and detail[0]=='document' and detail[1] in (0,1)
            else:
                assert detail in ('active','window','selection','tabs','groups','close')
            epoch+=1
        else:
            g = row['steps'][completed]['grant']
            assert g['id']==e['id']
            if kind=='issued':
                assert issued is None and detail==g['op'] and e['start']==epoch
                issued = epoch
            elif kind=='consume':
                assert issued==e['start']==epoch and detail==g['op']
                epoch+=1
                issued=None
                completed+=1
            else:
                assert stop and i==len(row['timeline']) and completed==len(row['steps'])-1
                if kind=='refused':
                    assert issued is not None and issued==e['start'] and detail in predicates
                    if detail=='epoch': assert issued<epoch
                else:
                    assert kind=='issue' and issued is None and e['start']==epoch and detail
                completed+=1
        assert e['epoch']==epoch
    assert completed==len(row['steps'])
    if stop: assert row['timeline'][-1]['kind'] in ('issue','refused')

def audit(rows):
    assert [r['profile'] for r in rows]==schedule
    used = set()
    def unique(value):
        assert re.fullmatch('[0-9a-f]{32}',value) and value not in used
        used.add(value)
    for row in rows:
        plan = profiles[row['profile']]
        stop = row.get('stop')
        assert ('failure' in row)==bool(stop)
        assert 0<len(row['steps'])<=len(plan) and (stop or len(row['steps'])==len(plan))
        session = row['session']
        unique(session)
        ticket = row['readTicket']
        unique(ticket['id'])
        assert ticket==dict(session=session,id=ticket['id'],op='read-on-refusal',
                            target='A/'+name,sibling='B/'+name)
        assert same(row['page'],[len(page),digest(page)])
        check(row['ready'],'')
        validate_log(row,stop)
        states = {}
        n = len(row['steps'])-int(bool(stop))
        for i,(op,step) in enumerate(zip(plan,row['steps']),1):
            g = step['grant']
            key = g['id']
            unique(key)
            assert same(g,grant(plan[:i-1],op,session,key))
            if i>n: break
            states[key] = 'unknown' if op=='D' else 'acknowledged'
            assert step['ledger']==states
            assert step['exit']==(-9 if op=='D' else 0)
            if op=='D':
                prefix,state = step['beforeKill']
                assert state=='unknown' and prefix[-1] in ['save4','acknowledged4']
                assert prefix==row['server'][:len(prefix)] and 'save4' in prefix
            check(row['after'+str(i)],plan[:i])
        assert {k for k in row if k.startswith('after')}=={'after'+str(i+1) for i in range(n)}
        assert ('reopened' in row)==(not stop and row['profile']=='normal')
        trace = row['server']
        if stop:
            assert stop['timeline']==row['timeline'] and stop['id']==ticket['id']
            expected = images(plan[:n])
            assert same(stop['samples'],[[len(b),digest(b),True] for b in expected])
            assert same(stop['diskAgain'],[True,True])
            prior = row['after'+str(n)] if n else row['ready']
            for k in ('events','live'):
                assert same(stop['state'][k],prior[k])
            if row['timeline'][-1]['kind']=='refused':
                states[key] = 'unknown' if op=='D' else 'refused'
                assert step['ledger']==states and 'beforeKill' not in step
                suffix = ['refused'+str(i)]
                if op!='D' or trace[-1]=='closed4': suffix.append('closed'+str(i))
                assert trace[-len(suffix):]==suffix
                trace = trace[:-len(suffix)]
            else:
                assert 'ledger' not in step and 'terminal' in row
        else:
            assert 'terminal' not in row
        trace_check(trace,plan[:n])
        if 'reopened' in row:
            check(row['reopened'],plan,True)


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]

def archive():
    boots = [load('boot%d.jsonl'%i) for i in (1,2)]
    assert [len(b) for b in boots]==[3,3]
    return sum(boots,[])

if __name__=='__main__':
    rows = archive()
    for i,row in enumerate(rows):
        print(i//3+1,i%3+1,row['profile'],row.get('failure','completed'),row.get('server'))
        if row.get('stop'): print(row['timeline'][-1],row['stop']['samples'])
    audit(rows)
    print('Validated six records including stops. Completed',sum('failure' not in r for r in rows))
