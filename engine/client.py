"""Reference v1 pipe codec. One caller plus an optional cancellation thread."""
import os
import struct
import subprocess
import threading
from typing import NamedTuple

OPEN, WAIT, TREE, FRAME, PROBE, RUN, CLOSE, OPEN_EXACT_V1 = range(1, 9)


def words(*items):
    return struct.pack(f"<{len(items)}I", *items)


def string(text):
    if text is None:
        return words(0)
    data = text.encode("utf-8") + b"\0"
    return words(len(data)) + data


def condition(role, name, expected=None):
    return string(role) + string(name) + string(expected)


def step(generation, op, before, after, *, role=None, name=None, value=None,
         x=0, y=0, x2=0, y2=0):
    return (struct.pack("<QIiiii", generation, op, x, y, x2, y2)
            + condition(role, name, value) + before + after)


class Response(NamedTuple):
    id: int
    status: int
    cause: int
    verified: int
    generation: int
    used: int
    width: int
    height: int
    data: bytes


class Worker:
    def __init__(self, binary, adapter, *, stderr=None):
        self.proc = subprocess.Popen(
            [binary], env=dict(os.environ, MD_ADAPTER=os.path.abspath(adapter)),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
        self.lock = threading.Lock()
        self.id = self.binding = 0
        self.pending = None

    def start(self, command, payload=b"", budget=1000):
        body = words(command, budget, self.binding) + payload
        if len(body) > 1048576:
            raise ValueError("Request too large")
        with self.lock:
            if self.pending:
                raise RuntimeError("Request already outstanding")
            self.id += 1
            self.pending = command
            self.proc.stdin.write(words(len(body), self.id) + body)
            self.proc.stdin.flush()
            return self.id

    def cancel(self, request_id):
        with self.lock:
            self.proc.stdin.write(words(0, request_id))
            self.proc.stdin.flush()

    def receive(self):
        def read(n):
            data = self.proc.stdout.read(n)
            if len(data) != n:
                raise EOFError("Incomplete response. Delivery unknown.")
            return data

        header = struct.unpack("<IiiIQIII", read(36))
        if header[0] != self.id or (header[1] == 1 and header[5] > 67108864):
            raise ValueError("Invalid response. Delivery unknown.")
        result = Response(*header, read(header[5]) if header[1] == 1 else b"")
        if result.status == 1:
            if self.pending in (OPEN, OPEN_EXACT_V1):
                self.binding = self.id
            elif self.pending == CLOSE:
                self.binding = 0
        self.pending = None
        return result

    def call(self, command, payload=b"", budget=1000):
        self.start(command, payload, budget)
        return self.receive()

    def bind(self, pid, title, flags=0):
        return self.call(OPEN, words(pid, flags) + string(title))

    def bind_exact(self, pid, title, window, birth, lifetime):
        return self.call(OPEN_EXACT_V1, struct.pack("<IIQQQ", pid, 0, window, birth, lifetime)
                         + string(title))

    def revoke(self):
        self.cancel(0)

    def wait(self, after=0, budget=0):
        return self.call(WAIT, struct.pack("<Q", after), budget)

    def run(self, *steps, budget=1000):
        return self.call(RUN, words(len(steps)) + b"".join(steps), budget)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdout.close()
            if self.proc.stderr:
                self.proc.stderr.close()
