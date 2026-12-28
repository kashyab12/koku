import json
from itertools import accumulate
from pathlib import Path
import sys
import tempfile
import unittest

local = Path(__file__).resolve().parent.parent
for name in ("cooperative-save", "logical-boundaries", "reliability"):
    sys.path.insert(0, str(local/("writer-"+name)))
from layout import exact, generate, layouts, nonce, plan, require
from contract import content
from compare import fingerprint


class Tests(unittest.TestCase):
    def test_body(self):
        doc = ('<o:document xmlns:o="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
               'xmlns:t="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
               'o:mimetype="application/vnd.oasis.opendocument.text">'
               '<o:body><o:text><t:p>{}</t:p></o:text></o:body></o:document>')
        br = "<t:soft-page-break/>"
        parts = ["ab ", "cd", "ef"]
        valid = br.join(parts)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"a"

            def check(body, observed=parts):
                path.write_text(doc.format(body))
                exact(path, ["ab cdef"], observed)

            check(valid)
            with self.assertRaises(ValueError):
                check(valid, ["ab", " cd", "ef"])
            for bad in ("", br*2, '<t:soft-page-break t:x="1"/>',
                        "<t:soft-page-break> </t:soft-page-break>",
                        "<t:soft-page-break><t:s/></t:soft-page-break>",
                        "<t:span/>", "</t:p><t:p>", "<?pi?>"+br, "<!-- -->"+br):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    check(valid.replace(br, bad, 1))
            for bad in (br+valid, valid+br, valid.replace("cd","dc"), valid+"x",
                        valid.replace(" "+br,br+" "), valid.replace(" ","<t:s/>"),
                        valid.replace("cd","cd "), valid.replace("ef","")):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    check(bad)

    def test_old(self):
        with self.assertRaises(ValueError):
            verify(local/"writer-clean-reopen/results.jsonl")


def verify(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    controls = dict(split="logical mismatch", suffix="logical mismatch", wrong="wrong recipient",
                    stale="disk changed after save grant")
    require(plan["controls"] == list(controls) and
            [r["case"] for r in rows] == [*controls, *layouts], "schedule")
    wraps = set()
    pages = []
    for row in rows:
        name = row["case"]
        positive, stale = name in layouts, name == "stale"
        font, raw = generate(name) if positive else (12, content("long", nonce))
        require(row["font"] == font and row["outcome"] == controls.get(name, "reopened"), name)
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
            value = raw.replace(nonce, "z"+nonce[1:]) if name == "suffix" else raw
            if i >= 2:
                value = "x"+value
            logical = [value]
            if name == "split":
                cut = raw.index("Section 53")
                logical = [raw[:cut], raw[cut:]]
            require(s["model"] == fingerprint(logical), "logical")
            ends = list(accumulate(n for n, _ in s["parts"]))
            require(ends[-1] == len(value) and all(n > 0 for n, _ in s["parts"]), "coverage")
            require(s["parts"] == fingerprint([value[a:b] for a,b in zip([0]+ends, ends)]), "order")
            saved = positive and i >= 4
            require(s["breaks"] == (ends[:-1] if saved else None), "markers")
            require(s["dirty"] == (i >= 2 and not saved) and
                    s["offset"] == int(2 <= i <= 4), "state")
            require((s["file"] != logs[0]["file"]) == saved and
                    s["bytes"] == logs[4 if saved else 0]["bytes"] > 0, "disk")
            if positive:
                require(s["pages"] == len(ends) >= 2, "pages")
        if positive:
            wraps.add(logs[-1]["breaks"][0])
            pages.append(logs[-1]["pages"])
            require(logs[-2]["parts"] == logs[-1]["parts"] and
                    logs[-2]["file"] == logs[-1]["file"] and row["samePath"] and
                    row["final"] == [logs[-1]["file"], row["guardFile"]], "persisted")
            require(row["events"] == [dict(label=n, soleClean=True, closed=True, emptyListening=True,
                                           accepted=True, exit=0, gone=True)
                                      for n in ("target","fresh","guard")], "lifecycle")
    require(len(wraps) == len(layouts) >= 3 and max(pages) >= 3, "variety")
    split, suffix, wrong, stale = (r["samples"][0]["parts"] for r in rows[:4])
    require(split == wrong == stale and suffix[:-1] == wrong[:-1] and suffix[-1] != wrong[-1],
            "control layouts")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        verify(Path(sys.argv.pop()))
    unittest.main()
