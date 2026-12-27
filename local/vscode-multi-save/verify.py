import hashlib, json, re

if not __debug__:
    raise SystemExit('Assertions required')
name = 'coast-archive.log'
lines = [b'Watch at sunset\n'] + [
    f'row {i:06} | marsh | tide {(i*17)%109:03} | west channel\n'.encode() for i in range(43001)]
positions = (12000,29000,43001)
page = b''.join(lines[:500])
profiles = {'normal':'ESESES','stale':'ESEER','disconnect':'ESED'}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def insertion(line):
    return f'[checked {line}] '


def regenerate(n):
    rows = lines.copy()
    for line in positions[:n]:
        rows[line] = insertion(line).encode()+rows[line]
    return b''.join(rows)


original = [regenerate(0),regenerate(0)+b'protected tail\n']
peer = original[1]+b'unsaved sibling\n'


def images(history, fresh=False):
    return [regenerate(history.count('E')),original[1] if fresh else peer,
            regenerate(history.count('S')+history.count('D')),original[1]]


def grant(history,op,session,key):
    n = history.count('E')
    line = positions[n] if op == 'E' else None
    a,b,c,d = images(history)
    return dict(session=session,id=key,target='A/'+name,tab='pinned-A',sibling='B/'+name,
                op='edit' if line else 'save',line=line,text=insertion(line) if line else '',
                version=1+n,peerVersion=2,dirty=a!=c,before=digest(a),peer=digest(b),
                disk=digest(c),peerDisk=digest(d),after=digest(regenerate(n+bool(line))))


def same(x,y):
    return json.dumps(x,sort_keys=True)==json.dumps(y,sort_keys=True)


def check(info,history,fresh=False):
    expected = images(history,fresh)
    events = [['change',1,2,None]]
    version = 1
    for op in history:
        if op == 'E':
            version += 1
            events.append(['change',0,version,True])
        elif op in 'SD':
            events.extend([[kind,0,version,True] for kind in ('manual','save')])
    dirty = expected[0]!=expected[2]
    assert info['ranges'] and len(info['selection'])==1
    assert all(0<=start<=end<500 for start,end in info['ranges'])
    assert same(info,dict(ranges=info['ranges'],selection=info['selection'],
        focused=True,editor=True,group=True,tabs=[[True,True,dirty],[True,False,not fresh]],
        events=[] if fresh else events,
        live=[[[True,1 if fresh else version,dirty,digest(expected[0])]],
              [[True,1 if fresh else 2,not fresh,digest(expected[1])]]],
        samples=[[len(b),digest(b),True] for b in expected]))


def trace_check(trace,history):
    wanted = []
    for i,op in enumerate(history,1):
        k = str(i)
        if history.startswith('ESEE') and i == 4:
            wanted.append('reserved')
        if op != 'R':
            wanted.append(('edit' if op=='E' else 'save')+k)
        if op == 'D':
            assert trace[len(wanted):] in (['closed4','acknowledged4','undeliverable'],
                                          ['acknowledged4','closed4','undeliverable'])
            assert trace[:len(wanted)]==wanted
            return
        wanted.extend([('refused' if op=='R' else 'acknowledged')+k,'closed'+k])
    assert trace==wanted,(trace,wanted)
