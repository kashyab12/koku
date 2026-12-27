"""Run only with the linked fixtures built by build.sh."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
from client import RUN, Worker, condition, step, words

if not __debug__:
    raise RuntimeError("Assertions required")


def edit(g=1, before="", after="X", *, role="textbox", name="Field",
         target="Field", value=None):
    return step(g, 2, condition("textbox", "Field", before), condition(role, name, after),
                role="textbox", name=target, value=after if value is None else value)


def run_case(arm, mode, steps, expected, exact):
    replies = []
    with Worker(Path(sys.argv[1]) / arm, "unused", stderr=subprocess.PIPE) as w:
        bound = w.bind_exact(42, mode, 1, 2, 3) if exact else w.bind(42, mode)
        assert bound.status == 1
        replies.append(bound)
        if mode.startswith("cancel"):
            rid = w.start(RUN, words(1) + steps[0], 10000)
            assert w.proc.stderr.readline() == b"ready\n"
            w.cancel(rid)
            r = w.receive()
        else:
            r = w.run(*steps, budget=10 if mode == "late-pre" else 1000)
        replies.append(r)
        assert (r.status, r.cause, r.verified) == expected, (mode, r)
        if r.status == -2:
            # Check the block using a distinct transition, never repeat the send.
            blocked = w.run(edit(r.generation, "X", "Y"))
            assert blocked.status == -1, blocked
            replies.append(blocked)
        w.proc.stdin.close()
        assert w.proc.wait(timeout=5) == 0
        counts = tuple(map(int, w.proc.stderr.read().split()))
    return replies, counts


def case(mode, status, probes, sends=0, saved=0, *, cause=0, verified=0, steps=None, exact=False):
    expected = (status, cause, verified)
    args = mode, steps if steps is not None else [edit()], expected, exact
    left, raw = run_case("reference", *args)
    right, planned = run_case("planned", *args)
    assert left == right and raw == (probes, sends) and planned == (probes - saved, sends), (
        mode, left, right, raw, planned)
    print(mode, status, cause, verified, raw, planned)


case("edit", 1, 3, 1, 1, verified=1)
case("same", -1, 2, saved=1, steps=[edit(after="")])
case("unmet", 0, 1, steps=[edit(before="Y")])
case("unicode", 1, 6, 2, 2, verified=2,
     steps=[edit(after="é"), edit(2, "é", "e\u0301")])
case("clear", 1, 6, 2, 2, verified=2, steps=[edit(), edit(2, "X", "")])
case("presence-pre", 1, 3, 1, verified=1, steps=[edit(before=None)])
case("presence-post", -1, 2, steps=[edit(after=None, value="X")])
case("label", 1, 3, 1, verified=1, steps=[edit(role="label")])
case("special", -4, 2, steps=[edit(role="focused-textbox")])
case("other-name", -2, 3, 1, cause=-6, steps=[edit(name="Other")])
case("other-target", -1, 2, steps=[edit(target="Other")])
case("other-value", -2, 3, 1, cause=-6, steps=[edit(value="Y")])
case("max", 1, 3, 1, 1, verified=1, steps=[edit(after="a"*65536)])
case("oversize", -1, 2, steps=[edit(after="a"*65537)])
case("ambiguous", -1, 1)
case("duplicate", -1, 2, saved=1)
case("silent", -3, 2, saved=1)
case("replace", -3, 2, saved=1)
case("stale", -3, 2, saved=1)
case("exact", 1, 3, 1, verified=1, exact=True)
case("replace", -3, 2, exact=True)
case("late-pre", -6, 1)
case("cancel-pre", -5, 1)
case("cancel-verify", -2, 3, 1, 1, cause=-5)
case("lost", -2, 2, 1, 1, cause=-2)
case("noop", -2, 3, 1, 1, cause=-6)
case("fleeting", -2, 4, 1, 1, cause=-6)
case("between", -1, 4, 1, 1, verified=1, steps=[edit(), edit(2, "X", "Y")])
case("prefix", -3, 3, 1, 1, verified=1, steps=[edit(), edit(1, "X", "Y")])
batch = [edit()] + [edit(i+1, "XY"[1-i%2], "XY"[i%2]) for i in range(1, 32)]
case("full", 1, 96, 32, 32, verified=32, steps=batch)
case("truncated", -1, 0, steps=batch[:-1] + [batch[-1][:-1]])
case("excess", -1, 0, steps=batch + [edit()])
