import unittest
from unittest.mock import Mock, patch

from client import Response, condition, step
from targeted import checked_step


def answer(status, generation=1, cause=0, verified=0):
    return Response(1, status, cause, verified, generation, 0, 0, 0, b"")


class Plans(unittest.TestCase):
    def setUp(self):
        self.worker = Mock()
        self.before = condition("button", "Cancel")
        self.after = condition("dialog-closed", "Open File")
        self.worker.wait.side_effect = [answer(1), answer(1, 3), answer(1, 4),
                                        answer(-6), answer(1, 7)]

    def send(self):
        return checked_step(self.worker, self.before, self.after, key="Escape", chooser=True)

    def test_fresh_after_stale(self):
        self.worker.run.side_effect = [answer(-3), answer(1, verified=1)]
        self.assertEqual(self.send(), 1)
        self.worker.call.assert_not_called()
        self.assertEqual(self.worker.wait.call_count, 5)
        self.assertEqual(self.worker.run.call_args.args,
                         (step(7, 6, self.before, self.after, value="Escape"),))

    def test_no_replay(self):
        for result in (answer(-2, cause=-3), answer(-3, cause=-5), answer(-3, verified=1),
                       answer(-1), answer(-5), answer(0), answer(-6), answer(1), EOFError()):
            self.worker.wait.side_effect = [answer(1)]
            self.worker.run.reset_mock()
            self.worker.run.side_effect = [result]
            with self.assertRaises((RuntimeError, EOFError)):
                self.send()
            self.worker.run.assert_called_once()

    def test_cancel_drain(self):
        self.worker.run.return_value = answer(-3)
        self.worker.wait.side_effect = [answer(1), answer(1, 2), answer(-5)]
        with self.assertRaisesRegex(RuntimeError, "burst wait -5"):
            self.send()
        self.worker.run.assert_called_once()

    def test_budget(self):
        self.worker.run.return_value = answer(-3)
        with patch("targeted.monotonic_ns", side_effect=[0, 1, 4_999_000_000, 5_000_000_000]):
            with self.assertRaises(TimeoutError):
                self.send()
        self.worker.run.assert_called_once()
        self.assertEqual(self.worker.wait.call_args.kwargs["budget"], 1)

    def test_wrong_dialog(self):
        self.after = condition("dialog-closed", "Other")
        with self.assertRaises(ValueError):
            self.send()
        self.worker.wait.assert_not_called()


if __name__ == "__main__":
    unittest.main()
