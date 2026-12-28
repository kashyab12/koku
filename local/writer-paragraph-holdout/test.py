from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

here = Path(__file__).resolve().parent
for name in ("cooperative-save", "logical-boundaries", "reliability"):
    sys.path.insert(0, str(here.parent/("writer-"+name)))
from layout import generate, layouts, nonce, plan, require, boundaries, inspect_xml
from compare import fingerprint


def verify(rows):
    controls = dict(split="logical mismatch", merge="logical mismatch", suffix="logical mismatch",
                    wrong="wrong recipient", stale="disk changed after save grant")
    require(plan["controls"] == list(controls) and
            [r["case"] for r in rows] == [*controls, *layouts], "schedule")
    for row in rows:
        name = row["case"]
        positive, stale = name in layouts, name == "stale"
        size, wanted, actual = generate(name)
        require(row["wanted"] == fingerprint(wanted) and row["font"] == size and
                row["outcome"] == controls.get(name, "reopened"), name)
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
        for i, s in enumerate(logs):
            model, flow, pages = s["model"], s["flow"], s["pages"]
            breaks = boundaries(model, flow, pages)
            require(s["breaks"] == breaks and pages >= 2, "layout")
            logical, soft, spaces = inspect_xml(s["xml"]["body"].encode())
            saved = positive and i >= 4
            require(logical == (model if saved else logs[0]["model"]) and
                    soft == s["xml"]["soft"] == (breaks if saved else []) and
                    spaces == s["xml"]["spaces"] and spaces, "XML")
            require(model == (actual if i < 2 else ["x"+actual[0], *actual[1:]]), "model")
            require(s["dirty"] == (i >= 2 and not saved) and
                    s["offset"] == int(2 <= i <= 4), "state")
            ref = logs[4 if saved else 0]
            require((s["file"] != logs[0]["file"]) == saved and
                    s["file"] == ref["file"] and s["bytes"] == ref["bytes"] > 0
                    and s["xml"] == ref["xml"], "disk")
            require(flow == logs[2 if i >= 2 else 0]["flow"], "drift")
            if name == "crossing":
                require(len(model) == len(flow) == pages == 2, "coincidence")
            if name == "voyage":
                require(pages >= 3 and len(flow) > len(model), "continuation")
            if name == "twins":
                require(len(model) == 3 and model[1] == model[2], "repeat")
        if positive:
            require(row["samePath"] and row["final"] == [logs[-1]["file"], row["guardFile"]],
                    "persisted")
            require(row["events"] == [dict(label=n, soleClean=True, closed=True, emptyListening=True,
                                           accepted=True, exit=0, gone=True)
                                      for n in ("target","fresh","guard")], "lifecycle")
    split, merge, suffix, wrong, stale = (r["samples"][0] for r in rows[:5])
    require(split["flow"] == merge["flow"] == wrong["flow"] == stale["flow"]
            and split["model"] == wrong["model"] != merge["model"]
            and suffix["flow"][:-1] == split["flow"][:-1] and suffix["flow"] != split["flow"],
            "lookalikes")


class Tests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(boundaries(["ab","cd"],["ab","cd"],2), [2])
        self.assertEqual(boundaries(["ab","cd"],["a","b","cd"],2), [1])
        for flow, pages in [(["abc","d"],2), (["ab","cd"],3), (["ab","c","d"],1),
                            (["ab","cd","ef"],2), (["ab","","cd"],2)]:
            with self.assertRaises(ValueError):
                boundaries(["ab","cd","ef"] if "ef" in flow else ["ab","cd"],flow,pages)

    def test_xml(self):
        doc = ('<o:document xmlns:o="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
               'xmlns:t="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
               'o:mimetype="application/vnd.oasis.opendocument.text">'
               '<o:body><o:text><t:p>a<t:s/></t:p><t:p><t:soft-page-break/>b</t:p>'
               '</o:text></o:body></o:document>')
        self.assertEqual(inspect_xml(doc.encode()), (["a ","b"],[2],[1]))
        for bad in ("<t:span/>", "<t:s t:c='2'/>", "<t:s>x</t:s>", "<t:s><t:s/></t:s>",
                    "<t:soft-page-break/>", "<?pi?>", "<!-- -->", "<t:soft-page-break x='1'/>"):
            with self.assertRaises(ValueError):
                inspect_xml(doc.replace("<t:s/>",bad).encode())

    def test_aborted(self):
        failed = [json.loads(line) for line in (here/"failed/results.jsonl").read_text().splitlines()]
        self.assertEqual([r["case"] for r in failed], [*plan["controls"],"crossing"])
        self.assertEqual(failed[-1]["calls"], ["edit","save"])
        self.assertEqual(failed[-1]["outcome"], "unknown")
        with self.assertRaises(ValueError):
            verify(failed)

    def test_records(self):
        if not records:
            self.skipTest("no live evidence supplied")
        rows = [json.loads(line) for line in records.read_text().splitlines()]
        verify(rows)
        # Retain the same bytes in reading order while moving only a logical
        # boundary, or moving a marker and its recorded offset together.
        for mutation in ("join", "shift", "space", "duplicate"):
            copy = deepcopy(rows)
            for sample in copy[5]["samples"][4:]:
                xml = sample["xml"]
                body = xml["body"]
                if mutation == "join":
                    left = body.index("</ns1:p>")
                    right = body.index(">", body.index("<ns1:p ", left))+1
                    xml["body"] = body[:left]+body[right:]
                elif mutation == "shift":
                    xml["body"] = body.replace("<ns1:soft-page-break />W", "W<ns1:soft-page-break />")
                    xml["soft"][0] += 1
                elif mutation == "space":
                    xml["body"] = body.replace("<ns1:s />"," ")
                    xml["spaces"] = []
                else:
                    xml["body"] = body.replace("<ns1:soft-page-break />","<ns1:soft-page-break />"*2)
                self.assertNotEqual(body, xml["body"])
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                verify(copy)
        for keys, bad in [
                ((-1,"samples",-1,"breaks",0),1),
                ((-1,"samples",-1,"xml","soft"),[]),
                ((-1,"samples",-1,"file"),"0"*64),
                ((-1,"samples",-1,"flow"),rows[0]["samples"][0]["flow"]),
                ((-1,"samples",-1,"pages"),1),
                ((-1,"samePath"),False), ((-1,"events",1,"gone"),False),
                ((4,"samples",-1,"offset"),0), ((4,"calls"),["edit","save"]),
                ((3,"calls"),["edit"]), ((-2,"samples",0,"model",1),"different"),
                ((0,"samples",0,"model"),rows[1]["samples"][0]["model"]),
                ((1,"samples",0,"xml"),rows[0]["samples"][0]["xml"])]:
            copy = deepcopy(rows)
            item = copy
            for key in keys[:-1]:
                item = item[key]
            item[keys[-1]] = bad
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                verify(copy)


records = None
if __name__ == "__main__":
    if len(sys.argv) > 1:
        records = Path(sys.argv.pop())
    unittest.main()
