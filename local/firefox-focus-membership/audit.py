"""Recheck all scheduled workflows from the driver root. Python 3 and Pillow."""
import json
import re
import sys
from pathlib import Path
from hashlib import sha256
from collections import Counter

sys.path.insert(0, "local/firefox-reliability-set")
import check
from membership import review
from plan import KEYS

here = Path(__file__).resolve().parent
size = 6
if sys.argv[1:] in (["detail"], ["edges"]):
    here = here / sys.argv[1]
    size = 3
else:
    assert not sys.argv[1:]
root = here / "results"
assert __debug__
seeds = (here / "schedule").read_text().split()
assert len(set(seeds)) == len(seeds) == size
rows = list(map(json.loads, (root / "rows.jsonl").read_text().splitlines()))
trace = (root / "trace").read_text()
used = set()
slips = {}

def pixels(seed, digest):
    assert re.fullmatch("[a-f0-9]{64}", digest)
    data = (root / (digest + ".png")).read_bytes()
    assert sha256(data).hexdigest() == digest
    used.add(digest)
    with check.Image.open(check.BytesIO(data)) as image:
        assert image.size == (1280, 1024) and image.mode == "RGB"
        state = check.tasks.inspect(image)
        if state:
            x, y = check.tasks.web.locate(image, (22, 105, 88))
            slip = image.crop((x, y+168, x+256, y+380)).tobytes()
            assert slips.setdefault(seed, slip) == slip
        return state

check.schedule = lambda _: [("mako", seed) for seed in seeds]
check.check_guest(0, rows, trace, pixels)
assert len(set(slips.values())) == len(slips)
assert used == {p.stem for p in root.glob("*.png")}
print("screens", len(used), "distinct slips", len(slips))
for stage in ["launch", "bind", *KEYS, "final"]:
    def counts(r):
        steps = [s for s, _ in r["steps_us"]]
        if stage == "launch":
            return "launch" in steps, "initial" in steps
        if stage == "bind":
            return "bind" in steps, bool(r.get("bound"))
        if stage == "final":
            return True, r["passed"]
        return stage in steps, stage in r["audits"]
    attempted, ok = zip(*map(counts, rows))
    print(stage, sum(ok), "/", sum(attempted))
print("exit decoy", Counter((r.get("last" if r["passed"] else "after_failure") or
                              ["", "unobserved"])[1] for r in rows))
totals = Counter()
for row, block in zip(rows, trace.split("OBS fresh ")[1:]):
    lines = block.splitlines()
    review(lines)
    samples = [l.split()[2:] for l in lines if l.startswith("OBS G ")]
    events = [l.split()[2:] for l in lines if l.startswith("OBS E ")]
    overflow = [l for l in lines if l.startswith("OBS overflow ")]
    if row.get("bound"):
        assert overflow == ["OBS overflow 0 0"], overflow
    assert all(l == "OBS overflow 0 0" for l in overflow)
    attempts = [name for name, _ in row["steps_us"] if name in KEYS]
    sent = set()
    for i, (seq, k, phase, ordinal, before, after, status, site, depth, reason) in enumerate(samples):
        assert int(seq) == i+1 and int(before) <= int(after)
        assert (int(status) == 1) == (reason == "-"), (seq, status, reason)
        totals[phase] += 1
        if phase == "wait":
            continue
        key = KEYS[int(k)-1]
        assert key in attempts
        if phase == "send":
            assert key not in sent
            sent.add(key)
        if phase == "verify":
            assert key in sent
    assert set(row["audits"]) <= sent
    for seq, k, gen, kind, mask, source in events:
        assert re.fullmatch("[01]{3}", mask)
        if int(seq):
            a = samples[int(seq)-1]
            assert int(a[4]) <= int(gen) <= int(a[5])
    totals["events"] += len(events)
    actions = [a for a in samples if a[2] != "wait"]
    failures = [a for a in actions if int(a[6]) < 0]
    assert not failures or failures == [actions[-1]]
    for key in sent:
        group = [a for a in actions if KEYS[int(a[1])-1] == key]
        assert [(a[2], a[6]) for a in group[:2]] == [("pre", "1"), ("negative", "0")]
        assert group[2][2] == "send"
        if group[2][6] == "1":
            totals["delivered"] += 1
        else:
            assert len(group) == 3
        for i, a in enumerate(group[3:], 1):
            assert a[2] == "verify" and int(a[3]) == i
        if key in row["audits"]:
            assert len(group) >= 4 and group[-1][6] == "1"
    if failures:
        print("events in failed call", Counter((kind, mask, cause) for seq, k, gen, kind, mask, cause
                                                in events if seq == failures[0][0]))
    print(row["seed"], row.get("failure", "pass"), "audits", len(row["audits"]),
          "events", len(events), "first action failure",
          next(iter(failures), None))
    for line in lines:
        if line.startswith(("OBS stop ", "OBS discarded ")):
            print(line)
print(totals)
