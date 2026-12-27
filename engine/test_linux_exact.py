"""Run only inside a disposable container with a private X server and bus."""
import ctypes as ct
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pyatspi
from client import Worker, TREE, condition, step, words

out = Path(sys.argv[1]).resolve()
title = "Mako fixture"
cookie = (5 << 32) | 7


def worker(adapter="md_fixture_only.so"):
    return Worker(out / "worker", out / adapter)


def mapping(pid, marker):
    # GTK placed the marker on the accessible object of the actual native
    # widget. Only the fixture and the private test parent know the association.
    desktop = pyatspi.Registry.getDesktop(0)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for app in desktop:
            if app and app.get_process_id() == pid:
                matches = [w for w in app if w and w.get_description() == marker]
                if matches:
                    assert len(matches) == 1
                    return matches[0].app.bus_name, matches[0].path
    raise RuntimeError("fixture registration missing")


def control(app, op="?"):
    app.stdin.write(op)
    app.stdin.flush()
    return tuple(map(int, app.stdout.readline().split()))


def mark(xid, low):
    subprocess.run(["xprop", "-id", str(xid), "-f", "_MAKO_CU_LIFETIME_V1", "32c",
                    "-set", "_MAKO_CU_LIFETIME_V1", f"{low}, 5"], check=True)


def press(gen):
    return step(gen, 1, condition("label", "Count", "0"),
                condition("label", "Count", "1"), role="button", name="Add")


def denied(w, identity):
    assert w.bind_exact(*identity).status == -4
    tree = w.call(TREE, words(65536))
    assert tree.status < 0 and not tree.data
    assert w.run(press(1)).status < 0
    assert w.bind(*identity[:2]).status == -5


def test(app, mode):
    xid, marker = app.stdout.readline().split()
    xid = int(xid)
    birth = int(Path(f"/proc/{app.pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    identity = (app.pid, title, xid, birth, cookie)
    mark(xid, 7)
    owner, path = mapping(app.pid, marker)
    os.environ.pop("MD_FIXTURE_GRANT", None)
    with worker() as w:
        denied(w, identity)
    prefix = f"{app.pid}/{xid}/{birth}/{cookie}/"
    for mismatch in [f":999.999|{path}", f"{owner}|/wrong"]:
        os.environ["MD_FIXTURE_GRANT"] = prefix + mismatch
        with worker() as w:
            denied(w, identity)
    os.environ["MD_FIXTURE_GRANT"] = prefix + f"{owner}|{path}"
    with worker("md_linux_exact.so") as w:
        denied(w, identity)
    if mode == "swap":
        with worker() as w:
            denied(w, identity)
        assert control(app)[0] == 0
        print("PASS swapped ATK names, missing/wrong mapping, general adapter: no tree, clicks=0")
        return
    if mode == "normal":
        for mode_flag in ("MD_LINUX_DELTA", "MD_LINUX_GRAPH"):
            with patch.dict(os.environ, {mode_flag: "1"}):
                with worker() as w:
                    denied(w, identity)
                # Exercise the direct adapter entry independently of the bridge.
                direct = ct.CDLL(str(out / "md_fixture_only.so")).md_open_exact_v1
                direct.argtypes = [ct.c_int32, ct.c_char_p, ct.c_uint32, ct.c_uint64,
                                   ct.c_uint64, ct.c_uint64, ct.POINTER(ct.c_void_p)]
                handle = ct.c_void_p()
                assert direct(app.pid, title.encode(), 0, xid, birth, cookie, ct.byref(handle)) == -4
                assert not handle.value
                assert control(app)[0] == 0
            print(f"PASS {mode_flag}=1 refused in worker and direct ABI, no tree, clicks=0")
        # Legacy-only users keep the v1 entry point in a separate child.
        with worker("md_linux_exact.so") as w:
            assert w.bind(app.pid, title).status == 1
            assert w.call(TREE, words(65536)).status == 1
        print("PASS Linux general adapter v1 bind and tree")
        for bad in [(xid, birth + 1, cookie), (xid + 1, birth, cookie), (xid, birth, cookie + 1)]:
            with worker() as w:
                assert w.bind_exact(app.pid, title, *bad).status == -3
    with worker() as w:
        bound = w.bind_exact(*identity)
        assert bound.status == 1, bound
        tree = w.call(TREE, words(65536))
        assert tree.status == 1 and b'"Add"' in tree.data, tree.status
        phase = mode.removesuffix("-restore")
        if phase in ("arm", "post"):
            assert control(app, mode[0])[:3] == (0, 0, 0)
        start = time.monotonic_ns()
        sent = w.run(press(tree.generation), budget=5000)
        elapsed = (time.monotonic_ns() - start) / 1e6
        count, reads, deleted, _ = control(app)
        if mode.endswith("-restore"):
            value = subprocess.check_output(
                ["xprop", "-id", str(xid), "_MAKO_CU_LIFETIME_V1"], text=True)
            assert value.strip().endswith("= 7, 5"), value
        if phase == "arm":
            assert (sent.status, sent.verified) == (-3, 0), (sent, count, reads, deleted)
            assert count == 0 and reads >= 3 and deleted == 1
            mark(xid, 7)
            assert w.wait().status < 0
            print(f"PASS {mode} lifetime deleted during Add lookup 3, reads={reads}, stale, clicks=0")
            return
        if phase == "post":
            assert (sent.status, sent.verified) == (-2, 0), sent
            assert count == 1 and deleted == 1
            print(f"PASS {mode} post-dispatch lifetime loss, unknown, clicks=1")
            return
        assert (sent.status, sent.verified, count) == (1, 1, 1), (sent, count)
        print(f"PASS cooperating GTK press {elapsed:.3f} ms, verified=1, clicks=1")
        mark(xid, 8)
        torn = w.call(TREE, words(65536))
        assert torn.status == -3 and not torn.data
        mark(xid, 7)
        assert w.wait().status == -5
    with worker() as w:
        assert w.bind_exact(*identity).status == 1
        replacement = control(app, "r")[3]
        assert replacement != xid
        mark(replacement, 7)
        lost = w.call(TREE, words(65536))
        assert lost.status < 0 and not lost.data
    print("PASS process birth, wrong XID, lifetime loss/restoration, same PID/title replacement")


# Only the explicit refusal test above enables the application-wide cache.
os.environ.pop("MD_LINUX_DELTA", None)
for case in ["swap", "arm", "arm-restore", "post", "post-restore", "normal"]:
    with subprocess.Popen([out / "fixture", case], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as fixture:
        try:
            test(fixture, case)
        finally:
            fixture.terminate()
