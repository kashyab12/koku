from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import experiment
import receipts as validate


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        root = Path(cls.directory.name)
        script = experiment.stage(root)
        subprocess.run(["sh", "-n"], input=script.encode(), check=True)
        sys.path.insert(0, str(root / "local/desktop-matrix"))
        import tasks
        cls.t = tasks

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def setUp(self):
        t = self.t
        t.target_name, t.sibling_name, text = t.fixture("ledger")
        t.original, t.sibling = text.encode(), text.encode()+b"protected tail\n"
        t.first_line = text.partition("\n")[0]
        self.home = Path(self.directory.name) / self._testMethodName
        self.home.mkdir()
        t.code(self.home, "ledger")

    def test_hidden_tail(self):
        t = self.t
        self.assertEqual(t.disk(self.home), ["clean", True])
        self.assertLess(len(t.pages(t.original.decode())["HOLDOUT_CLEAN"]), len(t.original)//10)
        (self.home / t.target_name).write_bytes(b"x"+t.original[:-1])
        self.assertEqual(t.disk(self.home), ["other", True])

    def test_sibling(self):
        t = self.t
        (self.home / t.sibling_name).write_bytes(t.original)
        self.assertEqual(t.disk(self.home), ["clean", False])

    def test_stop_before_input(self):
        t = self.t
        for focus, title, disk in [(False, t.target_name, ["clean", True]),
                                   (True, t.sibling_name, ["clean", True]),
                                   (True, t.target_name, ["clean", False])]:
            driver = Mock(worker=None)
            with patch.multiple(t, create=True, measured=lambda r, n, f, *a: f(*a),
                                require=self.assertTrue, active=lambda _: title, disk=lambda _: disk,
                                editor_focus=lambda *_: focus, read=Mock()), patch.object(t, "send") as send:
                with self.assertRaises(AssertionError):
                    t.editor_task({"seed": "ledger"}, driver, 1, t.target_name)
                send.assert_not_called()

    def test_ambiguous_focus(self):
        t = self.t
        app, window = Mock(), Mock()
        app.get_process_id.return_value = 123
        api = Mock()
        api.children.side_effect = [[app], [window]]
        with patch.multiple(t, create=True, Atspi=Mock(), h=api, row={}), \
                patch.object(t, "scan_window", side_effect=lambda _, text, found: found.extend([text, text])):
            self.assertFalse(t.scan_focus(123, "Watch at sunset"))

    def test_injected_receipt(self):
        rows = list(map(json.loads, Path(__file__).with_name("brief.jsonl").read_text().splitlines()))
        validate.injected(rows, "brief")
        trace = rows[1]["trace"]
        i = next(i for i, event in enumerate(trace) if event.startswith("injected "))
        j = next(j for j in range(i+1, len(trace)) if trace[j].startswith("observe "))
        old = trace[j].split()[1]
        trace[j] = f"observe {old} {old} 1"
        with self.assertRaises(ValueError):
            validate.injected(rows, "brief")

    def test_duplicate_run(self):
        with self.assertRaises(ValueError):
            validate.verify(dict(calls=["x", "Control+s", "Control+s"], passed=False))


if __name__ == "__main__":
    unittest.main()
