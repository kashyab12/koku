"""Show every failed action and event relation for each observed path."""
from pathlib import Path
from membership import sets, mark, describe
from collections import Counter
import sys

here = Path(__file__).resolve().parent
if sys.argv[1:] in (["detail"], ["edges"]):
    here = here / sys.argv[1]
else:
    assert not sys.argv[1:]
trace = (here / "results/trace").read_text()
counts = Counter()
for block in trace.split("OBS fresh ")[1:]:
    lines = block.splitlines()
    pairs = sets(lines)
    guards = [l.split()[2:] for l in lines if l.startswith("OBS G ")]
    events = [l.split()[2:] for l in lines if l.startswith("OBS E ")]
    changes = [l.split()[2:] for l in lines if l.startswith("OBS C ")]
    counts.update(c[1] for c in changes)
    print(lines[0])
    for g in guards:
        if g[2] == "wait" or int(g[6]) >= 0:
            continue
        seq = int(g[0])
        print("G", *g)
        pair = pairs.get(seq, {})
        ids = {m.id for rows in pair.values() for m in rows}
        for side, rows in pair.items():
            print(side, *map(describe, rows))
        for i, op, idx, detail, a, b in changes:
            e = events[int(i)-1]
            source, child = mark(a), mark(b)
            if e[0] == g[0] or source.id in ids or child.id in ids:
                print("E", i, "G", e[0], e[4], e[5], op, idx, detail,
                      describe(source), describe(child))
print(counts)
