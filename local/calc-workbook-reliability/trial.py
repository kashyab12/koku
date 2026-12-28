import json, os, sys, subprocess
from contextlib import ExitStack
from pathlib import Path
from book import generate, expected

if not (Path('/.dockerenv').exists() and Path.cwd()==Path('/work') and os.getuid()==65534
        and os.listdir('/sys/class/net')==['lo'] and os.environ.get('GDK_BACKEND')=='x11'):
    raise SystemExit('private fixture required')
import gi
gi.require_version('Atspi','2.0')
from gi.repository import Atspi, GLib
import smoke, client, office as o
from holdout import unique
from suite import require, stop
S = Atspi.StateType
o.S, o.Atspi, o.GLib, o.smoke, o.require, o.stop = S, Atspi, GLib, smoke, require, stop
o.command = lambda path, profile, app: ['libreoffice','--calc','--nologo','--norestore','--nofirststartwizard','-env:UserInstallation='+profile.as_uri(),str(path)]

def walk(n):
    yield n
    if n.get_role_name()!="table":
        require(0 <= n.get_child_count() < 1000, "unexpected subtree")
        for c in o.children(n):
            if c and o.state(c,S.SHOWING):
                yield from walk(c)

from hashlib import sha256
from book import read
from holdout import receipt

home = Path.home()
path = home/'order.ods'
title = 'order.ods - LibreOffice Calc'
label, layout, arm = sys.argv[1:]
nonce = "N"+os.urandom(8).hex()
row = dict(label=label, layout=layout, arm=arm, nonce=nonce, checks=[], frames=[],
           sent=[], receipts=[], stage='setup', result='failed')
before = expected(layout, nonce)
after = expected(layout, nonce, True)
digit = after[0][0][0]
original = generate(layout, nonce)


def inspect(win, phase):
    xid = o.active(win,title)
    nodes = list(walk(win))
    doc = unique((n for n in nodes if n.get_role_name()=='document spreadsheet'),'document')
    require(doc.get_name().startswith(path.as_uri()+' - '),'URI')
    grid = unique((n for n in nodes if n.get_role_name()=='table'),'grid')
    require(grid.get_name()=='Sheet Order' and o.state(grid,S.FOCUSED),'sheet')
    require(grid.get_child_count()==2147483647 and grid.get_parent()==doc,"grid identity")
    cells = [grid.get_accessible_at(i//3,i%3) for i in range(9)]
    names = [c.get_name() for c in cells]
    require(names==[c+r for r in '123' for c in 'ABC'],'addresses')
    focus = [c.get_name() for c in cells if o.state(c,S.FOCUSED)]
    editors = [n.get_text(0,-1) for n in nodes if n.get_role_name()=='paragraph' and o.state(n,S.FOCUSED)]
    values = [c.get_text(0,-1) for c in cells]
    data = path.read_bytes()
    snap = dict(phase=phase, pid=win.get_process_id(), xid=xid, focus=focus, editors=editors,
                values=values, sha=sha256(data).hexdigest(), disk=read(data))
    row['last'] = snap
    committed = phase not in ('initial','digit')
    saved = phase in ('saved','reopened')
    require(focus==(['B1'] if committed else ['A1']), 'cell focus')
    require(editors==([digit] if phase=='digit' else []),'edit buffer')
    require(values==[v for line in (after if committed else before) for v,_ in line],'live grid')
    require(snap['disk']==(after if saved else before),'disk cells')
    require(saved or data==original,'early write')
    require(o.active(win,title)==xid,'focus changed')
    row['checks'].append(snap)
    return unique((n for n in nodes if n.get_role_name()=='push button' and n.get_name()=='Save'),'Save')


def run(stack):
    path.write_bytes(original)
    (home/'source.ods').write_bytes(original)
    log=stack.enter_context((home/'log').open('w'))
    d=o.connect(stack,log,row)
    app,win=o.launch(stack,log,path,'profile','calc')
    pid=win.get_process_id()
    row['stage']='initial'
    inspect(win,'initial')
    o.proof('initial')
    for index,(key,phase) in enumerate([(digit,'digit'),('Tab','commit'),('Control+s','saved')]):
        row['stage']='observe '+phase
        d.bind(pid,title)
        if d.worker:
            o.await_read(d.quiet,'quiet')
            frame=d.worker.call(client.FRAME,client.words(16777216),budget=5000)
            require(frame.status==1 and frame.width*frame.height*4==len(frame.data)>0,'frame')
            row['frames'].append([frame.width,frame.height,frame.generation])
        else:
            frame=d.session.read(include_screenshot=True,include_accessibility_tree=False)
            f=frame.structured
            require(not frame.is_error and f['window_id']==d.session.window_id and f['pid']==pid
                    and f['window_title']==title and f['screenshot_frame_valid'],'frame')
            row['frames'].append([f['screenshot_width'],f['screenshot_height'],f['capture_id']])
        save=inspect(win,['initial','digit','commit'][index])
        if d.worker:
            pre=client.condition('window-title',title)
            editor=client.condition('focused-paragraph','',digit)
            if index==0:
                clean=o.digest(frame,save.get_extents(Atspi.CoordType.WINDOW))
                post=editor
            elif index==1:
                pre=editor
                post=client.condition('button','Formula')
            else:
                post=client.condition('button-pixels','Save',clean)
            row['stage']='preflight '+phase
            probe=d.worker.call(client.PROBE,post,budget=5000)
            row['probe']=probe.status
            require(probe.status==0 and probe.generation==frame.generation,'post must be observably unmet')
            command=client.step(frame.generation,6,pre,post,value=key)
        row['stage']='dispatch '+phase
        row['sent'].append(key)
        if d.worker:
            receipt(d.worker.run(command,budget=5000))
        else:
            d.key(key,title)
        row['receipts'].append(key)
        row['stage']='verify '+phase
        if phase=='saved':
            o.await_read(lambda: path.read_bytes()!=original,'unchanged file')
        inspect(win,phase)
        o.proof(phase)
    row['stage']='close'
    subprocess.run(['./close-fixture',o.active(win,title)],check=True)
    require(app.wait(timeout=8)==0,'close')
    o.await_read(lambda: not Path(f'/proc/{pid}').exists(),'old PID')
    require(not (home/'.~lock.order.ods#').exists() and not (home/'fresh').exists(),'lock or profile')
    row['closed']=pid
    row['stage']='reopen'
    _,win=o.launch(stack,log,path,'fresh','calc')
    require(win.get_process_id()!=pid,'PID reused')
    inspect(win,'reopened')
    o.proof('reopened')
    require(row['checks'][-1]['sha']==row['checks'][-2]['sha'],'file changed')
    row['stage']='teardown'


try:
    Atspi.get_desktop(0)
    with ExitStack() as stack:
        try:
            run(stack)
        except Exception:
            o.proof('failure')
            raise
    row['result']='complete'
except Exception as e:
    row['error']=type(e).__name__+': '+str(e)
    if row['stage']=='preflight digit' and row.get('probe') in (-1,-2,-4) and not row['sent']:
        row['result']='unsupported'
row['final']=sha256(path.read_bytes()).hexdigest() if path.exists() else None
(home/'result.json').write_text(json.dumps(row)+'\n')
