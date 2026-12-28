import json
from pathlib import Path
import sys
import tempfile
import unittest

here = Path(__file__).resolve().parent
base = here.parent/"writer-cooperative-save"
sys.path.insert(0, str(base))
from saved import exact
from audit import require
from importlib.util import spec_from_file_location, module_from_spec
spec = spec_from_file_location("original", base/"test.py")
original = module_from_spec(spec)
spec.loader.exec_module(original)


def verify(path):
    original.verify(path)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    main = rows[-1]
    raw = original.content("long", json.loads((base/"plan.json").read_text())["nonce"])
    for i, sample in enumerate(main["samples"]):
        require(sample["offset"] == (1 if 2 <= i <= 4 else 0), "offset")
        if i >= 2:
            require(sample["parts"] == original.fingerprint(["x"+raw[:3787], raw[3787:]]), "layout")
    require(main["samePath"] and main["final"] == [main["samples"][-1]["file"],
                                                  main["guardFile"]], "final")
    require(main["events"] == [dict(label=name, soleClean=True, closed=True, emptyListening=True,
                                    accepted=True, exit=0, gone=True)
                               for name in ("target", "fresh", "guard")], "lifecycle")


class Tests(unittest.TestCase):
    def test_marker(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/"a"
            prefix = "a"*3788
            doc = ('<o:document xmlns:o="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                   'xmlns:t="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
                   'o:mimetype="application/vnd.oasis.opendocument.text">'
                   '<o:body><o:text><t:p>{}</t:p></o:text></o:body></o:document>')
            br = "<t:soft-page-break/>"
            file.write_text(doc.format(prefix+br+"b"))
            exact(file, prefix+"b")
            for bad in ("", br*2, '<t:soft-page-break t:x="1"/>',
                        "<t:soft-page-break> </t:soft-page-break>",
                        "<t:soft-page-break><t:s/></t:soft-page-break>"):
                file.write_text(doc.format(prefix+bad+"b"))
                with self.assertRaises(ValueError):
                    exact(file, prefix+"b")
            file.write_text(doc.format(br+prefix+"b"))
            with self.assertRaises(ValueError):
                exact(file, prefix+"b")

    def test_old_failure(self):
        with self.assertRaises(ValueError):
            verify(base/"results.jsonl")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        verify(Path(sys.argv.pop()))
    unittest.main()
