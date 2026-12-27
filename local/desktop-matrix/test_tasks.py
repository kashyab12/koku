import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import check
import tasks


class Audit(unittest.TestCase):
    def test_disk(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(Path, "home", return_value=Path(directory)):
            home = Path(directory)
            tasks.code(home, "1234")
            self.assertEqual(tasks.disk("1234"), ["clean", True])
            target = home / "A1234.txt"
            before = target.read_bytes()
            self.assertGreater(len(before), 2**21)
            target.write_bytes(b"x"+before)
            self.assertEqual(tasks.disk("1234"), ["edited", True])
            target.write_bytes(b"x"+before[:-1])
            (home / "B1234.txt").write_bytes(before)
            self.assertEqual(tasks.disk("1234"), ["other", False])

    def test_fixture(self):
        page = tasks.orders("1234")
        for value in ("A1234", "B1234", "Z1234", "xA1234"):
            self.assertIn('value="'+value+'"', page)
        self.assertIn("show(100000)", page)
        self.assertNotIn("SEED", page)

    def test_unknown_stops(self):
        row = dict(seed="1234", audits=[])
        with patch.multiple(tasks, create=True, measured=lambda r, n, f, *a: f(*a),
                            require=self.assertTrue, inspect=lambda _: ["first", "intact", "closed"],
                            grab=Mock(), active=lambda pid: "orders", read=Mock()), \
                patch.object(tasks, "send", side_effect=RuntimeError("unknown")) as key:
            with self.assertRaisesRegex(RuntimeError, "unknown"):
                tasks.browser_task(row, Mock(), 1, "orders")
            key.assert_called_once()
            self.assertFalse(row["audits"])

    def test_incomplete(self):
        rows = [dict(app=b, arm=a, seed=c, passed=False, failure="unknown",
                     steps_us=[], tree_bytes=[]) for a, b, c in check.PLAN]
        self.assertEqual(check.summary(rows)["firefox mako"]["failed"]["n"], 2)
        with self.assertRaises(ValueError):
            check.summary(rows[1:])
        rows[2].update(passed=True, audits=[])
        with self.assertRaises(ValueError):
            check.summary(rows)

    def test_diagnostic_is_separate(self):
        rows = [dict(app=b, arm=a, seed=c, diagnostic=True, passed=False, failure="unknown",
                     steps_us=[], tree_bytes=[]) for a, b, c in check.PLAN if a == "mako"]
        with self.assertRaises(ValueError):
            check.summary(rows)
        self.assertEqual(check.summary(rows, True)["firefox mako"]["failed"]["n"], 2)

    def test_receipt_without_save(self):
        rows = [dict(app=b, arm=a, seed=c, passed=True, audits=check.KEYS[b],
                     tree_match=[True]*len(check.KEYS[b]), tree_bytes=[20]*len(check.KEYS[b]),
                     steps_us=[[k, 3] for k in check.KEYS[b]], disk=["edited", True],
                     total_us=10, workflow_us=9, driver_cpu_ms=1, rss_start_kib=22,
                     rss_end_kib=23, last=["edited", "intact", "closed"]) for a, b, c in check.PLAN]
        self.assertEqual(check.summary(rows)["vscode mako"]["passed"]["total_us"], [10, 10])
        rows[0]["disk"][0] = "clean"
        with self.assertRaises(ValueError):
            check.summary(rows)
        rows[0]["disk"][0] = "edited"
        rows[1]["last"][1] = "changed"
        with self.assertRaises(ValueError):
            check.summary(rows)


if __name__ == "__main__":
    unittest.main()
