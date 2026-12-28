"""Regression checks on archived observations and the original unknown."""
import copy
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from check import load, check, PLAN

root = Path(__file__).parent/'results'
rows = load(root)


class Evidence(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual([r['arm']+':'+r['seed'] for r in rows], PLAN)
        for row in rows:
            with redirect_stdout(io.StringIO()):
                check(root, row)

    def test_negative_controls(self):
        self.assertEqual(rows[-2]['negative'], [0,0,0])
        self.assertEqual(rows[-1]['negative'], [-5,0,0])
        for r in rows[-2:]:
            self.assertFalse(r.get('attempt') or r['dispatch'])

    def test_missing_subscription(self):
        row = copy.deepcopy(next(r for r in rows if 'top' in [s[0] for s in r['spans']]))
        next(s for s in row['spans'] if s[0]=='RegisterEvent')[3] = 0
        with redirect_stdout(io.StringIO()), self.assertRaises(AssertionError):
            check(root, row)

    def test_no_replay(self):
        row = copy.deepcopy(next(r for r in rows if r.get('attempt')))
        row['attempt'].append('End')
        with redirect_stdout(io.StringIO()), self.assertRaises(AssertionError):
            check(root, row)

    def test_live_lookup_and_timing(self):
        for r in rows[:4]:
            if not r.get('attempt'):
                continue
            spans = r['spans']
            top = next(s for s in spans if s[0]=='top')
            calls = [name for name,t,d,result in spans if top[1]<=t<top[1]+top[2]
                     and name!='top' and result==1]
            self.assertCountEqual(calls,['GetChildren','GetRole','GetState','Get'])
            self.assertTrue(any(name=='GetConnectionUnixProcessID' and result==1
                                for name,t,d,result in spans))
            phases = {name:(t,d) for name,t,d,result in spans if name in ('transport','locate')}
            start,duration = phases['transport']
            gap = phases['locate'][0] - start - duration
            if r['arm']=='early':
                self.assertGreaterEqual(gap,dict(r['steps_us'])['launch'])
            else:
                self.assertLess(gap,dict(r['steps_us'])['bind'])

    def test_verified_workflow(self):
        from check import witnessed
        row = copy.deepcopy(rows[2])
        self.assertTrue(row['passed'] and witnessed(row))
        next(e for e in row['events'] if e['event']=='keydown')['trusted'] = False
        self.assertFalse(witnessed(row))

    def test_history(self):
        prior = load(Path('local/chromium-dialog-reliability/results'))
        old = next(r for r in prior if r['arm']=='mako' and r['seed']=='9285')
        self.assertEqual(old['failure'],'RUN unknown, cause timeout, verified 0')
        self.assertEqual(old['attempt'],['End'])
        self.assertFalse(old.get('ack') or old['passed'])


if __name__=='__main__':
    unittest.main()
