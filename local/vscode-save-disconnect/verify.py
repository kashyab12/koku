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
profiles = {'control':'verified', 'disconnect':'unknown', 'cancel':'cancelled'}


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
    if row.get('state') == 'cancelled':
        return 'cancelled'
    if row.get('state') != 'acknowledged':
        return 'unknown'
    return 'verified' if all(same(row.get(p),expected(p)) for p in
                             ('ready','before','after','final')) else 'unverified'
