"""Additional fake-only checks, run from the repository root."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "engine"))
from client import PROBE, Worker, condition, step


def matches(op):
    return condition("label", "op", str(op))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Tests require assertions")
    with Worker(*sys.argv[1:]) as worker:
        bound = worker.bind(42, "Fixture")
        assert bound.status == 1
        batch = []
        previous = 0
        for i in range(32):
            op = i % 2 + 1
            batch.append(step(bound.generation + i, op, matches(previous), matches(op),
                              role="button", name="Go", value="" if op == 2 else None))
            previous = op

        # A truncated string at slot 287 invalidates even the first action.
        assert worker.run(*batch[:-1], batch[-1][:-1]).status == -1
        assert worker.call(PROBE, condition("label", "count", "0")).status == 1
        result = worker.run(*batch)
        assert (result.status, result.cause, result.verified) == (1, 0, 32), result
        assert result.generation == bound.generation + 32
        assert worker.call(PROBE, condition("label", "count", "32")).status == 1
    assert worker.proc.returncode == 0
    print("PASS 32-step batch, malformed last slot, exact sends")
