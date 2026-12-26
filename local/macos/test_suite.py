"""Synthetic protocol and answer checks. No desktop, drivers, or network."""
import csv
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from adapters import Stop
from summary import report
from suite import answer, cua_read, verify


class Fake:
    target = dict(pid=7, window_id=8)

    def __init__(self):
        self.data = dict(self.target, tree_markdown=(
            '  - [1] AXTextField = "🧭東京123456" (Entry) [actions=[confirm]]\n'
            '  - [2] AXTextField = "Other123456" (Reserve)\n'
            '  - AXStaticText = "Batch123456"\n'),
            elements=[dict(label="Entry", value="🧭東京123456"),
                      dict(label="Reserve", value="Other123456")])
        self.blocks = []

    def call(self, row, tool, **args):
        if tool != "get_window_state" or args != dict(
                include_accessibility_tree=True, include_screenshot=False,
                full_output=row["full"]):
            raise AssertionError("unexpected tool or scope")
        return dict(structuredContent=self.data, content=self.blocks)


class Checks(unittest.TestCase):
    def test_retired_batch(self):
        with Path(__file__).with_name("detail.csv").open() as src:
            historical = list(csv.DictReader(src))
        current = [row for row in historical if row["arm"] != "batch"]
        for rows, expected in [(historical, True), (current, False)]:
            with redirect_stdout(io.StringIO()) as output:
                report(rows)
            self.assertEqual("worker/batch" in output.getvalue(), expected)
            with self.assertRaises(ValueError):
                report(rows[:-1])

    def test_same_answer(self):
        fake = Fake()
        audit = dict(Entry="🧭東京123456", Reserve="Other123456", code="Batch123456", deliveries=0)
        for full in (True, False):
            nodes = cua_read(fake, dict(full=full), full)
            actual = answer("unicode", nodes)
            verify("unicode", actual, audit, 123456)
            with self.assertRaises(Stop):
                verify("unicode", actual, audit, 123457)
            with self.assertRaises(Stop):
                answer("unicode", nodes + [nodes[0]])
            with self.assertRaises(Stop):
                answer("unicode", nodes[:-1])

    def test_identity_and_image(self):
        fake = Fake()
        fake.data["pid"] += 1
        with self.assertRaises(Stop):
            cua_read(fake, dict(full=False), False)
        fake.data.update(fake.target)
        fake.blocks.append(dict(type="image"))
        with self.assertRaises(Stop):
            cua_read(fake, dict(full=True), True)

    def test_wrong_nonwinning_value(self):
        seed = 100070
        audit = dict(code=f"Batch{seed}", deliveries=0, largest=39)
        nodes = [(f"Line{i}", str(i * 197), None) for i in range(40)]
        verify("ledger", answer("ledger", nodes), audit, seed)
        nodes[0] = ("Line0", "1", None)
        with self.assertRaises(Stop):
            verify("ledger", answer("ledger", nodes), audit, seed)


if __name__ == "__main__":
    unittest.main()
