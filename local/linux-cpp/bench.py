"""Run only inside the private container session."""
import base64
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time

from PIL import Image
from client import FRAME, TREE, Worker, condition, step, words


def audit(command=b"?"):
    app.stdin.write(command)
    app.stdin.flush()
    text, count = app.stdout.readline().decode().rstrip("\n").split("\t")
    return text, int(count)


def rpc(name, **args):
    sock.sendall(json.dumps(dict(method="call", name=name, args=args)).encode() + b"\n")
    reply = json.loads(stream.readline())
    assert reply["ok"], reply
    return reply["result"]


def content(reply):
    assert not reply.get("isError"), str(reply)[:256]
    return reply["structuredContent"]


def observe(driver, before, row):
    text, count = before
    if driver == "cua":
        state = content(rpc("get_window_state", **target, include_screenshot=False))
        assert not state["truncated"] and state["window_id"] == target["window_id"]
        tokens = {}
        for task, pattern in [("press", 'push button "Add"'),
                              ("edit", f'text "Input" value="{re.escape(text)}"')]:
            index, = re.findall(r'\[(\d+)\] ' + pattern, state["tree_markdown"])
            tokens[task] = state["snapshot_id"] + ":" + index
        return tokens

    for _ in range(5):
        r = worker.call(TREE, words(65536))
        if r.status == -3:
            assert not r.data and not r.verified
            row["discarded"] += 1
            continue
        assert r.status == 1 and r.generation > 0 and len(r.data) == r.used, r
        items = json.loads(r.data)
        for key, value in [(("button", "Add"), None), (("textbox", "Input"), text),
                           (("label", "Count"), str(count))]:
            assert [n.get("value") for n in items if (n["role"], n["name"]) == key] == [value]
        return r.generation
    raise RuntimeError("No consistent observation")


def capture(driver):
    if driver == "cua":
        reply = rpc("get_window_state", **target, include_accessibility_tree=False)
        if backend == "wayland":
            assert "surface_identity_unproven" in str(reply)
            return None
        assert content(reply)["screenshot_frame_valid"]
        data, = [part["data"] for part in reply["content"] if part["type"] == "image"]
        image = Image.open(io.BytesIO(base64.b64decode(data)))
        assert image.size == (640, 360) and image.format == "PNG"
    else:
        r = worker.call(FRAME, words(640*360*4))
        if backend == "wayland":
            assert r.status == -4
            return None
        assert (r.status, r.width, r.height, r.used) == (1, 640, 360, 640*360*4)
        image = Image.frombytes("RGBA", (640, 360), r.data, "raw", "BGRA")
    return image.convert("RGB").tobytes()


def act(driver, task, token, before, value):
    if driver == "cua":
        reply = (rpc("set_value", **target, element_token=token["edit"], value=value)
                 if task == "edit" else rpc("click", **target, element_token=token["press"]))
        if task in ("stale", "disabled"):
            reason = "stale_element_token" if task == "stale" else "element_disabled"
            assert reply["isError"] and reason in str(reply["structuredContent"])
            return "refused"
        content(reply)
        return "pass"

    text, count = before
    if task == "edit":
        request = step(token, 2, condition("textbox", "Input", text),
                       condition("textbox", "Input", value), role="textbox", name="Input", value=value)
    else:
        request = step(token, 1, condition("label", "Count", str(count)),
                       condition("label", "Count", str(count+1)), role="button", name="Add")
    r = worker.run(request)
    assert r.cause == 0, r
    if task in ("stale", "disabled"):
        assert r.status == (-3 if task == "stale" else -1) and not r.verified, r
        return "refused"
    if r.status == -3:
        assert not r.verified
        return "stale"
    assert (r.status, r.verified) == (1, 1), r
    return "pass"


def footprint(pid):
    proc = Path("/proc") / str(pid)
    status = dict(line.split(":", 1) for line in (proc / "status").read_text().splitlines())
    files = {line.split(None, 5)[5] for line in (proc / "maps").read_text().splitlines()
             if len(line.split(None, 5)) == 6 and line.split(None, 5)[5].startswith("/")}
    return dict(peak_kib=int(status["VmHWM"].split()[0]),
                mapped_bytes=sum(os.stat(f).st_size for f in files if os.path.isfile(f)))


def cpu(pid):
    # Linux process CPU clock, all threads.
    return time.clock_gettime_ns((~pid << 3) | 2)


def measure(driver, task, pair, position):
    row = dict(driver=driver, task=task, pair=pair, position=position, discarded=0)
    before = audit()
    expected = before
    value = f"sample-{pair:03}-{position}"
    costs = {k: cpu(pid) for k, pid in [("driver", pids[driver]), ("gtk", app.pid),
                                      ("client", os.getpid())]}
    start = time.perf_counter_ns()
    outcome = "pass"
    if task == "capture":
        pixels = capture(driver)
        if pixels is None:
            outcome = "unsupported"
    else:
        token = observe(driver, before, row)
        if task == "stale":
            expected = audit(b"r")
            assert expected[0] != before[0]
            observe(driver, expected, row)
        if task != "read":
            outcome = act(driver, task, token, before, value)
            if outcome == "pass":
                expected = (value, before[1]) if task == "edit" else (before[0], before[1]+1)
    actual = audit()
    row.update(outcome=outcome, ns=time.perf_counter_ns()-start,
               driver_ns=cpu(pids[driver])-costs["driver"], gtk_ns=cpu(app.pid)-costs["gtk"],
               client_ns=cpu(os.getpid())-costs["client"])
    assert actual == expected, (row, actual, expected)
    if task == "capture":
        assert pixels == reference
    return row


if not __debug__:
    raise RuntimeError("Assertions required")
backend = os.environ["GDK_BACKEND"]
mode = os.environ["MODE"]
run = int(os.environ["ROUND"])
library = "before.so" if mode == "before" else "platform/linux/libmd_linux.so"
with socket.socket(socket.AF_UNIX) as sock, subprocess.Popen(
        ["./fixture"], stdin=-1, stdout=-1) as app, Worker("bin/worker", library) as worker:
    sock.settimeout(10)
    sock.connect(os.environ["HOME"] + "/upstream")
    stream = sock.makefile("rb")
    time.sleep(0.6)  # Fixture mapping and bus registration only.
    assert audit() == ("start", 0)
    assert worker.bind(app.pid, "Matched GTK").status == 1
    window, = content(rpc("list_windows", pid=app.pid))["windows"]
    assert window["title"] == "Matched GTK" and window["pid"] == app.pid
    target = dict(pid=app.pid, window_id=window["window_id"])
    pids = {"md": worker.proc.pid, "cua": int(os.environ["CUA_PID"])}
    reference = None
    if backend == "x11":
        assert audit(b"p") == ("start", 0)
        reference = Image.open("reference.png").convert("RGB").tobytes()
        assert min(reference) < 100
    rows = []
    for task in ("capture", "read", "edit", "press", "stale", "disabled"):
        if task == "disabled":
            audit(b"d")
        for pair in range(1 if task in ("stale", "disabled") else 40):
            if task == "read":
                assert audit(b"r")[0] == f"read-{pair+1:03}"
            order = ("md", "cua") if (pair+run) % 2 else ("cua", "md")
            for pos, driver in enumerate(order):
                rows.append(measure(driver, task, pair, pos))
        print(backend, mode, run, task, audit(), flush=True)
    assert audit()[1] == sum(r["task"] == "press" and r["outcome"] == "pass" for r in rows)
    report = dict(backend=backend, mode=mode, run=run,
                  memory={k: footprint(pid) for k, pid in pids.items()},
                  sizes={f: os.stat(f).st_size for f in ("bin/worker", library, "cua-driver")},
                  rows=rows)
    app.stdin.close()
    assert app.wait(timeout=5) == 0
assert worker.proc.returncode == 0
with open("result.json", "w") as out:
    json.dump(report, out)
