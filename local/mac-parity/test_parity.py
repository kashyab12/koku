import csv
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from adapters import Stop
from parity import ARMS, cua_nodes, worker_nodes
from report import check, ranks
from suite import answer, verify


class Tests(unittest.TestCase):
    def test_record(self):
        with Path(__file__).with_name("reads.csv").open() as src:
            rows = list(csv.DictReader(src))
        check(rows)
        for bad in [rows[:-1], rows + rows[:1], [dict(rows[0], status="error"), *rows[1:]],
                    [dict(rows[0], seed="0"), *rows[1:]]]:
            with self.assertRaises(ValueError):
                check(bad)
        current = [dict(row, order=str(ARMS.index(row["arm"])))
                   for row in rows if row["arm"] in ARMS]
        self.assertEqual(len(check(current)), 2 * 31 * 3)
        with self.assertRaises(ValueError):
            check(current[:-1])
        self.assertEqual(ranks(range(1, 21)), "10.000/19.000")

    def test_compact(self):
        target = dict(pid=10, window_id=2)
        d = dict(target, snapshot_id="s", truncated=False, returned_element_count=41,
                 total_element_count=41, elements_complete=False,
                 tree_markdown='AXTextField = "1" (Line0) [enabled=false]')
        result = dict(structuredContent=d, content=[])
        self.assertEqual(cua_nodes(result, target, False, dict(received_bytes=1)),
                         [("Line0", "1", None)])
        for change in [dict(pid=11), dict(truncated=True), dict(tree_markdown=""),
                       dict(returned_element_count=40), dict(snapshot_id=None)]:
            with self.assertRaises(Stop):
                cua_nodes(dict(result, structuredContent=dict(d, **change)), target, False, {})
        with self.assertRaises(Stop):
            cua_nodes(dict(result, content=[dict(type="image")]), target, False, {})

    def test_worker_metadata(self):
        def read(second=True, **metadata):
            fields = [dict(role="textbox", name="Line0", value="3", **metadata),
                      dict(role="textbox", name="Line1", value="5", enabled=second)]
            reply = SimpleNamespace(status=1, generation=1, data=json.dumps(fields).encode())
            row = {}
            self.assertEqual(worker_nodes(reply, row), [("Line0", "3", None), ("Line1", "5", None)])
            return row["disabled_seen"]

        self.assertEqual(read(), 0)
        self.assertEqual(read(enabled=False), 1)
        self.assertEqual(read(actions=[]), 0)
        self.assertEqual(read(enabled=False, actions=["press", "set"]), 1)
        for actions in ("press", None, {}, ["click"], [1]):
            with self.assertRaisesRegex(Stop, "worker_actions"):
                read(actions=actions)
        for value in (True, 0, None, "false"):
            with self.assertRaisesRegex(Stop, "worker_enabled"):
                read(enabled=value)
        with self.assertRaisesRegex(Stop, "worker_enabled"):
            read(second=False)
        with self.assertRaisesRegex(Stop, "worker_schema"):
            read(other=False)

    def test_stale(self):
        with self.assertRaises(Stop):
            worker_nodes(SimpleNamespace(status=1, generation=0, data=b"[]"), {})
        seed = 100000
        nodes = [(f"Line{i}", str((seed + i*197) % 10007), None) for i in range(40)]
        result = answer("ledger", nodes)
        audit = dict(largest=result[0], code=f"Batch{seed}", deliveries=0)
        verify("ledger", result, audit, seed)
        with self.assertRaises(Stop):
            answer("ledger", nodes + nodes[:1])
        nodes[2] = ("Line2", "0", None)
        with self.assertRaises(Stop):
            verify("ledger", answer("ledger", nodes), audit, seed)


if __name__ == "__main__":
    unittest.main()
