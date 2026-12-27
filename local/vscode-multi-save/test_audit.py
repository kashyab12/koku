import copy, unittest
from audit import audit, load, archive


class Audit(unittest.TestCase):
    def test_incomplete_boot_rejected(self):
        with self.assertRaises(AssertionError):
            audit(load('boot1.jsonl'))

    def test_evidence(self):
        rows = archive()
        audit(rows)
        for mutate in [
            lambda r:r.pop(),
            lambda r:r[0]['after1']['events'].pop(),
            lambda r:r[0]['after2']['samples'][3].__setitem__(2,False),
            lambda r:r[0]['after3']['live'][0][0].__setitem__(3,'wrong'),
            lambda r:r[0]['after4']['tabs'][1].__setitem__(0,False),
            lambda r:r[0]['steps'][4]['grant'].update(session=r[1]['session']),
            lambda r:r[0].pop('reopened'),
            lambda r:r[1]['reserve'].update(version=4),
            lambda r:r[1]['server'].insert(-2,'save5'),
            lambda r:r[2]['steps'][-1].update(exit=0),
            lambda r:r[2]['steps'][-1]['ledger'].clear(),
            lambda r:r[2]['server'].append('edit5')
        ]:
            changed = copy.deepcopy(rows)
            mutate(changed)
            with self.assertRaises(AssertionError):
                audit(changed)
