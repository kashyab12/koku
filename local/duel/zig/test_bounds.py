"""Extra protocol checks. Only use the engine fake. Put engine on PYTHONPATH."""
import sys

from client import CLOSE, OPEN, PROBE, RUN, Worker, condition, step, string, words


def batch(generation):
    def match(op):
        return condition("label", "op", str(op))

    return [
        step(generation + i, 1 + i % 2, match(0 if i == 0 else 2 - i % 2),
             match(1 + i % 2), role="button", name="Go", value="" if i % 2 else None)
        for i in range(32)
    ]


def check(w):
    for pid, flags in [(0, 0), (2**31, 0), (42, 2)]:
        assert w.bind(pid, "Fixture", flags).status == -1
    payload = words(42, 0) + string("Fixture")
    assert w.call(OPEN, payload, 60001).status == -1
    opened = w.call(OPEN, payload, 60000)
    assert opened.status == 1
    generation = opened.generation
    assert w.bind(42, "Fixture").status == -1
    assert w.call(CLOSE, b"!").status == -1
    assert w.call(8).status == -1
    assert w.call(RUN, words(0)).status == -1
    assert w.call(RUN, words(2**32 - 1)).status == -1

    steps = batch(generation)
    # A bad last step must invalidate every preceding step before dispatch.
    pre = condition("label", "op", "1")
    post = condition("label", "op", "2")
    for op, args in [(0, {}), (9, {}), (1, dict(role="button", name="Go", value="")),
                     (2, dict(role="button", name="Go")), (3, dict(x=-1)),
                     (4, dict(y2=-1)), (5, {}), (6, dict(value="")),
                     (7, dict(value="a", name="")), (8, dict(x2=1))]:
        bad = step(generation + 31, op, pre, post, **args)
        r = w.run(*steps[:-1], bad)
        assert (r.status, r.verified, r.generation) == (-1, 0, generation), r
    for n in range(len(steps[-1])):
        r = w.run(*steps[:-1], steps[-1][:n])
        assert (r.status, r.verified, r.generation) == (-1, 0, generation), r
    assert w.call(PROBE, condition("label", "count", "0")).status == 1
    r = w.run(*steps)
    assert (r.status, r.verified, r.generation) == (1, 32, generation + 32), r
    assert w.call(PROBE, condition("label", "count", "32")).status == 1

    w.id = 2**32 - 2
    assert w.wait().status == 1
    w.id = 0
    assert w.call(CLOSE).status == -1


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Tests require assertions")
    with Worker(*sys.argv[1:]) as worker:
        check(worker)
    assert worker.proc.returncode == 0
    print("PASS header bounds, malformed final step, 32 verified sends, request ID ceiling")
