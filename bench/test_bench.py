import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from adapters import Native, Stop, WorkerReads
from report import paired, stats, summarize
from run import classify, largest, predict, run, trial


class Benchmark(unittest.TestCase):
    def test_abi(self):
        with tempfile.TemporaryDirectory(dir=os.environ["MAKO_THREAD_SCRATCH_DIR"]) as scratch:
            stub = Path(scratch) / "stub.so"
            subprocess.run(["cc", "-Wall", "-Werror", "-shared", "-fPIC",
                            Path(__file__).with_name("stub.c"), "-o", stub],
                           env={**os.environ, "TMPDIR": scratch}, check=True)
            md = Native(stub)
            fixture = SimpleNamespace(pid=7, title="Fixture")
            for _ in range(2):
                with md.bind(fixture):
                    nodes = md.observe({})
                    self.assertEqual(nodes, [("Entry", "Start7", 1 << 40)])
                    md.set({}, "Entry", nodes[0][2], "Done7")
                    with self.assertRaisesRegex(Stop, "md_-3"):
                        md.set({}, "Entry", 1, "Done7")
                    self.assertEqual(list(md.observe({}, True).get_flattened_data()),
                                     [(255, 0, 0), (0, 0, 255)])

            if os.getenv("WORKER"):
                with WorkerReads(os.environ["WORKER"], stub).bind(fixture) as reader:
                    self.assertEqual(reader.observe({}), [("Entry", "Start7", None)])
                    with self.assertRaisesRegex(Stop, "worker_ax_only"):
                        reader.observe({}, True)

    def test_vision(self):
        for i in range(6):
            im = Image.new("RGB", (96, 60))
            x, y = (i % 3) * 32, (i // 3) * 30
            im.paste("lime", (x, y, x+32, y+30))
            self.assertEqual(classify(im), i)
        for color in ("lime", "blue"):
            with self.assertRaises(Stop):
                classify(Image.new("RGB", (96, 60), color))

    def test_ledger(self):
        nodes = [(f"Line{i}", str(i), None) for i in reversed(range(40))]
        self.assertEqual(largest(nodes), 39)
        for bad in [nodes[1:], nodes + nodes]:
            with self.assertRaises(Stop):
                largest(bad)

    def test_duplicate_and_changed_decoy(self):
        for extra in [[("Entry", "Start1", 3)], [("Reserve", "Other2", 2)]]:
            with self.assertRaises(Stop):
                predict([("Entry", "Start1", 1), *extra], "route")

    def test_no_write_without_disposable(self):
        with self.assertRaisesRegex(Stop, "writes_require"):
            run(SimpleNamespace(tasks=["fill"], rounds=1, disposable=False))

    def test_lost_reply_and_false_receipt(self):
        initial = [("Entry", "Start7", 1), ("Reserve", "Other7", 2)]
        for failure in ("lost", "readback", "model", None):
            sent = []

            def send(row, name, token, value):
                sent.append((name, token, value))
                if failure == "lost":
                    raise Stop("lost")

            def observe(*args):
                if not sent or failure == "readback":
                    return initial
                return [initial[0], ("Reserve", "Group7", 3)]

            def audit(cmd):
                return dict(code="Batch7", Entry="Start7",
                            Reserve="Other7" if failure else "Group7")

            args = (SimpleNamespace(observe=observe, set=send),
                    SimpleNamespace(ask=audit), "route", {})
            if failure:
                with self.assertRaisesRegex(Stop, failure):
                    trial(*args)
            else:
                trial(*args)
            self.assertEqual(sent, [("Reserve", 2, "Group7")])

    def test_pairing(self):
        first = dict(run="a", i=0, order=0, seed=3, ok=True, fixture_safe=True, total=4)
        second = dict(first, order=1, total=2)
        rows = [dict(first, task="read", driver="nightly"), dict(second, task="read", driver="md")]
        self.assertNotIn("current_over_driver", list(summarize(rows))[1])
        result = list(summarize(rows, "nightly"))[1]
        self.assertEqual(result["baseline_version"], "nightly")
        self.assertEqual(result["current_over_driver"]["p50"], 2)
        self.assertEqual(paired([first], [second])["p50"], 2)
        for change in (dict(order=0), dict(ok=False), dict(fixture_safe=False), dict(seed=4),
                       dict(run="b"), dict(dimensions=[1, 1]), dict(image_identity=False)):
            self.assertIsNone(paired([first], [dict(second, **change)]))
        self.assertIsNone(paired([first, first], [second, second]))
        self.assertEqual(stats(list(range(1, 21)))["p95"], 19)
        failures = list(summarize([dict(task="fill", driver="md", i=-1, ok=False, error="x")]))
        self.assertEqual(failures[0]["failed_warmups"], ["x"])


if __name__ == "__main__":
    unittest.main()
