import json, os, subprocess, time
from pathlib import Path
import gi
gi.require_version('Atspi','2.0')
from gi.repository import Atspi, GLib
from verify import name as target_name, original, page, digest, profiles, images, grant, check, trace_check

home = Path.home()
profile = os.environ['PROFILE']
row = dict(profile=profile)
paths = [home / side / target_name for side in 'AB']
def code(fresh=False):
    user = home / ("fresh/User" if fresh else "profile/User")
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
    if fresh: return launch(user,home / "extensions")
    for side in "AB":
        (home / side).mkdir()
    ext = home / "extensions" / "fixture.twin-1.0.0"
    ext.mkdir(parents=True)
    (ext / "package.json").write_text(json.dumps(dict(
        name="twin", publisher="fixture", version="1.0.0", engines={"vscode": "^1.90.0"},
        capabilities={"untrustedWorkspaces":{"supported":True}}, activationEvents=["*"], main="./controller.js")))
    for script in ["controller.js","permit.js","observer.js","readback.js"]:
        (ext/script).write_bytes(Path(script).read_bytes())
    for i,path in enumerate(paths):
        path.write_bytes(original[i])
    return launch(user,ext.parent)

def launch(user,extensions):
    return ["./VSCode-linux-arm64/code", "--extensions-dir=" + str(extensions), "--skip-welcome",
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


import client, secrets
session = row['session'] = secrets.token_hex(16)
row['steps'] = []
ticket = row['readTicket'] = dict(id=secrets.token_hex(16),session=session,op='read-on-refusal',
                                target='A/'+target_name,sibling='B/'+target_name)

def readback():
    result = row['stop'] = json.loads((home/'stop').read_text())
    assert result['id']==ticket['id']
    hist = profiles[profile][:len(row['steps'])-1]
    data = [(home/('stop'+str(i))).read_bytes() for i in range(4)]
    result['samples'] = [[len(b),digest(b),b==want] for b,want in zip(data,images(hist))]
    result['diskAgain'] = [p.read_bytes()==b for p,b in zip(paths,data[2:])]



def put(name,value):
    (home/'temp').write_text(json.dumps(value))
    (home/'temp').rename(home/name)


def sample(name,hist,fresh=False):
    path = home/name
    observe(lambda: path.exists() or (home/'failure').exists(),250)
    info = row[name] = json.loads(path.read_text())
    data = [(home/(name+str(i))).read_bytes() for i in range(2)] + [p.read_bytes() for p in paths]
    info['samples'] = [[len(x),digest(x),x==y] for x,y in zip(data,images(hist,fresh))]
    check(info,hist,fresh)


def trace():
    return (home/'server').read_text().splitlines() if (home/'server').exists() else []


def run(fresh=False):
    with (home/'log').open('a') as log:
        proc = subprocess.Popen(code(fresh),stdout=log,stderr=log,
            env=dict(os.environ,SESSION=session,READBACK=json.dumps(ticket) if not fresh else "",REOPEN='yes' if fresh else 'no'))
        try:
            plan = profiles[profile]
            if fresh:
                sample('reopened',plan,True)
                return
            client.create()
            sample('ready','')
            row['page'] = observe(lambda: inspect(proc.pid),40)
            expected = {}
            for i,op in enumerate(plan,1):
                hist = plan[:i-1]
                if profile=='stale' and i==4:
                    parked = row['reserve'] = grant(hist,'S',session,secrets.token_hex(16))
                    client.register(parked)
                    expected[parked['id']] = 'approved'
                    put('reserve',parked)
                g = parked if op=='R' else grant(hist,op,session,secrets.token_hex(16))
                step = dict(grant=g)
                row['steps'].append(step)
                if op!='R':
                    client.register(g)
                    put('grant'+str(i),g)
                observe(lambda: (home/('listen'+str(i))).exists() or (home/'failure').exists(),45)
                assert not (home/'failure').exists()
                with subprocess.Popen(['/usr/bin/python3','-B','client.py',g['id'],str(i)]) as owner:
                    if op=='D':
                        observe(lambda: 'save4' in trace() or (home/'stop').exists(),40)
                        if (home/'stop').exists():
                            step['ledger'] = client.ledger()
                            owner.terminate()
                            step['exit'] = owner.wait(60)
                            raise RuntimeError('disconnect refused before invocation')
                        step['beforeKill'] = [trace(),client.ledger()[g['id']]]
                        owner.kill()
                    step['exit'] = owner.wait(60)
                step['ledger'] = client.ledger()
                expected[g['id']] = {'D':'unknown','R':'refused'}.get(op,'acknowledged')
                assert step['ledger']==expected and step['exit']==(-9 if op=='D' else 0)
                sample('after'+str(i),plan[:i])
                trace_check(trace(),plan[:i])
        finally:
            row['server'] = trace()
            if not fresh:
                if (home/'stop').exists():
                    readback()
                    row['timeline'] = row['stop']['timeline']
                else:
                    logs = sorted(home.glob('events[1-6]'))
                    row['timeline'] = json.loads(logs[-1].read_text()) if logs else []
            if (home/'failure').exists():
                row['terminal'] = json.loads((home/'failure').read_text())
            if not fresh:
                subprocess.run(['scrot',str(home/'proof.png')],check=False)
            proc.terminate()
            proc.wait(20)


try:
    run()
    if profile=='normal':
        run(True)
except Exception as exc:
    import traceback
    row['failure'] = type(exc).__name__
print(json.dumps(row,separators=(',',':')))
