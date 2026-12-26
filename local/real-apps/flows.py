"""Real GTK applications. Run through run.sh in a fresh, private desktop."""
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


def descendants(root):
    for node in children(root):
        if visible(node):
            yield node
            yield from descendants(node)


def measured(row, name, fn):
    start = monotonic_ns()
    try:
        return fn()
    finally:
        row["steps_us"].append([name, (monotonic_ns() - start) // 1000])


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


def released(tree):
    states = [node.get("value") for node in tree if node["role"] == "togglebutton"]
    require(states, "missing controls")
    return all(state == "unchecked" for state in states)


class Driver:
    def __init__(self, stack, row, log):
        self.row = row
        if row["arm"] == "mako":
            self.worker = stack.enter_context(Worker("./out/worker", "platform/linux/libmd_linux.so"))
            self.procs = [self.worker.proc]
        else:
            self.worker = None
            self.session, self.procs = connect(stack, log)

    def bind(self, pid, title):
        if self.worker:
            if self.worker.binding:
                require(self.worker.call(CLOSE).status == 1, "close binding failed")
            result = self.worker.bind(pid, title, 1)
            require(result.status == 1, f"bind {result.status}")
        else:
            self.session.pid = pid
            listed = self.session.call("list_windows", {"pid": pid})
            self.session.window_id = unique(
                (w["window_id"] for w in listed.structured.get("windows", [])
                 if w["pid"] == pid and w["title"] == title), "window")

    def read(self):
        if self.worker:
            return self.read_until(released if self.row["task"] in ("calc", "buttons")
                                   else lambda tree: True)
        state = self.session.read(full_output=True)
        require(not state.is_error, "get_window_state failed")
        return state

    def read_until(self, ready):
        deadline = monotonic() + 4
        while (left := int((deadline - monotonic()) * 1000)) > 0:
            reply = self.worker.call(TREE, words(1048576), budget=left)
            if reply.status == -3:
                continue  # A generation changed during this read.
            require(reply.status == 1, f"tree {reply.status}")
            tree = json.loads(reply.data)
            if ready(tree):
                self.generation = reply.generation
                return tree
            # Wait from the observed generation so a release between TREE
            # and WAIT is never lost. Only a new tree can prove readiness.
            left = int((deadline - monotonic()) * 1000)
            if left <= 0:
                break
            event = self.worker.wait(reply.generation, budget=left)
            require(event.status == 1, f"wait {event.status}")
        raise RuntimeError("window did not settle")

    def run(self, command):
        reply = self.worker.run(command, budget=5000)
        require((reply.status, reply.cause, reply.verified) == (1, 0, 1),
                f"run {reply.status}, cause {reply.cause}, verified {reply.verified}")

    def call(self, tool, **args):
        result = self.session.call(tool, {"pid": self.session.pid, **args})
        require(not result.is_error, f"{tool} failed")


def dispose(proc):
    if proc.poll() is None:
        proc.kill()
        proc.wait()


TEXT = "alpha\nbeta"


def editor_text(window):
    node = unique((n for n in descendants(window) if n.get_role_name() == "text"), "text")
    return node.get_text(0, -1)


def key(driver, chord, before, after, *, effect=None):
    if driver.worker:
        if before == after and effect is None:
            raise RuntimeError("no worker predicate for external effect")
        pre = condition("textbox", "", before) if before is not None else condition("button", "Cancel")
        post = condition(*effect) if effect else condition("textbox", "", after)
        driver.run(step(driver.generation, 6, pre, post, value=chord))
    else:
        *mods, key_name = chord.split("+")
        driver.call("press_key", delivery_mode="foreground", key=key_name, modifiers=mods, window_id=driver.session.window_id)


def calculate(driver, window):
    row = driver.row
    before = "0"
    for chord, after in [("7", "7"), ("2", "72"), ("Backspace", "7"), ("6", "76")]:
        measured(row, "read", driver.read)
        measured(row, chord, lambda: key(driver, chord, before, after))
        until(lambda: editor_text(window) == after, f"expected {after}")
        row["effects"].append(after)
        before = after


def edit(driver, window, document):
    row = driver.row
    state = measured(row, "read", driver.read)

    clean = window.get_name()
    dirty = "*" + clean

    def insert():
        if driver.worker:
            driver.run(step(driver.generation, 7, condition("textbox", "", ""),
                            condition("window-title", dirty), value=TEXT))
        else:
            index = smoke.find_row(smoke.tree(state), smoke.ENTRY)
            require(index is not None, "missing text")
            driver.call("set_value", element_token=smoke.token(state, index), value=TEXT)

    try:
        measured(row, "insert", insert)
    finally:
        if editor_text(window) == TEXT:
            row["effects"].append("edited")
    require(row["effects"], "text mismatch")
    if driver.worker:
        require(window.get_name() == dirty, "unexpected modified title")
        measured(row, "bind modified", lambda: driver.bind(window.get_process_id(), dirty))
    measured(row, "read", driver.read)
    measured(row, "save", lambda: key(driver, "Control+s", TEXT, TEXT,
                                       effect=("window-title", clean)))
    until(lambda: document.read_bytes() == TEXT.encode(), "disk mismatch")
    row["effects"].append("saved")


def dialog(driver, pid, window):
    row = driver.row
    measured(row, "read", driver.read)
    measured(row, "open", lambda: key(driver, "Control+o", "", "", effect=("active-dialog", "Open File")))
    chooser = until(lambda: next((w for w in windows(pid) if w != window), None),
                    "missing dialog")
    require(chooser.get_role_name() in ("file chooser", "dialog") and "Open" in chooser.get_name(),
            "unexpected dialog")
    subprocess.run(["scrot", "-o", f'{row["arm"]}-chooser.png'], check=True)
    row["effects"].append("opened")
    measured(row, "bind dialog", lambda: driver.bind(pid, chooser.get_name()))
    measured(row, "read", driver.read)
    measured(row, "cancel", lambda: key(driver, "Escape", None, None, effect=("dialog-closed", chooser.get_name())))
    until(lambda: windows(pid) == [window], "still open")
    row["effects"].append("closed")


def buttons(driver, window):
    row = driver.row
    before = "0"
    for label, after in [("7", "7"), ("*", None), ("6", "6"), ("=", "42")]:
        state = measured(row, "read", driver.read)
        if driver.worker:
            node = unique((n for n in state if n["name"] == label), "calculator key")
            require(node["role"] == "togglebutton", "cannot press role " + node["role"])
            post = (condition("toggle-cycle", label) if after is None
                    else condition("textbox", "", after))
            command = step(driver.generation, 1, condition("textbox", "", before),
                           post, role="togglebutton", name=label)
            measured(row, label, lambda: driver.run(command))
        else:
            index = unique((i for i, text in smoke.rows(smoke.tree(state))
                            if text.startswith(f'toggle button "{label}"')), "calculator key")
            token = smoke.token(state, index)
            measured(row, label, lambda: driver.call("click", element_token=token))
        if after:
            until(lambda: editor_text(window) == after, f"expected {after}")
            row["effects"].append(after)
            before = after


def run(row):
    home = Path.home()
    document = home / "sample.txt"
    document.touch()
    command = ["galculator"] if row["task"] in ("calc", "buttons") else ["mousepad", str(document)]
    with ExitStack() as stack:
        log = stack.enter_context((home / "log").open("w"))
        driver = Driver(stack, row, log)

        def launch():
            proc = subprocess.Popen(command, stdout=log, stderr=log)
            stack.callback(dispose, proc)
            win = until(lambda: windows(proc.pid), "missing application")[0]
            until(lambda: win.get_state_set().contains(Atspi.StateType.ACTIVE), "inactive")
            sleep(1)  # Equal GTK startup allowance outside the measured interval.
            return proc, win

        app, window = launch()
        initial, _ = sample(driver.procs)
        app_initial, _ = sample([app])
        try:
            measured(row, "bind", lambda: driver.bind(app.pid, window.get_name()))
            if row["task"] == "calc":
                calculate(driver, window)
            elif row["task"] == "buttons":
                buttons(driver, window)
            elif row["task"] == "dialog":
                dialog(driver, app.pid, window)
            else:
                edit(driver, window, document)
        finally:
            final, row["rss_kib"] = sample(driver.procs)
            ticks = os.sysconf("SC_CLK_TCK")
            row["driver_cpu_ms"] = round((final - initial) * 1000 / ticks)
            row["app_cpu_ms"] = round((sample([app])[0] - app_initial) * 1000 / ticks)
            subprocess.run(["scrot", "-o", f'{row["arm"]}-{row["task"]}.png'], check=True)
        if row["task"] == "edit":
            stop(app)
            _, reopened = launch()
            until(lambda: editor_text(reopened) == TEXT, "reopen mismatch")
            row["effects"].append("reopened")
            subprocess.run(["scrot", "-o", f'{row["arm"]}-reopened.png'], check=True)


if __name__ == "__main__":
    require_env = (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
                   and os.environ.get("GDK_BACKEND") == "x11"
                   and os.listdir("/sys/class/net") == ["lo"])
    if not require_env:
        raise SystemExit("use run.sh")
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    import smoke
    from client import CLOSE, TREE, Worker, condition, step, words
    from suite import require, sample, stop

    result = dict(arm=sys.argv[1], task=sys.argv[2], passed=False, effects=[], steps_us=[])
    try:
        run(result)
        result["passed"] = True
    except RuntimeError as error:
        result["error"] = str(error)
    print(json.dumps(result), flush=True)
