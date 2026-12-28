import copy
from pathlib import Path
import unittest
from audit import load, witnessed, control

rows = load(Path(__file__).parent/'results')


class Evidence(unittest.TestCase):
    def test_unknown_stays_unknown(self):
        row = next(r for r in rows if r['seed']=='9285' and r['arm']=='mako')
        self.assertEqual(row['failure'], 'RUN unknown, cause timeout, verified 0')
        self.assertEqual(row['dispatch'], [1])
        self.assertEqual(row['exits'], [103])
        self.assertEqual(row['attempt'], ['End'])
        self.assertFalse(row.get('ack') or row['passed'] or witnessed(row))
        self.assertEqual(row['after_failure'], ['initial','intact','closed'])
        self.assertEqual([e['key'] for e in row['events'] if e['event']=='keydown'], ['End'])
        last = row['events'][-1]
        self.assertEqual((last['active'], last['value'], last['guard'], last['range']),
                         ('page','A9285','B9285',[9,99992,100000]))

    def test_late_open(self):
        trace = load(Path(__file__).parent/'trace')
        for row in [trace[0],trace[2]]:
            self.assertEqual(row['failure'], 'bind timeout')
            self.assertFalse(row.get('attempt') or row['dispatch'])
            name,raw,checked,elapsed = row['details'][0].split()
            self.assertEqual((name, raw, checked), ('open','1','-6'))
            self.assertGreaterEqual(int(elapsed),1000)

    def test_control(self):
        control(rows[0])

    def test_cannot_substitute(self):
        for arm in {r['arm'] for r in rows if r['passed'] and r['arm']!='control'}:
            base = next(r for r in rows if r['arm']==arm and witnessed(r))
            for kind, field, value in [('input','guard','changed'), ('keydown','trusted',False),
                                       ('keydown','range',[9,1,9]), ('focusin','same',False),
                                       ('focusin','active','guard'), ('focusin','connected',False),
                                       ('input','source','page'), ('focusin','memo','memo')]:
                with self.subTest(arm=arm, kind=kind, field=field):
                    row = copy.deepcopy(base)
                    e = next(e for e in reversed(row['events']) if e['event']==kind)
                    self.assertNotEqual(e[field],value)
                    e[field]=value
                    self.assertFalse(witnessed(row))

    def test_missing_or_repeated_key(self):
        for row in rows:
            if witnessed(row):
                event = next(e for e in row['events'] if e['event']=='keydown')
                for replacement in [[],[event,event]]:
                    events = [e for e in row['events'] if e is not event]+replacement
                    self.assertFalse(witnessed(dict(row,events=events)))


if __name__ == '__main__':
    unittest.main()
