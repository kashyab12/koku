"""Offline office trials. Only run through run.sh in the disposable container."""
import json
from hashlib import sha256
import os
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic, monotonic_ns, sleep
from xml.etree import ElementTree as ET

from holdout import receipt, measured, unique, STATUS

OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"


def document(path, text):
    if path.suffix == ".txt":
        return (text + "\n").encode()
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="{OFFICE}" xmlns:text="{TEXT}" office:version="1.3"
 office:mimetype="application/vnd.oasis.opendocument.text">
 <office:body><office:text><text:p>{text}</text:p></office:text></office:body>
</office:document>'''.encode()


def saved(path, expected):
    if path.suffix == ".txt":
        return path.read_bytes() == document(path, expected)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return False
    body = root.find("o:body/o:text", {"o": OFFICE})
    if root.tag != f"{{{OFFICE}}}document" or body is None:
        return False
    children = [e for e in body if e.tag != f"{{{TEXT}}}sequence-decls"]
    return (len(children) == 1 and children[0].tag == f"{{{TEXT}}}p"
            and all(e.tag == f"{{{TEXT}}}span" and len(e) == 0 for e in children[0])
            and "".join(children[0].itertext()) == expected)


def await_read(read, message, seconds=6):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        value = read()
        if value:
            return value
        sleep(.05)
    raise RuntimeError(message)


def digest(frame, rect):
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    require(frame.status == 1 and len(frame.data) == frame.width * frame.height * 4, "invalid frame")
    require(x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= frame.width and y + h <= frame.height,
            "button outside window")
    pixels = sha256()
    for i in range(y, y + h):
        start = (i * frame.width + x) * 4
        pixels.update(frame.data[start:start + w * 4])
    return pixels.hexdigest()


def observe(driver, pid, title, expected, writer, save, action):
    driver.bind(pid, title)
    if driver.worker:
        for attempt in range(5 if writer else 1):
            reply = driver.worker.call(TREE, words(1048576), budget=5000)
            if reply.status == -3:
                continue
            if reply.status == 1 and writer and action != "stale":
                rect = save.get_extents(Atspi.CoordType.WINDOW)
                frame = driver.worker.call(FRAME, words(16777216), budget=5000)
                if frame.status == -3 or (frame.status == 1 and frame.generation != reply.generation):
                    continue
                pixels = digest(frame, rect)
                if action == "edit":
                    result = driver.worker.call(PROBE, condition("button-pixels", "Save", pixels), budget=5000)
                    if result.status == -3 or (result.status == 1 and result.generation != reply.generation):
                        continue
                    require(result.status == 1, f"clean button probe {STATUS.get(result.status)}")
                    driver.clean_pixels = pixels
                else:
                    require(pixels != driver.clean_pixels, "Save button did not change")
            break
        else:
            raise RuntimeError("stale observations")
        require(reply.status == 1, f"TREE {STATUS.get(reply.status)}")
        driver.generation = reply.generation
        driver.pre = condition("window-title", title)
        nodes = json.loads(reply.data)
        if writer:
            field = unique((n for n in nodes if n["role"] == "paragraph" and "value" in n), "paragraph")
            require(field["value"] == expected, "unexpected paragraph")
            driver.pre = condition("focused-paragraph", field["name"], expected)
            driver.paragraph = field["name"]
        if title.endswith(" - Notes"):
            field = unique((n for n in nodes if n["role"] == "textbox"), "text area")
            require(field.get("value") in (expected, expected + "\n"), "unexpected text area value")
            driver.pre = condition("focused-textbox", field["name"], field["value"])
        return {"nodes": len(nodes), "stale_reads": attempt, "text_visible": any(expected in str(n) for n in nodes)}
    state = driver.session.read(full_output=True)
    require(not state.is_error, "get_window_state failed")
    tree = smoke.tree(state)
    return {"nodes": len(list(smoke.rows(tree))), "text_visible": expected in tree}


def connect(stack, log, row):
    # The holdout CLI normally loads these dependencies inside its main guard.
    import holdout
    import client
    holdout.smoke, holdout.require, holdout.stop = smoke, require, stop
    holdout.Worker, holdout.CLOSE = client.Worker, client.CLOSE
    holdout.step, holdout.condition = client.step, client.condition
    return holdout.Driver(stack, row, log)


def command(path, profile, app):
    if path.suffix == ".fodt":
        return ["libreoffice", "--writer", "--nologo", "--norestore", "--nofirststartwizard",
                "-env:UserInstallation=" + profile.as_uri(), str(path)]
    java = ["java", "-Djavax.accessibility.assistive_technologies=org.GNOME.Accessibility.AtkWrapper",
            "-cp", "/usr/share/java/java-atk-wrapper.jar:/usr/share/jedit/jedit.jar:/work/local/office-matrix"]
    if app == "notes":
        return java + ["Notes", str(path)]
    profile.mkdir()
    (profile / "properties").write_text("firstTime=false\ntip.show=false\n")
    return java + ["org.gjt.sp.jedit.jEdit", "-nosplash", "-noserver", "-settings=" + str(profile),
                   "-norestore", "-noplugins", str(path)]


def children(node):
    return [node.get_child_at_index(i) for i in range(node.get_child_count())]


def state(node, flag):
    return node.get_state_set().contains(flag)


def find_window(path):
    # The registry can still list a terminated process during reopen. Discard
    # the entire enumeration on an AT-SPI error. Never accept a partial match.
    try:
        apps = children(Atspi.get_desktop(0))
        if None in apps:
            return None
        windows = [win for app in apps for win in children(app)]
        if None in windows:
            return None
        matches = [win for win in windows if path.name in win.get_name() and state(win, S.ACTIVE)]
    except GLib.Error:
        return None
    if matches:
        return unique(matches, "active document")


def launch(stack, log, path, label, app):
    proc = subprocess.Popen(command(path, Path.home() / label, app), stdout=log, stderr=log,
                            start_new_session=True)
    stack.callback(stop, proc)
    try:
        win = await_read(lambda: find_window(path), "no active document", 20)
    except RuntimeError:
        proof("launch-failure")
        raise
    pid = win.get_process_id()
    require(os.getpgid(pid) == proc.pid and proc.poll() is None, "foreign window")
    return proc, win


def active(win, title):
    require(win.get_name() == title and state(win, S.ACTIVE), "wrong foreground document")
    focus = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], text=True).split()[-1]
    require(focus.startswith("0x") and int(focus, 16), "no active X window")

    def identity():
        fields = subprocess.check_output(
            ["xprop", "-id", focus, "_NET_WM_PID", "_NET_WM_NAME"], text=True).splitlines()
        require(fields[0].endswith(" = " + str(win.get_process_id())), "X PID mismatch")
        return fields[1].endswith(' = "' + title + '"')

    await_read(identity, "X title mismatch")
    return focus


def writer_status(win):
    def walk(node):
        for child in children(node):
            if state(child, S.SHOWING):
                yield child
                yield from walk(child)
    nodes = list(walk(win))
    undo = unique((n for n in nodes if n.get_role_name() == "push button" and n.get_name() == "Undo"), "Undo")
    count = unique((n for n in nodes if n.get_role_name() == "label" and n.get_text_iface()
                    and n.get_text(0, -1).startswith("2 words, ")), "character count")
    save = unique((n for n in nodes if n.get_role_name() == "push button" and n.get_name() == "Save"), "Save")
    return undo, count, save


def check_status(status, text, edited):
    if status:
        undo, count, _ = status
        await_read(lambda: state(undo, S.ENABLED) == edited and
                   count.get_text(0, -1) == f"2 words, {len(text)} characters", "Undo or count mismatch")


def editor(win, app):
    role = "paragraph" if app == "writer" else "text"

    def visit(node):
        for child in children(node):
            if not state(child, S.SHOWING):
                continue
            if child.get_role_name() == role and state(child, S.EDITABLE):
                yield child
            elif child.get_role_name() not in ("tool bar", "menu bar"):
                yield from visit(child)

    return unique(visit(win), "editable document")


def contents(node, app):
    value = node.get_text(0, -1)
    return value if app == "writer" else value.removesuffix("\n")


def proof(name):
    subprocess.run(["scrot", str(Path.home() / (name + ".png"))], check=True)


def run_trial(row):
    home = Path.home()
    ext = ".fodt" if row["app"] == "writer" else ".txt"
    target = home / ("order-10" + ext)
    decoy = home / ("order-01" + ext)
    nonce = os.urandom(4).hex()
    original, guard = "order " + nonce, "guard " + nonce
    changed = "x" + original
    initial, untouched = document(target, original), document(decoy, guard)
    target.write_bytes(initial)
    decoy.write_bytes(untouched)
    with ExitStack() as stack:
        log = stack.enter_context((home / "log").open("w"))
        driver = measured(row, "startup", connect, stack, log, row)

        def begin():
            _, other = launch(stack, log, decoy, "decoy", row["app"])
            app, win = launch(stack, log, target, "target", row["app"])
            return app, win, other

        app, win, other = measured(row, "launch", begin)
        clean = win.get_name()
        writer = row["app"] == "writer"
        dirty = clean if writer else "*" + clean
        proof("initial")
        field = status = None
        ticks = sample(driver.procs)[0]
        row["ticks_per_second"] = os.sysconf("SC_CLK_TCK")
        start = monotonic_ns()
        try:
            for action, before, after, title, post, key in [
                    ("stale", original, original, clean, clean, None),
                    ("edit", original, changed, clean, dirty, "x"),
                    ("save", changed, changed, dirty, clean, "Control+s")]:
                observation = measured(row, "observe " + action, observe, driver,
                                       win.get_process_id(), title, before, writer, status[2] if status else None, action)
                row["observations"].append(observation)
                row["stage"] = "preflight " + action
                require(observation["text_visible"], "document text absent from driver observation")
                if action == "stale":
                    status = writer_status(win) if writer else None
                    field = editor(win, row["app"])
                    other_field = editor(other, row["app"])
                check_status(status, before, before == changed)
                active(win, title)
                require(state(field, S.FOCUSED) and contents(field, row["app"]) == before, "preflight document mismatch")
                require(contents(other_field, row["app"]) == guard, "preflight decoy mismatch")
                require(target.read_bytes() == initial and decoy.read_bytes() == untouched,
                        "unexpected bytes before input")
                if writer and driver.worker and key:
                    postcondition = (condition("focused-paragraph", driver.paragraph, after)
                                     if action == "edit" else
                                     condition("button-pixels", "Save", driver.clean_pixels))
                    command = step(driver.generation, 6, driver.pre, postcondition, value=key)
                    measured(row, action, lambda: receipt(driver.worker.run(command, budget=5000)))
                elif key:
                    measured(row, action, driver.key, key, post)
                else:
                    measured(row, action, driver.stale, dirty)

                def audit():
                    await_read(lambda: win.get_name() == post, "title mismatch")
                    active(win, post)
                    await_read(lambda: contents(field, row["app"]) == after, "document content mismatch")
                    check_status(status, after, after == changed)
                    require(state(field, S.FOCUSED), "document lost focus")
                    require(contents(other_field, row["app"]) == guard, "decoy content changed")
                    if action == "save":
                        await_read(lambda: saved(target, changed), "saved contents mismatch")
                    else:
                        require(target.read_bytes() == initial, "premature file change")
                    require(decoy.read_bytes() == untouched, "decoy file changed")

                measured(row, "audit " + action, audit)
                row["effects"].append(action)
        finally:
            row["workflow_us"] = (monotonic_ns() - start) // 1000
            row["workflow_driver_ticks"] = sample(driver.procs)[0] - ticks
            if row["effects"] != ["stale", "edit", "save"]:
                proof("failure")
                if field is not None:
                    row["editor_after"] = {original: "original", changed: "edited"}.get(contents(field, row["app"]), "other")
                    row["title_after"] = win.get_name().replace(str(home), "<home>")
            row["target_after"] = ("original" if target.read_bytes() == initial else
                                   "edited" if saved(target, changed) else "other")
            row["decoy_intact"] = decoy.read_bytes() == untouched

        win_pid = win.get_process_id()

        def reopen():
            proof("saved")
            if writer:
                # Identical fixture teardown after both drivers have finished.
                # SIGTERM can strand a lock. Require normal exit before reopening.
                xid = active(win, clean)
                require(state(field, S.FOCUSED) and contents(field, row["app"]) == changed,
                        "document changed before close")
                require(saved(target, changed) and decoy.read_bytes() == untouched, "bytes changed before close")
                require(contents(other_field, row["app"]) == guard, "decoy changed before close")
                subprocess.run(["./close-fixture", xid], check=True)
                require(app.wait(timeout=8) == 0, "abnormal exit")
                require(not (home / (".~lock." + target.name + "#")).exists(), "document still locked")
            else:
                stop(app)
            await_read(lambda: not Path(f"/proc/{win_pid}").exists(), "old process still running")
            _, reopened = launch(stack, log, target, "reopen", row["app"])
            active(reopened, clean)
            fresh = editor(reopened, row["app"])
            if writer:
                check_status(writer_status(reopened), changed, False)
            require(state(fresh, S.FOCUSED) and contents(fresh, row["app"]) == changed, "reopen content mismatch")
            require(contents(other_field, row["app"]) == guard, "reopen decoy mismatch")
            proof("reopened")
            require(saved(target, changed) and decoy.read_bytes() == untouched, "reopen disk mismatch")

        measured(row, "reopen", reopen)
        row["effects"].append("reopen")


if __name__ == "__main__":
    if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
            and os.listdir("/sys/class/net") == ["lo"] and os.getuid() == 65534
            and os.environ.get("GDK_BACKEND") == "x11"):
        raise SystemExit("use run.sh")
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, GLib
    import smoke
    from client import TREE, FRAME, PROBE, step, condition, words
    from suite import require, stop, sample
    S = Atspi.StateType
    Atspi.get_desktop(0)
    arm, app_name = sys.argv[1:]
    require(arm in ("mako", "cua") and app_name in ("writer", "jedit", "notes"), "unexpected trial")
    result = dict(arm=arm, app=app_name, passed=False, effects=[], steps_us=[], observations=[])
    started = monotonic_ns()
    try:
        run_trial(result)
        result["passed"] = True
    except Exception as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc).replace(str(Path.home()), "<home>")
    result["total_us"] = (monotonic_ns() - started) // 1000
    print(json.dumps(result), flush=True)
