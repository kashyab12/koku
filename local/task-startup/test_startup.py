import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import ready
import report


class Fake:
    TREE = "tree"
    words = staticmethod(lambda n: n)

    def __init__(self, waits, trees):
        self.worker = self
        self.waits = iter(waits)
        self.trees = iter(trees)
        self.calls = []

    def wait(self, after=0, budget=0):
        self.calls.append((after, budget))
        status, generation = next(self.waits)
        return SimpleNamespace(status=status, generation=generation)

    def call(self, command, size, budget):
        self.calls.append(command)
        status, generation = next(self.trees)
        return SimpleNamespace(status=status, generation=generation)

    def quiet(self):
        self.calls.append("quiet")
        return True

    def observe(self, gate=None):
        return ready.observe(self, {}, self, lambda fn, _: fn(), gate)


class Gate(unittest.TestCase):
    def test_events_before_tree_and_independent_quiet_after(self):
        fake = Fake([(-6, 5)], [(1, 5)])
        gate = SimpleNamespace(wait=lambda _: fake.calls.append("gate"))
        self.assertEqual(fake.observe(gate).generation, 5)
        self.assertEqual(fake.calls, ["gate", "tree", (5, 80)])

    def test_distinct_menu_names(self):
        layout = object.__new__(ready.Layout)
        done = []
        layout.loop = SimpleNamespace(quit=lambda: done.append(True))
        layout.names = set()
        for role, name in [("text", "x"), ("menu item", "a"), ("menu item", "a"), ("menu item", "b")]:
            self.assertFalse(done)
            source = SimpleNamespace(get_role_name=lambda: role, get_name=lambda: name)
            layout.changed(SimpleNamespace(source=source))
        self.assertEqual(done, [True])

    def test_stock_reads_immediately(self):
        fake = Fake([(-6, 5)], [(1, 5)])
        self.assertEqual(fake.observe().generation, 5)
        self.assertEqual(fake.calls, ["tree", (5, 80)])

    def test_stale_and_post_read_change_require_fresh_tree(self):
        fake = Fake([(1, 3), (-6, 3)], [(-3, 1), (1, 2), (1, 3)])
        self.assertEqual(fake.observe().generation, 3)
        self.assertEqual(fake.calls, ["tree", "quiet", "tree", (2, 80), "quiet", "tree", (3, 80)])

    def test_stop_on_unknown(self):
        for waits, trees in [([(-2, 1)], [(1, 1)]), ([], [(-2, 1)])]:
            fake = Fake(waits, trees)
            with self.assertRaises(RuntimeError):
                fake.observe()
            self.assertEqual(fake.calls.count("tree"), 1)

    def test_bounded_reads(self):
        fake = Fake([], [(-3, 1)] * 5)
        with self.assertRaisesRegex(RuntimeError, "layout"):
            fake.observe()
        self.assertEqual(fake.calls.count("tree"), 5)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.rows = list(map(json.loads, Path(__file__).with_name("raw.jsonl").read_text().splitlines()))

    def test_exact_plan(self):
        with self.assertRaises(ValueError):
            report.render(self.rows[:-1])
        with self.assertRaises(ValueError):
            report.render(self.rows[::-1])

    def test_actions_and_audits(self):
        self.assertTrue(all(report.complete(r) == r["passed"] for r in self.rows))
        row = next(r for r in self.rows if r["passed"] and r["arm"] == "ready")
        row["calls"]["run"] += 1
        self.assertFalse(report.complete(row))
        row["calls"]["run"] -= 1
        del row["tasks"][1]["steps"][-1]["verify"]
        self.assertFalse(report.complete(row))

    def test_no_partial_ratios(self):
        for row in self.rows:
            if row["arm"] == "ready" and row["number"] == 27:
                row["passed"] = False
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertFalse(report.render(self.rows))
        self.assertEqual(out.getvalue().count("withheld"), 4)


if __name__ == "__main__":
    unittest.main()
