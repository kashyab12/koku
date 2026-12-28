"""Reads only. Both handles come from this session's fixture launcher."""
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess

import uno
import direct
import office_read as o
from compare import check, one, compare


def singleton(enum):
    check(enum.hasMoreElements(), "missing")
    item = enum.nextElement()
    check(item is not None and not enum.hasMoreElements(), "ambiguous")
    return item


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


def identity(desk, url):
    m = singleton(desk.Components.createEnumeration())
    check(m.supportsService("com.sun.star.text.TextDocument") and m.URL == url
          and desk.CurrentComponent == m and not m.isModified(), "model")
    c = singleton(m.getControllers())
    f = c.Frame
    check(c == m.CurrentController and c.Model == m and f.Controller == c
          and desk.Frames.Count == 1 and desk.Frames.getByIndex(0) == f
          and desk.CurrentFrame == f and f.isActive(), "controller/frame")
    return m, c, f, f.ContainerWindow, m.Text, m.RuntimeUID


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
    desk: object
    handles: tuple

    def verify(self, active):
        check(self.proc.poll() is None and os.getpgid(self.pid) == self.proc.pid
              and self.win.get_process_id() == self.pid
              and listener(self.pipe, self.pid) == self.inode, "process")
        current = identity(self.desk, self.url)
        check(current == self.handles, "replacement")
        _, _, frame, window, _, _ = current
        xid = window.getWindowHandle(uno.ByteSequence(b""), 6).WindowHandle
        check(xid == self.xid > 0 and frame.Title == self.title == self.win.get_name(), "frame")
        fields = subprocess.check_output(["xprop", "-id", hex(xid), "_NET_WM_PID", "_NET_WM_NAME"],
                                         text=True).splitlines()
        check(fields == [f"_NET_WM_PID(CARDINAL) = {self.pid}",
                         f'_NET_WM_NAME(UTF8_STRING) = "{self.title}"'], "X properties")
        matches = [w for a in o.children(o.Atspi.get_desktop(0)) for w in o.children(a)
                   if w.get_name() == self.title]
        check(one(matches) == self.win and not o.state(self.win, o.S.DEFUNCT)
              and o.state(self.win, o.S.ACTIVE) == active
              and (foreground() == xid) == active, "window")

    def paragraphs(self, active):
        self.verify(active)
        _, controller, _, _, text, _ = self.handles
        cursor = controller.ViewCursor
        check(cursor.Text == text and cursor.isCollapsed(), "cursor")
        enum = text.createEnumeration()
        result = []
        while enum.hasMoreElements():
            p = enum.nextElement()
            check(len(result) < 2 and p.supportsService("com.sun.star.text.Paragraph")
                  and p.Text == text, "paragraph")
            if not result:
                check(text.compareRegionStarts(cursor, p.Start) == 0
                      and text.compareRegionStarts(p.Start, text.Start) == 0, "caret")
            result.append(p.String)
        check(result and text.compareRegionEnds(p.End, text.End) == 0, "last paragraph")
        return result


def bind(proc, win, path, pipe):
    pid = win.get_process_id()
    check(proc.poll() is None and os.getpgid(pid) == proc.pid, "foreign process")
    inode = listener(pipe, pid)
    ctx = uno.getComponentContext()
    resolver = ctx.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", ctx)
    remote = resolver.resolve("uno:pipe,name=" + pipe + ";urp;StarOffice.ComponentContext")
    desk = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
    b = Binding(proc, win, pid, pipe, inode, path.as_uri(), path.name + " - LibreOffice Writer",
                foreground(), desk, identity(desk, path.as_uri()))
    b.verify(True)
    return b


def read(b, active):
    before = b.paragraphs(active)
    first = direct.snapshot(b.win)
    b.verify(active)
    second = direct.snapshot(b.win)
    after = b.paragraphs(active)
    b.verify(active)
    parts = compare(before, first, second, after, active)
    return before, parts, [n["size"] for n in first["nodes"]]
