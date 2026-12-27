"""Private negative controls. Never call RUN or send."""
import json
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from adapters import Lines, Stop, child, require
from checks import observe, verify
from engine.client import Worker


def expect(fn, reason):
    try:
        fn()
    except Stop as exc:
        require(str(exc) == reason, "wrong_reason")
        return
    raise AssertionError(reason)


def check(root):
    expect(lambda: verify([("x", "1"), ("x", "1")], {"x": "1"}), "ambiguous")
    expect(lambda: verify([("x", "2")], {"x": "1"}), "mismatch")
    expect(lambda: verify([], {"x": ""}), "mismatch")
    with ExitStack() as stack:
        home = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
        proc = stack.enter_context(child([root / "lab"], home))
        pipe = Lines(proc)

        def state(cmd):
            data = json.loads(pipe.exchange(cmd))
            require(not data["active"] and data["protectedReads"] == data["count"] == 0, "safety")

        state(None)
        state(b"twin")
        state(b"hideTwin")

        def reader(mode):
            with patch.dict(os.environ, MD_AX_INCREMENTAL=mode, MD_AX_TREE_ACTIONS="0"):
                w = stack.enter_context(Worker(root / "worker", root / "libmd_driver.dylib"))
            require(w.bind(proc.pid, "Driver fixture").status == 1, "bind")
            return w

        stock, batch, pin = reader("0"), reader("0"), reader("1")

        def probe(w):
            observe(w, "textbox", {"Entry": "Empty"}, {}, separate=True)

        def read():
            observe(batch, "textbox", {"Entry": "Empty"}, {})

        probe(stock)
        read()
        probe(pin)
        state(b"showTwin")
        try:
            probe(pin)
        except Stop as error:
            print("pin", error)
        else:
            print("pin accepted silent duplicate (unsafe for uniqueness)")
        expect(lambda: probe(stock), "md_-1")
        expect(read, "ambiguous")
        state(b"hideTwin")
        read()
        state(b"silent")
        expect(read, "mismatch")
        state(b"protect")
        expect(read, "mismatch")
        state(b"unprotect")
        state(b"modal")
        expect(read, "md_-1")
        state(b"dismiss")
        state(b"sheet")
        expect(read, "md_-1")
        state(b"read")
        print("duplicate, mismatch, protected, modal, sheet and safety checks passed")


if __name__ == "__main__":
    check(Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]))
