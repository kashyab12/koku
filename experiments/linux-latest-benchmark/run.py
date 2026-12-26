"""Run in the isolated session created by session.sh."""
import base64
import io
import json
import os
import re
import socket
import subprocess
import sys
from time import perf_counter_ns as clock, sleep

from PIL import Image

backend = os.environ["GDK_BACKEND"]
mode = os.getenv("LOCAL_MODE")
home = os.environ["HOME"]
app = subprocess.Popen(["./fixture"], stdin=-1, stdout=-1)
diagnostic = bool(os.getenv("TRACE_EVENTS"))
env = dict(os.environ, LD_PRELOAD="/work/trace.so") if diagnostic else None
adapter = subprocess.Popen(["python3", "experiments/linux-latest-benchmark/adapter.py", home + "/md"],
                           stdout=-1, env=env)
assert adapter.stdout.readline() == b"ready\n"


def connect(path):
    sock = socket.socket(socket.AF_UNIX)
    sock.settimeout(10)
    sock.connect(home + "/" + path)
    stream = sock.makefile("rb")

    def rpc(name, **args):
        sock.sendall(json.dumps(dict(method="call", name=name, args=args)).encode() + b"\n")
        return json.loads(stream.readline())

    return rpc


md, cua = connect("md"), connect("upstream")


def audit(command=b"?"):
    app.stdin.write(command)
    app.stdin.flush()
    text, count = app.stdout.readline().decode().rstrip("\n").split("\t")
    return text, int(count)


def result(reply):
    if not reply["ok"] or reply["result"].get("isError"):
        raise RuntimeError(str(reply)[:350])
    return reply["result"]["structuredContent"]


def checked(reply):
    if reply["status"] != 1:
        raise RuntimeError(reply["status"])
    return reply


def read(driver, expected, observation=None):
    if driver == "md":
        tree = checked(observation or md("tree"))["tree"]
        assert [e.get("value") for e in tree if (e["role"], e["name"]) ==
                ("textbox", "Input")] == [expected], tree
        assert sum(e["role"] == "button" and e["name"] == "Add" for e in tree) == 1
        return {}
    state = result(cua("get_window_state", **target, include_screenshot=False))
    tree = state["tree_markdown"]
    assert not state["truncated"] and state["window_id"] == target["window_id"]
    indices = {}
    for action, pattern in [("press", 'push button "Add"'), ("edit", f'text "Input" value="{expected}"')]:
        matches = re.findall(r'\[(\d+)\] ' + pattern, tree)
        assert len(matches) == 1, tree
        indices[action] = state["snapshot_id"] + ":" + matches[0]
    return indices


def capture(driver):
    if driver == "md":
        r = md("capture")
        if backend == "wayland":
            assert r["status"] == -4
            return "unsupported"
        data = checked(r)["data"]
    else:
        reply = cua("get_window_state", **target, include_accessibility_tree=False)
        if backend == "wayland":
            assert "surface_identity_unproven" in str(reply)
            return "surface_identity_unproven"
        assert result(reply)["screenshot_frame_valid"]
        data, = [part["data"] for part in reply["result"]["content"] if part["type"] == "image"]
    image = Image.open(io.BytesIO(base64.b64decode(data)))
    assert image.size == (640, 360) and image.format == "PNG"
    return image.convert("RGB").tobytes()


def measure(driver, task, value):
    before = audit()
    expected = before
    start = clock()
    prepared = start
    extra = {}
    observation = None
    if task == "capture":
        pixels = capture(driver)
    else:
        if task != "read" and driver == "md":
            if mode in ("stable", "serial"):
                observation = md("observe")
                if observation["status"] == -3:
                    assert audit() == before
                    return dict(outcome="stale", discarded=observation.get("discarded", 0))
            else:
                checked(md("prepare"))
        tokens = read(driver, before[0], observation)
        extra = dict(discarded=observation["discarded"]) if observation else {}
        if task != "read":
            prepared = clock()
            args = {"value": value} if task == "edit" else {}
            if driver == "md":
                reply = md(task, **args)
                if reply["status"] == -3:
                    assert audit() == before
                    return dict(outcome="stale", **extra)
                checked(reply)
            else:
                result(cua("click" if task == "press" else "set_value",
                           **target, element_token=tokens[task], **args))
            expected = (value, before[1]) if task == "edit" else (before[0], before[1] + 1)
    returned = clock()
    actual = audit()
    end = clock()
    assert actual == expected, (task, driver, actual, expected)
    if task == "capture":
        if backend == "wayland":
            return dict(outcome=pixels)
        assert pixels == reference and min(pixels) < 100
    return dict(outcome="pass", **extra, total_us=round((end-start)/1000),
                prepare_us=round((prepared-start)/1000), audit_us=round((end-returned)/1000))


sleep(0.6)  # Let GTK map the window and register on the private bus before binding.
assert audit() == ("start", 0)
checked(md("bind", pid=app.pid))
window, = result(cua("list_windows", pid=app.pid))["windows"]
assert window["title"] == "Matched GTK" and window["pid"] == app.pid
target = dict(pid=app.pid, window_id=window["window_id"])
if backend == "x11":
    assert audit(b"p") == ("start", 0)
    reference = Image.open("reference.png").convert("RGB").tobytes()
    if not mode:
        assert capture("md") == reference
        assert capture("cua") == reference
    Image.frombytes("RGB", (640, 360), reference).save("/tmp/fixture.png")


def negative(driver, task):
    before = audit()
    observation = md("observe") if driver == "md" else None
    tokens = read(driver, before[0], observation)
    if task == "stale":
        before = audit(b"r")
        read(driver, before[0])
    if driver == "md":
        status = md("press")["status"]
        assert status == (-3 if task == "stale" else -1), status
    else:
        reply = cua("click", **target, element_token=tokens["press"])
        error = reply["result"]
        code = "stale_element_token" if task == "stale" else "element_disabled"
        assert error["isError"] and code in str(error["structuredContent"]), str(error)[:300]
    assert audit() == before
    return dict(outcome="stale" if task == "stale" else "refused")


presses = 0
with open(backend + ".jsonl", "w") as out:
    for task in ["capture", "read", "edit", "press"]:
        for i in range(0 if mode else -4, 120 if diagnostic and task == "press" else 40):
            if task == "read":
                assert audit(b"r")[0] == f"read-{i+(1 if mode else 5):03}"
            order = ["md", "cua"] if i % 2 == 0 else ["cua", "md"]
            for position, driver in enumerate(order):
                value = f"sample-{i+4:03}-{position}"
                if diagnostic and driver == "md" and task in ("edit", "press"):
                    print("PAIR", i, position, file=sys.stderr)
                sample = measure(driver, task, value)
                if task == "press" and sample["outcome"] == "pass":
                    presses += 1
                if i >= 0:
                    print(json.dumps(dict(task=task, pair=i, position=position,
                                          driver=driver, **sample)), file=out, flush=True)
        print(backend, task, audit(), flush=True)
    if mode:
        for task in ("stale", "disabled"):
            if task == "disabled":
                audit(b"d")
            for position, driver in enumerate(("md", "cua")):
                print(json.dumps(dict(task=task, pair=0, position=position,
                                      driver=driver, **negative(driver, task))), file=out, flush=True)
assert audit()[1] == presses
app.stdin.close()
app.wait(timeout=5)
