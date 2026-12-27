"""Negative control for the cooperating fixture only. No action requests."""
import subprocess
from pathlib import Path
from unittest.mock import patch

from Xlib import X, Xatom, display
from client import TREE, Worker, words
from probe import observe, pyatspi


def check(proc):
    xid, marker = proc.stdout.readline().split()
    xid = int(xid)
    x = display.Display()
    windows, frames = observe(x, pyatspi.Registry.getDesktop(0), proc, 2)
    target, = (w for w in windows if w.id == xid)
    frame, = (w for w in frames if w.get_description() == marker)
    atom = x.intern_atom("_MAKO_CU_LIFETIME_V1")
    birth = int(Path(f"/proc/{proc.pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    tag = (5 << 32) | 7
    proof = f"{proc.pid}/{xid}/{birth}/{tag}/{frame.app.bus_name}|{frame.path}"
    target.change_property(atom, Xatom.CARDINAL, 32, [7, 5])
    observer = display.Display()
    watched = observer.create_resource_object("window", xid)
    x.sync()
    watched.change_attributes(event_mask=X.PropertyChangeMask | X.StructureNotifyMask)
    assert list(watched.get_full_property(atom, Xatom.CARDINAL).value) == [7, 5]
    with patch.dict("os.environ", MD_FIXTURE_GRANT=proof), \
            Worker(Path("out/worker"), Path("out/md_fixture_only.so")) as worker:
        assert worker.bind_exact(proc.pid, "Mako fixture", xid, birth, tag).status == 1
        assert worker.call(TREE, words(65536)).status == 1
        target.delete_property(atom)
        assert target.get_full_property(atom, Xatom.CARDINAL) is None
        target.change_property(atom, Xatom.CARDINAL, 32, [7, 5])
        x.sync()
        assert list(watched.get_full_property(atom, Xatom.CARDINAL).value) == [7, 5]
        changes = []
        while observer.pending_events():
            event = observer.next_event()
            if event.type == X.PropertyNotify and event.window.id == xid and event.atom == atom:
                changes.append(event.state)
        assert changes == [X.PropertyDelete, X.PropertyNewValue]
        print("PASS independent subscriber saw delete and restore before final read")
        tree = worker.call(TREE, words(65536))
        assert tree.status == -3 and not tree.data and not tree.used, tree.status
        assert worker.wait().status == -5
        print("PASS worker permanently refused tree after transient marker removal")
    with patch.dict("os.environ", MD_FIXTURE_GRANT=proof):
        with Worker(Path("out/worker"), Path("out/md_fixture_only.so")) as worker:
            assert worker.bind_exact(proc.pid, "Mako fixture", xid, birth, tag).status == 1
            target.change_property(x.intern_atom("_FIXTURE_OTHER"), Xatom.CARDINAL, 32, [1])
            other, = (w for w in windows if w.id != xid)
            other.change_property(atom, Xatom.CARDINAL, 32, [7, 5])
            x.sync()
            assert worker.call(TREE, words(65536)).status == 1
            target.change_property(atom, Xatom.CARDINAL, 32, [7, 5])
            x.sync()
            tree = worker.call(TREE, words(65536))
            assert tree.status == -3 and not tree.data and not tree.used, tree.status
            print("PASS worker ignored unrelated atom and XID, refused identical rewrite")
        subprocess.run(["out/direct", str(proc.pid), str(xid), str(birth), str(tag)], check=True)
    observer.close()
    x.close()
    proc.stdin.write("?")
    proc.stdin.flush()
    assert proc.stdout.readline().split()[0] == "0"


with subprocess.Popen(["out/fixture", "normal"], stdin=subprocess.PIPE,
                      stdout=subprocess.PIPE, text=True) as child:
    try:
        check(child)
    finally:
        child.terminate()
