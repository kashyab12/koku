"""Use only the child we just spawned. No activation or permission requests."""
import ctypes as c
import json
import os
import select
import statistics
import subprocess
import sys
import threading
import time

out = os.environ["MAKO_THREAD_SCRATCH_DIR"]
lib = c.CDLL(out + "/libmd_driver.dylib")
ptr, u32, u64, string = c.c_void_p, c.c_uint32, c.c_uint64, c.c_char_p
lib.md_open.argtypes = [c.c_int, string, u32, ptr]
lib.md_wait.argtypes = [ptr, u64, u32, ptr]
lib.md_probe.argtypes = [ptr, string, string, string]
lib.md_tree.argtypes = [ptr, ptr, u32, ptr]
lib.md_frame.argtypes = [ptr, ptr, u32, ptr, ptr]
lib.md_send.argtypes = [ptr, u64, c.c_int, string, string, string] + [c.c_int]*4
for f in (lib.md_cancel, lib.md_close):
    f.argtypes = [ptr]
    f.restype = None

OK, UNMET, REFUSED, UNKNOWN, STALE, UNSUPPORTED, CANCELLED, TIMEOUT = 1, 0, -1, -2, -3, -4, -5, -6
title = b"Driver fixture"
button = (1, b"button", b"Advance", None)
entry = (2, b"textbox", b"Entry", "Maple 🍁".encode())


def state(command=None):
    if command:
        proc.stdin.write(command + "\n")
        proc.stdin.flush()
    assert select.select([proc.stdout], [], [], 5)[0]
    line = proc.stdout.readline()
    assert line, proc.poll()
    row = json.loads(line)
    assert row["active"] is False
    return row


def wait(after=0, ms=0, expected=OK):
    g = u64()
    rc = lib.md_wait(s, after, ms, c.byref(g))
    assert rc == expected, (rc, expected)
    return g.value


def send(action, g=None):
    return lib.md_send(s, wait() if g is None else g, *action, 10, 10, 12, 12)


def tree():
    used = u32()
    buf = c.create_string_buffer(65536)
    assert lib.md_tree(s, buf, len(buf), c.byref(used)) == OK
    return json.loads(buf.raw[:used.value])


def check_controls(rows, enabled):
    assert [r for r in rows if r["name"] == "Advance"] == [
        dict(name="Advance", role="button", enabled=enabled, actions=["press"] if enabled else [])]
    entry, = [r for r in rows if r["name"] == "Entry"]
    assert entry["enabled"] is True and "set" in entry["actions"]
    assert [r for r in rows if r["role"] == "textbox" and r["name"] != "Entry"] == [
        dict(name="", role="textbox")]


def run():
    ax_only = "--ax-only" in sys.argv
    assert state()["count"] == 0
    assert lib.md_open(proc.pid, title, 2, c.byref(s)) == REFUSED
    rc = lib.md_open(proc.pid, title, 0 if ax_only else 1, c.byref(s))
    assert rc == OK, ("open failed, check existing AX access", rc)
    background = ptr()
    assert lib.md_open(proc.pid,title,0,c.byref(background)) == OK
    generation = u64()
    assert lib.md_wait(background,0,0,c.byref(generation)) == OK
    assert lib.md_send(background,generation,6,None,None,b"Enter",0,0,0,0) == REFUSED
    lib.md_close(background)
    assert wait() > 0
    wait(2**63, 0, TIMEOUT)
    wait(2**63, 5, TIMEOUT)
    assert lib.md_probe(s, b"button", b"advance", None) == UNMET
    assert lib.md_probe(s, b"button", b"Advance", None) == OK
    assert lib.md_probe(s, b"textbox", b"Entry", b"Empty") == OK
    assert lib.md_probe(s, b"textbox", b"Entry", b"Wrong") == UNMET
    used = u32()
    assert lib.md_tree(s, None, 0, c.byref(used)) == UNMET
    buf = c.create_string_buffer(used.value)
    assert lib.md_tree(s, buf, len(buf)-1, c.byref(used)) == UNMET and not any(buf.raw)
    assert lib.md_tree(s, buf, len(buf), c.byref(used)) == OK
    rows = json.loads(buf.raw)
    check_controls(rows, True)
    assert b"omit-this-marker" not in buf.raw
    assert any(r.get("name") == "Entry" and r.get("value") == "Empty" for r in rows)
    assert send((2,b"textbox",b"Protected",b"no")) < 0
    assert send((2,b"textbox",b"Entry",b"\xff")) == REFUSED
    assert send((9,None,None,None)) == UNSUPPORTED
    for op in range(3, 9):
        assert send((op,None,None,b"A")) == REFUSED
    before = wait()
    state("notify")
    assert wait(before, 1500) > before
    assert send(button, before) == STALE
    assert state("read")["count"] == 0
    assert send(entry) == OK
    assert state("read")["value"] == entry[-1].decode()
    assert send(button) == OK
    assert state("read")["count"] == 1
    assert lib.md_probe(s,b"label",b"Result",b"1") == OK
    samples = []
    for i in range(30):
        start = time.perf_counter_ns()
        assert lib.md_probe(s,b"button",b"Advance",None) == OK
        samples.append((time.perf_counter_ns()-start)/1e6)
    print("AX probe n=30 median %.3f ms" % statistics.median(samples))
    state("duplicate")
    assert send(button) == REFUSED
    state("reset")
    state("disable")
    check_controls(tree(), False)
    assert send(button) == REFUSED
    state("enable")
    check_controls(tree(), True)
    state("modal")
    assert lib.md_tree(s, buf, len(buf), c.byref(used)) == REFUSED and not used.value
    assert send(button) == REFUSED
    state("dismiss")
    check_controls(tree(), True)
    state("other")
    tmp = ptr()
    assert lib.md_open(proc.pid,title,0,c.byref(tmp)) == REFUSED and not tmp.value
    assert send(button) == REFUSED
    state("close")
    assert lib.md_probe(s,b"button",b"Advance",None) == OK
    w, h = u32(), u32()
    if not ax_only:
        check_capture(w, h)
    assert state("sheet")["sheet"]
    assert lib.md_probe(s,b"button",b"Advance",None) == REFUSED
    assert lib.md_tree(s, buf, len(buf), c.byref(used)) == REFUSED and not used.value
    assert send(button) in (REFUSED,STALE)
    assert state("read")["count"] == 1
    state("replace")
    assert lib.md_probe(s,b"button",b"Advance",None) == STALE
    assert lib.md_tree(s, buf, len(buf), c.byref(used)) == STALE and not used.value
    assert send(button) == STALE
    results = []
    def blocked():
        results.append(lib.md_wait(s, 2**63, 5000, c.byref(u64())))
    worker = threading.Thread(target=blocked)
    worker.start()
    lib.md_cancel(s)
    worker.join(1)
    assert results == [CANCELLED]
    wait(expected=CANCELLED)
    assert lib.md_tree(s, buf, len(buf), c.byref(used)) == CANCELLED and not used.value
    assert send(button,1) == CANCELLED
    assert lib.md_frame(s,None,0,c.byref(w),c.byref(h)) == CANCELLED
    print("AX, observer, cancellation, refusal tests passed. One press, one Unicode edit, zero activations.")


def check_capture(w, h):
    rc = lib.md_frame(s,None,0,c.byref(w),c.byref(h))
    print("frame query",rc,w.value,h.value)
    if rc == UNMET:
        pixels = c.create_string_buffer(w.value*h.value*4)
        assert lib.md_frame(s,pixels,len(pixels)-1,c.byref(w),c.byref(h)) == UNMET
        assert not any(pixels.raw)
        rc = lib.md_frame(s,pixels,len(pixels),c.byref(w),c.byref(h))
        assert rc == OK, rc
        def red():
            b,g,r,a = pixels.raw[(h.value//2*w.value+w.value*9//10)*4:][:4]
            return r > 180 and g < 100 and b < 100 and a == 255
        assert red()
        samples = []
        for i in range(20):
            start = time.perf_counter_ns()
            rc = lib.md_frame(s,pixels,len(pixels),c.byref(w),c.byref(h))
            assert rc == OK, (rc,w.value,h.value)
            samples.append((time.perf_counter_ns()-start)/1e6)
            assert red()
        print("warm frame n=20 median %.3f ms" % statistics.median(samples))
        before = wait()
        state("blue")
        deadline = time.monotonic()+2
        while True:
            before = wait(before, 2000)
            rc = lib.md_frame(s,pixels,len(pixels),c.byref(w),c.byref(h))
            assert rc == OK, (rc,w.value,h.value)
            b,g,r,a = pixels.raw[(h.value//2*w.value+w.value*9//10)*4:][:4]
            if b > 180 and g < 120 and r < 120 and a == 255:
                break
            assert time.monotonic() < deadline
        print("BGRA frame and observed red-to-blue repaint passed")
    else:
        preflight = c.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics").CGPreflightScreenCaptureAccess
        preflight.restype = c.c_bool
        assert not preflight() and rc in (REFUSED, STALE), rc
        print("SKIP capture unavailable or identity unprovable")


s = ptr()
with subprocess.Popen([out+"/lab"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                      env={"HOME":out, "TMPDIR":out, "PATH":"/usr/bin:/bin"}) as proc:
    try:
        run()
    finally:
        lib.md_close(s)
        proc.stdin.close()
        proc.wait(timeout=5)
        assert proc.returncode == 0
