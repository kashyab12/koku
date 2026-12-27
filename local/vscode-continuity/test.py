from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import run
import report

for folder in ("engine", "local/app-holdout", "local/conformance"):
    sys.path.insert(0, str(Path(folder).resolve()))
import client
import holdout
import observe_editor as obs


def reply(status=1, gen=1, nodes=None):
    data = b"" if nodes is None else json.dumps(nodes).encode()
    return client.Response(1, status, 0, 0, gen, len(data), 0, 0, data)


page = dict(role="textbox", name="editor", value="A4172\n012345")
tree = reply(nodes=[page])


class Acquisition(unittest.TestCase):
    def setUp(self):
        self.d = Mock()
        self.d.worker.wait.return_value = reply()
        self.row = dict(tree_bytes=[], tree_match=[])
        self.check = Mock()

    def read(self, *answers):
        self.d.worker.call.side_effect = answers
        obs.acquire(self.row, self.d, "A4172", self.check)

    def test_exact_page(self):
        self.read(reply(-2), reply(-3), reply(-6), tree)
        self.assertEqual(self.d.pre, client.condition("focused-textbox", "editor", page["value"]))
        self.assertEqual(self.row["tree_bytes"], [0, 0, 0, len(tree.data)])
        self.check.assert_called_once()

    def test_tail_changed(self):
        with self.assertRaisesRegex(RuntimeError, "focus changed"):
            self.d.worker.wait.return_value = reply(gen=2)
            self.read(tree, reply(gen=3, nodes=[dict(page, value="A4172\nother")]))

    def test_duplicate(self):
        with self.assertRaisesRegex(RuntimeError, "2 matches"):
            self.read(reply(nodes=[page, page]))

    def test_churn(self):
        self.d.worker.wait.return_value = reply(gen=2)
        with self.assertRaisesRegex(RuntimeError, "stale"):
            self.read(*[tree]*16)
        self.assertFalse(self.row["tree_match"])

    def test_deadline(self):
        with patch.object(obs, "monotonic", side_effect=[0, 46]):
            with self.assertRaisesRegex(RuntimeError, "timeout"):
                self.read(tree)
        self.d.worker.call.assert_not_called()

    def test_negative(self):
        for status in (-1, -4, -5, 0):
            with self.assertRaisesRegex(RuntimeError, "TREE"):
                self.read(reply(status))
        self.check.side_effect = RuntimeError("disk changed")
        with self.assertRaisesRegex(RuntimeError, "disk changed"):
            self.read(tree)
        self.assertFalse(self.row["tree_match"])

    def test_staged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = run.stage(root)
            subprocess.run(["sh", "-n"], input=script, text=True, check=True)
            for script in (root / run.matrix).glob("*.sh"):
                subprocess.run(["sh", "-n", script], check=True)
            path = root / run.matrix / "tasks.py"
            code = compile(path.read_text(), str(path), "exec")
            env = dict(__file__=str(path), __name__="test", client=client, h=holdout,
                       require=self.assertTrue, acquire=obs.acquire, measured=holdout.measured)
            exec(code, env)
            for status in (-2, -3, -5):
                self.d.worker.run.reset_mock()
                self.d.worker.call.side_effect = [tree]
                self.d.worker.run.return_value = reply(status)
                with self.assertRaisesRegex(RuntimeError, "RUN"):
                    env["act"](dict(tree_bytes=[], tree_match=[], steps_us=[]), self.d,
                               "x", "A4172", "dirty", False, Mock(), self.check)
                self.d.worker.run.assert_called_once()

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            report.summary([])


if __name__ == "__main__":
    unittest.main()
