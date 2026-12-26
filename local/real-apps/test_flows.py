import unittest
from types import SimpleNamespace

from check import summarize
from unittest.mock import Mock, patch

from flows import Driver, key, measured, unique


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

    def test_partial_results_rejected(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summarize([])


if __name__ == "__main__":
    unittest.main()
