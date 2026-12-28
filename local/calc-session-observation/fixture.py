import subprocess as sp, time, ctypes as c, os, gi
from pathlib import Path
from book import generate
from zipfile import ZipFile
from io import BytesIO
gi.require_version('Atspi','2.0')
from gi.repository import Atspi as A
assert Path("/.dockerenv").exists() and os.getuid()==65534 and os.listdir("/sys/class/net")==["lo"] and Path.cwd()==Path("/work")
home=Path.home()
path=home/'order.ods'
with ZipFile(BytesIO(generate('double','N123abc'))) as src, ZipFile(path,'w') as out:
 for name in src.namelist():
    b=src.read(name)
    if name=='content.xml':
        table=b[b.index(b'<table:table '):b.index(b'</office:spreadsheet>')]
        b=b.replace(b'</office:spreadsheet>',table.replace(b'Order',b'Other')+b'</office:spreadsheet>')
    out.writestr(name,b)
desktop=A.get_desktop(0)
app=sp.Popen(['libreoffice','--calc','--nologo','--norestore','--nofirststartwizard','-env:UserInstallation='+(home/'profile').as_uri(),str(path)])

x=c.CDLL('libX11.so.6')
t=c.CDLL('libXtst.so.6')
x.XOpenDisplay.restype=c.c_void_p
d=c.c_void_p(x.XOpenDisplay(None))
def key(*names):
 keys=[x.XKeysymToKeycode(d,x.XStringToKeysym(n.encode())) for n in names]
 assert all(keys)
 for k in keys: t.XTestFakeKeyEvent(d,k,1,0)
 for k in reversed(keys): t.XTestFakeKeyEvent(d,k,0,0)
 x.XSync(d,0)

def child(n,*ii):
 for i in ii:
    n.clear_cache()
    n=n.get_child_at_index(i)
 return n
# Fixture readiness barriers only. No sampled data is handed to the observers.
def until(condition):
 end=time.monotonic()+5
 while time.monotonic()<end:
    try:
        if condition(): return
    except Exception as exc:
        error=str(exc)
 raise RuntimeError('setup barrier '+locals().get('error','unmet'))
def panel():
 return child(desktop,0,0,0,1,0,1)
def doc():
 return child(panel(),0,4)
def address():
 return child(panel(),2,*([0]*8)).get_text(0,-1)
def mapped():
 active=sp.check_output(["xprop","-root","_NET_ACTIVE_WINDOW"],text=True).split()[-1]
 return active.startswith("0x") and active!="0x0" and "order.ods - LibreOffice Calc" in sp.check_output(["xprop","-id",active,"WM_NAME"],text=True)
until(mapped)
until(lambda: child(desktop,0,0).get_name()=='order.ods - LibreOffice Calc' and
      child(doc(),0).get_state_set().contains(A.StateType.FOCUSED))
pid=str(child(desktop,0,0).get_process_id())
for n in [] if os.getenv("COLD") else [child(desktop,0,0,0,1,0),child(desktop,0,0,0,1,0,1,2,0,0,0,0,0)]:
 up=n.get_parent()
 print("BRIDGE",up.path,up.get_role_name(),up.get_child_count(),n.path)
 child(up,0)
def launch():
 return sp.Popen(['./observe',pid],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
bound=None
arms=['session','fresh']
if os.getenv("ONLY"): arms=[os.environ["ONLY"]]
if os.getenv('REVERSE'): arms.reverse()
def start(arm,a,sheet,fault,uri):
 global bound
 if arm=='session':
    if bound is None: bound=launch()
    p=bound
 else: p=launch()
 p.stdin.write('\t'.join([sheet,a,fault,uri])+'\n')
 p.stdin.flush()
 return p
def finish(arm,name,p):
 line=p.stdout.readline().strip()
 assert line
 print('TEST',arm,name,line)
 if arm=='fresh':
    p.stdin.close()
    assert p.wait()==(0 if line.startswith('OK ') else 2)
def probe(name,a='A1',sheet='Order',fault='none',uri=path.as_uri()):
 for arm in arms:
    finish(arm,name,start(arm,a,sheet,fault,uri))
def capture(name):
 sp.run(['scrot',str(home/(name+'.png'))],check=True)
def state(name,*args):
 probe(name,*args)
 capture(name)
state('idle','A1')
probe('same')
for i,a in enumerate(['A0','A01','a1','XFE1','A1048577','A4','','A1:B2','A1 ']):
 probe('invalid'+str(i),a)
probe('no-sheet',sheet='')
for f in ['defunct','duplicate','stale','missing','replacement','mismatch']:
 probe(f,fault=f)
probe('wrong-uri',uri=(home/'another.ods').as_uri())
key('7')
until(lambda: doc().get_child_count()==2)
state('editing','A1')
key('Tab')
until(lambda: address()=='B1')
state('commit','B1')
key('Right')
until(lambda: address()=='C1')
state('first','C1')
pending=[]
for arm in arms:
 p=start(arm,'C1','Order','change',path.as_uri())
 line=p.stdout.readline().strip()
 assert line=='READY',line
 pending.append((arm,p))
key('Down')
until(lambda: address()=='C2')
for arm,p in pending:
 p.stdin.write('!\n')
 p.stdin.flush()
for arm,p in pending: finish(arm,'interleave',p)
probe('wrong-row','C1')
state('second','C2')
key('Shift_L','Left')
until(lambda: address()=='B2:C2')
probe('range','C2')
key('Control_L','Home')
until(lambda: address()=='A1')
state('home','A1')
key('Control_L','Next')
until(lambda: child(doc(),0).get_name()=='Sheet Other')
probe('wrong-sheet')
state('other','A1','Other')
key('Control_L','o')
until(lambda: child(desktop,0).get_child_count()>1 and not child(desktop,0,0).get_state_set().contains(A.StateType.ACTIVE))
capture('dialog')
probe('dialog','A1','Other')
if bound:
 bound.stdin.close()
 assert bound.wait()==2
