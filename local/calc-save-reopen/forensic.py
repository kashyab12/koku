from hashlib import sha256
from os import environ
from reader import launch, home, path, model, sp, child, check
from audit import record

check(path.parent.as_posix()==environ['SOURCE'] and path.parent!=home,'path')
sibling = path.with_name('sibling.ods')
saved,original = path.read_bytes(),sibling.read_bytes()
check(sha256(saved).hexdigest()==environ['EXPECT'] and
      sha256(original).hexdigest()==environ['ORIGINAL'],'hash')
print('PATH',path,environ['EXPECT'],environ['ORIGINAL'])
copy = home/'copy.ods'
copy.write_bytes(original)
guard = launch(copy)
fresh = launch(path)
check(fresh.pid!=guard.pid and fresh.pipe!=guard.pipe and fresh.xid!=guard.xid,'distinct')
print('BOUND',fresh.pid,fresh.xid,fresh.inode,guard.pid,guard.xid,guard.inode)
doc = child(fresh.win,0,1,0,1,0,4).path
samples = ['READ\tsample\t'+model.sample(fresh,guard) for _ in range(2)]
data = '\n'.join([*samples,record(saved,original),''])
print('GATE', 'reopen',doc,'pass')
print(data,end='')
sp.run(['./gate','reopen',doc],input=data,text=True,check=True)
sp.run(['scrot',str(home/'reopen.png')],check=True)
fresh.verify(True)
guard.verify(False)
check(saved==path.read_bytes() and original==sibling.read_bytes()==copy.read_bytes(),'disk drift')
print('VERIFIED')
