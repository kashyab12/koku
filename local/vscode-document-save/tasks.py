import json, os, subprocess, time
from pathlib import Path
import gi
gi.require_version('Atspi','2.0')
from gi.repository import Atspi, GLib
from verify import name as target_name, original, dirty, page, digest, expected

home = Path.home()
profile = os.environ['PROFILE']
row = dict(profile=profile, state='not requested')
paths = [home / side / target_name for side in 'AB']
def code():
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
    for side in "AB":
        (home / side).mkdir()
    ext = home / "extensions" / "fixture.twin-1.0.0"
    ext.mkdir(parents=True)
    (ext / "package.json").write_text(json.dumps(dict(
        name="twin", publisher="fixture", version="1.0.0", engines={"vscode": "^1.90.0"},
        capabilities={"untrustedWorkspaces":{"supported":True}}, activationEvents=["*"], main="./controller.js")))
    for script in ["controller.js","permit.js","observer.js"]:
        (ext/script).write_bytes(Path(script).read_bytes())
    for i,path in enumerate(paths):
        path.write_bytes(original[i])
        (home/("expected"+"AB"[i])).write_bytes(dirty[i])
    return ["./VSCode-linux-arm64/code", "--extensions-dir=" + str(ext.parent), "--skip-welcome",
            "--skip-release-notes", "--disable-gpu", "--force-renderer-accessibility",
            "--user-data-dir=" + str(user.parent), "--password-store=basic",
            str(home / "A" / target_name)]


def focused(root):
    root.clear_cache()
    for i in range(root.get_child_count()):
        node = root.get_child_at_index(i)
        node.clear_cache()
        state = node.get_state_set()
        if state.contains(Atspi.StateType.SHOWING):
            if state.contains(Atspi.StateType.FOCUSED):
                yield node
            yield from focused(node)


def inspect(pid):
    desktop = Atspi.get_desktop(0)
    desktop.clear_cache()
    for index in range(desktop.get_child_count()):
        app = desktop.get_child_at_index(index)
        if app.get_process_id() == pid:
            nodes = list(focused(app))
            if len(nodes) == 1 and nodes[0].get_name() == target_name:
                data = nodes[0].get_text(0,-1).encode()
                if data == page:
                    return [len(data),digest(data)]


def observe(read, seconds):
    end = time.monotonic()+seconds
    while time.monotonic() < end:
        try:
            value = read()
            if value:
                return value
        except (AttributeError,GLib.Error) as e:
            row.setdefault('errors',[]).append(type(e).__name__)
        time.sleep(.1)
    raise TimeoutError


def sample(phase):
    path = home/phase
    observe(lambda: path.exists() or (home/'after').exists(), 150)
    if not path.exists():
        raise RuntimeError('early end')
    info = row[phase] = json.loads(path.read_text())
    files = [p.read_bytes() for p in paths]
    disk = [dirty[0],original[1]] if profile == 'control' and phase == 'after' else original
    info.update(hashes=list(map(digest,files)), equal=[x == y for x,y in zip(files,disk)])
    if phase == 'after':
        row['state'] = info.get('state','unknown')
    if files != disk or any(info[k] != val for k,val in expected(profile,phase).items()):
        raise ValueError(phase)


def run():
    with (home/'log').open('w') as log:
        proc = subprocess.Popen(code(),stdout=log,stderr=log)
        try:
            sample('ready')
            row['pageA'] = observe(lambda: inspect(proc.pid),30)
            (home/'decision').write_text('save generated A once')
            sample('before')
            row['pageAtCommit'] = observe(lambda: inspect(proc.pid),30)
            row['state'] = 'unknown'
            (home/'commit').touch()
            sample('after')
        finally:
            if 'after' not in row and (home/'after').exists():
                row['terminal'] = json.loads((home/'after').read_text())
            subprocess.run(['scrot',str(home/'proof.png')],check=False)
            proc.terminate()


try:
    run()
except Exception as exc:
    row['failure'] = type(exc).__name__
print(json.dumps(row,separators=(',',':')))
