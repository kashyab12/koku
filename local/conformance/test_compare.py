import json
import unittest
from pathlib import Path

from compare import compare


class Comparison(unittest.TestCase):
    def test_archive(self):
        for name in ("integrated", "results"):
            path = Path(__file__).with_name(name + ".jsonl")
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            ratios = compare(rows)
            self.assertEqual(ratios["rss_kib"][1], rows[3]["rss_kib"] / rows[2]["rss_kib"])
            for invalid in (rows[:2], rows[1:] + rows[:1],
                            [dict(rows[0], sequential_effects=False), *rows[1:]],
                            [dict(rows[0], p95_us=0), *rows[1:]]):
                with self.assertRaises(ValueError):
                    compare(invalid)


if __name__ == "__main__":
    unittest.main()
