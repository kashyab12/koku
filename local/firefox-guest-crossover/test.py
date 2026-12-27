import base64
import json
import re
import unittest

from report import check, here, index, load, match, schedule


class Crossover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = here/'results'
        cls.data = load(root)
        cls.trace = (root/'0.txt').read_text()
        cls.rows = list(map(json.loads, (root/'0.jsonl').read_text().splitlines()))

    def test_balance(self):
        for g in range(2):
            group = schedule(g)
            self.assertEqual(group, [pair for i in range(0,8,2)
                                     for pair in reversed(schedule(1-g)[i:i+2])])
            self.assertEqual(sum(a == 'mako' for a, _ in group[::2]), 2)
            self.assertEqual(len(set(s for _, s in group)), 4)

    def test_opposite_winners(self):
        data = {k: {'passed': (k[0] == 0) == (k[1] == 'mako')} for k in self.data}
        self.assertEqual(list(match(data, 0).values()), ['mako']*4)
        self.assertEqual(list(match(data, 1).values()), ['cua']*4)

    def bad(self, rows, reason='row order', trace=None):
        with self.assertRaisesRegex(ValueError, reason):
            index(0, rows, self.trace if trace is None else trace)

    def test_missing(self):
        self.bad(self.rows[1:])

    def test_duplicate(self):
        self.bad([self.rows[0], *self.rows[:-1]])

    def test_order(self):
        self.bad([self.rows[1], self.rows[0], *self.rows[2:]])

    def test_wrong_guest(self):
        with self.assertRaisesRegex(ValueError, 'row order'):
            index(1, self.rows, self.trace)

    def test_trace(self):
        self.bad(self.rows, 'trace order', self.trace.replace('fresh mako:', 'fresh cua:', 1))

    def test_dom(self):
        token = re.search(r'^OBS FW1_(.*)$', self.trace, re.M)[1]
        event = json.loads(base64.b64decode(token))
        event['seed'] = '0000'
        wrong = base64.b64encode(json.dumps(event).encode()).decode()
        self.bad(self.rows, 'unexpected document', self.trace.replace(token, wrong, 1))

    def test_scope(self):
        text = self.trace.replace('OBS scope End True 85 ', 'OBS scope End True 86 ', 1)
        self.bad(self.rows, 'scope mismatch', text)

    def test_repeated_action(self):
        rows = list(self.rows)
        i = next(i for i, r in enumerate(rows) if 'unknown' in r.get('failure', ''))
        rows[i] = dict(rows[i], steps_us=rows[i]['steps_us'] + [['x', 1]])
        self.bad(rows, 'repeated or skipped key')

    def test_pixels(self):
        with self.assertRaisesRegex(ValueError, 'pixels 0'):
            check.check_guest(0, self.rows, self.trace, lambda seed, digest: None)

    def test_proof(self):
        text = self.trace.replace('OBS proof ', 'OBS proof wrong ', 1)
        with self.assertRaisesRegex(ValueError, 'proof order'):
            check.check_guest(0, self.rows, text, lambda seed, digest: None)

    def test_unknown_terminal(self):
        row = next(r for r in self.rows if r['passed'])
        bad = dict(row, passed=False, failure='RUN unknown')
        with self.assertRaisesRegex(ValueError, 'unknown replay'):
            check.check_row(bad, None, None, self.data[0, row['arm'], row['seed']]['discarded'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
