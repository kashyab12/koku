"""Run with the staged refresh fixture as the working directory."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from textwrap import dedent

if not __debug__:
    raise SystemExit(2)
tasks = Path("local/desktop-matrix/tasks.py").read_text()
exec(tasks[tasks.index("def fresh("):tasks.index("def browser_task(")])
exec(dedent(tasks[tasks.index('        PAGE = ['):tasks.index('    row = dict(arm=')]))
root = "/org/a11y/atspi/accessible/root"
base = root[:-4]
frame = (":1.2", base + "1")
page = ["2", "3", "6", "8", "11", "12", "13", "1"]
modal = ["43", "44", "42", *page[3:]]
frame_for = lambda pid: frame
GLib = SimpleNamespace(Variant=lambda *args: None)
acc = "Accessible"
query = lambda *args: "Order review"
measured = lambda row, key, fn, *args: fn(*args)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def trial(clock, failure="", substitute=None):
    global focused, snapshot, read, send
    scope = Scope(1)
    for key in ("End", "x", "Enter", "opened", "y"):
        ids = modal if key in ("opened", "y") else page
        roles = (REVIEW if ids == modal else PAGE) + ANCHOR
        hits = ([ids[2]] if ids == modal else []) + [ids[0]]
        snapshot = lambda f: ((f[0], base + ids[0]), list(zip(ids, roles)), hits)
        scope.check(key)
    events = []
    decision = Path.home() / "decision"
    samples = iter(clock)

    def wait():
        sample = next(samples)
        return SimpleNamespace(generation=sample, status=1 if sample else -1)

    driver = SimpleNamespace(worker=SimpleNamespace(wait=wait), generation=4)

    def read(row, *_):
        assert not decision.exists()
        driver.generation += 1
        row["tree_match"].append(True)
        events.append("read")

    def focused(f):
        events.append("approve")
        return [(f[0], base + item) for item in hits]

    def snapshot(f):
        assert decision.read_text().split()[:4] == ["y", str(driver.generation), f[0], base + "42"]
        events.append("check")
        if substitute is not None and driver.generation == 6:
            if substitute == 8:
                hits.append("99")
            else:
                ids = modal.copy()
                ids[substitute] = "99"
                return (f[0], base + ids[0]), list(zip(ids, roles)), hits
        return (f[0], base + modal[0]), list(zip(modal, roles)), hits

    def send(*args):
        events.append("RUN")
        assert decision.read_text().split()[1] == str(driver.generation)
        if failure:
            raise RuntimeError(failure)

    try:
        fresh({"tree_match": []}, driver, "y", "before", "after",
              lambda: events.append("audit"), scope)
    except RuntimeError as exc:
        assert str(exc) == failure and failure
    except AssertionError:
        if substitute is None:
            raise
        assert events[-1] == "check"
    else:
        assert not failure and substitute is None
    assert not decision.exists() and scope.index == 5
    return events


with tempfile.TemporaryDirectory() as home:
    import os
    os.environ["HOME"] = home
    cycle = ["read", "audit", "approve", "check"]
    assert trial([5, 6, 6, 6]) == cycle * 2 + ["RUN"]
    assert trial([6, 6, 6]) == cycle[:2] + cycle + ["RUN"]
    for outcome in ("unknown", "cancelled", "stale"):
        assert trial([5, 6, 6, 6], outcome) == cycle * 2 + ["RUN"]
    assert trial([5, 6, 6, 7, 7, 8], "TREE stale") == cycle * 3
    assert trial([5, 0], "generation unavailable") == cycle
    assert trial([5, 4], "generation regressed") == cycle
    for index in range(9):
        assert trial([5, 6, 6], substitute=index) == cycle * 2
print("Bounded renewal, retirement, substitution, duplicate focus, revoke and terminal RUN passed")
