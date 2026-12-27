import json, os, subprocess, time
from pathlib import Path
import gi
gi.require_version('Atspi','2.0')
from gi.repository import Atspi, GLib
from verify import name as target_name, original, dirty, page, digest, expected, disk_sample, same, verdict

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
    observe(lambda: path.exists() or (home/'failure').exists(), 150)
    if not path.exists():
        raise RuntimeError('early end')
    info = row[phase] = json.loads(path.read_text())
    files = [p.read_bytes() for p in paths]
    info['disk'] = disk_sample(files)
    if phase in ('after','final'):
        return
    elif not same(info,expected(phase)):
        raise ValueError(phase)


import client, socket
from contextlib import ExitStack


def exercise():
    trace = row['relay'] = []
    def mark(event):
        trace.append([event,time.monotonic_ns()])
    def server():
        return (home/'server').read_text().splitlines() if (home/'server').exists() else []
    def heard(event):
        observe(lambda: event in server() or (home/'failure').exists(),40)
        if event not in server():
            raise RuntimeError(event)
        mark(event)
    def command(mode):
        return ['/usr/bin/python3','-B','client.py',mode]
    def receive(proc):
        value = json.loads(proc.stdout.readline())
        row.setdefault('clients',[]).append(value)
        return value
    def send(proc,text):
        proc.stdin.write(text+'\n')
        proc.stdin.flush()
    client.create()
    cancel = profile == 'cancel'
    try:
        with ExitStack() as stack:
            def channel():
                sock = stack.enter_context(socket.socket(socket.AF_UNIX))
                sock.settimeout(45)
                return sock
            listener = channel()
            listener.bind(str(home/'relay'))
            listener.listen()
            def spawn(mode):
                proc = subprocess.Popen(command(mode),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
                stack.callback(lambda: proc.poll() is None and proc.kill())
                return proc
            owner = spawn('cancel' if cancel else 'save')
            other = spawn('save')
            assert receive(owner) == receive(other) == ['ready','approved']
            send(owner,'go')
            state = 'cancelled' if cancel else 'unknown'
            assert receive(owner) == ['cancelled' if cancel else 'claimed',state]
            assert client.read() == state
            mark(state)
            send(other,'go')
            assert receive(other) == ['spent',state] and other.wait(10) == 0
            mark('spent')
            if cancel:
                (home/'cancel').touch()
                heard('revoked')
            else:
                send(owner,'send')
                peer = stack.enter_context(listener.accept()[0])
                peer.settimeout(45)
                packet = peer.recv(10,socket.MSG_WAITALL)
                assert packet == b'save-A-v2\n'
                mark('request')
                service = channel()
                service.connect(str(home/'save'))
                service.sendall(packet)
                heard('invoked')
                if profile == 'disconnect':
                    owner.kill()
                    assert owner.wait(10) == -9
                    mark('killed')
                    assert peer.recv(1) == b''
                    mark('client EOF')
                    service.shutdown(socket.SHUT_WR)
                    assert service.recv(1) == b''
                    mark('server EOF')
                    heard('closed')
                    (home/'release').touch()
                    mark('released')
                    heard('undeliverable')
                else:
                    (home/'release').touch()
                    mark('released')
                    with service.makefile('rb') as stream:
                        ack = stream.read(128)
                    assert ack == b'ack-save-A-v2\n'
                    mark('receipt')
                    peer.sendall(ack)
                    peer.shutdown(socket.SHUT_WR)
                    assert receive(owner) == ['received','acknowledged']
                    mark('received')
            row['exit'] = owner.wait(10)
            mark('exit')
            recovered = spawn('restart')
            event,state = receive(recovered)
            assert event == 'recovered' and recovered.wait(10) == 0
            row['state'] = state
            mark('restart')
            listener.setblocking(False)
            try:
                listener.accept()
            except BlockingIOError:
                mark('empty')
            else:
                raise RuntimeError('unexpected connection')
    finally:
        row['server'] = server()
        row['record'] = client.read()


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
            exercise()
            (home/'inspection').write_text('read A and B twice')
            (home/'inspection').rename(home/'inspect')
            sample('after')
            (home/'resample').touch()
            sample('final')
        finally:
            if (home/'failure').exists():
                row['terminal'] = json.loads((home/'failure').read_text())
            subprocess.run(['scrot',str(home/'proof.png')],check=False)
            proc.terminate()


try:
    run()
except Exception as exc:
    row['failure'] = [type(exc).__name__,str(exc)]
row['verdict'] = verdict(row)
print(json.dumps(row,separators=(',',':')))
