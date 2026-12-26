import unittest
from pathlib import Path
from types import SimpleNamespace

from check import summarize
from unittest.mock import Mock, patch

from flows import Driver, key, measured, released, unique
from paired import schedule, variant
from report import report


class GuardTests(unittest.TestCase):
    def setUp(self):
        def require(ok, message):
            if not ok:
                raise RuntimeError(message)

        check = patch("flows.require", require, create=True)
        check.start()
        self.addCleanup(check.stop)

    def test_ambiguous_control(self):
        with self.assertRaisesRegex(RuntimeError, "2 matches"):
            unique([2, 5], "calculator")

    def test_missing_postcondition_does_not_send(self):
        with self.assertRaisesRegex(RuntimeError, "no worker predicate"):
            key(SimpleNamespace(worker=True), "Control+s", "alpha", "alpha")

    def test_uncertain_delivery_stops(self):
        row = {"steps_us": []}

        def unknown():
            raise EOFError("delivery unknown")

        with self.assertRaises(EOFError):
            measured(row, "save", unknown)
        self.assertEqual(len(row["steps_us"]), 1)

    def test_failed_close_prevents_rebinding(self):
        driver = Driver.__new__(Driver)
        driver.worker = Mock(binding=5)
        driver.worker.call.return_value.status = -2
        with patch("flows.CLOSE", 7, create=True), self.assertRaisesRegex(RuntimeError, "close"):
            driver.bind(42, "Other")
        driver.worker.bind.assert_not_called()

    def test_no_retry_after_unverified_action(self):
        for status in (-3, -2, 1):
            driver = Driver.__new__(Driver)
            driver.worker = Mock()
            driver.worker.run.return_value = SimpleNamespace(status=status, cause=0, verified=0)
            with self.assertRaises(RuntimeError):
                driver.run(b"command")
            driver.worker.run.assert_called_once()

    def reader(self, *responses):
        for key, value in (("TREE", 3), ("words", bytes)):
            symbol = patch("flows." + key, value, create=True)
            symbol.start()
            self.addCleanup(symbol.stop)
        driver = Driver.__new__(Driver)
        driver.worker = Mock()
        driver.worker.call.side_effect = responses
        driver.row = {"task": "calc"}
        return driver

    def test_only_fresh_unchecked_tree_permits_planning(self):
        driver = self.reader(
            SimpleNamespace(status=-3),
            SimpleNamespace(status=1, generation=7,
                            data='[{"role":"togglebutton","value":"checked"}]'),
            SimpleNamespace(status=1, generation=9,
                            data='[{"role":"togglebutton","value":"unchecked"}]'))
        driver.worker.wait.return_value.status = 1
        self.assertTrue(released(driver.read()))
        self.assertEqual(driver.generation, 9)
        self.assertEqual(driver.worker.wait.call_count, 1)
        self.assertEqual(driver.worker.wait.call_args.args, (7,))
        self.assertFalse(released([{"role": "togglebutton", "value": "mixed"}]))

    def test_no_release_is_not_success(self):
        driver = self.reader(SimpleNamespace(status=1, generation=4,
                                            data='[{"role":"togglebutton","value":"checked"}]'))
        driver.worker.wait.return_value.status = -6
        with self.assertRaisesRegex(RuntimeError, "wait -6"):
            driver.read()
        driver.worker.run.assert_not_called()

    def test_stable_dialog_requires_no_idle_timer(self):
        driver = self.reader(SimpleNamespace(status=1, generation=3, data="[]"))
        driver.row["task"] = "dialog"
        driver.read()
        driver.worker.wait.assert_not_called()
        self.assertEqual(driver.generation, 3)

    def test_paired_inputs(self):
        rows = list(schedule(2))
        self.assertEqual(len(rows), 48)
        for i in range(0, len(rows), 6):
            arms = [row[-1] for row in rows[i:i + 6]]
            self.assertEqual(arms[:3], arms[5:2:-1])
        variant(Path(__file__).with_name("flows.py").read_text())

    def test_unmatched_trials_excluded(self):
        rows = [dict(pair=i, reverse=j, task=task, arm=arm, passed=False)
                for i, j, task, arm in schedule(2)]
        for row in rows:
            if row["task"] == "dialog" and row["arm"] == "mako":
                row.update(passed=True, effects=["opened", "closed"])
        summary = next(r for r in report(rows) if r["task"] == "dialog" and r["arm"] == "mako")
        self.assertEqual(summary["passed"], 4)
        self.assertIsNone(summary["calls_ms"])

    def test_partial_results_rejected(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summarize([])


if __name__ == "__main__":
    unittest.main()
