import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import report

HERE = Path(__file__).resolve().parent


class TestReport(unittest.TestCase):
    def test_frozen_evidence(self):
        output = io.StringIO()
        with redirect_stdout(output):
            report.report(HERE / "raw")
        self.assertEqual(output.getvalue(), (HERE / "summary.txt").read_text())

    def test_no_silent_exclusions(self):
        lines = (HERE / "raw/batch2.jsonl").read_text().splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "batch3.jsonl").write_bytes((HERE / "raw/batch3.jsonl").read_bytes())
            target = folder / "batch2.jsonl"
            for change in ({"failure": {"receipt": [-2, -1, 0]}}, {"order": 1},
                           {"readMs": [1]}, {"clicks": 4}, {"checks": [-3, 1]}):
                with self.subTest(change=change):
                    row = json.loads(lines[1])
                    row.update(change)
                    target.write_text("\n".join([lines[0], json.dumps(row), *lines[2:]]))
                    with self.assertRaises(ValueError):
                        report.load(folder)
            target.write_text("\n".join(lines[:-1]))
            with self.assertRaises(ValueError):
                report.load(folder)


if __name__ == "__main__":
    unittest.main()
