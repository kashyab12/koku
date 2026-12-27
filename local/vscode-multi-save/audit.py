import json, re, sys
from pathlib import Path
from verify import profiles, grant, page, digest, same, check, trace_check


def audit(rows):
    assert [r['profile'] for r in rows]==list(profiles)
    used = set()
    for row in rows:
        assert 'failure' not in row and 'terminal' not in row and not row.get('errors')
        plan = profiles[row['profile']]
        assert len(row['steps'])==len(plan)
        session = row['session']
        def unique(value):
            assert re.fullmatch('[0-9a-f]{32}',value) and value not in used
            used.add(value)
        unique(session)
        assert same(row['page'],[len(page),digest(page)])
        check(row['ready'],'')
        trace_check(row['server'],plan)
        states = {}
        for i,(op,step) in enumerate(zip(plan,row['steps']),1):
            g = step['grant']
            key = g['id']
            if i==4 and plan=='ESEER':
                held = row['reserve']
                unique(held['id'])
                assert same(held,grant(plan[:3],'S',session,held['id']))
                states[held['id']] = 'approved'
            if op=='R':
                assert same(g,held)
            else:
                unique(key)
                assert same(g,grant(plan[:i-1],op,session,key))
            states[key] = {'R':'refused','D':'unknown'}.get(op,'acknowledged')
            assert step['ledger']==states
            assert step['exit']==(-9 if op=='D' else 0)
            if op=='D':
                prefix,state = step['beforeKill']
                assert state=='unknown' and prefix[-1] in ['save4','acknowledged4']
                assert prefix==row['server'][:len(prefix)] and 'save4' in prefix
            check(row['after'+str(i)],plan[:i])
        assert {k for k in row if k.startswith('after')}=={'after'+str(i+1) for i in range(len(plan))}
        assert ('reopened' in row)==(row['profile']=='normal')
        if 'reopened' in row:
            check(row['reopened'],plan,True)


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def archive():
    first = load('boot1.jsonl')
    assert [r['profile'] for r in first]==list(profiles)
    failed = first[-1]
    assert 'AssertionError' in failed['failure'] and 'after3' not in failed
    assert len(failed['steps'])==3 and 'terminal' not in failed
    assert failed['page']==[len(page),digest(page)]
    assert failed['server'][-2:]==['refused3','closed3']
    trace_check(failed['server'][:-2],'ES')
    check(failed['ready'],'')
    states = {}
    for i,step in enumerate(failed['steps'],1):
        key = step['grant']['id']
        assert key not in states and step['exit']==0
        states[key] = 'refused' if i==3 else 'acknowledged'
        assert step['ledger']==states
        assert same(step['grant'],grant('ES'[:i-1],'ESE'[i-1],failed['session'],key))
        if i<3:
            check(failed['after'+str(i)],'ES'[:i])
    print('Boot 1 disconnect failed before the kill. Verified through Save one and refusal of edit two.')
    rows = first[:2]+load('boot2.jsonl')
    for row in rows:
        assert failed['session']!=row['session']
        assert set(states).isdisjoint(step['grant']['id'] for step in row['steps'])
    return rows


if __name__=='__main__':
    rows = load(sys.argv[1]) if len(sys.argv)>1 else archive()
    audit(rows)
    for row in rows:
        print(row['profile'],len(row['steps']),row['server'])
