"""Offline tamper tests. Never launches a guest."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile

from test import require, verify

here = Path(__file__).resolve().parent
path = here/"results.jsonl"
verify(path)
rows = [json.loads(line) for line in path.read_text().splitlines()]


def reject(path):
    try:
        verify(path)
    except ValueError:
        return
    raise AssertionError("accepted bad evidence")


first = here/"failed/results.jsonl"
reject(first)
aborted = [json.loads(line) for line in first.read_text().splitlines()]
require([r["outcome"] for r in aborted] == ["logical mismatch", "logical mismatch",
                                            "wrong recipient", "unknown"]
        and aborted[-1]["calls"] == ["edit"], "aborted run")

with tempfile.TemporaryDirectory() as folder:
    file = Path(folder)/"changed"
    for keys, bad in [
            ((-1, "samples", -1, "breaks", 0), 1),
            ((-1, "samples", -2, "file"), "0"*64),
            ((-1, "samples", -1, "parts", -1, 1), "0"*64),
            ((-1, "samples", -1, "pages"), 1),
            ((-1, "samePath"), False),
            ((-1, "events", 1, "gone"), False),
            ((3, "samples", -1, "offset"), 0),
            ((3, "calls"), ["edit", "save"]),
            ((2, "calls"), ["edit"]),
            ((0, "samples", 0, "model"), rows[2]["samples"][0]["model"])]:
        copy = deepcopy(rows)
        item = copy
        for key in keys[:-1]:
            item = item[key]
        item[keys[-1]] = bad
        file.write_text("".join(json.dumps(row)+"\n" for row in copy))
        reject(file)
print("Aborted run and ten evidence mutations rejected")
