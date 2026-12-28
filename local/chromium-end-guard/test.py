"""Offline evidence regressions, including mutations of archived observations."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import unittest

from check import check, guards, load, plans, witnessed

root=Path(__file__).parent/'results'
first=load(root/'first')


class GuardEvidence(unittest.TestCase):
    def test_all_rows(self):
        for cohort,seeds in plans.items():
            rows=load(root/cohort)
            self.assertEqual([r['seed'] for r in rows], seeds.split())
            for r in rows:
                with self.subTest(seed=r['seed']), redirect_stdout(StringIO()):
                    check(root/cohort,r,cohort=='detail')

    def test_entry_drift(self):
        for row in (first[0],first[3]):
            self.assertGreater(row['counts'][0],512)
            self.assertEqual(row['dispatch'],[-3])
            self.assertEqual(row['exits'],[151])
            self.assertEqual(list(guards(row,False)),[
                (3,3,4,4,9,'entry','generation',0,
                 [(4,'post','PropertyChange','accessible-name',0,-1,'')])])

    def reject(self,row):
        with redirect_stdout(StringIO()), self.assertRaises(AssertionError):
            check(root/'first',row,False)

    def test_source_classification(self):
        detail=load(root/'detail')
        row=next(r for r in detail if r['seed']=='7531')
        self.assertEqual(row['dispatch'],[-3])
        self.assertEqual(list(guards(row,True)),[
            (3,3,4,4,9,'entry','generation',0,
             [(4,'post','PropertyChange','accessible-name',0,-1,'SOURCE 0 0 -1 -1 -1')])])
        # Positive control for path comparison and bounded event retention.
        complete=next(r for r in detail if r['seed']=='4612')
        changes=next(guards(complete,True))[-1]
        self.assertEqual(len(changes),16)
        self.assertEqual(changes[0][1:],('verify','TextChanged','delete',0,0,'SOURCE 0 0 79 1 1'))

    def test_generation_comparison_and_emission(self):
        for old,new in [('4 4 9','4 3 9'),('generation 0','generation 1')]:
            row=deepcopy(first[0])
            row['guard'][0]=row['guard'][0].replace(old,new)
            self.reject(row)

    def test_uncertain_stays_unknown(self):
        row=deepcopy(first[1])
        self.assertEqual(row['dispatch'],[1])
        self.assertEqual(row['exits'],[103])
        self.assertEqual(row['failure'],'RUN unknown, cause stale, verified 0')
        self.assertEqual(row['after_failure'],['initial','intact','closed'])
        self.assertEqual([e['key'] for e in row['events'] if e['event']=='keydown'],['End'])
        row['attempt'].append('End')
        self.reject(row)

    def test_replacement_focus_and_trust(self):
        for k,v in [('same',False),('connected',False),('active','guard'),('trusted',False)]:
            row=deepcopy(first[2])
            self.assertTrue(witnessed(row))
            next(e for e in row['events'] if e['event']=='keydown')[k]=v
            self.assertFalse(witnessed(row))
            self.reject(row)

    def test_cancelled_cannot_count_as_verified(self):
        row=deepcopy(first[2])
        row['dispatch'][0]=-5
        self.reject(row)


if __name__=='__main__':
    unittest.main(verbosity=2)
