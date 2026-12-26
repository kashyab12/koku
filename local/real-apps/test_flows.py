import unittest
from types import SimpleNamespace

from check import summarize
from flows import key, measured, unique


class GuardTests(unittest.TestCase):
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

    def test_partial_results_rejected(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summarize([])


if __name__ == "__main__":
    unittest.main()
