"""Offline checks for session validation and the paired latency calculation."""
import json
from pathlib import Path
import tempfile
import unittest

from report import load, percentile


class Results(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(percentile(iter(range(1, 121)), 95), 114)
        self.assertEqual(percentile([9, 3], 50), 3)

    def test_refuse_invalid_session(self):
        name = "layout-x11-1.json"
        raw = Path(__file__).parent / "raw" / name
        with tempfile.TemporaryDirectory() as tmp:
            for problem in ("duplicate", "missing", "disabled", "order"):
                data = json.loads(raw.read_text())
                rows = data["rows"]
                if problem == "duplicate":
                    rows.append(rows[0])
                elif problem == "missing":
                    rows.pop()
                elif problem == "disabled":
                    next(r for r in rows if r["task"] == "disabled")["outcome"] = "pass"
                else:
                    rows[0]["position"] ^= 1
                (Path(tmp) / name).write_text(json.dumps(data))
                with self.assertRaises(AssertionError, msg=problem):
                    load(Path(tmp), "layout", "x11", 1)


if __name__ == "__main__":
    unittest.main()
