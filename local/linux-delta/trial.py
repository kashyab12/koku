"""Run exactly one workflow in the disconnected container."""
import json
import os
from pathlib import Path
import sys
import time

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("use run.sh")

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi
import flows
import holdout
import smoke
from client import CLOSE, PROBE, TREE, Worker, condition, step, words
from suite import require, sample, stop

arm, task, trial = sys.argv[1:]
require(arm in ("before", "delta", "cua"), "invalid arm")
module = holdout if task == "pluma" else flows
for key in ("Atspi", "smoke", "CLOSE", "TREE", "Worker", "condition", "step", "words",
            "require", "sample", "stop"):
    setattr(module, key, globals()[key])
if arm == "before":
    module.Worker = lambda binary, _: Worker(binary, "reference/platform/linux/libmd_linux.so")
if arm == "delta":
    os.environ["MD_LINUX_DELTA"] = "1"
os.environ["MD_LINUX_TRANSITIONS"] = "1"

row = dict(arm="cua" if arm == "cua" else "mako", task=task, trial=int(trial),
           passed=False, effects=[], steps_us=[])


def current(driver, predicate):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        result = driver.worker.call(PROBE, predicate)
        if result.status == -3:
            continue  # Only the observation was attempted.
        require(result.status == 1, f"probe {result.status}")
        driver.generation = result.generation
        return
    raise RuntimeError("no stable display probe")


def planned_key(driver, chord, before, after, *, effect=None):
    if not driver.worker:
        return flows.key(driver, chord, before, after, effect=effect)
    pre = condition("textbox", "", before) if before is not None else condition("button", "Cancel")
    post = condition(*effect) if effect else condition("textbox", "", after)
    for attempt in range(12):
        if attempt or task == "keys":
            current(driver, pre)
        receipt = driver.worker.run(step(driver.generation, 6, pre, post, value=chord), budget=5000)
        result = receipt.status, receipt.cause, receipt.verified
        if result == (-3, 0, 0):
            # X11 key() can only return stale before either X event.
            row["stale_plans"] = row.get("stale_plans", 0) + 1
            continue
        require(result == (1, 0, 1), f"key receipt {result}")
        return
    raise RuntimeError("no stable key plan")


def changed(driver, window):
    before = "0"
    for chord, after in [("3", "3"), ("9", "39"), ("Backspace", "3"), ("5", "35")]:
        if task != "keys" or not driver.worker:
            flows.measured(row, "read", driver.read)
        send = planned_key if task == "keys" else flows.key
        flows.measured(row, chord, lambda: send(driver, chord, before, after))
        flows.until(lambda: flows.editor_text(window) == after, "display mismatch")
        row["effects"].append(after)
        before = after


original = changed if task in ("changed", "keys") else flows.calculate


def calculator(driver, window):
    original(driver, window)
    start = sample(driver.procs)[0]
    time.sleep(1)
    ticks = sample(driver.procs)[0] - start
    row["idle_driver_ms"] = ticks * 1000 // os.sysconf("SC_CLK_TCK")


flows.calculate = calculator
if task == "cancel":
    row["task"] = "dialog"
    if arm != "cua":
        def dialog_read(driver):
            pre = condition("button", "Cancel") if row["effects"] else condition("textbox", "", "")
            current(driver, pre)
        flows.Driver.read = dialog_read
        flows.key = planned_key
try:
    if task == "pluma":
        row["app"] = task
        holdout.execute(row)
    else:
        if task in ("changed", "keys"):
            row["task"] = "calc"
        flows.run(row)
        if arm == "delta":
            Path("mako-" + row["task"] + ".png").replace("delta-" + task + ".png")
            if task == "dialog":
                Path("mako-chooser.png").replace("delta-chooser.png")
    row["passed"] = True
except Exception as exc:
    row["error"] = str(exc)
row.update(arm=arm, task=task)
print(json.dumps(row))
