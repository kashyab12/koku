import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace as Obj
from unittest.mock import Mock
import unittest

from run import stage, matrix, study


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        for mode in (False, True):
            script = stage(root / str(mode), mode)
            subprocess.run(["sh", "-n", "-c", script], check=True)
        root /= "True"
        sys.path[:0] = [str(root / matrix), str(root / "engine"), str(root / "local/app-holdout")]
        import tasks, client, holdout
        tasks.client, tasks.h = client, holdout
        tasks.measured = lambda r, n, f, *args: f(*args)
        tasks.require = unittest.TestCase().assertTrue
        cls.tasks = tasks
        subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        str(study / "test.cpp"), "-o", str(root / "test")], check=True)
        subprocess.run([str(root / "test")], check=True)

    def exercise(self, trees, waits, failure):
        driver = Mock()
        worker = driver.worker
        worker.call.side_effect = [Obj(status=1, generation=i, data=json.dumps([
            dict(role="textbox", name=n, value="A") for n in names]).encode())
            for i, names in enumerate(trees, 1)]
        worker.wait.side_effect = [Obj(status=n, generation=2) for n in waits]
        audit = Mock()
        row = dict(audits=["End", "x"], tree_match=[], tree_bytes=[])
        with self.assertRaisesRegex((RuntimeError, AssertionError), failure):
            self.tasks.act(row, driver, "Enter", "A", "memo", True, audit)
        worker.run.assert_not_called()

    def test_unknown_after_delivery(self):
        driver = Mock()
        worker = driver.worker
        node = dict(role="textbox", name="Reference", value="A")
        worker.call.return_value = Obj(status=1, generation=2, data=json.dumps([node]).encode())
        worker.wait.side_effect = [Obj(status=-6), Obj(status=1, generation=2)]
        worker.run.return_value = Obj(status=-2, cause=-3, verified=0)
        row = dict(audits=["End", "x"], tree_match=[], tree_bytes=[])
        with self.assertRaisesRegex(RuntimeError, "RUN unknown, cause stale, verified 0"):
            self.tasks.act(row, driver, "Enter", "A", "memo", True, Mock())
        worker.run.assert_called_once()

    def test_duplicate(self):
        self.exercise([["Reference"]*2], [], "2 matches")

    def test_changed_target(self):
        self.exercise([["Reference"], ["Replacement"]], [1, 1], "focus changed")

    def test_cancel(self):
        self.exercise([["Reference"]], [-5], "wait failed")

    def test_churn(self):
        self.exercise([["Reference"]]*10, [1, 1]*10, "TREE stale")


if __name__ == "__main__":
    unittest.main()
