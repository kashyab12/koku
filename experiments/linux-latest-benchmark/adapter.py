"""One private Unix socket, one bound window, one serialized ctypes owner."""
import base64
import ctypes as C
import io
import json
import os
import socket
import sys

from PIL import Image

library = "serial.so" if os.getenv("LOCAL_MODE") == "serial" else "libmd_linux.so"
lib = C.CDLL("./platform/linux/" + library)
handle = C.c_void_p()
buf = C.create_string_buffer(1024 * 1024)
n, w, h = C.c_uint(), C.c_uint(), C.c_uint()
generation = C.c_uint64()
trace = C.CDLL(None) if os.getenv("TRACE_EVENTS") else None
if trace:
    trace.trace_end.restype = C.c_uint64


def call(name, args):
    if name == "bind":
        return dict(status=lib.md_open(args["pid"], b"Matched GTK", 0, C.byref(handle)))
    if name == "observe":
        # Start a new observation only while still preparing. Never resubmit a send.
        end = C.c_uint64()
        for attempt in range(3):
            rc = lib.md_wait(handle, C.c_uint64(0), 0, C.byref(generation))
            if rc != 1:
                return dict(status=rc)
            tree = call("tree", {})
            if tree["status"] != 1:
                return tree
            rc = lib.md_wait(handle, C.c_uint64(0), 0, C.byref(end))
            if rc != 1:
                return dict(status=rc)
            if generation.value == end.value:
                return dict(tree, discarded=attempt)
        return dict(status=-3, discarded=3)
    if name == "tree":
        rc = lib.md_tree(handle, buf, len(buf), C.byref(n))
        return dict(status=rc, tree=json.loads(buf[:n.value]) if rc == 1 else [])
    if name == "capture":
        rc = lib.md_frame(handle, buf, len(buf), C.byref(w), C.byref(h))
        if rc != 1:
            return dict(status=rc)
        image = Image.frombytes("RGBA", (w.value, h.value), buf.raw, "raw", "BGRA")
        png = io.BytesIO()
        image.save(png, format="PNG", compress_level=1)
        return dict(status=rc, data=base64.b64encode(png.getvalue()).decode())
    if name == "prepare":
        status = lib.md_wait(handle, C.c_uint64(0), 0, C.byref(generation))
        if trace:
            trace.trace_begin()
        return dict(status=status)
    if name == "edit":
        target = (2, b"textbox", b"Input", args["value"].encode())
    elif name == "press":
        target = (1, b"button", b"Add", None)
    else:
        raise ValueError(name)
    status = lib.md_send(handle, generation, *target, 0, 0, 0, 0)
    if trace:
        delta = trace.trace_end() - generation.value
        print("SEND", name, status, delta, file=sys.stderr)
    return dict(status=status)


with socket.socket(socket.AF_UNIX) as listener:
    listener.bind(sys.argv[1])
    listener.listen()
    print("ready", flush=True)
    conn, _ = listener.accept()
    with conn, conn.makefile("rb") as stream:
        for line in stream:
            req = json.loads(line)
            reply = call(req["name"], req["args"])
            conn.sendall(json.dumps(reply).encode() + b"\n")
    lib.md_close(handle)
