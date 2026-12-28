import copy
import json
import sys
import unittest
from pathlib import Path

from audit import classify, digest

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "writer-reliability"))
from contract import content


class Tests(unittest.TestCase):
    def setUp(self):
        self.a = dict(before=1, after=1, nodes=[
            {"id": "a", "focus": True, "from": [], "to": ["b"], "count": 2, "value": "a "},
            {"id": "b", "focus": False, "from": ["a"], "to": [], "count": 1, "value": "b"}])

    def test_ambiguity(self):
        self.assertEqual(classify(self.a, self.a, b"a b"), "ambiguous paragraph boundary")

    def test_missing(self):
        self.a["nodes"].pop()
        self.a["nodes"][0]["to"] = []
        with self.assertRaisesRegex(ValueError, "missing tail"):
            classify(self.a, self.a, b"a b")

    def test_suffix(self):
        with self.assertRaisesRegex(ValueError, "byte mismatch"):
            classify(self.a, self.a, b"a c")

    def test_generation(self):
        self.a["after"] += 1
        with self.assertRaisesRegex(ValueError, "stale"):
            classify(self.a, self.a, b"a b")

    def test_identity_and_edges(self):
        for change in ({"id": "c"}, {"id": "a"}, {"focus": True}, {"from": []},
                       {"to": ["a"]}, {"to": ["a", "b"]}):
            b = copy.deepcopy(self.a)
            b["nodes"][1].update(change)
            with self.assertRaisesRegex(ValueError, "unstable"):
                classify(self.a, b, b"a b")
            with self.assertRaises(ValueError):
                classify(b, b, b"a b")

    def test_evidence(self):
        rows = list(map(json.loads, (here / "results.jsonl").read_text().splitlines()))
        self.assertEqual([r["case"] for r in rows], ["primary", "split", "suffix", "small", "large"])
        nonce = rows[0]["nonce"]
        original = content("long", nonce)
        sizes = [3787, 2060]
        for r, counts in zip(rows, [sizes, sizes, sizes, [5652, 195], [2805, 2807, 235]]):
            self.assertEqual(r["nonce"], nonce)
            suffix = r["case"] == "suffix"
            expected = original.replace(nonce, "z" + nonce[1:]) if suffix else original
            self.assertEqual(r["status"], "961 words, 5,847 characters")
            self.assertEqual(r["verdict"], "byte mismatch" if suffix else "ambiguous paragraph boundary")
            d, a = r["driver"], r["independent"]
            self.assertFalse(d["exact"])
            self.assertEqual(d["count"], counts[0])
            self.assertEqual(d["sha256"], digest(original[:counts[0]]))
            self.assertEqual(a["before"], a["after"])
            self.assertEqual(d["generation"], a["before"])
            self.assertEqual(int(a["pages"]["total-pages"]), len(counts))
            nodes = a["nodes"]
            self.assertEqual([n["count"] for n in nodes], counts)
            ids = [n["id"] for n in nodes]
            self.assertEqual(len(set(ids)), len(nodes))
            for i, n in enumerate(nodes):
                self.assertEqual(n["focus"], i == 0)
                self.assertEqual(n["from"], ids[max(0,i-1):i])
                self.assertEqual(n["to"], ids[i+1:i+2])
                self.assertEqual(n["sha256"], digest(expected[sum(counts[:i]):sum(counts[:i+1])]))
            self.assertEqual(sum(counts), len(expected))
        for x, y in zip(*(r["independent"]["nodes"] for r in rows[:2])):
            # Object paths are local to each fresh session.
            keys = set(x) - {"id", "from", "to"}
            self.assertEqual({k:x[k] for k in keys}, {k:y[k] for k in keys})


if __name__ == "__main__":
    unittest.main()
