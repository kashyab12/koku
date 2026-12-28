"""Private Xvfb only. Reuse the original observation, binding and receipt code."""
import json
import os
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic_ns

from contract import ACTIONS, PLAN, digest, documents

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.getuid() == 65534
        and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("private fixture required")

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib
import smoke
import client
import office as o
from holdout import measured, receipt, unique
from suite import require, stop, sample

S = Atspi.StateType
o.S, o.Atspi, o.GLib, o.smoke, o.require, o.stop = S, Atspi, GLib, smoke, require, stop
o.TREE, o.FRAME, o.PROBE = client.TREE, client.FRAME, client.PROBE
o.words, o.condition = client.words, client.condition


def status(win, text):
    def walk(node):
        for child in o.children(node):
            if o.state(child, S.SHOWING):
                yield child
                yield from walk(child)
    nodes = list(walk(win))
    def button(name):
        return unique((n for n in nodes if n.get_role_name() == "push button" and n.get_name() == name), name)
    prefix = f"{len(text.split()):,} words, "
    count = unique((n for n in nodes if n.get_role_name() == "label" and n.get_text_iface()
                    and n.get_text(0, -1).startswith(prefix)), "character count")
    return button("Undo"), count, button("Save")


def run(row, stack):
    home = Path.home()
    target, sibling = home / "order-10.fodt", home / "order-01.fodt"
    original, guard, source, protected = documents(row["layout"], row["nonce"], o.document)
    changed = "x" + original
    target.write_bytes(source)
    sibling.write_bytes(protected)
    log = stack.enter_context((home / "log").open("w"))
    driver = measured(row, "startup", o.connect, stack, log, row)

    def begin():
        _, other = o.launch(stack, log, sibling, "decoy", "writer")
        app, win = o.launch(stack, log, target, "target", "writer")
        return app, win, other

    app, win, other = measured(row, "launch", begin)
    title = win.get_name()
    pid = win.get_process_id()
    o.proof("initial")
    controls = None

    def audit(label, expected, persisted=False, fresh=False):
        xid = o.active(win, title)
        o.await_read(lambda: o.contents(field, "writer") == expected, "document content mismatch")
        undo, count, _ = controls
        summary = f"{len(expected.split()):,} words, {len(expected):,} characters"
        o.await_read(lambda: o.state(undo, S.ENABLED) == (expected == changed and not fresh)
                     and count.get_text(0, -1) == summary, "Undo or count mismatch")
        require(o.state(field, S.FOCUSED), "lost focus")
        if persisted:
            o.await_read(lambda: o.saved(target, changed), "saved content mismatch")
        data = target.read_bytes()
        require(o.saved(target, changed) if persisted else data == source, "unexpected target bytes")
        live = o.contents(field, "writer")
        decoy = o.contents(other_field, "writer")
        raw = sibling.read_bytes()
        require(live == expected and decoy == guard and raw == protected, "document or sibling mismatch")
        require(o.active(win, title) == xid and o.state(field, S.FOCUSED), "foreground changed")
        row["checks"].append([label, digest(live.encode()), digest(data), digest(decoy.encode()), digest(raw)])
        return xid

    ticks = sample(driver.procs)[0]
    start = monotonic_ns()
    try:
        for action in ACTIONS:
            before = changed if action == "save" else original
            obs = measured(row, "observe " + action, o.observe, driver, pid, title, before, True,
                           controls[2] if controls else None, action)
            row["observations"].append(obs)
            row["stage"] = "preflight " + action
            require(obs["text_visible"], "document text absent from driver observation")
            if action == "stale":
                controls = status(win, original)
                field = o.editor(win, "writer")
                other_field = o.editor(other, "writer")
            audit("before " + action, before)
            if action == "stale":
                measured(row, action, driver.stale, title)
            else:
                key = "x" if action == "edit" else "Control+s"
                if driver.worker:
                    post = (client.condition("focused-paragraph", driver.paragraph, changed)
                            if action == "edit" else client.condition("button-pixels", "Save", driver.clean_pixels))
                    command = client.step(driver.generation, 6, driver.pre, post, value=key)
                    measured(row, action, lambda: receipt(driver.worker.run(command, budget=5000)))
                else:
                    measured(row, action, driver.key, key, title)
            row["receipts"].append("stale refused" if action == "stale" else key)
            measured(row, "audit " + action, audit, "after " + action,
                     original if action == "stale" else changed, action == "save")
            row["effects"].append(action)
    finally:
        row["workflow_us"] = (monotonic_ns() - start) // 1000
        row["workflow_driver_ticks"] = sample(driver.procs)[0] - ticks

    def close():
        o.proof("saved")
        xid = audit("before close", changed, True)
        subprocess.run(["./close-fixture", xid], check=True)
        require(app.wait(timeout=8) == 0, "abnormal exit")
        require(not (home / (".~lock." + target.name + "#")).exists(), "document locked")
        o.await_read(lambda: not Path(f"/proc/{pid}").exists(), "old process remains")
        row["fixture_closed"] = True

    def reopen():
        nonlocal win, field, controls
        require(not (home / "reopen").exists(), "profile reused")
        _, win = o.launch(stack, log, target, "reopen", "writer")
        require(win.get_process_id() != pid, "process reused")
        field = o.editor(win, "writer")
        controls = status(win, changed)
        o.proof("reopened")
        audit("after reopen", changed, True, True)
        row["effects"].append("reopen")

    measured(row, "fixture close", close)
    measured(row, "reopen", reopen)


env, layout, arm = sys.argv[1:]
require((env, layout, arm) in PLAN, "invalid trial")
row = dict(env=env, layout=layout, arm=arm, app="writer", nonce=os.urandom(8).hex(),
           stage="setup", passed=False, effects=[], steps_us=[], observations=[], receipts=[], checks=[])
started = monotonic_ns()
try:
    Atspi.get_desktop(0)
    with ExitStack() as stack:
        run(row, stack)
        row["stage"] = "teardown"
    row["passed"] = True
except Exception as exc:
    row["error"] = type(exc).__name__ + ": " + str(exc).replace(str(Path.home()), "<home>")
    try:
        o.proof("failure")
    except Exception:
        pass
row["total_us"] = (monotonic_ns() - started) // 1000
orig, _, src, sibling = documents(layout, row["nonce"], o.document)
target = Path.home() / "order-10.fodt"
row["decoy_intact"] = (Path.home() / "order-01.fodt").is_file() and (Path.home() / "order-01.fodt").read_bytes() == sibling
row["target_after"] = ("absent" if not target.is_file() else "original" if target.read_bytes() == src
                       else "edited" if o.saved(target, "x" + orig) else "other")
print(json.dumps(row), flush=True)
