"""Reject missing evidence and avoid turning a failed task into a latency."""
import unittest
from check import EFFECTS, summarize


class Results(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(task=task, arm=arm, trial=i, effects=effects, passed=True,
                          decoy_intact=True, steps_us=[["read", i * 1000]], driver_cpu_ms=10)
                     for task, effects in EFFECTS.items()
                     for arm in ("before", "delta", "cua") for i in range(1, 4)]

    def test_failures(self):
        self.rows[0].update(passed=False, error="not verified")
        summary = list(summarize(self.rows, 3))
        self.assertEqual(summary[0]["operations_ms"], [2, 3])
        self.assertEqual(summary[0]["successes"], 2)
        for row in self.rows[:3]:
            row["passed"] = False
        self.assertIsNone(next(summarize(self.rows, 3))["operations_ms"])

    def test_evidence(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                list(summarize(rows, 3))
        self.rows[-1]["decoy_intact"] = False
        with self.assertRaises(ValueError):
            list(summarize(self.rows, 3))
        self.rows[-1]["decoy_intact"] = True
        self.rows[0]["effects"] = []
        with self.assertRaises(ValueError):
            list(summarize(self.rows, 3))


if __name__ == "__main__":
    unittest.main()
