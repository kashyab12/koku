import copy, unittest
from audit import audit, archive


class Audit(unittest.TestCase):
    def test_incomplete_boot_rejected(self):
        with self.assertRaises(AssertionError):
            audit(archive()[:3])

    def test_evidence(self):
        rows = archive()
        audit(rows)
        normal = next(i for i,r in enumerate(rows) if r.get('reopened'))
        disconnect = next(i for i,r in enumerate(rows) if r.get('steps') and 'beforeKill' in r['steps'][-1])
        for mutate in [
            lambda r:r.pop(),
            lambda r:r[normal]['after1']['events'].pop(),
            lambda r:r[normal]['after2']['samples'][3].__setitem__(2,False),
            lambda r:r[normal]['after3']['live'][0][0].__setitem__(3,'wrong'),
            lambda r:r[normal]['after4']['tabs'][1].__setitem__(0,False),
            lambda r:r[normal]['steps'][4]['grant'].update(session='other'),
            lambda r:r[normal].pop('reopened'),
            lambda r:r[normal]['readTicket'].update(op='save'),
            lambda r:r[normal]['timeline'][0].update(seq=2),
            lambda r:r[normal]['timeline'][-1].update(epoch=999),
            lambda r:r[normal]['server'].insert(-2,'save5'),
            lambda r:r[disconnect]['steps'][-1].update(exit=0),
            lambda r:r[disconnect]['steps'][-1]['ledger'].clear(),
            lambda r:r[disconnect]['server'].append('edit5')
        ]:
            changed = copy.deepcopy(rows)
            mutate(changed)
            with self.assertRaises(AssertionError):
                audit(changed)

    def test_synthetic_stop_is_a_failure(self):
        rows = archive()
        index = next(i for i,r in enumerate(rows) if r.get('reopened'))
        row = rows[index]
        row.pop('reopened')
        for i in range(3,7): row.pop('after'+str(i))
        row['steps'] = row['steps'][:3]
        key = row['steps'][-1]['grant']['id']
        row['steps'][-1]['ledger'][key] = 'refused'
        row['server'] = row['server'][:6]+['refused3','closed3']
        row['failure'] = 'AssertionError'
        log = row['timeline']
        del log[next(i for i,e in enumerate(log) if e['id']==key)+1:]
        start = log[-1]['start']
        log.append(dict(seq=len(log)+1,kind='invalidate',detail='tabs',id=None,start=None,epoch=start+1))
        log.append(dict(seq=len(log)+1,kind='refused',detail='epoch',id=key,start=start,epoch=start+1))
        state = copy.deepcopy(row['after2'])
        row['stop'] = dict(id=row['readTicket']['id'],samples=state.pop('samples'),
                           diskAgain=[True,True],state=state,timeline=log)
        audit(rows)
        for mutate in [lambda r:r.pop('failure'),lambda r:r.pop('stop'),
                       lambda r:r['stop'].update(id=key),
                       lambda r:r['stop']['samples'][1].__setitem__(2,False),
                       lambda r:r['stop']['diskAgain'].__setitem__(1,False),
                       lambda r:r['stop']['state']['events'].append(['save',1,2,True]),
                       lambda r:r['timeline'][-1].update(detail='bogus'),
                       lambda r:r['server'].append('edit3')]:
            changed = copy.deepcopy(rows)
            mutate(changed[index])
            with self.assertRaises(AssertionError):
                audit(changed)
