"""One independent application and driver per arm. Run via session.sh."""
from collections import Counter
from datetime import datetime, timezone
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
from gi.repository import Atspi
import flows
import smoke
from client import CLOSE, WAIT, RUN, PROBE, Worker, condition
from suite import require, sample, stop
from targeted import checked_step

arm, block, order, cycles = sys.argv[1:]
cycles = int(cycles)
row = dict(arm="cua" if arm == "cua" else "mako", task="dialog", block=int(block),
           order=int(order), cycles=cycles, effects=[], steps_us=[], status="failed",
           utc=datetime.now(timezone.utc).isoformat(), load=os.getloadavg()[0],
           counts=Counter(), stale=0)
for key in ("Atspi", "smoke", "CLOSE", "require", "stop"):
    setattr(flows, key, globals()[key])
start = finish = None
measure, dialog, send = flows.measured, flows.dialog, flows.key


class CountingWorker(Worker):
    def call(self, command, *args, **kwargs):
        result = super().call(command, *args, **kwargs)
        if command in (WAIT, PROBE, RUN):
            name = {WAIT: "wait", PROBE: "probe", RUN: "run"}[command]
            row["counts"][f"{name}/{result.status}"] += 1
            if result.status == -3:
                row["stale"] += 1
        return result


class Driver(flows.Driver):
    def __init__(self, *args):
        begin = monotonic_ns()
        super().__init__(*args)
        row["startup_ms"] = (monotonic_ns() - begin) / 1e6

    def read(self):
        # Same empty read hooks as gtk-workflow-cost for both key paths.
        pass


def key(driver, chord, before, after, *, effect):
    if not driver.worker:
        return send(driver, chord, before, after, effect=effect)
    pre = condition("button", "Cancel") if before is None else condition("textbox", "", before)
    checked_step(driver.worker, pre, condition(*effect), key=chord, chooser=arm == "fresh")


def repeat(driver, pid, window):
    for cycle in range(cycles):
        if cycle:
            measure(row, "bind", lambda: driver.bind(pid, window.get_name()))
        dialog(driver, pid, window)


def timed(record, name, fn):
    global start
    if name == "bind" and start is None:
        start = monotonic_ns()
    return measure(record, name, fn)


def samples(processes):
    global finish
    if start and finish is None:
        finish = monotonic_ns()
        row["peak_bytes"] = sum(int(line.split()[1]) * 1024 for p in processes
                                for line in Path(f"/proc/{p.pid}/status").read_text().splitlines()
                                if line.startswith("VmHWM:"))
    return sample(processes)


flows.Worker = CountingWorker
flows.Driver = Driver
flows.key = key
flows.dialog = repeat
flows.measured = timed
flows.sample = samples
try:
    flows.run(row)
    require(row["effects"] == ["opened", "closed"] * cycles, "incomplete effects")
    row["status"] = "verified"
except Exception as exc:
    row["error"] = str(exc)[:120]
    if isinstance(exc, (EOFError, TimeoutError)) or "-2" in str(exc) or "unknown" in str(exc):
        row["status"] = "unknown"
if start:
    row["wall_ms"] = ((finish or monotonic_ns()) - start) / 1e6
row["arm"] = arm
print(json.dumps(row), flush=True)
