"""Run with worker and fake adapter paths. Never point at an actual adapter."""
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
from client import CLOSE, FRAME, OPEN, PROBE, RUN, TREE, WAIT, Worker, condition, step, words

G = 2**53 + 1


def matches(n):
    return condition("label", "op", str(n))


def text(gen, value, before=0):
    return step(gen, 7, matches(before), matches(7), value=value)


def check(w):
    def bind():
        if w.binding:
            assert w.call(CLOSE).status == 1
        r = w.bind(42, "Fixture")
        assert r.status == 1 and r.generation == G, r

    def count(n):
        assert w.call(PROBE, condition("label", "count", str(n))).status == 1

    assert w.wait().status == -1
    assert w.bind(42, "Other").status == -1
    assert w.bind(42, "Fixture\0suffix").status == -1
    assert w.call(OPEN, words(42, 0, 3) + b"\xc0\x80\0").status == -1
    bind()
    current = w.binding
    w.binding -= 1
    assert w.run(text(G, "wrong binding")).status == -1
    w.binding = current
    assert w.wait().generation == G
    assert w.wait(G).status == -6
    assert w.wait(G - 1).status == 1
    assert w.call(PROBE, condition("label", "op")).status == 1
    assert w.call(PROBE, condition("label", "op", "")).status == 0
    r = w.call(TREE, words(0))
    assert r.status == 0 and r.used and not r.data
    data = w.call(TREE, words(r.used)).data
    assert json.loads(data) == [{"role": "label", "name": "op"}]
    assert w.call(TREE, words(4194305)).status == -1
    r = w.call(FRAME, words(7))
    assert r.status == 0 and (r.width, r.height) == (2, 1)
    assert w.call(FRAME, words(8)).data == b"BGRA\0\r\n!"
    assert w.call(FRAME, words(67108865)).status == -1
    assert w.run(text(G+1, "bad")).status == -3
    assert w.run(text(G, "bad", 1)).status == 0
    assert w.run(step(G, 7, matches(0), matches(0), value="bad")).status == -1
    assert w.run(text(G, "unsupported")).status == -4
    assert w.run(text(G, "bad"), b"").status == -1
    assert w.run(text(G, "bad") + b"!").status == -1
    assert w.run(text(G, "bad"), budget=0).status == -1
    assert w.run(*[text(G, "bad")]*33).status == -1
    count(0)

    args = [dict(role="button", name="Go"), dict(role="button", name="Go", value=""),
            dict(x=2, y=3), dict(x=2, y=3, x2=5, y2=6), dict(x=2, y=3, x2=-4, y2=5),
            dict(value="Control+A"), dict(value="🐟\t\n"), dict(x=2, y=3)]
    steps = [step(G+i, i+1, matches(i), matches(i+1), **kw) for i, kw in enumerate(args)]
    r = w.run(*steps)
    assert (r.status, r.generation, r.verified) == (1, G+8, 8), r
    count(8)
    bind()
    assert w.run(text(G, "delay")).generation == G+2
    bind()
    r = w.run(*[steps[0], steps[2]])
    assert (r.status, r.verified) == (-3, 1)
    count(1)
    bind()
    race = step(G, 7, condition("label", "race"), matches(7), value="race")
    assert w.run(race).status == -3
    count(0)
    assert w.call(PROBE, condition("label", "torn")).status == 1
    assert w.call(TREE, words(64)).status == -3
    assert w.call(FRAME, words(8)).status == -2
    bind()
    assert w.call(PROBE, condition("label", "regress")).status == -2
    for fault, cause in [("lost", -2), ("late", -6), ("blind", -1), ("noop", -6), ("fleeting", -6)]:
        bind()
        r = w.run(steps[0], text(G+1, fault, 1), steps[2])
        assert (r.status, r.cause, r.verified) == (-2, cause, 1), r
        count(2)
        assert w.run(text(w.wait().generation, "again")).status == -1
        count(2)
    bind()
    slow = step(G, 7, condition("label", "slow"), matches(7), value="slow")
    assert w.run(slow, budget=10).status == -6
    count(0)
    r = w.run(text(G, "slow"), budget=10)
    assert (r.status, r.cause, r.verified) == (-2, -6, 0), r
    count(1)
    for post in (False, True):
        bind()
        if post:
            rid = w.start(RUN, words(1)+text(G, "noop"), 10000)
        else:
            rid = w.start(WAIT, words(1, 0x200000), 10000)
        assert w.proc.stderr.readline() in (b"waiting\n", b"waiting\r\n")
        w.cancel(rid)
        r = w.receive()
        assert (r.status, r.cause) == ((-2, -5) if post else (-5, 0)), r
        assert w.wait().status == -5
    bind()
    w.cancel(w.id)
    assert w.wait().status == 1
    w.id -= 1
    assert w.run(steps[0]).status == -1
    count(0)
    print("PASS guards, all ops, sequences, observations, bounds, faults, deadlines, cancellation")


def bench(w):
    for label, n, warmup in [("wait", 5000, 200), ("tree", 5000, 200),
                            ("verified", 5000, 200), ("1080p", 100, 5)]:
        if label == "1080p":
            assert w.call(CLOSE).status == 1
            assert w.bind(42, "1080p").status == 1
        samples = []
        g = w.wait().generation
        for i in range(n+warmup):
            if label == "verified":
                op = i % 2 + 1
                payload = words(1)+step(g, op, matches(0 if not i else 3-op), matches(op),
                                        role="button", name="Go", value=None if op == 1 else "")
                command = RUN
            elif label == "1080p":
                command, payload = FRAME, words(1920*1080*4)
            elif label == "wait":
                command, payload = WAIT, words(0, 0)
            else:
                command, payload = TREE, words(64)
            start = time.perf_counter_ns()
            r = w.call(command, payload)
            elapsed = time.perf_counter_ns() - start
            assert r.status == 1 and r.verified == int(command == RUN), r
            g = r.generation
            if label == "1080p":
                assert (r.width, r.height, len(r.data)) == (1920, 1080, 1920*1080*4)
                assert r.data[0] == r.data[-1] == 42
            if i >= warmup:
                samples.append(elapsed/1000)
        p = statistics.quantiles(samples, n=100, method="inclusive")
        print(f"{label} n={n} p50={p[49]:.2f} p95={p[94]:.2f} p99={p[98]:.2f} us")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Tests require assertions")
    with Worker(*sys.argv[1:], stderr=subprocess.PIPE) as worker:
        check(worker)
        bench(worker)
        # Reuse the process after closing a large frame binding.
        closed = worker.call(CLOSE)
        assert closed.status == 1 and not closed.used and not closed.data
        assert worker.bind(42, "Fixture").status == 1
        assert worker.call(FRAME, words(8)).data == b"BGRA\0\r\n!"
        assert json.loads(worker.call(TREE, words(256)).data) == [{"role": "label", "name": "op"}]
    assert worker.proc.returncode == 0

    # Only one child has run so far. Include startup, guards and warmups in
    # process totals. macOS reports bytes, Linux reports KiB.
    if sys.platform in ("darwin", "linux"):
        import resource
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        rss = usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        print(f"worker user_s={usage.ru_utime:.6f} system_s={usage.ru_stime:.6f} "
              f"peak_rss_bytes={rss} executable_bytes={Path(sys.argv[1]).stat().st_size}")

    # Parent loss while waiting must wake md_wait and release the binding.
    with Worker(*sys.argv[1:], stderr=subprocess.PIPE) as worker:
        assert worker.bind(42, "Fixture").status == 1
        worker.start(WAIT, words(1, 0x200000), 10000)
        assert worker.proc.stderr.readline() in (b"waiting\n", b"waiting\r\n")
        worker.proc.stdin.close()
        worker.proc.wait(timeout=3)
        assert worker.receive().status == -5
    assert worker.proc.returncode == 0
    print("PASS EOF interrupts active wait")

    if sys.platform == "darwin":
        from unittest.mock import patch
        import os

        with patch.dict(os.environ, MD_AX_INCREMENTAL="1"), Worker(*sys.argv[1:]) as worker:
            assert worker.bind(42, "Fixture").status == 1
            assert worker.call(PROBE, matches(0)).status == 1
            result = worker.run(text(G, "read only"))
            assert result.status == -4 and not result.verified
            assert worker.call(PROBE, condition("label", "count", "0")).status == 1
        print("PASS indexed AX worker refuses RUN before dispatch")
