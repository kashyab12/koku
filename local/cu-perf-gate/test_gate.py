import json
import unittest
from hashlib import sha256
from pathlib import Path

import archive
import gate

HERE = Path(__file__).resolve().parent


def evaluate(plan, rows):
    data = b"".join(json.dumps(x).encode() + b"\n" for x in rows)
    return gate.report(dict(plan, rows_sha256=sha256(data).hexdigest()), data)["tasks"]


class GateTests(unittest.TestCase):
    def setUp(self):
        self.plan = dict(v=1, tasks=["edit"], kind="real", scope="end_to_end",
                         source="test only", revision="test", method="unit test",
                         fixture="test fixture", cua_version=gate.PIN, cua_sha256="a"*64,
                         pin_verified=True, independent=True, equivalent=True, load="isolated",
                         controls="passed", units={k: k for k in sorted(gate.METRICS)},
                         sessions=[dict(id=str(i), first="cua", pairs=20) for i in range(3)])
        self.rows = [dict(v=1, session=s["id"], pair=p, order=1+((p+i-1)%2), task="edit",
                          arm=a, status="verified", wall_ms=(100, 10)[i], cpu_ms=2,
                          startup_ms=p, peak_bytes=100+p, bytes=p)
                     for s in self.plan["sessions"] for p in range(1, 21)
                     for i, a in enumerate(gate.ARMS)]

    def test_archives(self):
        for name in archive.ARCHIVES:
            raw = (HERE.parent/"real-apps"/(name+".jsonl")).read_bytes()
            plan, data = archive.convert(name, raw)
            self.assertEqual((HERE/"evidence"/(name+".jsonl")).read_bytes(), data)
            self.assertEqual(gate.decode((HERE/"evidence"/(name+".json")).read_bytes()), plan)
            with self.assertRaises(ValueError):
                archive.convert(name, raw+b" ")
            tasks = gate.report(plan, data)["tasks"]
            self.assertEqual(len(tasks), 4)
            for t in tasks:
                self.assertTrue(t["insufficient_samples"])
                self.assertFalse(t["sustained_workflow_10x"])
                for run in t["sessions"]:
                    self.assertNotIn("peak_bytes", run["arms"]["mako"])
                    if name == "results":
                        self.assertEqual(t["wall_screen"], "blocked")
                        self.assertNotIn("wall_cua_over_mako", run)
                        self.assertEqual(run["arms"]["mako"]["outcomes"]["failed"], 1)
                    else:
                        self.assertEqual(t["wall_screen"], "pilot")
                        self.assertEqual(run["matched"], 1)
                        self.assertEqual(set(run["wall_cua_over_mako"]), {"mean"})
        calc = next(t for t in tasks if t["task"] == "calc")
        self.assertAlmostEqual(calc["sessions"][0]["wall_cua_over_mako"]["mean"], 343.248/1432.275)

    def test_threshold_and_tail(self):
        result = evaluate(self.plan, self.rows)[0]
        self.assertTrue(result["sustained_workflow_10x"])
        arm = result["sessions"][0]["arms"]["mako"]
        self.assertEqual(arm["peak_bytes"]["largest_observed"], 120)
        self.assertEqual(arm["bytes"]["per_verified"], 10.5)
        self.assertEqual(arm["startup_ms"]["verified"]["p95"], 19)
        self.rows[-1]["wall_ms"] = 1000
        self.rows[-3]["wall_ms"] = 10.000001
        result = evaluate(self.plan, self.rows)[0]
        self.assertFalse(result["sustained_workflow_10x"])
        self.assertEqual(result["minimum_wall_ratios"]["p50"], 10)
        self.assertLess(result["minimum_wall_ratios"]["p95"], 10)
        self.assertEqual(result["wall_screen"], "missed")

    def test_no_pooling(self):
        rows = self.rows + [dict(r, task="calc") for r in self.rows]
        for outcome in gate.OUTCOMES[1:]:
            rows[-1]["status"] = outcome
            rows[-1]["cpu_ms"] = 42
            edit, calc = evaluate(dict(self.plan, tasks=["edit", "calc"]), rows)
            self.assertTrue(edit["sustained_workflow_10x"])
            self.assertEqual(calc["wall_screen"], "blocked")
            self.assertNotIn("minimum_wall_ratios", calc)
            for run in calc["sessions"]:
                self.assertNotIn("wall_cua_over_mako", run)
            arm = calc["sessions"][-1]["arms"]["mako"]
            self.assertEqual(arm["cpu_ms"]["per_verified"], 80/19)
        del rows[-1]["cpu_ms"]
        calc = evaluate(dict(self.plan, tasks=["edit", "calc"]), rows)[1]
        self.assertIsNone(calc["sessions"][-1]["arms"]["mako"]["cpu_ms"]["per_verified"])

    def test_attribution(self):
        for change in [dict(equivalent=False), dict(pin_verified=False),
                       dict(cua_version="other"), dict(controls="failed")]:
            result = evaluate(dict(self.plan, **change), self.rows)[0]
            self.assertEqual(result["wall_screen"], "blocked")
            self.assertNotIn("wall_cua_over_mako", result["sessions"][0])
        for change in [dict(kind="synthetic"), dict(scope="component"), dict(load="shared"),
                       dict(load="unknown"), dict(controls="absent"), dict(independent=False)]:
            result = evaluate(dict(self.plan, **change), self.rows)[0]
            self.assertFalse(result["sustained_workflow_10x"])
        self.plan["sessions"].pop()
        result = evaluate(self.plan, self.rows[:80])[0]
        self.assertTrue(result["insufficient_samples"])
        self.assertEqual(result["wall_screen"], "pilot")

    def test_corruption(self):
        for change in [dict(order=2), dict(pair=True), dict(order=1.0), dict(v=2),
                       dict(status="pass"), dict(arm="other"), dict(wall_ms=0),
                       dict(bytes=0.5), dict(extra=2), dict(cpu_ms=-1), dict(cpu_ms=True),
                       dict(cpu_ms=float("nan")), dict(wall_ms=float("inf")), dict(peak_bytes=None)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate(self.plan, [dict(self.rows[0], **change)] + self.rows[1:])
        for rows in [self.rows[1:], self.rows + self.rows[:1], self.rows[1:]+self.rows[1:2]]:
            with self.assertRaises(ValueError):
                evaluate(self.plan, rows)
        with self.assertRaises(ValueError):
            gate.decode(b'{"x":0,"x":1}')
        with self.assertRaises(ValueError):
            gate.decode(b'10.00000000000000001')
        with self.assertRaises(ValueError):
            gate.report(dict(self.plan, rows_sha256="b"*64), b"")
        for change in [dict(pin_verified="true"), dict(tasks=[]), dict(revision=""),
                       dict(sessions=self.plan["sessions"]*2), dict(cua_sha256="")]:
            with self.assertRaises(ValueError):
                evaluate(dict(self.plan, **change), self.rows)


if __name__ == "__main__":
    unittest.main()
