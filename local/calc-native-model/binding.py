from dataclasses import dataclass, replace
import os
from pathlib import Path
import subprocess
import office_read as o
from compare import check, one

def listener(name, pid):
    # Linux OSL names the listening Unix socket by uid and accept name.
    path = f"/tmp/OSL_PIPE_{os.getuid()}_{name}"
    rows = [line.split() for line in Path("/proc/net/unix").read_text().splitlines()]
    inode = one(r[6] for r in rows if len(r) == 8 and r[7] == path and r[3] == "00010000")
    check(any(os.readlink(fd) == f"socket:[{inode}]"
              for fd in Path(f"/proc/{pid}/fd").iterdir()), "listener owner")
    return inode


def foreground():
    raw = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], text=True)
    return int(raw.split()[-1], 16)


@dataclass(frozen=True)
class Binding:
    proc: object
    win: object
    pid: int
    pipe: str
    inode: str
    url: str
    title: str
    xid: int
    reader: object
    uid: str

    def request(self, command):
        self.reader.stdin.write(command+'\n')
        self.reader.stdin.flush()
        fields = self.reader.stdout.readline().rstrip('\n').split('\t')
        check(len(fields)==(26 if command=='read' else 4), 'reader reply')
        check(fields[:3]==[self.url,self.title,str(self.xid)] and fields[3] and
              (not self.uid or fields[3]==self.uid),'reader identity')
        return fields[3:]

    def verify(self, active):
        check(self.proc.poll() is None and os.getpgid(self.pid) == self.proc.pid
              and self.win.get_process_id() == self.pid
              and listener(self.pipe, self.pid) == self.inode, "process")
        self.request("verify")
        xid = self.xid
        fields = subprocess.check_output(["xprop", "-id", hex(xid), "_NET_WM_PID", "_NET_WM_NAME"],
                                         text=True).splitlines()
        check(fields == [f"_NET_WM_PID(CARDINAL) = {self.pid}",
                         f'_NET_WM_NAME(UTF8_STRING) = "{self.title}"'], "X properties")
        matches = [w for a in o.children(o.Atspi.get_desktop(0)) for w in o.children(a)
                   if w.get_name() == self.title]
        check(one(matches) == self.win and not o.state(self.win, o.S.DEFUNCT)
              and o.state(self.win, o.S.ACTIVE) == active
              and (foreground() == xid) == active, "window")

def bind(proc, win, path, pipe):
    pid = win.get_process_id()
    check(proc.poll() is None and os.getpgid(pid) == proc.pid, "foreign process")
    inode = listener(pipe, pid)
    env = dict(os.environ, URE_BOOTSTRAP="vnd.sun.star.pathname:/usr/lib/libreoffice/program/fundamentalrc")
    reader = subprocess.Popen(['./observer',pipe], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True, env=env)
    b = Binding(proc,win,pid,pipe,inode,path.as_uri(),path.name+' - LibreOffice Calc',
                foreground(),reader,'')
    b = replace(b,uid=b.request('verify')[0])
    b.verify(True)
    return b
