"""Run only inside the offline fixture created by run.sh."""
import json
import os
import re
import resource
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic_ns, process_time_ns

if (__name__ != "__main__" or not Path("/.dockerenv").exists()
        or Path.cwd() != Path("/work") or os.listdir("/sys/class/net") != ["lo"]
        or os.getuid() == 0 or os.environ.get("GDK_BACKEND") != "x11"):
    raise SystemExit("use run.sh")

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi
import client
import ready
import client_gate
import holdout as h
import smoke
from suite import require, stop, sample

# The holdout loads its live dependencies only in its script entry point.
h.Atspi, h.smoke, h.require, h.stop = Atspi, smoke, require, stop
h.CLOSE, h.step, h.condition = client.CLOSE, client.step, client.condition


class CountedWorker(client.Worker):
    def call(self, command, *args, **kwargs):
        name = ("", "open", "wait", "tree", "frame", "probe", "run", "close")[command]
        calls = row["calls"]
        calls[name] = calls.get(name, 0) + 1
        reply = super().call(command, *args, **kwargs)
        row["pipe_bytes"] += 20 + (len(args[0]) if args else 0) + 36 + len(reply.data)
        if command == client.RUN:
            row["receipts"].append([reply.status, reply.cause, reply.verified])
        return reply


class CountedSession(smoke.Smoke):
    def __init__(self, mcp, *args, **kwargs):
        super().__init__(mcp, *args, **kwargs)
        # Count UTF-8 lines across the MCP tool boundary after initialization.
        write = mcp.proc.stdin.write
        get = mcp.lines.get

        def send_line(line):
            count = write(line)
            row["pipe_bytes"] += len(line[:count].encode())
            return count

        def receive_line(*args, **kwargs):
            line = get(*args, **kwargs)
            row["pipe_bytes"] += len(line.encode())
            return line

        mcp.proc.stdin.write = send_line
        mcp.lines.get = receive_line

    def call(self, tool, *args, **kwargs):
        calls = row["calls"]
        calls[tool] = calls.get(tool, 0) + 1
        return super().call(tool, *args, **kwargs)


h.Worker = CountedWorker
smoke.Smoke = CountedSession


def timed(trace, stage, fn, *args):
    row["stage"] = stage
    start = monotonic_ns()
    try:
        return fn(*args)
    finally:
        trace[stage] = (monotonic_ns() - start) // 1000


def observe(driver, trace):
    if driver.worker:
        phase = (len(row["tasks"]), len(row["tasks"][-1]["steps"]))
        if arm == "client":
            reply = client_gate.observe(driver.worker, client, trace, app_name, phase, single=mode == "single")
        else:
            if arm == "probe" and phase[1] == 1:
                client_gate.profile(driver.worker, trace)
            reply = ready.observe(driver, trace, client, h.until, None)
        driver.generation = reply.generation
        return reply.data
    trace["reads"] = 1
    state = driver.session.read(full_output=True)
    require(not state.is_error, "tree failed")
    return smoke.tree(state).encode()


def encode(driver, tree, task):
    if driver.worker:
        node = h.unique((n for n in json.loads(tree)
                         if n["role"] == "textbox" and "order " in (n.get("value") or "")), "editor")
        driver.editor = node
        driver.pre = client.condition("focused-textbox", node["name"], node["value"])
        line = node["value"].splitlines()[0]
    else:
        matches = [m.group() for _, text in smoke.rows(tree.decode())
                   if " @(" in text and re.fullmatch(smoke.ENTRY, re.split(r'["\[]', text, 1)[0].strip(), re.I)
                   for m in re.finditer(r"[a-z]*order [0-9]{2}", text)]
        line = h.unique(matches, "editor")
    return json.dumps(dict(task=task, line=line)).encode() + b"\n"


def start_model(stack):
    model = subprocess.Popen([sys.executable, "local/task-startup/policy.py"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    stack.callback(stop, model)
    require(model.stdout.readline() == b"ready\n", "model unavailable")
    return model


def choose(model, packet, trace):
    row["stage"] = "policy"
    start = monotonic_ns()
    model.stdin.write(packet)
    model.stdin.flush()
    key, elapsed = model.stdout.readline().split()
    duration = monotonic_ns() - start
    trace["infer"] = int(elapsed) // 1000
    trace["ipc"] = (duration - int(elapsed)) // 1000
    return key.decode()


def send(driver, key, title, same_title):
    if not driver.worker or key == "Control+s" or not same_title:
        return driver.key(key, title)
    node = driver.editor
    value = node["value"]
    index = value.index("order ")
    after = client.condition("focused-textbox", node["name"], value[:index] + key + value[index:])
    command = client.step(driver.generation, 6, driver.pre, after, value=key)
    h.receipt(driver.worker.run(command, budget=5000))


def audit(win, other, target, decoy, guard, title, expected, saved):
    h.until(lambda: h.content(win) == expected.rstrip("\n"), "buffer")
    h.until(lambda: win.get_name() == title, "title")
    h.until(lambda: target.read_bytes() == saved.encode(), "disk")
    h.disk(target, decoy, saved, guard)
    require(other.get_text(0, -1).removesuffix("\n") == guard.rstrip("\n"), "decoy buffer")


def execute(stack):
    home = Path.home()
    target, decoy = home / "ledger-10.txt", home / "ledger-01.txt"
    number = row["number"]
    original = f"order {number}\nprice £27\n"
    guard = "guard\nprice £72\n"
    target.write_bytes(original.encode())
    decoy.write_bytes(guard.encode())
    log = stack.enter_context((home / "log").open("w"))
    model = timed(row, "model_start", start_model, stack)
    if arm == "client":
        os.environ["MD_LINUX_DELTA"] = "1"
    control = "cua" if arm == "cua" else "mako"
    driver = timed(row, "startup", h.Driver, stack, dict(arm=control), log)
    if arm == "client" and app_name == "featherpad":
        timed(row, "registry", lambda: Atspi.get_desktop(0).get_child_count())
    app, win, other = timed(row, "launch", h.launch, stack, log, row["app"], target, decoy, original)
    clean = title = win.get_name()
    bound = None
    saved = expected = original
    groups = {"driver": driver.procs, "app": [app], "model": [model]}
    row["setup_cpu"] = (process_time_ns() - cpu_start) // 1000 + round(
        sum(sample(v)[0] for v in groups.values()) * 1e6 / os.sysconf("SC_CLK_TCK"))
    row["to_launch"] = (monotonic_ns() - session_start) // 1000
    # Independent oracle, including the final save. Never send an unexpected key.
    route = ("e" if number // 10 % 2 == 0 else "w") + ("n" if number % 2 == 0 else "s")
    priority = ("h" if number >= 50 else "l") + ("b" if number % 3 == 0 else "a")
    prefix = ""
    for task, letters in (("route", route), ("priority", priority)):
        trial = dict(task=task, steps=[], verified=False)
        row["tasks"].append(trial)
        baseline = {k: sample(v)[0] for k, v in groups.items()}
        cpu = process_time_ns()
        start = monotonic_ns()
        try:
            for wanted in [*letters, "Control+s"]:
                trace = {}
                trial["steps"].append(trace)
                if bound is None or (driver.worker and bound != title):
                    timed(trace, "bind", driver.bind, app.pid, title)
                    bound = title
                before = sum(row["calls"].values())
                tree = timed(trace, "observe", observe, driver, trace)
                trace["observe_calls"] = sum(row["calls"].values()) - before
                if len(row["tasks"]) == 1 and len(trial["steps"]) == 1:
                    row["first_done"] = (monotonic_ns() - session_start) // 1000
                packet = timed(trace, "encode", encode, driver, tree, task)
                require(json.loads(packet)["line"] == expected.splitlines()[0], "observation")
                trace.update(tree_bytes=len(tree), prompt_bytes=len(packet))
                key = choose(model, packet, trace)
                require(key == wanted, "decision")
                trace["key"] = key
                if key == "Control+s":
                    title, saved = clean, expected
                else:
                    prefix += key
                    title, expected = "*" + clean, prefix + original
                timed(trace, "action", send, driver, key, title, bound == title)
                timed(trace, "verify", audit, win, other, target, decoy, guard, title, expected, saved)
            trial["verified"] = True
        finally:
            trial["wall"] = (monotonic_ns() - start) // 1000
            trial["runner_cpu"] = (process_time_ns() - cpu) // 1000
            for name, group in groups.items():
                ticks, rss = sample(group)
                trial[name + "_cpu"] = round((ticks - baseline[name]) * 1e6 / os.sysconf("SC_CLK_TCK"))
                trial[name + "_rss_kib"] = rss
    stop(app)
    timed(row, "reopen", h.launch, stack, log, row["app"], target, decoy, saved)
    h.disk(target, decoy, saved, guard)


arm, app_name, number, block, mode = sys.argv[1:]
require(arm in ("mako", "probe", "client", "cua") and app_name in ("featherpad", "pluma"), "unexpected trial")
row = dict(mode=mode, block=int(block), arm=arm, app=app_name, number=int(number), model="scripted", calls={}, tasks=[], passed=False)
row["pipe_bytes"] = 0
if arm != "cua":
    row["receipts"] = []
session_start = monotonic_ns()
cpu_start = process_time_ns()
try:
    with ExitStack() as resources:
        execute(resources)
    row["passed"] = True
    del row["stage"]
except Exception as exc:
    row["error"] = type(exc).__name__
    if "no accessible window" in str(exc):
        row["registry_apps"] = Atspi.get_desktop(0).get_child_count()
        log = Path.home().joinpath("log").read_text(errors="replace")
        row["bus_warning"] = "accessibility bus" in log.lower()
    for category in ("foreground_unavailable", "RUN unknown", "RUN stale", "RUN refused",
                     "inactive editor", "wrong active tab", "initial document mismatch",
                     "layout", "no accessible window", "observation", "decision"):
        if category in str(exc):
            row["error"] = category
            break
row["total"] = (monotonic_ns() - session_start) // 1000
children = resource.getrusage(resource.RUSAGE_CHILDREN)
row["cpu"] = ((process_time_ns() - cpu_start) // 1000
              + round((children.ru_utime + children.ru_stime) * 1e6))
print(json.dumps(row, separators=(",", ":")), flush=True)
