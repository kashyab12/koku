"""Reuse the pinned chooser harness, with the same independent observer."""
from pathlib import Path
import os
import sys

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("disconnected fixture only")
sys.path.insert(0, "local/chooser-cost")
import flows
from client import condition
from targeted import checked_step

task = sys.argv.pop()
if sys.argv[1] == "graph":
    os.environ["MD_LINUX_GRAPH"] = "1"
else:
    os.environ.pop("MD_LINUX_GRAPH", None)


def editor(driver, pid, window):
    clean = window.get_name()
    before = ""
    for ch in "abcd":
        after = before + ch

        def send():
            if driver.worker:
                effect = condition("window-title", "*" + clean) if not before else condition("textbox", "", after)
                checked_step(driver.worker, condition("textbox", "", before), effect, key=ch)
            else:
                driver.call("press_key", delivery_mode="foreground", key=ch, modifiers=[],
                            window_id=driver.session.window_id)

        flows.measured(driver.row, ch, send)
        flows.until(lambda: flows.editor_text(window) == after, "text mismatch")
        if not before:
            flows.until(lambda: window.get_name() == "*" + clean, "dirty title")
            flows.measured(driver.row, "rebind", lambda: driver.bind(pid, "*" + clean))
        driver.row["effects"].append(after)
        before = after


if task == "editor":
    flows.dialog = editor
source = Path("local/chooser-cost/trial.py").read_text()
source = source.replace('chooser=arm == "fresh"', 'chooser=arm in ("fresh", "graph")')
source = source.replace('row["arm"] = arm', 'row["arm"] = arm\nrow["task"] = task')
if task == "editor":
    source = source.replace('["opened", "closed"] * cycles', '["a", "ab", "abc", "abcd"]')
exec(compile(source, "chooser-trial", "exec"))
