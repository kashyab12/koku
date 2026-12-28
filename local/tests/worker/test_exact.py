"""Exercise exact authorization using private pipes and synthetic identities only."""
import os
import struct
import subprocess
import sys
import threading
import time
from unittest.mock import patch

from client import CLOSE, OPEN_EXACT_V1, PROBE, RUN, TREE, WAIT, Worker, condition, step, string, words

binary, legacy, adapter = sys.argv[1:]
identity = (0x10000000000001, 0x20000000000002, 0x8000000000000003)
generation = 0x20000000000001


def bind(worker):
    opened = worker.bind_exact(42, "Fixture", *identity)
    assert opened.status == 1 and opened.generation == generation


def change(gen=generation, value="ok"):
    return step(gen, 7, condition("label", "count", "0"),
                condition("label", "op", "7"), value=value)


def checks():
    if sys.platform.startswith("linux"):
        with patch.dict(os.environ, MD_LINUX_DELTA="1"):
            with Worker(binary, adapter) as w:
                assert w.bind_exact(42, "Fixture", *identity).status == -4
                assert w.bind(42, "Fixture").status == -5
            with Worker(binary, legacy) as w:
                assert w.bind(42, "Fixture").status == 1
        print("PASS Linux worker rejects delta before exact fake admission, legacy still available")
    with Worker(binary, legacy) as w:
        assert w.bind_exact(42, "Fixture", *identity).status == -4
        assert w.bind(42, "Fixture").status == -5  # cannot downgrade
    for bad in [b"", words(42, 0), struct.pack("<IIQQQ", 42, 1, *identity) + string("Fixture")]:
        with Worker(binary, adapter) as w:
            assert w.call(OPEN_EXACT_V1, bad).status == -1
            assert w.bind(42, "Fixture").status == -5
    for field in range(3):
        reused = list(identity)
        reused[field] ^= 1 << 48
        with Worker(binary, adapter) as w:
            assert w.bind_exact(42, "Fixture", *reused).status == -3
            assert w.call(TREE, words(128)).status == -5
    with Worker(binary, adapter) as w:
        for field in range(3):
            missing = list(identity)
            missing[field] = 0
            assert w.bind_exact(42, "Fixture", *missing).status == -1
        for flags, suffix in [(1, b""), (0, b"!")]:
            payload = struct.pack("<IIQQQ", 42, flags, *identity) + string("Fixture") + suffix
            assert w.call(OPEN_EXACT_V1, payload).status == -1
        bind(w)
        assert w.run(change(generation - 1)).status == -3
        assert w.call(PROBE, condition("label", "count", "0")).status == 1
        assert w.run(change()).verified == 1
        assert w.call(CLOSE).status == 1
        assert w.bind(42, "Fixture").status == -5
    with Worker(binary, adapter) as w:
        bind(w)
        replaced = step(generation, 7, condition("label", "replace"),
                        condition("label", "count", "1"), value="ok")
        assert w.run(replaced).status == -3
        assert w.wait().status == -5
    with Worker(binary, adapter) as w:
        bind(w)
        unknown = w.run(change(value="lost"))
        assert (unknown.status, unknown.cause, unknown.verified) == (-2, -2, 0)
        other = step(unknown.generation, 7, condition("label", "count", "1"),
                     condition("label", "count", "2"), value="other")
        assert w.run(other).status == -1
        assert w.call(PROBE, condition("label", "count", "1")).status == 1
    with Worker(binary, adapter) as w:
        bind(w)
        w.revoke()
        assert w.run(change()).status == -5
        assert w.call(TREE, words(128)).status == -5
        assert w.call(CLOSE).status == 1
    print("PASS absent capability, PID/title reuse, lifetime, stale generation, no replay, idle revoke")


def interrupt(phase, signal):
    with Worker(binary, adapter, stderr=subprocess.PIPE) as w:
        timer = threading.Timer(10, w.proc.kill)
        timer.start()
        try:
            bind(w)
            if phase == "before":
                request = w.start(WAIT, struct.pack("<Q", generation), 60000)
            else:
                request = w.start(RUN, words(1) + change(value="noop"), 60000)
            assert w.proc.stderr.readline() == b"waiting\n"
            start = time.monotonic_ns()
            if signal == "disconnect":
                w.proc.stdin.close()
            elif signal == "revoke":
                w.revoke()
            else:
                w.cancel(request)
            result = w.receive()
            elapsed = (time.monotonic_ns() - start) / 1000
            assert result.verified == 0 and not result.data
            assert (result.status, result.cause) == ((-5, 0) if phase == "before" else (-2, -5))
            if signal == "disconnect":
                assert w.proc.wait(timeout=5) == 0
            else:
                assert w.wait().status == -5
                assert w.call(CLOSE).status == 1
            print(f"PASS {signal} {phase} dispatch {elapsed:.1f} us")
        finally:
            timer.cancel()
            timer.join()


checks()
for event in ["cancel", "revoke", "disconnect"]:
    for stage in ["before", "after"]:
        interrupt(stage, event)
