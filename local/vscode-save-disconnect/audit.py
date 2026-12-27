"""Independently check the three complete trial transcripts, including event order."""
import json
import sys
from verify import expected, visible, profiles, same, verdict

cases = {
    'control': ('acknowledged',0,
                'unknown spent request invoked released receipt received exit restart empty',
                'connected request invoked acknowledged sending'),
    'disconnect': ('unknown',-9,
                   'unknown spent request invoked killed client_EOF server_EOF closed released undeliverable exit restart empty',
                   'connected request invoked acknowledged closed undeliverable'),
    'cancel': ('cancelled',0,
               'cancelled spent revoked exit restart empty',
               'revoked')
}


def check(row):
    profile = row['profile']
    state,code,relay,server = cases[profile]
    assert not set(row).intersection({'failure','terminal','errors'}), 'diagnostics'
    assert row['state'] == row['record'] == state, 'record'
    assert same(row['exit'],code), 'exit'
    cancel = profile == 'cancel'
    claim = 'cancelled' if cancel else 'unknown'
    clients = [['ready','approved'],['ready','approved'],
               ['cancelled' if cancel else 'claimed',claim],['spent',claim]]
    if profile == 'control':
        clients.append(['received','acknowledged'])
    assert row['clients'] == clients + [['recovered',state]], 'consumers'
    labels,times = zip(*row['relay'])
    assert list(labels) == [x.replace('_',' ') for x in relay.split()], 'relay'
    assert all(type(t) is int and t > 0 for t in times)
    assert all(x < y for x,y in zip(times,times[1:])), 'clock'
    # On control the relay can snapshot before Node observes its FIN.
    choices = [server.split()]
    if profile == 'control':
        choices.append(server.split()+['closed'])
    if profile == 'disconnect':
        # The promise can settle on either side of closure. Delivery is gated.
        choices.append('connected request invoked closed acknowledged undeliverable'.split())
    assert row['server'] in choices, 'service'
    for key in ('pageA','pageAtCommit'):
        assert same(row[key],visible), key
    for phase in ('ready','before','after','final'):
        if cancel and phase in ('after','final'):
            want = dict(expected('before'),state='refused')
        else:
            want = expected(phase)
        assert same(row[phase],want), phase
    assert row['verdict'] == verdict(row) == profiles[profile], 'outcome'


def audit(rows):
    assert [row['profile'] for row in rows] == list(cases), 'missing, reordered or duplicate profiles'
    for row in rows:
        check(row)


if __name__ == '__main__':
    with open(sys.argv[1]) as stream:
        rows = [json.loads(line) for line in stream]
    audit(rows)
    for row in rows:
        print(row['profile'],row['state'],row['verdict'],row['after']['invocations'],'PASS')
