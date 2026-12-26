"""Compare every row on the same private controls. No input or capture."""
import json
import os
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from adapters import child, Lines, require
from engine.client import Worker, TREE, PROBE, condition, words


def reader(stack, root, arm, pid, title):
    folder = root / "base" if arm == "base" else root
    with patch.dict(os.environ, {"MD_AX_TREE_ACTIONS": "0" if arm == "values" else "1"}):
        worker = stack.enter_context(Worker(root / "worker", folder / "libmd_driver.dylib"))
    require(worker.bind(pid, title).status == 1, "bind")
    return worker


def tree(worker):
    reply = worker.call(TREE, words(4 << 20))
    require(reply.status == 1 and reply.generation > 0, "tree")
    return json.loads(reply.data)


def test(root):
    with ExitStack() as stack:
        lab = stack.enter_context(child([root / "lab"], root))
        pipe = Lines(lab)
        initial = json.loads(pipe.exchange(None))
        require(not initial["active"] and initial["count"] == 0, "unsafe")
        base, rich, values = [reader(stack, root, arm, lab.pid, "Driver fixture")
                              for arm in ("base", "rich", "values")]
        for command in (b"read", b"disable", b"enable", b"duplicate", b"reset"):
            require(json.loads(pipe.exchange(command)) == initial, "state")
            rows = tree(base)
            require(rows == tree(rich), "default")
            require({"role": "textbox", "name": ""} in rows and
                    "omit-this-marker" not in str(rows) and "Protected" not in str(rows), "secure")
            button = next(r for r in rows if r["name"] == "Advance")
            require(button["actions"] == ([] if command == b"disable" else ["press"]), "press")
            for row in rows:
                if row.get("enabled"):
                    row.pop("actions", None)
            require(rows == tree(values), "projection")
            for worker in (rich, values):
                reply = worker.call(PROBE, condition("button", "Advance"))
                require(reply.status == (-1 if command == b"duplicate" else 1), "duplicate")
        require(json.loads(pipe.exchange(b"read")) == initial, "changed")
    print("PASS default rows, action projection, disabled, secure, duplicate")


if __name__ == "__main__":
    test(Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve())
