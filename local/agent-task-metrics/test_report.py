import json
import unittest
from pathlib import Path

from report import checked, export, metrics, status


class Evidence(unittest.TestCase):
    def setUp(self):
        self.rows = list(map(json.loads, Path(__file__).with_name("raw.jsonl").read_text().splitlines()))

    def test_complete(self):
        checked(self.rows)
        for a, b in zip(self.rows[::2], self.rows[1::2]):
            x, y = metrics(a), metrics(b)
            self.assertLess(x["floor ms"], x["total ms"])
            for key in ("prompt_tokens", "key_tokens"):
                self.assertEqual(x[key], y[key])

    def test_incomplete_or_reordered(self):
        for rows in (self.rows[:-1], self.rows[::-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                checked(rows)

    def test_extra_dispatch(self):
        self.rows[0]["calls"]["press_key"] += 1
        with self.assertRaises(ValueError):
            checked(self.rows)

    def test_false_inference(self):
        self.rows[0]["tasks"][0]["steps"][0]["inference"] = 5
        with self.assertRaises(ValueError):
            checked(self.rows)

    def test_unknown_blocks(self):
        self.rows[1].update(passed=False, stage="action", error="RUN unknown")
        self.assertEqual(status(self.rows[1]), "unknown")
        result = export(self.rows[:12], "script", "test")[2]
        self.assertEqual(result["wall_screen"], "blocked")
        self.assertNotIn("wall_cua_over_mako", result["sessions"][0])

    def test_unverified(self):
        self.rows[-1]["tasks"][-1]["verified"] = False
        with self.assertRaises(ValueError):
            checked(self.rows)


if __name__ == "__main__":
    unittest.main()
