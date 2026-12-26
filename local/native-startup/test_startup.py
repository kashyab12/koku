from contextlib import chdir
import os
import socket
import tempfile
import unittest
from pathlib import Path

from adapters import Stop
from measure import check_peer, schedule
from report import summarize
from suite import answer, verify


class Startup(unittest.TestCase):
    def test_peer(self):
        with tempfile.TemporaryDirectory(dir=os.environ["MAKO_THREAD_SCRATCH_DIR"]) as home, \
                chdir(home), socket.socket(socket.AF_UNIX) as sock:
            path = Path("s")
            sock.bind(str(path))
            sock.listen(3)
            check_peer(path, os.getpid())
            with self.assertRaises(Stop):
                check_peer(path, os.getpid() + 1)

    def test_balance(self):
        rows = list(schedule())
        for arm in ("worker", "pin", "night"):
            for order in range(3):
                self.assertEqual(sum(r["arm"] == arm and r["order"] == order for r in rows), 4)
        with self.assertRaises(ValueError):
            summarize(rows)

    def test_stale_read(self):
        seed = 156900
        nodes = [(f"Line{i}", str((seed + i * 197) % 10007), None) for i in range(40)]
        actual = answer("ledger", nodes)
        audit = dict(largest=actual[0], deliveries=0, code=f"Batch{seed}")
        verify("ledger", actual, audit, seed)
        audit["code"] = f"Batch{seed + 1}"
        with self.assertRaises(Stop):
            verify("ledger", actual, audit, seed + 1)


if __name__ == "__main__":
    unittest.main()
