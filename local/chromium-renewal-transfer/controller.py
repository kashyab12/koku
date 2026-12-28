"""Guest-only observer. The policy receives only a barrier byte."""
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

home = Path.home()

def launch(stack, cmd, log):
    # Give the browser and controller opposite ends of two private pipes.
    read, tx = os.pipe()
    rx, write = os.pipe()
    parent, child = socket.socketpair()
    stack.enter_context(parent)
    controller = subprocess.Popen(['/usr/bin/python3', 'controller.py', 'watch',
                                   str(tx), str(rx), str(child.fileno())],
                                  pass_fds=(tx,rx,child.fileno()), stderr=log)
    child.close()
    os.close(tx)
    os.close(rx)
    stack.callback(controller.wait, timeout=5)
    stack.callback(parent.close)
    browser = subprocess.Popen(['/usr/bin/python3','controller.py','browser',
                                str(read),str(write),*cmd,'--remote-debugging-pipe'],
                               pass_fds=(read,write),stdout=log,stderr=log)
    os.close(read)
    os.close(write)
    return browser, parent

def barrier(sock, step):
    sock.sendall(step)
    if sock.recv(1) != b'.':
        raise RuntimeError('controller lost')

def watch(tx,rx,sock):
    seq = 0
    buf = b''
    def rpc(method, **params):
        nonlocal seq, buf
        seq += 1
        msg = dict(id=seq,method=method,params=params)
        if method.startswith('Runtime.'):
            msg['sessionId'] = session
        data = json.dumps(msg).encode()+b'\0'
        assert os.write(tx,data)==len(data)
        while True:
            while b'\0' not in buf:
                chunk = os.read(rx,65536)
                if not chunk:
                    raise EOFError
                buf += chunk
            packet,buf = buf.split(b'\0',1)
            reply = json.loads(packet)
            if reply.get('id')==seq:
                return reply['result']
    if sock.recv(1)!=b'1':
        return
    page, = [t for t in rpc('Target.getTargets')['targetInfos']
             if t['type']=='page' and t['url']==(home/'orders.html').as_uri()]
    session = rpc('Target.attachToTarget',targetId=page['targetId'],flatten=True)['sessionId']
    case = os.environ['CHANGE']
    change = {
        'same':'',
        'focus':'guard.focus();',
        'clone':'original.replaceWith(copy); copy.focus();',
        'duplicate':'original.after(copy);'
    }[case]
    script = """(async () => {
      const original=target, guard=document.querySelector('[name=guard]');
      const copy=original.cloneNode(true);
      const snapshot=()=>({
        focused:document.hasFocus(), connected:original.isConnected,
        active:document.activeElement===original?'original':
          document.activeElement===guard?'guard':document.activeElement===copy?'copy':'other',
        visible:[...document.querySelectorAll('section input[aria-label=Reference]')]
          .filter(n=>n.getClientRects().length && getComputedStyle(n).visibility==='visible')
          .map(n=>[n===original?'original':n===copy?'copy':'other',n.value]),
        guard:guard.value, keys:window.auditKeys
      });
      window.transferSnapshot=snapshot;
      const before=snapshot();
      CHANGE
      await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())));
      return {before,after:snapshot()};
    })()""".replace('CHANGE',change)
    for index,expression in enumerate([script,'window.transferSnapshot()']):
        if index and sock.recv(1)!=b'2':
            return
        value = rpc('Runtime.evaluate',expression=expression,awaitPromise=True,
                    returnByValue=True)['result']['value']
        (home/f'audit{index}').write_text(json.dumps(value))
        sock.sendall(b'.')

if __name__=='__main__':
    if sys.argv[1]=='browser':
        read,write = map(int,sys.argv[2:4])
        # Both descriptors are inherited, and read precedes write.
        assert read>=3 and write>read
        os.dup2(read,3)
        os.dup2(write,4)
        os.set_inheritable(3,True)
        os.set_inheritable(4,True)
        for fd in (read,write):
            if fd>4:
                os.close(fd)
        os.execv(sys.argv[4],sys.argv[4:])
    watch(int(sys.argv[2]),int(sys.argv[3]),socket.socket(fileno=int(sys.argv[4])))
