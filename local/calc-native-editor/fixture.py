import secrets
from setup import home, path, key, until, A, sp
from binding import bind, foreground
from dataclasses import replace
from compare import check, one
import office_read as o
import model

# Python tree traversal is only for setup barriers and binding.
def child(n,*indices):
    for i in indices:
        n.clear_cache()
        n=n.get_child_at_index(i)
    return n

def focused(n):
    n.clear_cache()
    return n.get_state_set().contains(A.StateType.FOCUSED)



o.Atspi, o.S = A, A.StateType
desktop = A.get_desktop(0)

def launch(file):
    pipe = "calc" + secrets.token_hex(16)
    proc = sp.Popen(["libreoffice", "--calc", "--nologo", "--norestore",
                     "--nofirststartwizard", "-env:UserInstallation=" + (home/file.stem).as_uri(),
                     "--accept=pipe,name=" + pipe + ";urp;StarOffice.ComponentContext", str(file)],
                    start_new_session=True)
    title = file.name + " - LibreOffice Calc"
    def ready():
        xid = foreground()
        return xid and title in sp.check_output(["xprop", "-id", hex(xid), "WM_NAME"], text=True)
    until(ready)
    def window():
        return one(w for a in o.children(desktop) for w in o.children(a) if w.get_name()==title)
    until(lambda: focused(child(window(),0,1,0,1,0,4,0)))
    return bind(proc, window(), file, pipe)

other = home/'sibling.ods'
original = path.read_bytes()
other.write_bytes(original)
guard = launch(other)
target = launch(path)
check(guard.pid != target.pid and guard.xid != target.xid, "distinct")
guard.verify(False)
def doc():
    return child(target.win,0,1,0,1,0,4)
def address():
    return child(target.win,0,1,0,1,2,*([0]*8)).get_text(0,-1)
def stage(name):
    for _ in range(2):
        emit(name)
    if name in ('editing','commit'):
        sp.run(['scrot',str(home/(name+'.png'))],check=True)

def emit(name):
    print('READ',name,model.sample(target,guard),sep='\t')

for bad in (replace(target,url=guard.url),replace(target,reader=guard.reader),
            replace(target,inode=guard.inode),replace(target,xid=guard.xid),replace(target,uid="wrong")):
    try:
        bad.verify(True)
    except ValueError:
        continue
    raise RuntimeError('accepted wrong binding')
print('BOUND',target.pid,target.xid,target.uid,guard.pid,guard.xid,guard.uid)
print('REFUSED url reader inode xid uid')
model.controls(target, guard)
stage('idle')
key('7')
until(lambda: doc().get_child_count()==2)
stage('editing')
key('Tab')
until(lambda: address()=='B1')
stage('commit')
key('Right')
until(lambda: address()=='C1')
stage('first')
emit('stale')
key('Down')
until(lambda: address()=='C2')
emit('stale')
stage('second')
key('Shift_L','Left')
until(lambda: address()=='B2:C2')
stage('range')
key('Control_L','Home')
until(lambda: address()=='A1')
stage('home')
key('Control_L','Next')
until(lambda: child(doc(),0).get_name()=='Sheet Other')
stage('other')
check(other.read_bytes()==original==path.read_bytes(), 'disk drift')
print('DISK unchanged')
for b in (target,guard):
    b.reader.stdin.close()
    check(b.reader.wait(timeout=10)==0, 'observer exit')
