"""Negative checks for the evidence reader only."""
import unittest
from evidence import actions, interval


class Trace(unittest.TestCase):
    def setUp(self):
        self.lines = ['OBS probe 10 1 1']
        for g in (10, 11):
            self.lines.extend([
                f'OBS property sender=:1.1 bound=:1.1 path=/org/a11y/atspi/accessible/{g} '
                f'detail=accessible-parent gen={g}->{g+1} tree=9 chain=0 sealed=1 sent=1 outside=0',
                'OBS event PropertyChange other'])
        self.lines.append('OBS probe 12 1 -3')

    def test_interval(self):
        self.assertEqual(interval(self.lines, 0, 5), [10, 11])

    def test_dropped(self):
        self.assertRaises(ValueError, interval, self.lines[:1]+self.lines[3:], 0, 3)

    def test_reordered(self):
        self.lines[1], self.lines[3] = self.lines[3], self.lines[1]
        self.assertRaises(ValueError, interval, self.lines, 0, 5)

    def test_other_owner_or_chain(self):
        for old, new in [('bound=:1.1', 'bound=:1.2'), ('chain=0', 'chain=1')]:
            self.assertRaises(ValueError, interval, [s.replace(old, new) for s in self.lines], 0, 5)

    def test_duplicate_dispatch(self):
        lines = ['OBS final key=x', 'OBS dispatch 9 1', 'OBS dispatch 10 1'] + self.lines
        with self.assertRaisesRegex(ValueError, 'dispatch count'):
            list(actions(lines, dict(steps_us=[['x', 1]])))


if __name__ == '__main__':
    unittest.main()
