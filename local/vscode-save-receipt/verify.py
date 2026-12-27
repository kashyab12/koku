import hashlib

if not __debug__:
    raise SystemExit("Verification requires Python assertions")

name = 'coast-archive.log'
a = b'Watch at sunset\n' + b''.join(
    f'row {i:06} | marsh | tide {(i*17)%109:03} | west channel\n'.encode() for i in range(43001))
original = [a, a+b'protected tail\n']
dirty = [b'x'+x for x in original]
page = b''.join(dirty[0].splitlines(True)[:500])


def digest(x):
    return hashlib.sha256(x).hexdigest()


import json

tail = b'participant-only tail\n'
visible = [len(page), digest(page)]
profiles = {'control':'verified', 'participant':'divergent', 'loss':'unknown'}


def disk_sample(files):
    return dict(hashes=list(map(digest,files)), sizes=list(map(len,files)),
                matchesApproved=[x == y for x,y in zip(files,dirty)],
                matchesOriginal=[x == y for x,y in zip(files,original)],
                matchesTail=files[0] == dirty[0]+tail)


def expected(phase, changed=False, lost=False):
    post = phase in ('after','final')
    version = 3 if changed else 2
    content = dirty[0]+tail if changed else dirty[0]
    events = [['change',0,2,None],['change',1,2,None]]
    if post:
        events.append(['manual',0,2,True])
        if changed:
            events.append(['change',0,3,True])
        events.append(['save',0,version,True])
    info = dict(focused=True, editor=True, group=True,
                tabs=[[True,True,not post],[True,False,True]], events=events,
                approved=list(map(digest,dirty)),
                live=[[[True,version,not post,digest(content),not changed]],
                      [[True,2,True,digest(dirty[1]),True]]],
                disk=disk_sample([content,original[1]] if post else original))
    if phase != 'ready':
        info.update(called=post, invocations=int(post),
                    state=('unknown' if lost else 'acknowledged') if post else 'approved')
    return info


def same(actual, required):
    # Python equality alone equates True and 1.
    return json.dumps(actual,sort_keys=True) == json.dumps(required,sort_keys=True)


def verdict(row):
    # No profile input. Only the single pinned request in this private session.
    if row.get('state') != 'acknowledged':
        return 'unknown'
    if any(k in row for k in ('failure','terminal')) or not all(
            same(row.get(k),visible) for k in ('pageA','pageAtCommit')):
        return 'unverified'
    if not all(same(row.get(p),expected(p)) for p in ('ready','before')):
        return 'unverified'
    samples = [row.get(p) for p in ('after','final')]
    if not all(isinstance(x,dict) and x.get('state') == 'acknowledged' for x in samples):
        return 'unknown'
    if all(same(x,expected(p)) for x,p in zip(samples,('after','final'))):
        return 'verified'
    for x in samples:
        disk = x.get('disk')
        if isinstance(disk,dict) and same(disk.get('matchesApproved'),[False,False]):
            return 'divergent'
    return 'unverified'


def verify(row):
    profile = row['profile']
    assert 'failure' not in row and 'terminal' not in row
    assert same(row['pageA'],visible) and same(row['pageAtCommit'],visible)
    for p in ('ready','before','after','final'):
        post = p in ('after','final')
        want = expected(p, post and profile == 'participant', post and profile == 'loss')
        assert same(row[p],want), (p,[k for k in want if not same(row[p].get(k),want[k])])
    assert row['state'] == row['final']['state']
    assert row['verdict'] == verdict(row) == profiles[profile]


if __name__ == '__main__':
    import sys
    rows = [json.loads(line) for line in open(sys.argv[1])]
    assert [r['profile'] for r in rows] == list(profiles)
    ok = True
    for row in rows:
        try:
            verify(row)
            print(row['profile'],row['state'],row['verdict'],'PASS')
        except (AssertionError,KeyError) as error:
            ok = False
            print(row['profile'],'failed',error)
    sys.exit(int(not ok))
