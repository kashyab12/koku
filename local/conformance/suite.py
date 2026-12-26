"""Selected GTK live-smoke checks. Run only via run.sh."""
import json
import os
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
import re
import subprocess
from time import monotonic_ns, sleep

from client import TREE, Worker, condition, step, words


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def action(nodes, index, generation, tool, value):
    """Only the three controls in this fixture have defined effect checks."""
    node = nodes[index]
    key = node["role"], node["name"]
    require(sum((n["role"], n["name"]) == key for n in nodes) == 1, "ambiguous row")
    if key == ("textbox", "Name field") and tool == "set_value" and value == "Ada":
        return step(generation, 2, condition(*key, ""), condition(*key, value),
                    role=key[0], name=key[1], value=value)
    require(tool == "click" and value is None, "unsupported action")
    if key == ("button", "Increment"):
        counts = [n["name"] for n in nodes if n["role"] == "label"
                  and re.fullmatch(r"Count: [0-9]+", n["name"])]
        require(len(counts) == 1, "missing or ambiguous count")
        before = counts[0]
        after = f"Count: {int(before.split()[1]) + 1}"
    elif key == ("button", "Apply"):
        before, after = "Status: idle", "Applied: Ada"
    else:
        raise ValueError("unsupported target")
    return step(generation, 1, condition("label", before, before),
                condition("label", after, after), role=key[0], name=key[1])


class BoundWindow:
    """A Smoke.request transport for one already bound GTK window."""

    def __init__(self, worker, pid):
        self.worker = worker
        self.pid = pid
        self.tokens = {}

    def request(self, method, params, timeout):
        args = params["arguments"]
        tool = params["name"]
        require(method == "tools/call" and args.get("pid", self.pid) == self.pid, "wrong scope")
        if tool == "get_window_state":
            self.tokens.clear()
            require(args == {"pid": self.pid, "window_id": self.worker.binding}, "wrong binding")
            for _ in range(4):
                reply = self.worker.call(TREE, words(1048576), budget=5000)
                if reply.status != -3:
                    break
            require(reply.status == 1 and reply.generation, f"tree status {reply.status}")
            self.nodes = json.loads(reply.data)
            self.generation = reply.generation
            rows = []
            for i, node in enumerate(self.nodes):
                role = "text" if node["role"] == "textbox" else node["role"]
                rows.append(f'- [{i}] {role} {json.dumps(node["name"])}')
                self.tokens[f"{reply.id}:{i}"] = i
            return {"result": {"structuredContent": {
                "snapshot_id": str(reply.id), "tree_markdown": "\n".join(rows)}}}

        index = self.tokens.get(args["element_token"])
        self.tokens.clear()
        if index is None:
            return {"result": {"isError": True, "structuredContent": {
                "refusal": {"code": "stale_element_token"}}}}
        command = action(self.nodes, index, self.generation, tool, args.get("value"))
        receipt = self.worker.run(command, budget=5000)
        require((receipt.status, receipt.cause, receipt.verified) == (1, 0, 1),
                f"{tool} status {receipt.status}, cause {receipt.cause}")
        return {"result": {"isError": False}}


def setup(stack, arm, log):
    fixture = smoke.start_fixture(log)
    stack.callback(stop, fixture)
    if arm == "mako":
        worker = stack.enter_context(Worker("./out/worker", "platform/linux/libmd_linux.so"))
        sleep(1)  # Allow the new fixture to register on the private accessibility bus.
        opened = worker.bind(fixture.pid, smoke.TITLE)
        require(opened.status == 1, f"bind status {opened.status}")
        session = smoke.Smoke(BoundWindow(worker, fixture.pid), Path.cwd())
        session.window_id = worker.binding
        processes = [worker.proc]
    else:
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
        session.window_id = smoke.find_window(session, fixture.pid)
        processes = [rpc.proc, daemon]
    session.pid = fixture.pid
    return session, processes


def stop(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=5)


def sample(processes):
    ticks = rss = 0
    for proc in processes:
        path = Path("/proc") / str(proc.pid)
        fields = (path / "stat").read_text().rsplit(")", 1)[1].split()
        ticks += int(fields[11]) + int(fields[12])
        rss += int((path / "statm").read_text().split()[1])
    return ticks, rss * os.sysconf("SC_PAGE_SIZE") // 1024


def check(session, count, applied=False):
    state = session.read()
    md = smoke.tree(state)
    require(not state.is_error and re.findall(r"Count: (\d+)", md) == [str(count)],
            "wrong count")
    require(not applied or "Applied: Ada" in md, "missing applied value")
    return state


def scenario(session, processes):
    check(session, 0)
    times = []
    for count in range(1, 22):
        if count == 2:
            initial, _ = sample(processes)
        start = monotonic_ns()
        ok, _ = smoke.click_still_lands(session)
        elapsed = monotonic_ns() - start
        require(ok and not any(c["is_error"] for c in session.calls), "click failed")
        if count == 1:
            # Port the effects of run_checks #5 with fresh targets for each send.
            for tool, role, name, extra in [
                ("set_value", smoke.ENTRY, "Name field", {"value": "Ada"}),
                ("click", smoke.BUTTON, "Apply", {}),
            ]:
                state = check(session, 1)
                index = smoke.find_row(smoke.tree(state), role, name)
                require(index is not None, "missing control")
                response = session.call(tool, {"pid": session.pid,
                                               "element_token": smoke.token(state, index), **extra})
                require(not response.is_error, f"{tool} failed")
        else:
            times.append(elapsed // 1000)
        check(session, count, applied=True)
    final, rss = sample(processes)
    # This upstream check deliberately sends a nonexistent token. On Mako
    # the scoped transport owns tokens, so this tests its refusal boundary.
    with redirect_stdout(StringIO()):
        smoke.token_without_pid_check(session)
    require([r["status"] for r in session.results] == ["pass"], "token check failed")
    check(session, 22, applied=True)
    return dict(click_still_lands=21, sequential_effects=True,
                token_without_pid_check=True, click_us=times,
                p50_us=sorted(times)[9], p95_us=sorted(times)[18], rss_kib=rss,
                cpu_ms=round((final - initial) * 1000 / os.sysconf("SC_CLK_TCK")))


if __name__ == "__main__":
    require(Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
            and os.environ.get("GDK_BACKEND") == "x11", "run via run.sh")
    import smoke

    for arm in os.environ["ARMS"].split():
        require(arm in ("cua", "mako"), "invalid arm")
        with ExitStack() as stack:
            log = stack.enter_context(open(Path.home() / f"{arm}.log", "w"))
            result = scenario(*setup(stack, arm, log))
        with open("results.jsonl", "a") as out:
            print(json.dumps({"arm": arm, **result}), file=out)
