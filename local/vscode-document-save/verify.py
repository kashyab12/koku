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


def expected(profile, phase):
    moved = int(profile == 'transfer' and phase != 'ready')
    changed = profile == 'version' and phase != 'ready'
    saved = profile == 'control' and phase == 'after'
    events = [['change',0,2],['change',1,2]]
    if changed:
        events.append(['change',0,3])
    if saved:
        events.append(['save',0,2])
    return dict(active=moved, selected=moved, focused=True, events=events,
                live=[[[2+changed, not saved, digest(dirty[0]+(b'y' if changed else b''))]],
                      [[2, True, digest(dirty[1])]]])


def verify(row):
    assert 'failure' not in row, row.get('failure')
    profile = row['profile']
    assert row['pageA'] == row['pageAtCommit'] == [len(page), digest(page)]
    for phase in ['ready','before','after']:
        info = row[phase]
        disk = [dirty[0],original[1]] if profile == 'control' and phase == 'after' else original
        assert info['hashes'] == list(map(digest,disk))
        assert info['equal'] == [True,True]
        for k,val in expected(profile,phase).items():
            assert info[k] == val, (phase,k,info[k])
    assert row['before']['called'] is False
    assert row['after']['called'] is (profile == 'control')
    assert row['state'] == row['after']['state'] == (
        'acknowledged' if profile == 'control' else 'refused')


if __name__ == '__main__':
    import json, sys
    rows = [json.loads(line) for line in open(sys.argv[1])]
    assert [r['profile'] for r in rows] == ['control','transfer','version']
    ok = True
    for row in rows:
        try:
            verify(row)
            print(row['profile'],row['state'],'verified')
        except (AssertionError,KeyError) as error:
            ok = False
            print(row['profile'],'failed',error)
    sys.exit(int(not ok))
