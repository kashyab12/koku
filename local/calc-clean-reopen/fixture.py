from pathlib import Path
from hashlib import sha256
from dataclasses import replace
from launcher import launch, home, path, model, sp, key, until, child, check
from audit import record
from lifecycle import shutdown
from binding import foreground
import json

original = path.read_bytes()
other = home/'sibling.ods'
other.write_bytes(original)
guard = launch(other)
baseline = model.model(guard,True)
target = launch(path)

def verify(b):
    check(b.url==path.as_uri() and guard.url==other.as_uri(),'wrong target')
    check(b.pid!=guard.pid and b.xid!=guard.xid and b.pipe!=guard.pipe,'distinct')
    guard.verify(False)
    b.verify(True)
    m = b.handles[0]
    check(m.hasLocation() and m.getLocation()==b.url and not m.isReadonly(),'writable')

def binding(b):
    verify(b)
    print('BOUND pid xid inode uid',b.pid,b.xid,b.inode,b.handles[-2],
          'guard',guard.pid,guard.xid,guard.inode,guard.handles[-2])
    return child(b.win,0,1,0,1,0,4).path

def disk(expected):
    a,b = path.read_bytes(),other.read_bytes()
    check(a==expected and b==original and not path.samefile(other),'disk drift')
    return record(a,b)

def gate(phase,doc,data,reason=None):
    print('GATE',phase,doc,reason or 'pass')
    print(data,end='')
    p = sp.run(['./gate',phase,doc],input=data,text=True,capture_output=True,timeout=5)
    print(p.stdout+p.stderr,end='')
    if reason:
        check(p.returncode==1 and p.stderr=='refused '+reason+'\n','control '+reason)
    else:
        check(p.returncode==0 and not p.stderr,'gate '+phase)

def pair(b,doc,phase,expected):
    verify(b)
    samples = ['READ\tsample\t'+model.sample(b,guard) for _ in range(2)]
    print('HASH',sha256(expected).hexdigest(),sha256(original).hexdigest())
    data = '\n'.join([*samples,disk(expected),''])
    gate(phase,doc,data)
    verify(b)
    return data

def picture(name):
    sp.run(['scrot',str(home/(name+'.png'))],check=True)

def address():
    return child(target.win,0,1,0,1,2,*([0]*8)).get_text(0,-1)

def finish(b,file,expected):
    events=[]
    try:
        shutdown(b,file,True,events)
    finally:
        print('LIFE',json.dumps(events))
    disk(expected)
    if b is not guard:
        print('EXIT',b.pid,sha256(expected).hexdigest())

def close(b,expected):
    verify(b)
    finish(b,path,expected)
    until(lambda: foreground()==guard.xid)
    check(model.model(guard,True)==baseline,'guard drift')
    print('SIBLING',guard.pid,sha256(other.read_bytes()).hexdigest())

doc = binding(target)
pair(target,doc,'idle',original)
key('7')
until(lambda: child(target.win,0,1,0,1,0,4).get_child_count()==2)
pending = pair(target,doc,'pending',original)
picture('pending')
gate('commit',doc,pending,'editor')
key('Tab')
until(lambda: address()=='B1')
committed = pair(target,doc,'commit',original)
picture('commit')
for name,bad in [('sibling',guard),('url',replace(target,url=guard.url)),
                 ('handles',replace(target,handles=guard.handles)),
                 ('inode',replace(target,inode=guard.inode)),
                 ('xid',replace(target,xid=guard.xid))]:
    try:
        verify(bad)
    except ValueError as e:
        print('REFUSED',name,str(e))
    else:
        raise RuntimeError('accepted '+name)
for bad in ['8=A1*2','14=A1+7']:
    check(committed.count('14=A1*2')==4,'mutation')
    gate('commit',doc,committed.replace('14=A1*2',bad),'model')
key('Right')
until(lambda: address()=='C1')
away = pair(target,doc,'away',original)
gate('commit',doc,away,'selection')
key('Left')
until(lambda: address()=='B1')
pair(target,doc,'commit',original)
disk(original)
verify(target)
print('STORE begin',target.pid)
target.handles[0].store()
print('STORE returned')
saved = path.read_bytes()
check(saved!=original,'unchanged')
stored = pair(target,doc,'stored',saved)
prefix,xml = stored.rsplit('XML\t',1)
check(xml.count('14=A1*2')==1,'disk mutation')
gate('stored',doc,prefix+'XML\t'+xml.replace('14=A1*2','8=A1*2'),'disk')
close(target,saved)
fresh = launch(path)
check(fresh.pid!=target.pid and fresh.pipe!=target.pipe and fresh.inode!=target.inode
      and fresh.url==target.url,'fresh')
pair(fresh,binding(fresh),'reopen',saved)
picture('reopen')
close(fresh,saved)
finish(guard,other,saved)
print('PASS')
