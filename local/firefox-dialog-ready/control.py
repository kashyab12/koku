"""Run after the tests have been staged, on the traced control driver."""
from pathlib import Path
import sys
import tempfile

here = Path(sys.argv[1])
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for file in ("test.py","events.c"):
        (folder/file).write_bytes((here/file).read_bytes())
    cases = (here/"cases.c").read_text()
    start = cases.index("    scenario(")
    end = cases.index("\n}",start)
    (folder/"cases.c").write_text(cases[:start]+'''    scenario("late focus", "H", "M", MD_STALE);
    scenario("empty then attached", "PH", "E", MD_REFUSED);
    scenario("signal during read", "H", "R", MD_REFUSED);
    scenario("already ready", "H", "BB", MD_OK);'''+cases[end:])
    sys.argv[1] = tmp
    exec((folder/"test.py").read_text())
