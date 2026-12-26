"""Offline checks of the public record. No driver or accessibility access."""
import csv
import unittest
from pathlib import Path

from report import check, probe_report, ranks


class ReportTests(unittest.TestCase):
    def test_reads(self):
        with Path(__file__).with_name("reads.csv").open() as src:
            rows = list(csv.DictReader(src))
        check(rows)
        first = next(x for x in rows if x["arm"] == "after" and x["pair"] == "1")
        for bad in (rows[:-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                check(bad)
        for change in (dict(disabled_seen="0"), dict(rows="39"), dict(seed="0"), dict(status="error")):
            with self.assertRaises(ValueError):
                check(dict(row, **change) if row is first else row for row in rows)

    def test_probes(self):
        with Path(__file__).with_name("probes.csv").open() as src:
            rows = list(csv.DictReader(src))
        for bad in (rows[:-1], rows + rows[:1], [dict(rows[0], order="1"), *rows[1:]]):
            with self.assertRaises(ValueError):
                probe_report(bad)
        self.assertEqual(ranks(range(1, 21)), "10.000/19.000")


if __name__ == "__main__":
    unittest.main()
