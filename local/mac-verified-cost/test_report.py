import csv
import io
import json
import unittest
from pathlib import Path

import report


class TestPlan(unittest.TestCase):
    def setUp(self):
        with Path(__file__).with_name("immediate.csv").open() as f:
            self.rows = list(csv.DictReader(f))

    def test_failed_attempts_remain(self):
        out = io.StringIO()
        report.export(report.index(self.rows, 1, 3), out)
        entries = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(entries), 6 * 3 * 2 * 2)
        self.assertEqual(sum(x["status"] == "failed" for x in entries),
                         sum(2 for r in self.rows if r["arm"] == "batch" and
                             r["pair"] != "0" and r["status"] != "verified"))
        self.assertTrue(all(a["order"] + b["order"] == 3 for a, b in zip(entries[::2], entries[1::2])))

    def test_missing(self):
        with self.assertRaises(ValueError):
            report.index(self.rows[1:], 1, 3)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            report.index(self.rows * 2, 1, 3)

    def test_mismatched(self):
        self.rows[0]["seed"] = "42"
        with self.assertRaises(ValueError):
            report.index(self.rows, 1, 3)

    def test_order(self):
        self.rows[-1]["order"], self.rows[-2]["order"] = self.rows[-2]["order"], self.rows[-1]["order"]
        with self.assertRaises(ValueError):
            report.index(self.rows, 1, 3)

    def test_nearest_rank(self):
        self.assertEqual(report.ranks([dict(x=n) for n in range(1, 21)], "x"), "10.000/19.000")


if __name__ == "__main__":
    unittest.main()
