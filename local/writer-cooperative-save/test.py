from pathlib import Path
import json
import sys
import unittest
from types import SimpleNamespace

from audit import Grant, paragraphs, require

here = Path(__file__).parent
sys.path.insert(0, str(here.parent/"writer-reliability"))
sys.path.insert(0, str(here.parent/"writer-logical-boundaries"))
from contract import content
from compare import fingerprint


class Checks(unittest.TestCase):
    def test_xml(self):
        def xml(body):
            return f'''<o:document xmlns:o="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
              xmlns:t="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
              o:mimetype="application/vnd.oasis.opendocument.text">
              <o:body><o:text>{body}</o:text></o:body></o:document>'''.encode()
        self.assertEqual(paragraphs(xml("<t:p>a<t:s/></t:p><t:p>b</t:p>")), ["a ", "b"])
        self.assertEqual(paragraphs(xml("<t:p>a<t:span>b</t:span>c</t:p>")), ["abc"])
        self.assertEqual(paragraphs(xml("<t:p>a<t:soft-page-break/>b</t:p>")), ["ab"])
        for bad in ("<t:p><t:soft-page-break>bad</t:soft-page-break></t:p>", "", "<t:p>a<t:tab/></t:p>", "<t:p>a</t:p>x", "<t:h/>", "<t:p><t:p/></t:p>"):
            with self.assertRaises(ValueError):
                paragraphs(xml(bad))

    def test_consumed(self):
        a = SimpleNamespace(handles=(object(),))
        for owner, op, state in [(a, "save", (1,2)), (a, "edit", (1,2)),
                                 (SimpleNamespace(handles=a.handles), "save", (1,2)),
                                 (a, "save", (1,3)), (a, "save", (2,2))]:
            g = Grant(a, "save", (1,2))
            if owner is a and op == "save" and state == (1,2):
                self.assertIs(g.consume(owner, op, lambda: state), a.handles[0])
            else:
                with self.assertRaises(ValueError):
                    g.consume(owner, op, lambda: state)
            with self.assertRaisesRegex(ValueError, "spent"):
                g.consume(a, "save", lambda: (1,2))

    def test_evidence(self):
        rows = list(map(json.loads, (here/"results.jsonl").read_text().splitlines()))
        plan = json.loads((here/"plan.json").read_text())
        self.assertEqual([r["case"] for r in rows], list(plan["cases"]))
        for row in rows[:-1]:
            self.assertEqual(row["outcome"], plan["cases"][row["case"]])
            self.assertEqual(row["calls"], ["edit"] if row["case"] == "stale" else [])
        self.assertTrue(rows[-2]["newInode"])
        main = rows[-1]
        self.assertEqual(main["calls"], ["edit","save"])
        self.assertEqual(main["outcome"], "unknown")
        initial = main["samples"][0]["parts"]
        self.assertEqual(initial, rows[0]["samples"][0]["parts"])
        self.assertEqual(initial[0], rows[1]["samples"][0]["parts"][0])
        self.assertNotEqual(initial[1], rows[1]["samples"][0]["parts"][1])
        first, second = json.loads((here/"post.json").read_text())
        self.assertEqual(first, second)
        self.assertEqual(first["xml"], fingerprint(["x"+content("long", plan["nonce"])]))
        self.assertEqual(first["xml"], main["samples"][-1]["model"])
        self.assertEqual(first["guardFile"], main["guardFile"])
        self.assertNotEqual(first["file"], main["samples"][0]["file"])

    def test_unknown(self):
        g = Grant(self, "edit", ())
        with self.assertRaises(ZeroDivisionError):
            g.consume(self, "edit", lambda: 1/0)
        with self.assertRaisesRegex(ValueError, "spent"):
            g.consume(self, "edit", lambda: ())


def verify(path):
    plan = json.loads((here/"plan.json").read_text())
    nonce = plan["nonce"]
    raw = content("long", nonce)
    rows = list(map(json.loads, path.read_text().splitlines()))
    require([r["case"] for r in rows] == list(plan["cases"]), "schedule")
    for row in rows:
        name = row["case"]
        positive, stale = name == "primary", name == "stale"
        require(row["outcome"] == plan["cases"][name], name)
        require(row["calls"] == (["edit","save"] if positive else ["edit"] if stale else []), "calls")
        require(row["guard"] == fingerprint(["protected "+nonce])
                and row["guardFile"] == rows[0]["guardFile"], "guard")
        logs = row["samples"]
        labels = ["before", "refused"]
        if positive or stale:
            labels = ["before", "edit", "edited", "save"] + (
                ["saved", "reopened"] if positive else ["refused"])
        require([s["label"] for s in logs] == labels, "sequence")
        if stale:
            require(row["newInode"], "stale")
        for i,s in enumerate(logs):
            value = raw.replace(nonce, "z"+nonce[1:]) if name == "suffix" else raw
            if i >= 2:
                value = "x"+value
            logical = [value[:3787], value[3787:]] if name == "split" else [value]
            require(s["model"] == fingerprint(logical), "logical")
            size = s["parts"][0][0]
            require((size == 3787 or i >= 2) and
                    s["parts"] == fingerprint([value[:size], value[size:]]), "fragments")
            require(s["dirty"] == (i >= 2 and (stale or i < 4)), "dirty")
            require((s["file"] != logs[0]["file"]) == (positive and i >= 4), "disk")
        if positive:
            require(logs[-2]["file"] == logs[-1]["file"], "persisted")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        verify(Path(sys.argv.pop()))
    unittest.main()
