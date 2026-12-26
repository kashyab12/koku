"""Disposable dual-tab editor workflows. Start with run.sh."""
import json
import os
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic, monotonic_ns, sleep


def unique(items, description):
    matches = list(items)
    if len(matches) != 1:
        raise RuntimeError(f"{description}: {len(matches)} matches")
    return matches[0]


def until(read, description):
    deadline = monotonic() + 4
    while monotonic() < deadline:
        result = read()
        if result:
            return result
        sleep(.04)
    raise RuntimeError(description)


def children(node):
    return [node.get_child_at_index(i) for i in range(node.get_child_count())]


def visible(node):
    return node.get_state_set().contains(Atspi.StateType.SHOWING)


def windows(pid):
    return [win for app in children(Atspi.get_desktop(0))
            if app.get_process_id() == pid for win in children(app) if visible(win)]


def descendants(root, hidden=False):
    for node in children(root):
        if hidden or visible(node):
            yield node
            yield from descendants(node, hidden)


def connect(stack, log):
    driver = str(Path("cua-driver").resolve())
    socket = str(Path.home() / "driver.sock")
    daemon = subprocess.Popen([driver, "serve", "--embedded", "--socket", socket],
                              stdout=log, stderr=log)
    stack.callback(stop, daemon)
    for _ in range(200):
        if Path(socket).is_socket():
            break
        sleep(.05)
    require(Path(socket).is_socket(), "missing daemon socket")
    rpc = smoke.Mcp(driver, socket, os.environ, log)
    stack.callback(rpc.close)
    init = rpc.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "conformance", "version": "1"}})
    require("result" in init, "MCP initialization failed")
    rpc.proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    rpc.proc.stdin.flush()
    session = smoke.Smoke(rpc, Path.cwd())
    return session, [rpc.proc, daemon]


STATUS = {1: "ok", 0: "unmet", -1: "refused", -2: "unknown", -3: "stale",
          -4: "unsupported", -5: "cancelled", -6: "timeout"}


def receipt(reply, stale=False):
    expected = (-3, 0, 0) if stale else (1, 0, 1)
    if (reply.status, reply.cause, reply.verified) != expected:
        raise RuntimeError(f"RUN {STATUS.get(reply.status, reply.status)}, "
                           f"cause {STATUS.get(reply.cause, reply.cause) if reply.cause else 'none'}, "
                           f"verified {reply.verified}")


def disk(target, decoy, expected, guard):
    if decoy.read_bytes() != guard.encode():
        raise RuntimeError("decoy changed")
    if target.read_bytes() != expected.encode():
        raise RuntimeError("target bytes differ")


def check_stale(response):
    code = (response.structured.get("refusal") or {}).get("code")
    if not response.is_error or code != "stale_element_token":
        raise RuntimeError("expected stale_element_token")


class Driver:
    def __init__(self, stack, row, log):
        self.worker = None
        if row["arm"] == "mako":
            self.worker = stack.enter_context(Worker("./out/worker", "platform/linux/libmd_linux.so"))
            self.procs = [self.worker.proc]
        else:
            self.session, self.procs = connect(stack, log)

    def bind(self, pid, title):
        if self.worker:
            if self.worker.binding:
                require(self.worker.call(CLOSE).status == 1, "close binding failed")
            result = self.worker.bind(pid, title, 1)
            require(result.status == 1, f"bind {STATUS.get(result.status)}")
        else:
            self.session.pid = pid
            listed = self.session.call("list_windows", {"pid": pid})
            self.session.window_id = unique(
                (w["window_id"] for w in listed.structured.get("windows", [])
                 if w["pid"] == pid and w["title"] == title), "window")

    def quiet(self):
        current = self.worker.wait()
        require(current.status == 1, "generation unavailable")
        event = self.worker.wait(current.generation, budget=80)
        require(event.status in (-6, 1), "wait failed")
        return event.status == -6

    def read(self, before, settle=False):
        if self.worker:
            for attempt in range(5):
                if settle or attempt:
                    # Layout events can follow a title change.
                    until(self.quiet, "no quiet interval")
                reply = self.worker.call(TREE, words(1048576), budget=5000)
                if reply.status != -3:
                    break
            require(reply.status == 1, f"TREE {STATUS.get(reply.status)}")
            self.generation = reply.generation
            node = unique((n for n in json.loads(reply.data)
                           if n["role"] == "textbox" and n.get("value") in (before, before.removesuffix("\n"))), "editor")
            self.pre = condition("focused-textbox", node["name"], node["value"])
        else:
            state = self.session.read(full_output=True)
            require(not state.is_error, "get_window_state failed")
            require(smoke.find_row(smoke.tree(state), smoke.ENTRY,
                                   before.splitlines()[0]) is not None, "missing editor text")

    def stale(self, dirty):
        if self.worker:
            # A non-current generation, just as the upstream token is synthetic.
            command = step(self.generation + 1, 6, self.pre, condition("window-title", dirty), value="q")
            receipt(self.worker.run(command), stale=True)
        else:
            check_stale(self.session.call("set_value", {"element_token": "s0fffffff:0", "value": "q"}))

    def key(self, chord, title):
        if self.worker:
            command = step(self.generation, 6, self.pre, condition("window-title", title), value=chord)
            receipt(self.worker.run(command, budget=5000))
        else:
            *mods, key = chord.split("+")
            response = self.session.call("press_key", dict(pid=self.session.pid,
                window_id=self.session.window_id, delivery_mode="foreground", modifiers=mods, key=key))
            require(not response.is_error, f"press_key failed: {response.first_line()}")


def focused(node):
    return node.get_state_set().contains(Atspi.StateType.FOCUSED)


def content(window):
    editor = unique((n for n in descendants(window)
                     if focused(n) and n.get_role_name() == "text"), "focused editor")
    return editor.get_text(0, -1).removesuffix("\n")


def guard_editor(win, guard):
    return unique((n for n in descendants(win, hidden=True)
                   if n.get_role_name() == "text" and n.get_state_set().contains(Atspi.StateType.EDITABLE)
                   and n.get_text(0, -1).removesuffix("\n") == guard.removesuffix("\n")), "decoy")


def launch(stack, log, app, target, decoy, expected):
    proc = subprocess.Popen([app, str(target), str(decoy)], stdout=log, stderr=log)
    stack.callback(stop, proc)
    win = unique(until(lambda: windows(proc.pid), "no accessible window"), "window")
    until(lambda: win.get_state_set().contains(Atspi.StateType.ACTIVE), "inactive editor")
    until(lambda: target.name in win.get_name(), "wrong active tab")
    until(lambda: content(win) == expected.removesuffix("\n"), "initial document mismatch")
    guard = decoy.read_text()
    other = guard_editor(win, guard)
    return proc, win, other


def measured(row, name, fn, *args):
    row["stage"] = name
    start = monotonic_ns()
    try:
        return fn(*args)
    finally:
        row["steps_us"].append([name, (monotonic_ns() - start) // 1000])


def execute(row):
    home = Path.home()
    target, decoy = home / "ledger-10.txt", home / "ledger-01.txt"
    nonce = os.urandom(5).hex()
    original = f"order {nonce}\nprice £27\n"
    guard = f"guard {nonce}\nprice £72\n"
    changed = "x" + original
    target.write_bytes(original.encode())
    decoy.write_bytes(guard.encode())
    with ExitStack() as stack:
        log = stack.enter_context((home / "log").open("w"))
        driver = measured(row, "startup", Driver, stack, row, log)
        app, win, other = measured(row, "launch", launch, stack, log, row["app"], target, decoy, original)

        def audit(expected):
            disk(target, decoy, expected, guard)
            require(other.get_text(0, -1).removesuffix("\n") == guard.removesuffix("\n"),
                    "decoy editor changed")

        clean = win.get_name()
        dirty = "*" + clean
        initial = sample(driver.procs)[0], sample([app])[0]
        start = monotonic_ns()
        try:
            measured(row, "bind", driver.bind, app.pid, clean)
            measured(row, "read", driver.read, original)
            measured(row, "stale", driver.stale, dirty)
            audit(original)
            require(content(win) == original.removesuffix("\n") and win.get_name() == clean, "stale request mutated editor")
            row["effects"].append("refused stale")
            for name, chord, before, after, title in [
                    ("edit", "x", original, changed, dirty),
                    ("undo", "Control+z", changed, original, clean),
                    ("redo", "Control+Shift+z", original, changed, dirty),
                    ("save", "Control+s", changed, changed, clean)]:
                if name != "edit" and driver.worker:
                    measured(row, "rebind", driver.bind, app.pid, win.get_name())
                measured(row, "read", driver.read, before, True)
                measured(row, name, driver.key, chord, title)
                row["stage"] = name + " audit"
                until(lambda: content(win) == after.removesuffix("\n"), "editor content mismatch")
                until(lambda: win.get_name() == title, "title mismatch")
                if name == "save":
                    until(lambda: target.read_bytes() == changed.encode(), "save missing")
                audit(changed if name == "save" else original)
                row["effects"].append(name)
        finally:
            row["workflow_us"] = (monotonic_ns() - start) // 1000
            ticks = os.sysconf("SC_CLK_TCK")
            for i, (label, procs) in enumerate([("driver", driver.procs), ("app", [app])]):
                row[label + "_cpu_ms"] = round((sample(procs)[0] - initial[i]) * 1000 / ticks)
            row["target_after"] = {original.encode(): "original", changed.encode(): "edited"}.get(
                target.read_bytes(), "other")
            row["decoy_intact"] = (decoy.read_bytes() == guard.encode() and
                                   other.get_text(0, -1).removesuffix("\n") == guard.removesuffix("\n"))
            row["editor_after"] = {original: "original", changed: "edited"}.get(content(win) + "\n", "other")
        stop(app)
        measured(row, "reopen", launch, stack, log, row["app"], target, decoy, changed)
        disk(target, decoy, changed, guard)
        row["effects"].append("reopen")


def cpu():
    import resource
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e6 * (usage.ru_utime + usage.ru_stime))


if __name__ == "__main__":
    if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
            and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
        raise SystemExit("use run.sh")
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    import smoke
    from client import CLOSE, TREE, Worker, condition, step, words
    from suite import require, sample, stop

    arm, app_name = sys.argv[1:]
    require(arm in ("mako", "cua") and app_name in ("featherpad", "pluma"), "unexpected trial")
    result = dict(arm=arm, app=app_name, passed=False, effects=[], steps_us=[])
    baseline = cpu()
    started = monotonic_ns()
    try:
        execute(result)
        result["passed"] = True
    except Exception as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)
    result["total_us"] = (monotonic_ns() - started) // 1000
    result["children_cpu_us"] = cpu() - baseline
    print(json.dumps(result), flush=True)
