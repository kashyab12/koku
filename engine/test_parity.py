"""Independent v1 wire oracle. Run via check.sh with its private fake only."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import sys
import threading
import struct
import subprocess

OPEN, WAIT, TREE, FRAME, PROBE, RUN, CLOSE = range(1, 8)
G = 0x20000000000001
MAX = 0xffffffff
LIMIT = 1 << 20
JSON = b'[{"role":"label","name":"op"}]'
BGRA = b"BGRA\0\r\n!"
HEADER = struct.Struct("<IiiIQIII")
WIRE_SHA256 = "e46208f44a6c88e6188e35fc7bf56cc264eddfa697a5951b7a9d2a6433aefdbf"


def words(*values):
    return struct.pack("<%dI" % len(values), *(v & MAX for v in values))


def wide(value):
    return struct.pack("<Q", value)


def string(value):
    if value is None:
        return words(0)
    data = value.encode() if isinstance(value, str) else value
    return words(len(data) + 1) + data + b"\0"


def condition(name, expected=None, role="label"):
    return string(role) + string(name) + string(expected)


def step(g=G, op=7, xy=(0, 0, 0, 0), role=None, name=None, value="hello",
         pre=condition("op", "0"), post=condition("op", "7")):
    return (wide(g) + words(op, *xy) + string(role) + string(name) +
            string(value) + pre + post)


def sequence(*steps):
    return words(len(steps)) + b"".join(steps)


def exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise EOFError("worker exited during reply")
    return data


class Session:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], env=dict(os.environ, MD_ADAPTER=FAKE),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
        # Anonymous pipes cannot be selected on Windows. Bound the entire
        # session, including writes, independently of the worker deadline.
        self.watchdog = threading.Timer(30, self.p.kill)
        self.watchdog.start()
        self.high = self.binding = self.gen = 0
        self.counts = Counter()
        self.digest = sha256()
        self.group = "initial"

    def send(self, data):
        self.digest.update(data)
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def call(self, cmd, args=b"", status=1, *, ms=2000, binding=None, rid=None,
             gen=None, verified=0, cause=0, used=0, width=0, height=0, data=b"",
             cancel=False, pipeline=False, raw=None):
        if binding is None:
            binding = self.binding
        if rid is None:
            rid = self.high + 1
        self.high = max(self.high, rid)
        body = words(cmd, ms, binding) + args if raw is None else raw
        self.send(words(len(body), rid) + body)
        if cancel or pipeline:
            marker = self.p.stderr.readline(9)
            if marker not in (b"waiting\n", b"waiting\r\n"):
                raise ValueError(marker)
            if pipeline:
                # A nonzero next header while busy must stop the reader.
                self.send(words(12, rid + 1) + words(CLOSE, 2000, self.binding))
            else:
                self.send(words(0, rid + 1) + words(0, rid))
        if status == 1 and cmd == OPEN:
            self.binding, self.gen = rid, G
        if status == 1 and cmd == CLOSE:
            self.binding = self.gen = 0
        if gen is not None:
            self.gen = gen
        want = (rid, status, cause, verified, self.gen, used or len(data), width, height)
        header = exact(self.p.stdout, HEADER.size)
        got = HEADER.unpack(header)
        if got != want:
            raise ValueError((self.group, cmd, "expected", want, "got", got))
        payload = exact(self.p.stdout, len(data))
        if payload != data:
            raise ValueError((self.group, rid, "wrong payload"))
        self.digest.update(header)
        self.digest.update(payload)
        self.counts[status] += 1

    def open(self, title="Fixture"):
        self.call(OPEN, words(42, 0) + string(title))

    def count(self, n, **kwargs):
        self.call(PROBE, condition("count", str(n)), **kwargs)

    def cleanup(self):
        self.watchdog.cancel()
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()
        self.p.stderr.close()

    def finish(self):
        self.p.stdin.close()
        if self.p.wait(timeout=5) or self.p.stdout.read() or self.p.stderr.read():
            raise ValueError("unexpected exit, trailing bytes or diagnostics")


def boundaries(w):
    for cmd in range(WAIT, CLOSE + 1):
        w.call(cmd, status=-1)
    for pid, flags, title in [(0, 0, "Fixture"), (1 << 31, 0, "Fixture"),
                              (42, 1, "Fixture"), (42, 2, "Fixture"),
                              (42, 0, None), (42, 0, ""), (42, 0, "fixture")]:
        w.call(OPEN, words(pid, flags) + string(title), -1)
    valid = words(42, 0) + string("Fixture")
    w.call(OPEN, valid, -1, binding=4)
    w.call(OPEN, valid, -1, ms=0)
    w.open()
    old = w.binding
    w.call(OPEN, valid, -1)
    w.call(OPEN, valid, -1, binding=0)
    for cmd in [0, 8, MAX]:
        w.call(cmd, status=-1)
    for ms in [0, 60001, MAX]:
        w.call(TREE, words(40), -1, ms=ms)
    for after in [0, G - 1, G, G + 1, (1 << 64) - 1]:
        w.call(WAIT, wide(after), 1 if after < G else -6, ms=0)
    w.call(WAIT, wide(0), ms=60000)
    for cmd, limit, data, dims in [(TREE, 4 * LIMIT, JSON, {}),
                                   (FRAME, 64 * LIMIT, BGRA, dict(width=2, height=1))]:
        for cap in [0, len(data) - 1]:
            w.call(cmd, words(cap), 0, used=len(data) if cmd == TREE else 0, **dims)
        for cap in [len(data), limit]:
            w.call(cmd, words(cap), data=data, **dims)
        for cap in [limit + 1, MAX]:
            w.call(cmd, words(cap), -1)
    w.call(CLOSE, b"!", -1)
    w.call(CLOSE)
    w.open("1080p")
    w.call(RUN, sequence(step()), -1, binding=old)
    w.count(0)
    w.call(FRAME, words(8294400), width=1920, height=1080, data=b"*" * 8294400)
    w.call(CLOSE)


def malformed(w):
    w.open()
    for name, role in [(None, "label"), ("count", ""), ("count", None)]:
        w.call(PROBE, condition(name, role=role), -1)
    w.call(PROBE, condition(""), 0)
    w.call(PROBE, condition("op", ""), 0)
    w.call(PROBE, condition("op"))
    for bad in [b"a\0b", b"\x80", b"\xc0\x80", b"\xe0\x9f\xbf", b"\xed\xa0\x80",
                b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xf0\x90", b"\xc2a"]:
        w.call(PROBE, condition("op", bad), -1)
        w.call(RUN, sequence(step(value=bad)), -1)
    for suffix in [words(MAX), words(1) + b"x", words(2) + b"\0"]:
        w.call(PROBE, string("label") + string("op") + suffix, -1)
    for n in [0, 33, MAX]:
        w.call(RUN, words(n) + step() * (33 if n == 33 else 0), -1)
    for cmd, args in [(WAIT, wide(0)), (TREE, words(64)), (FRAME, words(8)),
                      (PROBE, condition("op")), (RUN, sequence(step(), step(G + 1)))]:
        body = words(cmd, 2000, w.binding) + args
        for length in range(1, len(body)):
            w.call(cmd, status=-1, raw=body[:length])
        w.call(cmd, status=-1, raw=body + b"!")
    for invalid in [step(0), step(op=0), step(op=9), step(op=MAX),
                    step(name="x"), step(role="x"), step(value=None), step(value=""),
                    step(op=1, role="button", name="Go"), step(op=2, value=None),
                    step(op=3, xy=(-1, 3, 0, 0), value=None),
                    step(op=4, xy=(2, 3, -1, 6), value=None),
                    step(op=5, xy=(2, 3, 0, 0), value=None),
                    step(op=6, value=""), step(xy=(0, 0, 1, 0)),
                    step(op=8, xy=(2, 3, 0, 1), value=None),
                    step(pre=condition(None)), step(post=condition("op", role=""))]:
        w.call(RUN, sequence(step(), invalid), -1)
    w.count(0)
    padding = LIMIT - 12 - len(sequence(step(value="")))
    w.call(RUN, sequence(step(value=b"x" * padding)), gen=G + 1, verified=1)
    w.count(1)
    w.call(CLOSE)


def operations(w):
    w.open()
    fields = [
        dict(role="button", name="Go", value=None),
        dict(role="button", name="Go", value=""),
        dict(xy=(2, 3, 0, 0), value=None),
        dict(xy=(2, 3, 5, 6), value=None),
        dict(xy=(2, 3, -4, 5), value=None),
        dict(value="Control+A"),
        dict(value="é水🦈\U0010ffff"),
        dict(xy=(2, 3, 0, 0), value=None),
    ]
    steps = []
    for i in range(32):
        op = i % 8 + 1
        steps.append(step(G + i, op, pre=condition("count", str(i)),
                          post=condition("op", str(op)), **fields[op - 1]))
    w.call(RUN, sequence(*steps[:-1], steps[-1][:-1]), -1)
    w.count(0)
    w.call(RUN, sequence(*steps), verified=32, gen=G + 32)
    w.count(32)
    w.call(CLOSE)


def fences(w):
    w.open()
    w.call(RUN, sequence(step(G + (1 << 32))), -3)
    w.call(RUN, sequence(step(pre=condition("op", "1"))), 0)
    w.call(RUN, sequence(step(post=condition("op", "0"))), -1)
    w.call(RUN, sequence(step(op=6, value="wrong")), -1)
    w.call(RUN, sequence(step(value="unsupported")), -4)
    w.call(RUN, sequence(step(pre=condition("race"))), -3)
    w.call(RUN, sequence(step()), -3, gen=G + 1)
    w.count(0)
    w.call(PROBE, condition("race"), -3, gen=G + 2)
    w.call(RUN, sequence(step(G + 2), step(G + 2)), -3, verified=1, gen=G + 3)
    w.count(1)
    w.call(CLOSE)
    w.open()
    w.call(PROBE, condition("torn"))
    w.call(TREE, words(64), -3, gen=G + 1, used=len(JSON))
    w.call(FRAME, words(8), -2, width=MAX, height=MAX)
    w.call(CLOSE)
    w.open()
    w.call(PROBE, condition("regress"), -2)
    w.call(RUN, sequence(step()), -1)
    w.call(CLOSE)


def delivery(w):
    w.open()
    w.call(RUN, sequence(step(value="delay")), verified=1, gen=G + 2)
    w.count(1)
    w.call(CLOSE)
    for value, cause, delta in [("lost", -2, 0), ("late", -6, 0), ("slow", -6, 0),
                                ("blind", -1, 1), ("noop", -6, 1), ("fleeting", -6, 2)]:
        w.open()
        first = step(op=1, role="button", name="Go", value=None, post=condition("op", "1"))
        second = step(G + 1, value=value, pre=condition("op", "1"))
        w.call(RUN, sequence(first, second, step(G + 2)), -2, cause=cause, verified=1,
               gen=G + 1 + delta, ms=15 if value == "slow" else 2000)
        w.count(2, gen=G + 2 + (value == "fleeting"))
        # A fresh, otherwise valid request must still be blocked.
        retry = step(w.gen, pre=condition("count", "2"), post=condition("count", "3"))
        w.call(RUN, sequence(retry), -1)
        w.count(2)
        w.call(CLOSE)
    w.open()
    w.call(PROBE, condition("slow"), -6, ms=15)
    w.call(RUN, sequence(step(pre=condition("slow"))), -6, ms=15)
    w.count(0)
    w.call(CLOSE)


def cancellation(w):
    w.open()
    w.call(WAIT, wide(G), -5, ms=60000, cancel=True)
    w.call(WAIT, wide(0), -5)
    w.call(CLOSE)
    w.open()
    w.call(RUN, sequence(step(value="noop")), -2, cause=-5, ms=60000, cancel=True, gen=G + 1)
    w.call(RUN, sequence(step(G + 1)), -1)
    w.call(PROBE, condition("op"), -5)
    w.call(CLOSE)
    w.open()
    w.count(0)
    w.call(CLOSE)


def replay(w):
    w.open()
    w.call(RUN, sequence(step()), verified=1, gen=G + 1, rid=1 << 31)
    retry = sequence(step(w.gen, pre=condition("count", "1"), post=condition("count", "2")))
    for rid in [1 << 31, (1 << 31) - 1, 1]:
        w.call(RUN, retry, -1, rid=rid)
    w.count(1)
    w.call(CLOSE, rid=MAX - 2)
    w.open()
    w.call(RUN, sequence(step()), verified=1, gen=G + 1, rid=MAX)
    w.call(CLOSE, status=-1, rid=MAX)
    w.call(CLOSE, status=-1, rid=1)


def invalid_streams(exe):
    cases = [b"", b"123", words(1, 0) + b"x", words(LIMIT + 1, 1),
             words(MAX, 1), words(12, 1) + words(OPEN), words(0, 42)]
    for data in cases:
        p = subprocess.run([exe], env=dict(os.environ, MD_ADAPTER=FAKE),
                           input=data, capture_output=True, timeout=10)
        if p.returncode or p.stdout or p.stderr:
            raise ValueError(("malformed stream", data))
    for path in [Path(FAKE).name, FAKE + ".missing"]:
        p = subprocess.run([exe], env=dict(os.environ, MD_ADAPTER=path),
                           input=b"", capture_output=True, timeout=10)
        if p.returncode != 1 or p.stdout or not p.stderr.startswith(b"Expected MD_ADAPTER"):
            raise ValueError("adapter startup guard")
    busy = Session(exe)
    try:
        busy.open()
        busy.call(WAIT, wide(G), -5, ms=60000, pipeline=True)
        busy.p.wait(timeout=5)  # Must exit before the parent sends EOF.
        busy.finish()
    finally:
        busy.cleanup()
    return len(cases) + 3


def run(exe):
    name = Path(exe).name
    print(name, "isolated exit checks (includes 2 extra replies)", invalid_streams(exe))
    w = Session(exe)
    try:
        for test in [boundaries, malformed, operations, fences, delivery, cancellation, replay]:
            w.group = test.__name__
            before = w.counts.copy()
            test(w)
            print(name, w.group, sorted((w.counts - before).items()))
        w.finish()
    finally:
        w.cleanup()
    print(name, "replies", sum(w.counts.values()), "wire sha256", w.digest.hexdigest())
    if w.digest.hexdigest() != WIRE_SHA256:
        raise ValueError("v1 transcript changed")


if __name__ == "__main__":
    worker, fake = sys.argv[1:]
    FAKE = str(Path(fake).resolve(strict=True))
    run(str(Path(worker).resolve(strict=True)))
    print("PASS independent v1 transcript and exits")
