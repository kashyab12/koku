import tempfile
import unittest
from pathlib import Path

from report import expected_status, FIELDS, latency, read, summarize


class Report(unittest.TestCase):
    def test_target_requires_each_run_and_all_attempts(self):
        pairs = {(i, j): {"mako": ("ok", 10), "cua": ("ok", 101)}
                 for i in range(2) for j in range(20)}
        self.assertEqual(summarize(pairs)[0], "10×")
        for j in range(11):
            pairs[1, j]["cua"] = ("ok", 99)
        self.assertEqual(summarize(pairs)[0], "below 10×")
        pairs[0, 0]["mako"] = ("stale", 0)
        pairs[0, 1]["cua"] = ("error", 0)
        verdict, counts, times, _ = summarize(pairs)
        self.assertEqual((verdict, counts, len(times[0])), ("incomplete", [39, 39], 38))

    def test_control_depends_on_task_not_outcome(self):
        self.assertEqual(expected_status("x11", "disabled"), ("refused", "refused"))
        self.assertEqual(expected_status("wayland", "stale"), ("stale", "stale"))
        self.assertEqual(expected_status("windows", "minimized"), ("stale", "refused"))
        self.assertIsNone(expected_status("windows", "popup-press"))
        self.assertIsNone(expected_status("x11", "press"))

    def test_limits(self):
        pair = dict.fromkeys(("mako", "cua"), ("unsupported", 0))
        self.assertEqual(summarize({(1, 1): pair})[0], "unsupported")
        self.assertEqual(latency(range(1000, 21000, 1000)), "10.000 / 19.000")

    def test_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "samples.csv"
            first = "macos,read,1,0,mako,ok,1,\n"
            second = "macos,read,1,0,cua,ok,10,2\n"
            for bad in ["", first, second + first, second.replace("10", "nan"),
                        second.replace("10", "1"), second.replace("ok", "unknown")]:
                path.write_text(",".join(FIELDS) + "\n" + first + bad)
                with self.assertRaises(ValueError):
                    read([path])
            path.write_text(",".join(FIELDS) + "\n" + first + second)
            self.assertEqual(summarize(read([path])["macos", "read"])[0], "limited")


if __name__ == "__main__":
    unittest.main()
