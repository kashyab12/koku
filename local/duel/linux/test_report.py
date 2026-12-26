import unittest

from report import ratios, validate


def sample(i):
    v = 100 if (i//2+i%2) % 2 else 200
    return dict(backend="x11", run=1, pair=i//2, serial=i+1, lang="cpp" if v == 200 else "zig",
                clicks=i+1, value=f"edit-{i+1:03}", ok=True, discarded=[0]*6,
                stale=[-3, 0, 0, f"edit-{i+1:03}", i],
                edit=[1, 0, 1, f"edit-{i+1:03}", i],
                press=[1, 0, 1, f"edit-{i+1:03}", i+1], idle_kib=1, peak_kib=2,
                first_ns=v+10, bind_ns=v, warm_ns=[v, v*2, v*3], edit_ns=v, press_ns=v, cpu_us=v)


class Tests(unittest.TestCase):
    def setUp(self):
        self.rows = [sample(i) for i in range(26)]

    def test_pair_direction_and_exclusion(self):
        self.rows[0]["warm_ns"] = [9, 9, 9]
        pairs = validate(self.rows, "x11", 1)
        self.assertEqual(ratios(pairs, "warm_ns"), [[2, 2, 2]]*12)
        self.assertEqual(ratios(pairs, "edit_ns"), [[2]]*12)

    def test_stale_edit(self):
        r = self.rows[2]
        r["value"] = "read-003"
        r["edit"] = [-3, 0, 0, "read-003", 2]
        for key in ("stale", "press"):
            r[key][3] = "read-003"
        pairs = validate(self.rows, "x11", 1)
        self.assertEqual(len(ratios(pairs, "edit_ns")), 11)
        self.assertEqual(len(ratios(pairs, "press_ns")), 12)

    def test_reject(self):
        for bad in (dict(ok=False), dict(stale=1), dict(clicks=5), dict(lang="zig"),
                    dict(warm_ns=[1, 2]), dict(peak_kib=0), dict(cpu_us=-1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate([dict(self.rows[0], **bad)] + self.rows[1:], "x11", 1)
        with self.assertRaises(ValueError):
            validate(self.rows[:-1], "x11", 1)


if __name__ == "__main__":
    unittest.main()
