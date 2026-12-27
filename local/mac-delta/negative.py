"""The only send is a refused AX edit to a private replacement field."""
import ctypes as c
import json
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

from adapters import Lines, child, require
from study import bind


def check(root, scenario):
    with ExitStack() as scope:
        home = scope.enter_context(tempfile.TemporaryDirectory(dir=root))
        proc = scope.enter_context(child([root / "lab"], home))
        pipe = Lines(proc)

        def state(cmd):
            result = json.loads(pipe.exchange(cmd))
            require(not result["active"] and result["count"] == result["protectedReads"] == 0, "state")
            return result

        state(None)
        fixture = SimpleNamespace(title="Driver fixture", pid=proc.pid)
        driver = bind(scope, root, fixture, "1")
        lib, session = driver.lib, driver.handle

        def probe(want=b"Revised", valid=(1,)):
            rc = lib.md_probe(session, b"textbox", b"Entry", want)
            require(rc in valid, f"{scenario} probe {rc}")

        def generation(after=0):
            g = c.c_uint64()
            require(lib.md_wait(session, after, 1500, c.byref(g)) == 1, "event")
            return g.value

        probe(b"Empty")
        initial = state(b"silent")["reads"]
        probe(b"Empty", (0,))
        probe()
        if scenario == "refresh":
            require(initial > 0 and state(b"read")["reads"] > initial, "missing fresh selector walk")
            before = generation()
            state(b"layout")
            generation(before)
            probe()
            updated = state(b"read")["reads"]
            require(updated > initial, "missing invalidation")
            for _ in range(2):
                probe()
            require(state(b"read")["reads"] >= updated + 2, "missing fresh walks")
            state(b"rename")
            probe(valid=(-3, 0))
            state(b"restore")
            probe()
            state(b"protect")
            probe(valid=(-1, 0))
            require(not any(name == "Entry" for name, _, _ in driver.observe({})), "secure tree")
            state(b"unprotect")
            probe()
            state(b"modal")
            probe(valid=(-1,))
            state(b"dismiss")
            probe()
            state(b"sheet")
            probe(valid=(-1,))
        elif scenario == "bounds":
            state(b"groups")
            probe()
            scanned = state(b"read")["reads"]
            probe()
            require(state(b"read")["reads"] > scanned, "fresh large tree")
            state(b"oversize")
            probe(valid=(-1,))
        elif scenario == "replace":
            state(b"replace")
            probe(valid=(-3,))
        elif scenario == "swap":
            state(b"twin")
            probe(valid=(-1,))
            state(b"untwin")
            probe()
            state(b"swap")
            probe(valid=(-3,))
            probe(None, (-3,))
            require(lib.md_send(session, generation(), 2, b"textbox", b"Entry", b"Forbidden",
                                0, 0, 0, 0) == -3, "retarget")
            require(state(b"read")["value"] == "Revised", "wrong write")
        else:
            lib.md_cancel.argtypes = [c.c_void_p]
            lib.md_cancel.restype = None
            lib.md_cancel(session)
            probe(valid=(-5,))
        state(b"read")
        print(scenario, "passed")


for case in ("refresh", "replace", "swap", "cancel", "bounds"):
    check(Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]), case)
