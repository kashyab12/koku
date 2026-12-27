import json
import unittest
from copy import deepcopy
from pathlib import Path

from verify import verdict, verify, digest, dirty, original, tail


class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.control, cls.changed, cls.loss = [
            json.loads(line) for line in Path('boot1.jsonl').read_text().splitlines()]

    def test_reference(self):
        for row in (self.control, self.changed, self.loss):
            verify(row)
        self.assertEqual(verdict(self.control), 'verified')
        self.assertEqual(verdict(self.changed), 'divergent')
        self.assertEqual(verdict(self.loss), 'unknown')

    def test_missing(self):
        for field in ('ready','before','after','final','state','pageA','pageAtCommit'):
            row = deepcopy(self.control)
            del row[field]
            self.assertNotEqual(verdict(row), 'verified', field)
        for phase in ('after','final'):
            for key in self.control[phase]:
                row = deepcopy(self.control)
                del row[phase][key]
                self.assertNotEqual(verdict(row), 'verified', key)
            for key in self.control[phase]['disk']:
                row = deepcopy(self.control)
                del row[phase]['disk'][key]
                self.assertNotEqual(verdict(row), 'verified', key)

    def test_late_changes(self):
        for path, value in [
            (('disk','hashes',0), digest(dirty[0]+tail)),
            (('disk','hashes',1), digest(dirty[1])),
            (('disk','matchesOriginal',1), False),
            (('disk','matchesApproved',0), False),
            (('approved',0), digest(original[0])),
            (('editor',), False), (('group',), False),
            (('tabs',0,0), False), (('tabs',1,0), False),
            (('live',0,0,0), False), (('live',0,0,1), 3),
            (('live',1,0,2), False), (('live',1,0,3), digest(original[1])),
            (('live',0,0,4), False), (('invocations',), 2), (('invocations',), True)
        ]:
            row = deepcopy(self.control)
            target = row['final']
            for k in path[:-1]:
                target = target[k]
            target[path[-1]] = value
            self.assertNotEqual(verdict(row), 'verified', path)
        for event in (['save',0,2,True], ['change',1,3,True], ['close',0,2,True]):
            row = deepcopy(self.control)
            row['final']['events'].append(event)
            self.assertNotEqual(verdict(row), 'verified')

    def test_receipt_cannot_override_disk(self):
        row = deepcopy(self.control)
        row['final']['disk'] = self.changed['final']['disk']
        self.assertEqual(verdict(row),'divergent')

    def test_loss_dominates_even_if_disk_diverged(self):
        row = deepcopy(self.loss)
        row['final']['disk'] = self.changed['final']['disk']
        self.assertEqual(verdict(row),'unknown')

    def test_profile_label_is_not_evidence(self):
        row = deepcopy(self.changed)
        row['profile'] = 'control'
        self.assertEqual(verdict(row),'divergent')
