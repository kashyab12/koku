"""Run from driver root. Only modify disposable matrix inputs."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

matrix = Path("local/desktop-matrix")
here = Path(__file__).resolve().parent


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def stage(root):
    script = (matrix / "run.sh").read_text()
    marker = 'tar -cf "$tmp/source.tar" '
    files = script.split(marker)[1].split("\ndocker exec")[0].replace("\\\n", "").replace('"$here/', str(matrix)+"/").replace('"', '')
    for name in files.split():
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(name, dest)
    def apply(data):
        subprocess.run(["patch", "-p1", "-f", "-F0", "-s"], input=data, check=True, cwd=root)

    if os.getenv("FIREFOX_PATCH"):
        data = Path(os.environ["FIREFOX_PATCH"]).read_bytes()
        if hashlib.sha256(data.replace(b"\n \n", b"\n\n")).hexdigest() != "30e08f810deac7d52ce1a7206a5bb09ad051d2edd1a10e878d2ca4fbb547626f":
            raise ValueError("wrong Firefox patch")
        apply(data)
        apply((here / "after-firefox.diff").read_bytes())
    else:
        apply((here / "editor.diff").read_bytes())
    dest = root / matrix
    shutil.copyfile(here / "observe_editor.py", dest / "observe_editor.py")
    trials = dest / "trials.sh"
    trials.write_text(replace(trials.read_text(), "for app in vscode firefox", "export MD_EDITOR_PILOT=1\n    for app in vscode"))
    session = dest / "session.sh"
    session.write_text(replace(session.read_text(), "grep '^{' /tmp/output",
                               """grep '^{' /tmp/output
sed -n '/^PROOF$/,/^PROOFEND$/p' /tmp/output >&2"""))
    tasks = dest / "tasks.py"
    s = tasks.read_text()
    s = replace(s, '    import client', '    import client\n    from observe_editor import acquire, bind')
    s = s[:s.index('    # The diagnostic')] + '''    if driver.worker:
        audit()
        measured(row, "read", acquire, row, driver, value, check)
    else:
        measured(row, "read", read, row, driver, value, browser)
        audit()
''' + s[s.index('    measured(row, key, send'):]
    s = replace(s, 'goal, browser, audit):', 'goal, browser, audit, check=None):')
    s = replace(s, '        act(row, driver, key, value, goal, False, audit)', '''        def check():
            require(disk(seed) == ["clean", True], "disk changed")
            require(active(pid) == current, "focus changed")
        act(row, driver, key, value, goal, False, audit, check)''')
    s = replace(s, 'driver.bind, pid, title', 'bind, driver, pid, title')
    s = replace(s, 'driver.bind, pid, current', 'bind, driver, pid, current')
    s = replace(s, '(bind|TREE)', '(bind|TREE|probe)')
    s = replace(s, 'from gi.repository import Atspi', 'from gi.repository import Atspi, GLib')
    s = replace(s, 'def editor_focus(pid, expected):', """class MissingChild(Exception):
    pass


def visible_children(parent):
    parent.clear_cache()
    for child in h.children(parent):
        if child is None:
            raise MissingChild
        child.clear_cache()
        if h.visible(child):
            yield child
            yield from visible_children(child)


def editor_focus(pid, expected):
    for attempt in range(3):
        try:
            return scan_focus(pid, expected)
        except (GLib.Error, MissingChild):
            row["audit_errors"] = row.get("audit_errors", 0) + 1
            if attempt == 2:
                raise


def scan_focus(pid, expected):""")
    s = replace(s, 'in h.descendants(win)', 'in visible_children(win)')
    tasks.write_text(s)
    return replace(script, marker, marker + '"$here/observe_editor.py" ')


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["pilot"]):
        raise SystemExit("optional pilot")
    with tempfile.TemporaryDirectory() as tmp:
        script = stage(Path(tmp))
        subprocess.run(["sh", "-c", script], cwd=tmp, check=True,
                       env=dict(os.environ, DIAGNOSTIC=str(int(len(sys.argv) == 2))))
