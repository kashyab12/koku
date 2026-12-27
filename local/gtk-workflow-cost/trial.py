"""One private desktop and process group per arm."""
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("use run.sh")

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib
import flows
import smoke
from client import CLOSE, TREE, Worker, condition, step, words
from suite import require, sample, stop
from targeted import checked_step

arm, task, session, pair, order = sys.argv[1:]
targeted = arm == "mako"
for key in ("Atspi", "smoke", "CLOSE", "TREE", "Worker", "condition", "step", "words",
            "require", "sample", "stop"):
    setattr(flows, key, globals()[key])
row = dict(v=1, arm=arm, task=task, session=session, pair=int(pair), order=int(order),
           status="failed", effects=[], steps_us=[], stale=0, releases=[])
measure = flows.measured
start = None
finish = None


def samples(processes):
    global finish
    if start and finish is None:
        finish = monotonic_ns()
        row["peak_bytes"] = sum(int(line.split()[1]) * 1024 for p in processes
                                for line in Path(f"/proc/{p.pid}/status").read_text().splitlines()
                                if line.startswith("VmHWM:"))
    return sample(processes)


class Meter:
    def __init__(self, stream):
        self.stream = stream

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def __iter__(self):
        for line in self.stream:
            row["bytes"] += len(line.encode())
            yield line

    def read(self, n):
        data = self.stream.read(n)
        row["bytes"] += len(data)
        return data

    def write(self, data):
        row["bytes"] += len(data.encode() if isinstance(data, str) else data)
        return self.stream.write(data)


class MeteredMcp(smoke.Mcp):
    def _read(self):
        self.proc.stdout = Meter(self.proc.stdout)
        super()._read()


row["bytes"] = 0
smoke.Mcp = MeteredMcp
flows.sample = samples



def timed(record, name, fn):
    global start
    if name == "bind":
        row["bytes"] = 0
        start = monotonic_ns()
    return measure(record, name, fn)


def apply(driver, pre, post, **action):
    row["stale"] += checked_step(driver.worker, pre, post, **action)


class Driver(flows.Driver):
    def __init__(self, *args):
        begin = monotonic_ns()
        super().__init__(*args)
        row["startup_ms"] = (monotonic_ns() - begin) / 1e6
        wire = self.procs[0]
        wire.stdin = Meter(wire.stdin)
        if self.worker:
            wire.stdout = Meter(wire.stdout)

    def read(self):
        if task == "dialog":
            # Both key paths already have a bound window. RUN checks its predicates.
            return
        return super().read()


send_key = flows.key


def key(driver, chord, before, after, *, effect=None):
    if not targeted or task == "edit":
        return send_key(driver, chord, before, after, effect=effect)
    pre = condition("textbox", "", before) if before is not None else condition("button", "Cancel")
    post = condition(*effect) if effect else condition("textbox", "", after)
    apply(driver, pre, post, key=chord)


def released(window):
    # Read the real controls even when the driver saw no event.
    controls = [n for n in flows.descendants(window) if n.get_role_name() == "toggle button"]
    require(controls, "no controls")
    for control in controls:
        control.clear_cache()
        state = control.get_state_set()
        require(not state.contains(Atspi.StateType.DEFUNCT), "defunct")
        if state.contains(Atspi.StateType.CHECKED) or state.contains(Atspi.StateType.INDETERMINATE):
            return False
    return len(controls)


def calculator(driver, window):
    buttons = task == "buttons"
    actions = ([("7", "7"), ("*", None), ("6", "6"), ("=", "42")] if buttons else
               [("7", "7"), ("2", "72"), ("Backspace", "7"), ("6", "76")])
    transitions = []
    loop = GLib.MainLoop()

    def changed(event):
        if event.source.get_process_id() == window.get_process_id():
            transitions.append([event.source.get_name(), event.detail1])
            if not event.detail1:
                loop.quit()

    listener = Atspi.EventListener.new(changed)
    require(listener.register("object:state-changed:checked"), "no checked listener")

    def release():
        # Wake on the edge, then read every visible toggle again.
        expired = False

        def timeout():
            nonlocal expired
            expired = True
            loop.quit()
            return False

        timer = GLib.timeout_add(4000, timeout)
        loop.run()
        if not expired:
            GLib.source_remove(timer)
        require(not expired, "missing release event")
        row.setdefault("events", []).append(list(transitions))
        name = "<-" if label == "Backspace" else label
        require(transitions == [[name, 1], [name, 0]], "missing or unexpected toggle cycle")
        transitions.clear()
        return flows.until(lambda: released(window), "still checked")

    before = "0"
    count = measure(row, "initial", lambda: released(window))
    require(count, "initially checked")
    for label, after in actions:
        if buttons and not targeted:
            state = measure(row, "read", driver.read)
        if not buttons:
            measure(row, label, lambda: key(driver, label, before, after))
        elif targeted:
            pre = condition("textbox", "", before)
            post = condition("toggle-cycle", label) if after is None else condition("textbox", "", after)
            measure(row, label, lambda: apply(driver, pre, post, toggle=label))
        else:
            i = flows.unique((i for i, text in smoke.rows(smoke.tree(state))
                              if text.startswith(f'toggle button "{label}"')), "button")
            token = smoke.token(state, i)
            measure(row, label, lambda: driver.call("click", element_token=token))
        expected = after or before
        measure(row, "display", lambda: flows.until(lambda: flows.editor_text(window) == expected,
                                                  "wrong display"))
        row["effects"].append(expected)
        before = expected
        size = measure(row, "release", release)
        require(size == count, "control count changed")
        row["releases"].append(size)
    listener.deregister("object:state-changed:checked")


flows.Driver = Driver
flows.key = key
flows.calculate = flows.buttons = calculator
flows.measured = timed
try:
    flows.run(row)
    row["status"] = "verified"
except Exception as exc:
    row["error"] = str(exc)[:100]
    if isinstance(exc, (EOFError, TimeoutError)) or "-2" in str(exc):
        row["status"] = "unknown"
if start:
    row["wall_ms"] = (finish - start) / 1e6 if finish else (monotonic_ns() - start) / 1e6
if "driver_cpu_ms" in row:
    row["cpu_ms"] = row.pop("driver_cpu_ms")
print(json.dumps(row), flush=True)
