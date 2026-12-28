"""New profiles. Read the long document twice per arm. No input or saved changes."""
import os
import json
from contextlib import ExitStack
from pathlib import Path
import sys

import observer as t


def read(driver, win, expected):
    driver.bind(win.get_process_id(), win.get_name())
    if driver.worker:
        for _ in range(5):
            reply = driver.worker.call(t.client.TREE, t.client.words(1048576), budget=5000)
            if reply.status != -3:
                break
        t.require(reply.status == 1, "TREE failed")
        values = [n["value"] for n in json.loads(reply.data) if n["role"] == "paragraph" and "value" in n]
        value = t.unique(values, "focused paragraph")
    else:
        state = driver.session.read(full_output=True)
        t.require(not state.is_error, "read failed")
        tree = t.smoke.tree(state)
        value = tree[tree.index("Section 1 "):]
    field = t.o.editor(win, "writer")
    live = t.o.contents(field, "writer")
    t.require(t.o.state(field, t.S.FOCUSED), "lost focus")
    def prefix(s):
        return len(os.path.commonprefix([s, expected]))
    return dict(expected=len(expected), independent=len(live), independent_prefix=prefix(live),
                driver_prefix=prefix(value), status=[n.get_text(0,-1) for n in [t.status(win, expected)[1]]])


arm = sys.argv[1]
home = Path.home()
nonce = os.urandom(8).hex()
original, guard, source, protected = t.documents("long", nonce, t.o.document)
target, sibling = home / "order-10.fodt", home / "order-01.fodt"
target.write_bytes(source)
sibling.write_bytes(protected)
t.Atspi.get_desktop(0)
with ExitStack() as stack:
    log = stack.enter_context((home / "log").open("w"))
    driver = t.o.connect(stack, log, {"arm": arm})
    _, other = t.o.launch(stack, log, sibling, "decoy", "writer")
    _, win = t.o.launch(stack, log, target, "target", "writer")
    title = win.get_name()
    for i in range(2):
        t.o.active(win, title)
        data = read(driver, win, original)
        t.require(t.o.contents(t.o.editor(other, "writer"), "writer") == guard, "sibling changed")
        t.require(target.read_bytes() == source and sibling.read_bytes() == protected, "files changed")
        print(json.dumps(dict(arm=arm, read=i+1, **data)), flush=True)
