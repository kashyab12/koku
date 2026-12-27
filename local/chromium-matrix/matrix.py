"""Native X11 keys against a local review form. See run.sh."""
import json
import os
import re
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic, monotonic_ns, sleep

# An opaque modal leaves both editors and the printed reference rows visible.
PAGE = """<!doctype html><meta charset=utf-8><title>Order desk</title>
<style>
body {margin:0;background:#eff4fa;color:#1e3658;font:18px sans-serif}
section {position:absolute;top:72px;left:36px;background:#166958;padding:16px}
input {display:block;width:256px;height:44px;padding:0 8px;border:none;
 background:white;color:black;caret-color:transparent;font:24px monospace;
 margin:0 0 12px;outline:none}
input:focus {outline:3px solid #f8bd32}
input[readonly] {pointer-events:none}
h2,p {margin-left:36px}
dialog {position:absolute;inset:72px auto auto 400px;margin:0;background:#793281;
 color:white;padding:16px;border:0}
dialog::backdrop {background:transparent}
</style>
<h2>Order desk</h2>
<form onsubmit="document.querySelector('dialog').showModal();return false">
<section>
<input name=target aria-label="Reference" value="SEED" autofocus>
<input name=guard aria-label="Order 01" value="GUARD">
<div style="height:56px;color:white">Reference slips</div>
<input readonly tabindex=-1 aria-hidden=true value="SEED">
<input readonly tabindex=-1 aria-hidden=true value="xSEED">
<input readonly tabindex=-1 aria-hidden=true value="GUARD">
</section>
<button style="margin:410px 36px">Review order</button></form>
<dialog aria-label="Order review"><form method=dialog><div style="height:24px">Review note</div>
<input aria-label="Reference" value="memo" autofocus>
<input readonly tabindex=-1 aria-hidden=true value="memo">
<input readonly tabindex=-1 aria-hidden=true value="ymemo">
<button>Close</button></form></dialog>"""


def locate(image, color):
    # Locate the top left corner of a panel without consulting either driver.
    data = image.tobytes()
    offset = data.find(bytes(color) * 280)
    if offset < 0 or offset % 3:
        return None
    y, x = divmod(offset // 3, image.width)
    return x + 16, y + 16


def inspect(image):
    def match(origin, indexes):
        x, y = origin

        def crop(i):
            top = y + 56 * i
            pixels = image.crop((x, top, x + 256, top + 44)).convert("L")
            return pixels.point(lambda v: 255 if v > 128 else 0).tobytes()

        refs = [crop(i) for i in indexes]
        if len(set(refs)) != len(refs) or any(min(r) or max(r) != 255 for r in refs):
            raise ValueError("unreadable references")
        return refs, crop

    origin = locate(image, (22, 105, 88))
    if origin is None:
        return None
    refs, crop = match(origin, (3, 4, 5))
    target = crop(0)
    state = ["initial" if target == refs[0] else "edited" if target == refs[1] else "other",
             "intact" if crop(1) == refs[2] else "changed", "closed"]
    modal = locate(image, (121, 50, 129))
    if modal:
        x, y = modal
        refs, crop = match((x, y + 24), (1, 2))
        state[2] = "memo" if crop(0) == refs[0] else "ymemo" if crop(0) == refs[1] else "other"
    x, y = origin if not modal else (modal[0], modal[1]+24)
    if image.getpixel((x-2, y+8)) != (248, 189, 50):
        state.append("unexpected focus")
    return state


def observe(fn, seconds, message):
    deadline = monotonic() + seconds
    while True:
        result = fn()
        if result:
            return result
        if monotonic() >= deadline:
            raise RuntimeError(message)
        sleep(.08)


def pixels(row, expected):
    def read():
        image = ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).convert("RGB")
        try:
            row["last"] = inspect(image)
        except ValueError:
            row["last"] = None
        if row["last"] == expected:
            return image
    image = observe(read, 8, "pixel mismatch")
    row["audits"].append(expected)
    return image


def launch(stack, log, row, seed, guard):
    home = Path.home()
    page = home / "ledger.html"
    page.write_text(PAGE.replace("SEED", seed).replace("GUARD", guard))
    args = ["--user-data-dir=" + str(home / "profile"), "--no-first-run",
            "--disable-background-networking", "--no-default-browser-check",
            "--disable-gpu", "--force-renderer-accessibility", "--ozone-platform=x11",
            "--force-device-scale-factor=1", "--password-store=basic"]
    if row["app"] == "electron":
        cmd = ["./electron/electron", *args, "local/chromium-matrix/main.js"]
    else:
        cmd = ["/usr/lib/chromium/chromium", *args, "--app=" + page.as_uri()]
    proc = subprocess.Popen(cmd, stdout=log, stderr=log)
    stack.callback(stop, proc)

    def ready():
        require(proc.poll() is None, "browser exited")
        def prop(*args):
            return subprocess.check_output(["xprop", *args], text=True)
        win = prop("-root", "_NET_ACTIVE_WINDOW").split()[-1]
        if not win.startswith("0x") or win == "0x0":
            return None
        result = prop("-id", win, "_NET_WM_PID", "_NET_WM_NAME")
        if not re.search(rf"PID\(CARDINAL\) = {proc.pid}\n", result):
            return None
        match = re.search(r'UTF8_STRING\) = "(Order desk[^"]*)"', result)
        return match and match[1]

    return proc.pid, observe(ready, 60, "no active browser window")


def read(driver, before):
    # Both arms obtain full state. Require visible focus and exact rendered text
    # independently. The browser tree may omit a rendered field entirely.
    if driver.worker:
        for _ in range(5):
            h.until(driver.quiet, "no quiet interval")
            reply = driver.worker.call(client.TREE, client.words(1048576), budget=5000)
            if reply.status != -3:
                break
        require(reply.status == 1, f"TREE {h.STATUS.get(reply.status)}")
        driver.generation = reply.generation
        return any(n["role"] == "textbox" and n.get("value") == before
                   for n in json.loads(reply.data))
    state = driver.session.read(full_output=True)
    require(not state.is_error, "get_window_state failed")
    return smoke.find_row(smoke.tree(state), smoke.ENTRY, before) is not None


def actions(seed):
    changed = "x" + seed
    return [("x", seed, changed, "closed"), ("Enter", changed, "memo", "memo"),
            ("y", "memo", "ymemo", "ymemo"), ("Escape", "ymemo", changed, "closed")]


def send_key(driver, chord, before, after):
    if not driver.worker:
        # The upstream foreground key path uses the bound window ID.
        return driver.key(chord, None)
    pre = client.condition("focused-textbox", "Reference", before)
    post = client.condition("focused-textbox", "Reference", after)
    require(pre != post, "already satisfied postcondition")
    command = client.step(driver.generation, 6, pre, post, value=chord)
    h.receipt(driver.worker.run(command, budget=5000))


def execute(row):
    seed = "A" + row["seed"]
    with ExitStack() as stack:
        log = stack.enter_context((Path.home() / "log").open("w"))
        driver = measured(row, "startup", h.Driver, stack, row, log)
        pid, title = measured(row, "launch", launch, stack, log, row, seed, "B" + row["seed"])
        initial = measured(row, "initial", pixels, row, ["initial", "intact", "closed"])
        ticks = sample(driver.procs)[0]
        start = monotonic_ns()
        try:
            measured(row, "bind", driver.bind, pid, title)
            for chord, before, after, modal in actions(seed):
                row["tree_match"].append(measured(row, "read", read, driver, before))
                measured(row, chord, send_key, driver, chord, before, after)
                frame = measured(row, "audit", pixels, row, ["edited", "intact", modal])
                if chord == "y":
                    proof = frame
        except Exception:
            try:
                row["after_failure"] = inspect(ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).convert("RGB"))
            except (OSError, ValueError):
                row["after_failure"] = None
            raise
        finally:
            row["workflow_us"] = (monotonic_ns() - start) // 1000
            row["driver_cpu_ms"] = round((sample(driver.procs)[0] - ticks)*1000/os.sysconf("SC_CLK_TCK"))
            if "after_failure" in row:
                initial.save(Path.home() / "initial.png")
                # Postmortem only. Never substitute this for a driver receipt.
                import gi
                gi.require_version("Atspi", "2.0")
                from gi.repository import Atspi, GLib
                try:
                    row["frame_active_after_failure"] = [
                        w.get_state_set().contains(Atspi.StateType.ACTIVE)
                        for app in h.children(Atspi.get_desktop(0)) if app.get_process_id() == pid
                        for w in h.children(app) if w.get_name() == title]
                except GLib.Error:
                    row["frame_active_after_failure"] = None
        proof.save(Path.home() / "proof.png")


if __name__ == "__main__":
    if not (os.getuid() == 65534 and Path.cwd() == Path("/work")
            and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("DISPLAY", "").startswith(":")
            and Path("/proc/cmdline").read_text().find("rdinit=/bin/sh") >= 0):
        raise SystemExit("use run.sh")
    from PIL import ImageGrab
    import holdout as h
    import smoke
    import client
    from suite import require, sample, stop
    from holdout import measured
    h.Worker, h.CLOSE = client.Worker, client.CLOSE
    h.require, h.stop, h.smoke = require, stop, smoke
    arm, app, seed = sys.argv[1:]
    row = dict(arm=arm, app=app, seed=seed, passed=False, audits=[], tree_match=[], steps_us=[])
    started = monotonic_ns()
    try:
        execute(row)
        row["passed"] = True
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        message = str(exc)
        if re.fullmatch(r"(bind|TREE) (unmet|unknown|unsupported|stale|timeout|refused)|"
                        r"RUN [a-z]+, cause [a-z]+, verified [01]|"
                        r"(editor|window): [0-9]+ matches|missing editor text|"
                        r"get_window_state failed|no quiet interval|pixel mismatch|"
                        r"browser exited|no active browser window", message):
            row["failure"] = message
        elif message.startswith("press_key failed:"):
            row["failure"] = "press_key refused" if "refus" in message else "press_key failed"
        else:
            row["failure"] = type(exc).__name__
    row["total_us"] = (monotonic_ns()-started)//1000
    print(json.dumps(row), flush=True)
