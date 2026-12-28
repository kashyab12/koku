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
time.sleep(2)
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
 time.sleep(.25)
def child(n,*ii):
 for i in ii:
    n.clear_cache()
    n=n.get_child_at_index(i)
 return n
pid=str(child(desktop,0,0).get_process_id())
def cmd(a='A1',sheet='Order',fault='none',uri=path.as_uri()):
 return ['./observe',pid,uri,'Sheet '+sheet,a,fault]

def probe(name,*args,**kw):
 r=sp.run(cmd(*args,**kw),capture_output=True,text=True)
 print('TEST',name,r.returncode,r.stdout.strip(),r.stderr.strip())

# Separate diagnostic, never passed to the observer. Descendants of
# the defunct panel are recorded only to demonstrate the hazard.
def state(name,a,sheet='Order'):
 probe(name,a,sheet)
 sp.run(['scrot',str(home/(name+'.png'))],check=True)
 panel=child(desktop,0,0,0,1,0,1)
 doc=child(panel,0,4)
 bar=child(panel,2)
 line=child(bar,7,*([0]*10))
 for n in [doc,child(doc,0),*([child(doc,1),child(doc,1,0)] if doc.get_child_count()==2 else []),
           child(bar,4),child(bar,5),child(bar,6),line,child(line,0)]:
    n.clear_cache()
    print('TRACE',name,n.path.split('/')[-1],n.get_role_name(),n.get_name(),
          ','.join(i.value_nick for i in n.get_state_set().get_states()),
          n.get_text(0,-1) if n.get_role_name()=='paragraph' else '-')

# Establish the two GTK bridge objects before the measured observations.
for n in [] if os.getenv("COLD") else [child(desktop,0,0,0,1,0),child(desktop,0,0,0,1,0,1,2,0,0,0,0,0)]:
 up=n.get_parent()
 print("BRIDGE",up.path,up.get_role_name(),up.get_child_count(),child(up,0).path,n.path)
state('idle','A1')
for i,a in enumerate(['A0','A01','a1','XFE1','A1048577','A4','','A1:B2','A1 ']):
 probe('invalid'+str(i),a)
for f in ['defunct','duplicate','stale','missing']:
 probe(f,fault=f)
probe('wrong-uri',uri=(home/'another.ods').as_uri())
key('7')
state('editing','A1')
key('Tab')
state('commit','B1')
key('Right')
state('first','C1')
p=sp.Popen(cmd('C1',fault='change'),stdin=sp.PIPE,stdout=sp.PIPE,text=True)
assert p.stdout.readline().strip()=='READY'
key('Down')
result=p.communicate('!')[0]
print('TEST interleave',p.returncode,result.strip())
probe('wrong-row','C1')
state('second','C2')
key('Shift_L','Left')
probe('range','C2')
key('Control_L','Home')
state('home','A1')
key('Control_L','Next')
probe('wrong-sheet')
state('other','A1','Other')
key('Control_L','o')
sp.run(['scrot',str(home/'dialog.png')],check=True)
probe('dialog','A1','Other')
