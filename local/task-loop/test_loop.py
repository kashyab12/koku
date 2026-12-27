import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import policy
import report


class Decisions(unittest.TestCase):
    def test_live_pipe(self):
        packets, expected = [], []
        for number, labels in [(27, "eslb"), (64, "enha"), (38, "wnla"),
                               (93, "wshb"), (52, "wnha"), (15, "wslb")]:
            prefix = ""
            for name, suffix in zip(report.TASKS, (labels[:2], labels[2:])):
                for key in [*suffix, "Control+s"]:
                    packets.append(json.dumps(dict(task=name, line=f"{prefix}order {number}")))
                    expected.append(key)
                    if len(key) == 1:
                        prefix += key
        result = subprocess.run([sys.executable, str(Path(policy.__file__))],
                                input="\n".join(packets), capture_output=True, text=True, check=True)
        ready, *results = result.stdout.splitlines()
        self.assertEqual(ready, "ready")
        self.assertEqual([r.split()[0] for r in results], expected)
        self.assertTrue(all(int(r.split()[1]) >= 0 for r in results))

    def test_stop_on_invalid_state(self):
        for task, line in [("priority", "order 27"), ("route", "worder 27"),
                           ("route", "guard"), ("route", "order 270"), ("other", "order 27")]:
            with self.assertRaises(ValueError):
                policy.decide(task, line)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for number, app, arm in report.plan():
            tasks = []
            labels = report.labels(number)
            for name, pair in zip(report.TASKS, (labels[:2], labels[2:])):
                steps = [dict.fromkeys((*report.STAGES, "reads", "prompt_bytes", "tree_bytes"), 1)
                         for _ in range(3)]
                for step, key in zip(steps, [*pair, "Control+s"]):
                    step["key"] = key
                tasks.append(dict(task=name, verified=True, steps=steps, wall=50,
                                  **dict.fromkeys(report.COSTS, 1)))
            self.rows.append(dict(number=number, app=app, arm=arm, model="scripted", tasks=tasks,
                                  model_start=1, startup=1, launch=1, reopen=1, total=110, passed=True))

    def test_no_partial_ratios(self):
        self.assertTrue(report.eligible(self.rows))
        self.assertFalse(report.eligible(self.rows[:-1]))
        self.assertFalse(report.eligible(self.rows[::-1]))
        self.rows[-1]["passed"] = False
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertFalse(report.render(self.rows))
        self.assertIn("Ratios withheld", output.getvalue())
        self.assertIn("| total | 110 / 110 | 110 / 110 | — |", output.getvalue())
        self.assertIn("| total | 110 / 110 | 110 / 110 | 1 / 1 |", output.getvalue())

    def test_same_work(self):
        self.rows[1]["tasks"][1]["steps"][0]["key"] = "q"
        self.assertFalse(report.eligible(self.rows))

    def test_no_missing_verification(self):
        del self.rows[2]["tasks"][0]["steps"][0]["verify"]
        self.assertFalse(report.eligible(self.rows))

    def test_invalid_cost(self):
        self.rows[0]["tasks"][0]["model_cpu"] = -1
        self.assertFalse(report.eligible(self.rows))

    def test_distribution(self):
        self.assertEqual(report.distribution(range(1, 21)), "10.5 / 19")


if __name__ == "__main__":
    unittest.main()
