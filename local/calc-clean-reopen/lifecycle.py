"""Only for this generated, disconnected guest."""
import os
from pathlib import Path
import time

from compare import check as require
from binding import listener


def shutdown(binding, path, active, events):
    b = binding
    socket = Path(f"/tmp/OSL_PIPE_{os.getuid()}_{b.pipe}")
    profile = Path.home()/(path.stem+b.pipe)
    lock = path.with_name(".~lock."+path.name+"#")
    pid = Path(f"/proc/{b.pid}")
    start = time.monotonic()
    event = dict(file=path.name, launcher=b.proc.pid, pid=b.pid, inode=b.inode)
    events.append(event)

    def owner():
        args = (pid/"cmdline").read_bytes().decode().split("\0")
        require(b.proc.poll() is None and os.getpgid(b.pid) == b.proc.pid
                and "-env:UserInstallation="+profile.as_uri() in args
                and "--accept=pipe,name="+b.pipe+";urp;StarOffice.ComponentContext" in args
                and socket.is_socket() and listener(b.pipe, b.pid) == b.inode, "owner")

    require(path.parent == Path.home() and b.url == path.as_uri()
            and lock.is_file() and (profile/".lock").is_file(), "locks")
    owner()
    b.verify(active)
    require(not b.handles[0].isModified(), "dirty")
    event["soleClean"] = True
    b.handles[0].close(True)
    event["closed"] = True
    owner()
    require(not os.path.lexists(lock) and not b.desk.Components.createEnumeration().hasMoreElements()
            and b.desk.Frames.Count == 0, "desktop not empty")
    event["emptyListening"] = True
    owner()
    require((profile/".lock").is_file(), "profile")
    event["documentUnlocked"] = True
    require(b.desk.terminate(), "termination veto")
    event["accepted"] = True
    remaining = 15 - (time.monotonic()-start)
    require(remaining > 0 and b.proc.wait(timeout=remaining) == 0, "exit")
    event["exit"] = b.proc.returncode
    require(not any(os.path.lexists(p) for p in (pid, Path(f"/proc/{b.proc.pid}"),
                                                socket, lock, profile/".lock"))
            and all(fields[6] != b.inode and str(socket) not in fields
                    for fields in map(str.split, Path("/proc/net/unix").read_text().splitlines()))
            and time.monotonic()-start < 15, "residue")
    event["gone"] = True
    event["elapsedMs"] = round(1000*(time.monotonic()-start), 2)
