import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import client_gate
import summary
from plan import plan


class Worker:
    TREE = 3
    words = staticmethod(lambda size: size)

    def __init__(self, waits=(), trees=((1, 12),)):
        self.waits = iter(waits)
        self.trees = iter(trees)
        self.calls = []
        self.trace = {}

    def wait(self, after=0, budget=0):
        self.calls.append(("wait", after, budget))
        status, generation = next(self.waits)
        return SimpleNamespace(status=status, generation=generation)

    def call(self, command, size, budget):
        assert (command, size, budget) == (3, 1048576, 5000)
        self.calls.append(("tree",))
        status, generation = next(self.trees)
        return SimpleNamespace(status=status, generation=generation)

    def observe(self, phase, app="pluma"):
        return client_gate.observe(self, self, self.trace, app, phase)


class TestClient(unittest.TestCase):
    def test_startup_resets_quiet_then_observes_after_event(self):
        worker = Worker([(1, 1), (1, 4), (-6, 0), (1, 10)])
        self.assertEqual(worker.observe((1, 1)).generation, 12)
        self.assertEqual(worker.calls[1:3], [("wait", 1, 48), ("wait", 4, 48)])
        self.assertEqual(worker.calls[3][:2], ("wait", 4))
        self.assertEqual(worker.calls[-1], ("tree",))

    def test_save_gate_before_fourth_then_fresh_fifth(self):
        worker = Worker([(1, 2), (1, 7), (1, 8), (-6, 0), (1, 10)], [(-3, 8), (1, 10), (1, 11)])
        self.assertEqual(worker.observe((2, 1)).generation, 10)
        self.assertEqual(worker.observe((2, 2)).generation, 11)
        self.assertEqual([c[0] for c in worker.calls], ["wait"] * 5 + ["tree"] * 3)

    def test_timeout_does_not_supply_generation(self):
        worker = Worker([(1, 5), (-6, 0)])
        self.assertEqual(worker.observe((2, 1)).generation, 12)
        self.assertNotIn("event_us", worker.trace)

    def test_invalid_generation_stops(self):
        for result in [(-2, 0), (1, 9), (1, 10)]:
            worker = Worker([(1, 10), result])
            with self.assertRaisesRegex(RuntimeError, "generation"):
                worker.observe((2, 1))
            self.assertEqual(len(worker.calls), 2)

    def test_only_stale_reads_can_repeat(self):
        for status in [-1, -2, -4, -5, -6, 0, -3]:
            count = 5 if status == -3 else 1
            worker = Worker(trees=[(status, 1)] * count)
            with self.assertRaises(RuntimeError):
                worker.observe((2, 2))
            self.assertEqual(len(worker.calls), count)

    def test_qt_reads_immediately(self):
        worker = Worker()
        self.assertEqual(worker.observe((1, 1), "featherpad").generation, 12)
        self.assertEqual(worker.calls, [("tree",)])

    def test_alternation_and_missing_rows(self):
        trials = list(plan())
        self.assertEqual(len(trials), 144)
        for app in ("pluma", "featherpad"):
            self.assertEqual([a for _, _, name, a in trials if name == app and a != "mako"],
                             ["cua", "client", "client", "cua"] * 12)
        with self.assertRaisesRegex(ValueError, "schedule"):
            summary.render([])

    def test_two_schedules_never_pool(self):
        with self.assertRaisesRegex(ValueError, "mode mismatch"):
            summary.validate_schedule([{"mode": "measure"}, {"mode": "single"}])

    def test_incomplete_receipts_and_reopen_rejected(self):
        row = json.loads(Path(__file__).with_name("probe.jsonl").read_text().splitlines()[0])
        self.assertTrue(summary.complete(row))
        for receipt in [[-3, 0, 0], [-2, -6, 0]]:
            bad = copy.deepcopy(row)
            bad["receipts"][4] = receipt
            self.assertFalse(summary.complete(bad))
        extra = copy.deepcopy(row)
        extra["calls"]["run"] += 1
        self.assertFalse(summary.complete(extra))
        changed = copy.deepcopy(row)
        changed["tasks"][1]["steps"][1]["key"] = "x"
        self.assertFalse(summary.complete(changed))
        del row["reopen"]
        self.assertFalse(summary.complete(row))


if __name__ == "__main__":
    unittest.main()
