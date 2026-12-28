"""Deterministic negative controls against the frozen evidence."""
import json
from copy import deepcopy
from pathlib import Path
import unittest

from check import check, complete, PLAN


ROWS = [json.loads(line) for line in Path(__file__).with_name("results.jsonl").read_text().splitlines()]


class Checker(unittest.TestCase):
    def test_frozen(self):
        self.assertEqual(len(PLAN), 12)
        self.assertEqual(check(ROWS), [layout != "long" for env, layout, arm in PLAN])
        for arm in ("mako", "cua"):
            for layout in ("note", "styled", "long"):
                self.assertEqual(sum(a == arm and l == layout for e,l,a in PLAN[::2]), 1)

    def test_missing_duplicate_order(self):
        for batch in ([], ROWS[1:], ROWS + ROWS, [ROWS[1]] + ROWS[1:], ROWS[::-1]):
            with self.assertRaises(ValueError):
                check(batch)
        batch = deepcopy(ROWS)
        batch[1]["nonce"] = batch[0]["nonce"]
        with self.assertRaises(ValueError):
            check(batch)

    def test_false_pass(self):
        self.assertFalse(complete(dict(ROWS[2], passed=True)))
        for key, value in dict(error="unknown", stage="save", passed=1, effects=["save"],
                               target_after="original", decoy_intact=1, fixture_closed=False,
                               receipts=["stale refused", "x", "Control+s", "Control+s"],
                               workflow_us=1, total_us=1, steps_us=[], observations=[]).items():
            with self.subTest(key=key):
                self.assertFalse(complete(dict(ROWS[0], **{key:value})))

    def test_evidence(self):
        for index in range(8):
            for col in range(5):
                row = deepcopy(ROWS[0])
                row["checks"][index][col] = "0"*64
                self.assertFalse(complete(row))
        for key, value in (("nodes", True), ("stale_reads", 5), ("text_visible", False)):
            row = deepcopy(ROWS[1])
            row["observations"][1][key] = value
            self.assertFalse(complete(row))

    def test_wrapper(self):
        batch = deepcopy(ROWS)
        batch[0] = dict(env="A", layout="note", arm="cua", stage="wrapper", passed=False)
        self.assertFalse(check(batch)[0])


if __name__ == "__main__":
    unittest.main()
