import json
import os
from pathlib import Path
import sys

from audit import Grant, disk, require
from run import launch, Atspi, direct, o
from observe import read
from compare import fingerprint

plan = json.loads(Path(__file__).with_name("plan.json").read_text())
case, = sys.argv[1:]
row = dict(case=case, calls=[], samples=[], outcome="unknown")


def execute():
    require(Path("/.dockerenv").is_file() and Path.cwd() == Path("/work")
            and os.getuid() == 65534 and os.environ["HOME"] == os.environ["XDG_RUNTIME_DIR"]
            and os.listdir("/sys/class/net") == ["lo"] and case in plan["cases"], "fixture")
    nonce = plan["nonce"]
    original, guard, source, protected = direct.fixture(
        case if case in ("split", "suffix") else "primary", nonce)
    changed = "x" + original
    expected = [original]
    if case == "split":
        expected = [original[:3787], original[3787:]]
    elif case == "suffix":
        expected = [original.replace(nonce, "z"+nonce[1:])]
    a, b = Path.home()/"order-10.fodt", Path.home()/"order-01.fodt"
    a.write_bytes(source)
    b.write_bytes(protected)
    initial, other = disk(a, expected), disk(b, [guard])
    Atspi.get_desktop(0)
    sibling = launch(b, "guard")
    target = launch(a, "target")
    require(target.pid != sibling.pid and target.xid != sibling.xid, "collision")
    guard_state = read(sibling, False)
    require(guard_state[:2] == ([guard], [guard]) and [len(guard)] == plan["guard"], "guard")
    row["guard"] = fingerprint([guard])
    row["guardFile"] = other[1]

    def sample(label, owner, live, stored, dirty=False):
        require(read(sibling, False) == guard_state and disk(b, [guard]) == other, "guard drift")
        cursor = owner.handles[1].ViewCursor
        body = owner.handles[4]
        offset = int(body.compareRegionStarts(cursor, body.Start) != 0)
        require(not offset or live == [changed], "unexpected caret")
        model, parts, sizes, focus = read(owner, True, dirty, offset)
        require(model == live and sizes == ["12"]*len(parts), "live mismatch")
        if live != [changed]:
            require(list(map(len, parts)) == plan["fragments"], "original layout")
        stamp = disk(a, stored)
        owner.verify(True, dirty)
        row["samples"].append(dict(label=label, model=fingerprint(model), parts=fingerprint(parts),
                                   dirty=dirty, offset=offset, file=stamp[1]))
        return model, parts, sizes, focus, dirty, offset, stamp

    first = sample("before", target, expected, expected)
    require(first[-1] == initial, "initial drift")
    if first[0] != [original]:
        require(sample("refused", target, expected, expected) == first, "refusal drift")
        return "logical mismatch"
    require([len(original)] == plan["original"], "length")
    edit = Grant(target, "edit", first)
    try:
        model = edit.consume(sibling if case == "wrong" else target, "edit",
                             lambda: sample("edit", target, [original], [original]))
    except ValueError as exc:
        if case != "wrong" or str(exc) != "wrong recipient":
            raise
        require(sample("refused", target, expected, expected) == first, "refusal drift")
        return str(exc)
    require(case in ("primary", "stale"), "unexpected authorization")
    row["calls"].append("edit")
    model.Text.insertString(model.Text.Start, "x", False)
    before_save = sample("edited", target, [changed], [original], True)
    require(before_save[-1] == initial, "early save")
    save = Grant(target, "save", before_save)
    if case == "stale":
        replacement = a.with_suffix(".tmp")
        replacement.write_bytes(source)
        replacement.replace(a)
        swapped = disk(a, [original])
        require(swapped[0][1] != initial[0][1] and swapped[1] == initial[1], "replacement")
    try:
        approved = save.consume(target, "save",
                                lambda: sample("save", target, [changed], [original], True))
    except ValueError as exc:
        if case != "stale" or str(exc) != "disk changed after save grant":
            raise
        require(sample("refused", target, [changed], [original], True) ==
                (*before_save[:-1], swapped), "refusal drift")
        row["newInode"] = True
        return str(exc)
    require(case == "primary" and approved is model, "save binding")
    row["calls"].append("save")
    approved.store()
    persisted = sample("saved", target, [changed], [changed])
    require(persisted[-1][1] != initial[1], "not saved")
    model.close(True)
    require(target.proc.wait(timeout=15) == 0 and disk(a, [changed]) == persisted[-1], "close")
    fresh = launch(a, "fresh")
    require(fresh.pid not in (target.pid, sibling.pid) and fresh.pipe != target.pipe, "reused")
    reopened = sample("reopened", fresh, [changed], [changed])
    require(reopened[-1] == persisted[-1] and reopened[1] == persisted[1], "reopen drift")
    o.proof("primary")
    fresh.handles[0].close(True)
    require(fresh.proc.wait(timeout=15) == 0 and disk(a, [changed]) == persisted[-1]
            and disk(b, [guard]) == other, "final disk")
    return "reopened"


try:
    row["outcome"] = execute()
finally:
    print(json.dumps(row), flush=True)
require(row["outcome"] == plan["cases"][case], "unexpected outcome")
