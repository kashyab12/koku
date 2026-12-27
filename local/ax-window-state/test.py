"""Regressions on an offscreen lab. No action commands or screenshots."""
import json
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from adapters import Lines, child, require
from engine.client import Worker, PROBE, condition


def exercise(root, replace):
    with ExitStack() as stack:
        home = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
        app = stack.enter_context(child([root / "lab"], home))
        pipe = Lines(app)

        def command(cmd):
            data = json.loads(pipe.exchange(cmd))
            require(not data["active"] and data["protectedReads"] == data["count"] == 0, "safety")

        command(None)
        if not replace:
            command(b"twin")
            command(b"hideTwin")
        title = "Driver fixture"
        with patch.dict(os.environ, MD_AX_INCREMENTAL="1"):
            worker = stack.enter_context(Worker(root / "worker", root / "libmd_driver.dylib"))
        require(worker.bind(app.pid, title).status == 1, "open")
        proc = stack.enter_context(child([root / "reader", str(app.pid), title, "textbox"], home))
        stream = Lines(proc)
        require(stream.exchange(None) == b"ready", "planner")

        def quiet():
            gen = worker.wait()
            for _ in range(64):
                require(gen.status == 1, "monitor")
                gen = worker.wait(gen.generation, 16)
                if gen.status == -6:
                    return gen.generation
            raise AssertionError("busy")

        def check(status, want="Revised"):
            reply = stream.exchange(json.dumps({"Entry": want}).encode())
            rc, visited, reused, dirty = map(int, reply.split())
            require(rc == status, f"plan_{rc}_expected_{status}")
            result = worker.call(PROBE, condition("textbox", "Entry", want))
            require(result.status == status, f"probe_{result.status}_expected_{status}")
            command(b"read")
            return visited, reused, dirty

        quiet()
        check(1, "Empty")
        if replace:
            command(b"swap")
            quiet()
            check(-3)
            check(-3)
            print("Replacement stays stale")
        else:
            command(b"layout")
            quiet()
            visited, reused, dirty = check(1, "Empty")
            require(visited > 1 and not reused and dirty, "root invalidation")
            gen = quiet()
            command(b"silent")
            visited, reused, dirty = check(1)
            require(visited == reused and not dirty, "silent value")
            check(0, "Empty")
            def pair(status):
                reply = stream.exchange(b'{"Renamed":"Revised","Entry":"Revised"}')
                require(int(reply.split()[0]) == status, "combined duplicate/missing")
                command(b"read")

            pair(1)
            command(b"showTwin")
            pair(-1)
            # Both identities now return the same name AND the same value.
            require(check(-1)[2] == 0 and worker.wait().generation == gen, "unexpected notification")
            command(b"hideTwin")
            check(1)
            command(b"protect")
            check(0)
            command(b"unprotect")
            check(1)
            command(b"oversize")
            require(check(-1)[2] == 0, "silent structural overflow")
            command(b"normalSize")
            check(1)
            command(b"modal")
            check(-1)
            command(b"dismiss")
            check(1)
            command(b"sheet")
            check(-1)
            print("Layout, silent value and duplicate, protection, modal and sheet passed")
        stream.exchange(b"close", receive=False)
        require(proc.wait(timeout=5) == 0, "close")
        worker.revoke()
        require(worker.call(PROBE, condition("textbox", "Entry", "Revised")).status == -5,
                "cancellation")


for replacement in (False, True):
    exercise(Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]), replacement)
