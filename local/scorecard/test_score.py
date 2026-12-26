"""Run directly or with unittest discovery. No driver or fixture processes."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import score

ROOT = Path(os.environ.get("SCORECARD_ROOT", score.HERE.parent))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = score.build(ROOT)
        cls.suites = {s["name"]: s for s in cls.data["suites"]}

    def setUp(self):
        self.src = score.Inputs(ROOT)

    def test_snapshot(self):
        self.assertEqual(len(self.data["sha256"]), 77)
        self.assertEqual(len(self.suites), 31)
        self.assertTrue(self.data["recorded"])
        self.assertEqual(self.data["windows_race_refusals"], 3)
        self.assertIsNone(self.data["installed_storage_bytes"])
        self.assertTrue(all(c["status"] != "both ranks" for s in self.suites.values()
                            for c in s["cards"]))

    def test_recorded_markdown(self):
        self.assertEqual((score.HERE / "SCORE.md").read_bytes(),
                         score.markdown(self.data).encode())

    def test_snapshot_lock_independent_of_schema(self):
        with patch.object(score, "SNAPSHOT", "stale"):
            with self.assertRaisesRegex(ValueError, "digest"):
                score.build(ROOT)
            self.assertFalse(score.build(ROOT, review=True)["recorded"])

    def test_deterministic(self):
        other = score.build(ROOT)
        self.assertEqual(json.dumps(self.data, sort_keys=True), json.dumps(other, sort_keys=True))
        self.assertEqual(score.markdown(self.data), score.markdown(other))

    def test_no_credit_for_failed_work(self):
        for c in self.suites["real-apps results"]["cards"]:
            self.assertIsNone(c["target"])
            self.assertIsNone(c["mako"]["matched"])
            self.assertIsNone(c["mako"]["per_completion"])
            self.assertGreater(c["mako"]["all_attempts"]["wall_ms"]["total"], 0)
        c = self.suites["real-apps gtk-workflows-repeat"]["cards"][1]
        self.assertEqual(c["status"], "pilot")
        self.assertAlmostEqual(c["mako"]["matched"]["read_ms"]["mean"], 1148.4985)
        self.assertGreater(c["target"]["mean"]["factor_needed"], 41)

    def test_false_success_and_missing_steps(self):
        for key, value in (("effects", ["edited"]), ("steps_us", [["bind", 1]]),
                           ("passed", 1), ("arm", "mako"), ("error", "uncertain"),
                           ("driver_cpu_ms", True), ("app_cpu_ms", -1)):
            rows = self.src.lines("real-apps/gtk-workflows.jsonl")
            rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                score.workflow(rows, "fixture")

    def test_smoke(self):
        for key, value in (("sequential_effects", False), ("token_without_pid_check", 1),
                           ("click_still_lands", 20), ("p95_us", 1), ("click_us", [1]*19)):
            rows = self.src.lines("conformance/integrated.jsonl")
            rows[2][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                score.smoke(rows, "fixture")

    def test_linux_damage(self):
        folder = "linux-cpp/integrated"
        for fault in ("duplicate", "control", "missing", "negative", "position", "size"):
            data = self.src.lines(folder+"/pipeline-x11-1.json")[0]
            rows = data["rows"]
            if fault == "duplicate":
                rows[2] = rows[0]
            elif fault == "control":
                rows[-1]["outcome"] = "pass"
            elif fault == "missing":
                rows.pop()
            elif fault == "negative":
                rows[0]["driver_ns"] = -1
            elif fault == "position":
                rows[0]["position"] = 1
            else:
                data["sizes"]["bin/worker"] = 0
            with self.subTest(fault=fault), patch.object(self.src, "read", return_value=json.dumps(data)):
                with self.assertRaises(ValueError):
                    score.linux(self.src, folder, "pipeline", "x11")

    def test_windows_damage(self):
        read = self.src.read
        for old, new in (("cua,refused", "cua,ok"), ("sticky cancellation", ""),
                         ("read,mako,", "read,cua,"), ("read,1,0,cua", "read,1,1,cua")):
            with self.subTest(old=old), patch.object(self.src, "read",
                    side_effect=lambda name: read(name).replace(old, new)):
                with self.assertRaises(ValueError):
                    score.windows(self.src, "batch", "standard")

    def test_ledger_pairing(self):
        for key, value in (("seed", "1"), ("order", "1"), ("arm", "full"),
                           ("observe", "nan"), ("cpu_us", "inf")):
            read = self.src.table

            def damaged(*args):
                rows = read(*args)
                rows[0][key] = value
                return rows

            with self.subTest(key=key), patch.object(self.src, "table", damaged):
                with self.assertRaises(ValueError):
                    list(score.ax(self.src))

    def test_startup_missing_launch(self):
        data = self.src.read("native-startup/startup.csv").splitlines()
        with patch.object(self.src, "read", return_value="\n".join(data[:-1])):
            with self.assertRaises(ValueError):
                score.startup(self.src)

    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            score.decode('{"passed": false, "passed": true}')

    def test_unmatched(self):
        result = score.card("partial", [[(score.sample(10, driver_ms=1), score.sample(100)),
                                       (score.sample(1, "failed", driver_ms=5), score.sample(1000))]])
        self.assertEqual(result["matched"], 1)
        self.assertIsNone(result["target"])
        self.assertEqual(result["mako"]["per_completion"]["driver_ms"], 6)
        self.assertEqual(result["mako"]["all_attempts"]["driver_ms"]["mean"], 3)
        self.assertEqual(result["mako"]["matched"]["driver_ms"]["mean"], 1)
        self.assertEqual(result["cua"]["matched"]["wall_ms"]["mean"], 100)
        self.assertEqual(result["cua"]["per_completion"]["wall_ms"], 550)
        c = self.suites["linux-cpp/integrated before x11"]["cards"][-1]
        self.assertEqual(c["matched"], 100)
        self.assertIsNone(c["target"])
        self.assertEqual(self.suites["linux-cpp/integrated before wayland"]["cards"][0]["status"],
                         "unsupported")

    def test_no_pooled_win(self):
        fast = (score.sample(1), score.sample(10))
        slow = (score.sample(2), score.sample(10))
        good = [fast]*20
        self.assertEqual(score.card("positive", [good]*3)["status"], "both ranks")
        self.assertEqual(score.card("pilot", [good]*2)["status"], "pilot")
        result = score.card("tail", [good, good, [fast]*18+[slow]*2])
        self.assertEqual(result["status"], "gap")
        self.assertEqual(result["mako"]["matched"]["wall_ms"]["p95"], 1)
        self.assertEqual(result["target"]["p95"]["factor_needed"], 2)


if __name__ == "__main__":
    unittest.main()
