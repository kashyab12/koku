"""In the disconnected QEMU guest only. Withhold X setup or the first atom reply."""
import os
from pathlib import Path
import select
import socket
import struct
from time import monotonic_ns
from client import Worker, OPEN, string, words

assert os.getuid() == 65534 and "rdinit=/bin/sh" in Path("/proc/cmdline").read_text()
assert os.listdir("/sys/class/net") == ["lo"]
os.environ.update(DISPLAY=":177", TEST_CANCEL="1", DBUS_SESSION_BUS_ADDRESS="unix:abstract=fixture-bus")
os.environ.pop("XAUTHORITY", None)


def listen(name):
    server = socket.socket(socket.AF_UNIX)
    server.bind("\0"+name)
    server.listen()
    server.settimeout(2)
    return server


def trial(stage, mode):
    # A second stalled peer keeps AT-SPI pending while XCB is in setup.
    with Worker("./out/worker", "platform/linux/libmd_linux.so") as worker:
        begin = monotonic_ns()
        req = worker.start(OPEN, words(os.getpid(), 1)+string("target"))
        with display.accept()[0] as peer, bus.accept()[0] as pending:
            peer.settimeout(2)
            pending.settimeout(2)
            assert peer.recv(12, socket.MSG_WAITALL)[:1] == b"l"
            auth = b""
            while not auth.endswith(b"\r\n"):
                chunk = pending.recv(1024)
                assert chunk and len(auth) < 1024
                auth += chunk
            # Minimal successful setup, one root and no visuals. Never supplies a window.
            setup = struct.pack("<BBHHHIIIIHHBBBBBBBBI", 1,0,11,0,18,0,0x200000,0x1fffff,
                                0,0,65535,1,0,0,0,32,32,8,255,0) + words(1) + bytes(36)
            if stage == "atom":
                peer.sendall(setup)
                assert peer.recv(128)[0] == 16
            ready = monotonic_ns()
            if mode != "expiry":
                worker.cancel(req + 1)
                worker.cancel(req if mode == "cancel" else 0)
            assert select.select([worker.proc.stdout], [], [], 2)[0]
            result = worker.receive()
            end = monotonic_ns()
            assert result.status == (-6 if mode == "expiry" else -5) and result.id == req
            assert not any(result[2:]) and not worker.binding
            assert worker.proc.wait(timeout=1) == 0
            assert not Path(f"/proc/{worker.proc.pid}").exists()
            assert worker.proc.stdout.read() == b""
            for sock in (peer, pending):
                try:
                    assert sock.recv(1024) == b""
                except ConnectionResetError:
                    pass
            try:
                peer.sendall(setup if stage == "setup" else bytes(32))
                raise AssertionError("accepted late reply")
            except (BrokenPipeError, ConnectionResetError):
                pass
            total = (end-begin)//1000
            delta = (end-ready)//1000
            print("OBS stall", stage, mode, result.status, "total_us", total,
                  "from_ready_us", delta, "reaped EOF no binding", flush=True)
            if mode != "expiry":
                assert total < 1000000
            else:
                assert total >= 999000


with listen("/tmp/.X11-unix/X177") as display, listen("fixture-bus") as bus:
    count = len(os.listdir("/proc/self/fd"))
    for stage in ("setup", "atom"):
        for mode in ("cancel", "revoke", "expiry"):
            trial(stage, mode)
            assert len(os.listdir("/proc/self/fd")) == count
