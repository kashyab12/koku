"""Exercise the guest client alone with a fresh HOME and no relay."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Restart(unittest.TestCase):
    def test_death_after_claim_before_send(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home)
            root = Path(__file__).resolve().parent
            command = [sys.executable, '-B']
            subprocess.run(command + ['-c', 'import client; client.create()'],
                           cwd=root, env=env, check=True)
            with subprocess.Popen(command + ['client.py', 'save'], cwd=root,
                                  env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True) as owner:
                try:
                    self.assertEqual(json.loads(owner.stdout.readline()), ['ready', 'approved'])
                    owner.stdin.write('go\n')
                    owner.stdin.flush()
                    self.assertEqual(json.loads(owner.stdout.readline()), ['claimed', 'unknown'])
                finally:
                    owner.kill()
                    owner.wait()

            for mode in ('save', 'cancel'):
                result = subprocess.run(command + ['client.py', mode], cwd=root,
                                        env=env, input='go\n', text=True,
                                        capture_output=True, check=True, timeout=10)
                self.assertEqual(list(map(json.loads, result.stdout.splitlines())),
                                 [['ready', 'unknown'], ['spent', 'unknown']])
