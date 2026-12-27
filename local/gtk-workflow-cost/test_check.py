"""The independent observer must see every release, including the last one."""
from copy import deepcopy
import unittest
from check import validate


class Endpoints(unittest.TestCase):
    def setUp(self):
        self.row = dict(task="calc", effects=["7", "72", "7", "76"], wall_ms=1,
                        bytes=128, steps_us=[["bind", 20]], releases=[27] * 4,
                        events=[[[k, 1], [k, 0]] for k in ("7", "2", "<-", "6")])

    def test_complete(self):
        validate(self.row)

    def test_incomplete(self):
        for field in ("effects", "events", "releases"):
            row = deepcopy(self.row)
            row[field].pop()
            with self.assertRaises(ValueError):
                validate(row)

    def test_crossed_signals(self):
        self.row["events"][0][1][0] = "6"
        with self.assertRaises(ValueError):
            validate(self.row)

    def test_missing_press(self):
        self.row["events"][1].pop(0)
        with self.assertRaises(ValueError):
            validate(self.row)

    def test_partial_clock(self):
        self.row["steps_us"].append(["release", 2000])
        with self.assertRaises(ValueError):
            validate(self.row)


if __name__ == "__main__":
    unittest.main()
