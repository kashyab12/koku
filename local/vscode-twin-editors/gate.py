import hashlib
import json
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def allowed(state, a, b, dirty=False, saved=False):
    events = [["change", 0, 2]] if dirty or saved else []
    if saved:
        events.append(["save", 0, 2])
    return state == dict(active=0, selected=0, count=2, groups=1, focused=True,
                         events=events, buffers=[
        dict(pinned=True, active=True, dirty=dirty, version=2 if events else 1,
             hash=digest((b"x" if events else b"")+a)),
        dict(pinned=True, active=False, dirty=False, version=1, hash=digest(b))])


def request(row, label, observe, op="read"):
    home = Path.home()
    history = row.setdefault("oracle", [])
    seq = len(history)+1
    entry = dict(label=label, op=op)
    history.append(entry)
    path = home / ("answer"+str(seq))
    (home / "new").write_text(json.dumps([seq, op]))
    (home / "new").rename(home / "request")
    observe(path.exists, 10, "oracle unavailable")
    entry["state"] = json.loads(path.read_text())
    return entry["state"]
