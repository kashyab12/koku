"""Regression checks on real session data. Run with assertions enabled."""
import json
from pathlib import Path
import sys
import unittest

from report import pairs, quantiles


class Checks(unittest.TestCase):
    def setUp(self):
        self.session = json.loads((folder / "paced-x11-1.json").read_text())
        self.records = self.session["records"]

    def rejects(self):
        with self.assertRaises((AssertionError, KeyError)):
            list(pairs(self.session))

    def test_complete(self):
        self.assertEqual(len(list(pairs(self.session))), 160)
        self.assertEqual(quantiles(iter(range(1, 21))), "10/19")
        self.assertEqual(quantiles([]), "-")

    def test_missing_partner(self):
        self.records.pop(1)
        self.rejects()

    def test_duplicate(self):
        self.records.append(self.records[-1])
        self.rejects()

    def test_replay(self):
        next(r for r in self.records if r["task"] == "press" and r["driver"] == "md")["sends"] = 2
        self.rejects()

    def test_stale_negative(self):
        next(r for r in self.records if r["task"] == "stale")["outcome"] = "pass"
        self.rejects()

    def test_no_score_for_refusal(self):
        self.records[-1]["total_us"] = 5
        self.rejects()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    folder = Path(sys.argv.pop(1))
    unittest.main()
