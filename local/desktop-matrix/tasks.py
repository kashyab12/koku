"""Inside the isolated guest only. See run.sh."""
import json
import os
import re
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chromium-matrix"))
import matrix as web


def document(prefix):
    return prefix + "\n" + ("0123456789abcdef" * 4 + "\n") * 32768


def code(home, seed):
    user = home / "profile/User"
    user.mkdir(parents=True)
    (user / "settings.json").write_text(json.dumps({
        "workbench.statusBar.visible": False, "workbench.activityBar.location": "hidden",
        "workbench.layoutControl.enabled": False, "breadcrumbs.enabled": False,
        "window.menuBarVisibility": "hidden", "window.commandCenter": False,
        "workbench.startupEditor": "none", "workbench.tips.enabled": False,
        "window.title": "${dirty}${activeEditorShort}", "editor.accessibilitySupport": "on",
        "chat.disableAIFeatures": True, "editor.minimap.enabled": False, "telemetry.telemetryLevel": "off",
        "update.mode": "none", "files.autoSave": "off"
    }))
    for key in ("A", "B"):
        (home / (key + seed + ".txt")).write_text(document(key + seed))
    return ["./VSCode-linux-arm64/code", "--disable-extensions", "--skip-welcome",
            "--skip-release-notes", "--disable-gpu", "--force-renderer-accessibility",
            "--user-data-dir=" + str(user.parent), "--password-store=basic",
            str(home / ("A" + seed + ".txt"))]


def firefox(home, seed):
    profile = home / "profile"
    profile.mkdir()
    (profile / "user.js").write_text('''user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);
user_pref("browser.tabs.warnOnClose", false);
user_pref("browser.startup.page", 0);
user_pref("accessibility.force_disabled", -1);
''')
    page = home / "orders.html"
    page.write_text(orders(seed))
    return ["/usr/lib/firefox-esr/firefox-esr", "-no-remote", "-profile", str(profile), page.as_uri()]


def active(pid):
    def prop(*args):
        return subprocess.check_output(["xprop", *args], text=True)
    win = prop("-root", "_NET_ACTIVE_WINDOW").split()[-1]
    if not win.startswith("0x") or win == "0x0":
        return None
    result = prop("-id", win, "_NET_WM_PID", "_NET_WM_NAME")
    if re.search(rf"PID\(CARDINAL\) = {pid}\n", result):
        match = re.search(r'UTF8_STRING\) = "([^"]*)"', result)
        return match and match[1]


def close_app(proc):
    try:
        stop(proc)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def launch(stack, log, row):
    browser = row["app"] == "firefox"
    seed = row["seed"]
    cmd = (firefox if browser else code)(Path.home(), seed)
    proc = subprocess.Popen(cmd, stdout=log, stderr=log)
    stack.callback(close_app, proc)

    def ready():
        require(proc.poll() is None, "app exited")
        title = active(proc.pid)
        if title and (title.startswith("Order desk") if browser else title == "A"+seed+".txt"):
            return title
    return proc.pid, web.observe(ready, 120, "window unavailable")


def grab():
    return ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).convert("RGB")


# Only the current nine records are mounted. The same input is reused at
# both ends. Static slips, independent of the key handler, anchor the audit.
LIST = """
<aside style="position:absolute;left:400px;top:72px;border-top:8px solid #2055a4">
<b>100,000 orders · End to jump to last</b><ol aria-label="Orders"></ol></aside>
<script>
const target = document.querySelector('[name=target]');
const list = document.querySelector('ol');
function show(last) {
  list.replaceChildren();
  for (let n = last - 8; n <= last; ++n) {
    const item = document.createElement('li');
    item.value = n;
    item.setAttribute('aria-posinset', n);
    item.setAttribute('aria-setsize', 100000);
    item.textContent = n === last ? target.value : 'Order ' + n;
    list.appendChild(item);
  }
}
show(9);
target.addEventListener('keydown', event => {
  if (event.key === 'End') {
    event.preventDefault();
    target.value = 'ASEED';
    target.setSelectionRange(0, 0);
    show(100000);
    if (list.children.length === 9 && list.firstChild.value === 99992 &&
        list.lastChild.value === 100000) list.parentNode.style.borderColor = '#34822b';
  }
});
</script>"""


def orders(seed):
    form = web.PAGE.replace('value="SEED" autofocus', 'value="ZSEED" autofocus')
    form = form.replace('value="SEED">', 'value="ASEED">').replace("xSEED", "xASEED")
    form = form.replace("</section>", '<input readonly tabindex=-1 aria-hidden=true value="ZSEED"></section>')
    return (form + LIST).replace("GUARD", "BSEED").replace("SEED", seed)


def inspect(image):
    origin = web.locate(image, (22, 105, 88))
    state = web.inspect(image)
    if origin and state[0] == "other":
        x, y = origin
        def mask(i):
            top = y + 56*i
            return image.crop((x, top, x+256, top+44)).convert("L").point(
                lambda v: 255 if v > 128 else 0).tobytes()
        slip = mask(6)
        if slip == mask(0) and min(slip) == 0 and max(slip) == 255 and slip != mask(5):
            state[0] = "first"
    if origin and state[2] == "closed":
        x, y = origin
        color = (32, 85, 164) if state[0] == "first" else (52, 130, 43)
        if image.getpixel((x+360, y-12)) != color:
            state.append("wrong list page")
    return state


def read(row, driver, expected, browser):
    if not driver.worker:
        state = driver.session.read(full_output=True)
        require(not state.is_error, "get_window_state failed")
        tree = smoke.tree(state)
        row["tree_bytes"].append(len(tree.encode()))
        match = smoke.find_row(tree, smoke.ENTRY, expected) is not None
    else:
        for _ in range(5):
            h.until(driver.quiet, "no quiet interval")
            reply = driver.worker.call(client.TREE, client.words(1048576), budget=5000)
            row["tree_bytes"].append(len(reply.data))
            if reply.status != -3:
                break
        require(reply.status == 1, f"TREE {h.STATUS.get(reply.status)}")
        driver.generation = reply.generation
        nodes = [n for n in json.loads(reply.data) if n["role"] == "textbox"]
        candidates = [n for n in nodes if (n.get("value") == expected if browser else
                      n.get("value", "").split("\n")[0] == expected)]
        match = len(candidates) == 1
        if not browser:
            node = h.unique(candidates, "editor")
            driver.pre = client.condition("focused-textbox", node["name"], node["value"])
    row["tree_match"].append(match)


def screen(row, expected):
    def check():
        image = grab()
        try:
            row["last"] = inspect(image)
        except ValueError:
            row["last"] = None
        if row["last"] == expected:
            return image
    return web.observe(check, 10, "pixel mismatch")


def send(driver, key, before, after):
    if not driver.worker:
        return driver.key(key, None)
    if before is None:
        pre, post = driver.pre, client.condition("window-title", after)
    else:
        pre = client.condition("focused-textbox", "Reference", before)
        post = client.condition("focused-textbox", "Reference", after)
    require(pre != post, "already satisfied postcondition")
    command = client.step(driver.generation, 6, pre, post, value=key)
    h.receipt(driver.worker.run(command, budget=20000))


def act(row, driver, key, value, goal, browser, audit):
    # The diagnostic changes only observation order and quiet interval.
    # No action is attempted twice, including on stale receipts.
    if row.get("diagnostic"):
        audit()
        def settled():
            current = driver.worker.wait()
            require(current.status == 1, "generation unavailable")
            event = driver.worker.wait(current.generation, budget=800)
            require(event.status in (-6, 1), "wait failed")
            return event.status == -6
        measured(row, "settle", web.observe, settled, 20, "no quiet interval")
    measured(row, "read", read, row, driver, value, browser)
    if not row.get("diagnostic"):
        audit()
    measured(row, key, send, driver, key, value if browser else None, goal)


def browser_task(row, driver, pid, title):
    seed = row["seed"]
    before = "A"+seed
    previous = ["first", "intact", "closed"]
    for key, value, goal, modal in [("End", "Z"+seed, before, "closed"), *web.actions(before)]:
        def audit():
            require(inspect(grab()) == previous and active(pid) == title, "focus changed")
        act(row, driver, key, value, goal, True, audit)
        previous = ["initial" if key == "End" else "edited", "intact", modal]
        frame = measured(row, "audit", screen, row, previous)
        row["audits"].append(key)
        if key == "y":
            proof = frame
    return proof


def disk(seed):
    original = document("A"+seed).encode()
    home = Path.home()
    target = (home / ("A"+seed+".txt")).read_bytes()
    decoy = (home / ("B"+seed+".txt")).read_bytes()
    return [{original: "clean", b"x"+original: "edited"}.get(target, "other"),
            decoy == document("B"+seed).encode()]


def editor_focus(pid, expected):
    found = []
    for win in h.windows(pid):
        for node in h.descendants(win):
            node.clear_cache()
            if h.focused(node) and node.get_state_set().contains(Atspi.StateType.EDITABLE):
                found.append(node.get_text(0, len(expected)+1).rstrip("\n"))
    return found == [expected]


def editor_task(row, driver, pid, title):
    seed = row["seed"]
    prefix = "A"+seed
    dirty = "● " + title
    for key, value, current, goal in [("x", prefix, title, dirty),
                                      ("Control+s", "x"+prefix, dirty, title)]:
        if key != "x":
            measured(row, "rebind", driver.bind, pid, current)
        def audit():
            require(disk(seed) == ["clean", True], "disk changed")
            require(editor_focus(pid, value) and active(pid) == current, "focus changed")
        act(row, driver, key, value, goal, False, audit)
        web.observe(lambda: active(pid) == goal, 10, "title mismatch")
        require(editor_focus(pid, "x"+prefix), "edit mismatch")
        expected = "clean" if key == "x" else "edited"
        require(disk(seed) == [expected, True], "file mismatch")
        row["audits"].append(key)
    return grab()


def execute(row):
    browser = row["app"] == "firefox"
    seed = row["seed"]
    with ExitStack() as stack:
        log = stack.enter_context((Path.home() / "log").open("w"))
        driver = measured(row, "startup", h.Driver, stack, row, log)
        complete = False

        def snapshot():
            if complete:
                return
            try:
                frame = grab()
                frame.save(Path.home() / "proof.png")
                if browser:
                    row["after_failure"] = inspect(frame)
                else:
                    row["disk"] = disk(seed)
            except Exception:
                row["postmortem_failed"] = True

        pid, title = measured(row, "launch", launch, stack, log, row)
        stack.callback(snapshot)
        if browser:
            measured(row, "initial", screen, row, ["first", "intact", "closed"])
        else:
            measured(row, "initial", web.observe, lambda: editor_focus(pid, "A"+seed),
                     90, "editor not ready")
        ticks, row["rss_start_kib"] = sample(driver.procs)
        start = monotonic_ns()
        try:
            measured(row, "bind", driver.bind, pid, title)
            task = browser_task if browser else editor_task
            proof = task(row, driver, pid, title)
        finally:
            row["workflow_us"] = (monotonic_ns()-start)//1000
            end, row["rss_end_kib"] = sample(driver.procs)
            row["driver_cpu_ms"] = round((end-ticks)*1000/os.sysconf("SC_CLK_TCK"))
            if not browser:
                row["disk"] = disk(seed)
        complete = True
        proof.save(Path.home() / "proof.png")


if __name__ == "__main__":
    if not (os.getuid() == 65534 and Path.cwd() == Path("/work")
            and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("DISPLAY", "").startswith(":")
            and "rdinit=/bin/sh" in Path("/proc/cmdline").read_text()):
        raise SystemExit("use run.sh")
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    from PIL import ImageGrab
    import holdout as h
    import smoke
    import client
    from suite import require, sample, stop
    from holdout import measured
    h.Atspi = Atspi
    h.Worker, h.CLOSE = client.Worker, client.CLOSE
    h.require, h.stop, h.smoke = require, stop, smoke
    arm, app, seed = sys.argv[1:]
    row = dict(arm=arm, app=app, seed=seed, passed=False, audits=[], steps_us=[], tree_match=[], tree_bytes=[])
    if os.environ.get("DIAGNOSTIC") == "1":
        if arm != "mako":
            raise SystemExit("worker diagnostic only")
        row["diagnostic"] = True
    started = monotonic_ns()
    try:
        execute(row)
        row["passed"] = True
    except Exception as exc:
        message = str(exc)
        if re.fullmatch(r"(bind|TREE) (unmet|unknown|unsupported|stale|timeout|refused)|"
                        r"RUN [a-z]+, cause [a-z]+, verified [01]|"
                        r"(editor|window): [0-9]+ matches|focus changed|disk changed|"
                        r"get_window_state failed|no quiet interval|pixel mismatch|"
                        r"editor not ready|title mismatch|edit mismatch|file mismatch|"
                        r"app exited|window unavailable", message):
            row["failure"] = message
        elif message.startswith("press_key failed:"):
            row["failure"] = "press_key failed"
        else:
            row["failure"] = type(exc).__name__
    row["total_us"] = (monotonic_ns()-started)//1000
    print(json.dumps(row), flush=True)
