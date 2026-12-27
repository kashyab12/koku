"""Reuse the private ledger, settlement and independent audit of mac-verified-cost."""
import json
import sys
import tempfile
from contextlib import contextmanager
from unittest.mock import patch

from adapters import Lines, child, require
import study


@contextmanager
def reader(root, version, arm, fixture):
    if arm != "plan":
        with original(root, version, arm, fixture) as driver:
            yield driver
        return
    role = "textbox" if fixture.pipe.process.args[0].name == "APPKIT" else "label"
    with tempfile.TemporaryDirectory(dir=root) as home, child(
            [root / "reader", str(fixture.pid), fixture.title, role], home) as proc:
        pipe = Lines(proc)
        require(pipe.exchange(None) == b"ready", "open")

        def observe(kind, expected, row):
            require(kind == role, "role")
            reply = pipe.exchange(json.dumps(expected).encode())
            row["bytes"] = len(reply) + 1
            rc, row["visited"], row["reused"], row["dirty"] = map(int, reply.split())
            require(rc == 1, f"md_{rc}")

        yield [proc.pid], observe
        pipe.exchange(b"close", receive=False)
        require(proc.wait(timeout=5) == 0, "close")


original = study.reader
study.ARMS = ("plan", "batch", "compact", "probes")
study.COLUMNS += ["visited", "reused", "dirty"]
with patch.object(study, "reader", reader):
    study.collect(sys.argv[1], 1, int(sys.argv[2]), sys.argv[3], sys.argv[4] == "settled",
                  cases=((8, "dense"), (96, "dense"), (96, "sparse"), (320, "sparse")), failures=("partial",))
