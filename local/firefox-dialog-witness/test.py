import copy
from pathlib import Path
import unittest
from audit import controls, continuity, events, join, removed, stable
import check

here = Path(__file__).resolve().parent


class Test(unittest.TestCase):
    def test_controls(self):
        controls(here)
        rows = events((here/'controls.txt').read_text(), '6102')
        self.assertFalse(stable(rows[-1], '6102'))

    def test_sequence(self):
        data = (here/'controls.txt').read_text()
        for bad in (data+data, data.replace('OBS FW1_', 'missing', 1)):
            with self.assertRaises(ValueError):
                events(bad, '6102')
        with self.assertRaises(ValueError):
            events(data, '6103')

    def test_missing(self):
        self.assertFalse(continuity([], '6102'))
        self.assertFalse(removed(''))

    def test_dom_breaks(self):
        for key, value in [('same', False), ('connected', False), ('current','clone'),
                           ('document', False), ('decoy', False), ('guard','edited'),
                           ('active','guard'), ('modal',['review','second']), ('review',False)]:
            rows = copy.deepcopy(self.rows)
            next(e for e in rows if e['event']=='keydown' and e['key']=='y')[key] = value
            self.assertFalse(continuity(rows, self.seed), key)
        for name in ('cancel', 'close', 'focusin', 'input'):
            self.assertFalse(continuity([e for e in self.rows if e['event'] != name], self.seed))

    def test_unknown_stays_unknown(self):
        row = dict(arm='mako', seed=self.seed, passed=False, failure='RUN unknown, cause stale, verified 0',
                   audits=check.KEYS[:-1])
        result = join(row, self.block)
        self.assertTrue(result['same_return'])
        self.assertEqual(result['failure'], row['failure'])
        self.assertFalse(result['passed'])

    def test_real_partial(self):
        import json
        results = here/'results'
        row = json.loads((results/'0.jsonl').read_text().splitlines()[4])
        block = (results/'0.txt').read_text().split('OBS fresh ')[5]
        r = join(row, block)
        self.assertEqual(r['seed'], '9426')
        self.assertIn('unknown', r['failure'])
        self.assertEqual(r['down'], ['End','x','Enter'])
        self.assertTrue(r['last']['open'] and r['old_unknown_object'] and r['original_all_samples'])
        self.assertEqual(row['after_failure'][-1], 'closed')
        self.assertFalse(r['passed'] or r['joint'])

    def test_atspi(self):
        self.assertTrue(removed(self.block))
        for bad in ['UnknownObject','OBS enter ', 'OBS scope returned False', 'document web']:
            self.assertFalse(removed(self.block.replace(bad,'absent')))

    @classmethod
    def setUpClass(cls):
        for i in range(2):
            for block in (here/'results'/f'{i}.txt').read_text().split('OBS fresh ')[1:]:
                seed = block.split()[0].split(':')[1]
                rows = events(block,seed)
                if removed(block) and continuity(rows,seed):
                    cls.seed, cls.block, cls.rows = seed, block, rows
                    return
        raise ValueError('no positive joint case')


if __name__ == '__main__':
    unittest.main()
