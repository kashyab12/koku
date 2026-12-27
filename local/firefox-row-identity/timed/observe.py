import os
import json
import sys
import subprocess
from time import monotonic_ns, sleep
from pathlib import Path
from PIL import ImageGrab
from classify import MASK, flags, scope, change
from fixture import firefox
from live import frame_for, query, GLib, spi, acc

variant, seed = sys.argv[1:]
home = Path.home()
start = monotonic_ns()
ids = {}
records = []


def now():
    return (monotonic_ns() - start) // 1000


def ident(obj):
    return ids.setdefault(obj, len(ids)+1)


def collect():
    rule = ([MASK, 0], 2, {}, 1, [0]*4, 2, [], 1, False)
    return query(frame, "GetMatches", spi+"Collection",
                 GLib.Variant("((aiia{ss}iaiiasib)uib)", (rule, 1, 3, True)))


def read(obj, *args):
    if obj[0] != frame[0]:
        return None
    try:
        return query(obj, *args)
    except GLib.Error:
        return None


def chain(obj):
    path = []
    for _ in range(20):
        role = read(obj, "GetRoleName")
        edge = [ident(obj), role, None]
        path.append(edge)
        if obj == frame:
            break
        parent = read(obj, "Get", "org.freedesktop.DBus.Properties",
                      GLib.Variant("(ss)", (acc, "Parent")))
        if not parent or ident(parent) in [r[0] for r in path]:
            break
        children = read(parent, "GetChildren")
        edge[2] = children.count(obj) if children is not None else None
        obj = parent
    return path


def sample(phase, full=False):
    old = records[-1]["hits"] if records else []
    begin = now()
    hits = collect()
    end = now()
    keys = list(map(ident, hits))
    kind = change(old, keys)
    record = dict(seq=len(records)+1, phase=phase, begin=begin, end=end, hits=keys, kind=kind)
    if full or kind != "same" or len(keys) == 3:
        rows = []
        for obj in sorted(hits[::-1], key=lambda o: ident(o) in old):
            words = read(obj, "GetState")
            rows.append(dict(id=ident(obj), at=now(), words=words, flags=flags(words)))
        for row in rows:
            obj = hits[keys.index(row["id"])]
            row["path"] = chain(obj)
            row["scope"] = scope(row["path"], ident(frame), doc)
            row["after"] = read(obj, "GetState")
            row["done"] = now()
        record["rows"] = rows
    records.append(record)
    return record


def observe():
    global frame, doc
    frame = doc = None
    if variant != "blank":
        for _ in range(250):
            image = ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).convert("RGB")
            if bytes((22,105,88))*280 in image.tobytes():
                break
            sleep(.2)
        else:
            raise RuntimeError("fixture not painted")
    for _ in range(300):
        frame = frame_for(proc.pid)
        if frame:
            break
        sleep(.1)
    assert frame
    ident(frame)
    if variant == "blank":
        sleep(2)
        sample("blank", True)
        sample("blank", True)
        return
    for _ in range(100):
        r = sample("load", True)
        if len(r["hits"]) == 1:
            row = r["rows"][0]
            docs = [i for i, role, _ in row["path"] if role == "document web"]
            if len(docs) == 1 and row["flags"] and row["flags"]["focused"] and row["path"][0][1] == "entry":
                doc = docs[0]
                if scope(row["path"], 1, doc) == "fixture":
                    break
        sleep(.1)
    else:
        raise RuntimeError("load")
    sample("before", True)
    watch = now()
    for _ in range(600):
        sample("watch")
        if now()-watch >= 24000000:
            break
    assert frame_for(proc.pid) == frame
    sample("end", True)


cmd = firefox(home, seed)
page = home / "orders.html"
script = """
<script>
const review = document.querySelector("dialog");
setTimeout(() => {
  PRE
  EXTRA
  setTimeout(() => review.close(), 9500);
}, 10000);
</script>"""
pre = "review.showModal();"
if variant == "submit":
    pre = "target.value='xA'+target.value.slice(1);show(100000);target.form.requestSubmit();"
extra = """setTimeout(() => {
    let extra=document.createElement('div');
    extra.setAttribute('role','dialog');extra.setAttribute('aria-modal','true');
    extra.innerHTML='<button>Detail</button>';review.append(extra);
    setTimeout(() => extra.remove(), 3500);
}, 3000);""" if variant == "delayed" else ""
page.write_text(page.read_text()+script.replace("PRE", pre).replace("EXTRA", extra))
proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    observe()
    records.append(dict(complete=True))
finally:
    for record in records:
        print(json.dumps(dict(case=variant, seed=seed, frame=1, doc=doc, **record)), flush=True)
    proc.terminate()
    proc.wait(timeout=10)
