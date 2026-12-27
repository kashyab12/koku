from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from client import condition, PROBE
from targeted import checked_step


def reply(status, generation=1, cause=0, verified=0):
    return SimpleNamespace(status=status, cause=cause, verified=verified, generation=generation)


class Plans(unittest.TestCase):
    def setUp(self):
        self.worker = Mock()
        self.worker.wait.return_value = reply(1)
        self.before = condition("textbox", "", "0")
        self.after = condition("textbox", "", "7")

    def send(self):
        return checked_step(self.worker, self.before, self.after, key="7")

    def test_unknown_never_replayed(self):
        for receipt in (reply(-2, cause=-3), reply(-3, verified=1), reply(-3, cause=-3),
                        reply(-1), reply(0), reply(1), reply(-5)):
            self.worker.run.reset_mock()
            self.worker.run.return_value = receipt
            with self.assertRaises(RuntimeError):
                self.send()
            self.worker.run.assert_called_once()
            self.worker.call.assert_not_called()

    def test_refresh_before_replanning(self):
        self.worker.run.side_effect = [reply(-3), reply(1, verified=1)]
        self.worker.call.return_value = reply(1, 27)
        self.assertEqual(self.send(), 1)
        self.assertEqual(self.worker.call.call_args.args, (PROBE, self.before))
        self.assertEqual(int.from_bytes(self.worker.run.call_args.args[0][:8], "little"), 27)

    def test_changed_target(self):
        self.worker.run.return_value = reply(-3)
        self.worker.call.return_value = reply(0)
        with self.assertRaises(RuntimeError):
            self.send()
        self.worker.run.assert_called_once()

    def test_burst_requires_fresh_precondition(self):
        self.worker.run.side_effect = [reply(-3)] * 3
        self.worker.call.side_effect = [reply(1), reply(1), reply(0)]
        self.worker.wait.side_effect = [reply(1), reply(1, 3), reply(1, 4), reply(-6)]
        with self.assertRaisesRegex(RuntimeError, "observation 0"):
            checked_step(self.worker, self.before, self.after, toggle="7")
        self.assertEqual(self.worker.run.call_count, 3)
        self.assertEqual(self.worker.wait.call_args.args, (4,))

    def test_missing_generation(self):
        self.worker.wait.return_value = reply(1, 0)
        with self.assertRaises(RuntimeError):
            self.send()
        self.worker.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
