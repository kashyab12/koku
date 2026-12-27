"""Exercise the observation loop without a native transport."""
import sys
from types import SimpleNamespace
import refresh as r


def trial(generations, outcome):
    events = []
    driver = SimpleNamespace(generation=4, worker=SimpleNamespace(
        wait=lambda: SimpleNamespace(status=1, generation=next(generations))))
    row = {"tree_match": []}

    def read(*args):
        driver.generation += 1
        events.append("read")
        row["tree_match"].append(True)

    def send(*args):
        events.append("run")
        raise RuntimeError(outcome)

    def require(ok, message):
        if not ok:
            raise RuntimeError(message)

    r.require, r.sys, r.read, r.send = require, sys, read, send
    r.measured = lambda row, key, fn, *args: fn(*args)
    scope = SimpleNamespace(finish=lambda *_: events.append("approve"))
    try:
        r.fresh(row, driver, "y", "memo", "ymemo", lambda: events.append("audit"), scope)
    except RuntimeError as exc:
        assert str(exc) == outcome
        return events
    raise AssertionError("expected stop")


for failure in ("unknown", "cancelled", "stale"):
    assert trial(iter([6, 6]), failure) == ["read", "audit"] * 2 + ["approve", "run"]
assert trial(iter([6, 7, 8]), "TREE stale") == ["read", "audit"] * 3
print("stale reads discarded before approval and RUN never replayed")
