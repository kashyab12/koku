from pathlib import Path
import copy
import json
import unittest
from audit import audit
from verify import verdict


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [json.loads(line) for line in Path('boot2.jsonl').read_text().splitlines()]
        audit(cls.rows)

    def reject(self, index, path, replacement):
        rows = copy.deepcopy(self.rows)
        target = rows[index]
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = replacement
        with self.assertRaises(AssertionError):
            audit(rows)

    def test_interrupted(self):
        control,loss,_ = self.rows
        self.assertEqual(control['after'],loss['after'])
        self.assertEqual(control['final'],loss['final'])
        self.assertEqual(verdict(loss),'unknown')
        self.reject(1,['record'],'acknowledged')
        self.reject(1,['clients',4,1],'approved')
        self.reject(1,['server',-1],'sending')
        self.reject(1,['relay',5,0],'receipt')
        self.reject(1,['relay',7,1],1)
        self.reject(1,['exit'],0)

    def test_exclusivity(self):
        for i,row in enumerate(self.rows):
            self.reject(i,['clients',3,0],'claimed')
            self.reject(i,['server'],row['server']+['request'])
            self.reject(i,['relay',-1,0],'request')
            self.reject(i,['after','invocations'],True)
            self.reject(i,['final','events'],row['final']['events']+[['save',1,2,True]])

    def test_coverage(self):
        for i in range(3):
            for key in ('ready','before','after','final'):
                for j in (0,1):
                    self.reject(i,[key,'live',j,0,0],False)
                    self.reject(i,[key,'live',j,0,3],'')
                    self.reject(i,[key,'disk','hashes',j],'')
                    self.reject(i,[key,'tabs',j,0],False)
            self.reject(i,['errors'],['error'])
        with self.assertRaises(AssertionError):
            audit(self.rows[:-1])
        with self.assertRaises(AssertionError):
            audit(self.rows+self.rows)

    def test_failed_boot_is_rejected(self):
        failed = [json.loads(line) for line in Path('boot1.jsonl').read_text().splitlines()]
        self.assertEqual([row['profile'] for row in failed],['control','disconnect','cancel'])
        for row in failed:
            self.assertEqual(row['failure'][0],'PermissionError')
            self.assertEqual(row['server'],[])
            self.assertEqual(row['record'],'approved')
        with self.assertRaises(AssertionError):
            audit(failed)
