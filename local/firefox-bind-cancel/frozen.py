"""A private real server with no replies. No browser, global input or desktop."""
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
from time import monotonic_ns
from client import Worker, OPEN, string, words

assert os.getuid() == 65534 and "rdinit=/bin/sh" in Path("/proc/cmdline").read_text()
assert os.listdir("/sys/class/net") == ["lo"]
os.environ.update(TEST_CANCEL="1", DBUS_SESSION_BUS_ADDRESS="unix:abstract=frozen-fixture")
with socket.socket(socket.AF_UNIX) as bus, socket.socket(socket.AF_UNIX) as proxy:
    proxy.bind("\0/tmp/.X11-unix/X188")
    proxy.listen()
    proxy.settimeout(2)
    bus.bind("\0frozen-fixture")
    bus.listen()
    bus.settimeout(2)
    with subprocess.Popen(["Xvfb", "-displayfd", "1", "-nolisten", "tcp", "-noreset"],
                          stdout=subprocess.PIPE) as server:
        try:
            number = int(server.stdout.readline())
            assert number != 188
            os.environ["DISPLAY"] = ":188"
            server.send_signal(signal.SIGSTOP)
            assert os.WIFSTOPPED(os.waitpid(server.pid, os.WUNTRACED)[1])
            for mode, status in (("cancel",-5), ("expiry",-6), ("bus_closed",-4)):
                with Worker("./out/worker", "platform/linux/libmd_linux.so") as worker:
                    begin = monotonic_ns()
                    req = worker.start(OPEN, words(os.getpid(), 1)+string("target"))
                    with (bus.accept()[0] as pending, proxy.accept()[0] as peer,
                          socket.socket(socket.AF_UNIX) as upstream):
                        pending.settimeout(2)
                        assert pending.recv(1024)
                        peer.settimeout(2)
                        upstream.settimeout(2)
                        upstream.connect(f"/tmp/.X11-unix/X{number}")
                        data = peer.recv(4096)
                        assert data[:1] == b"l"
                        upstream.sendall(data)
                        ready = monotonic_ns()
                        if mode == "cancel":
                            worker.cancel(req)
                        elif mode == "bus_closed":
                            pending.close()
                        assert select.select([worker.proc.stdout], [], [], 2)[0]
                        result = worker.receive()
                        end = monotonic_ns()
                        print("OBS frozen", mode, result.status, "total_us", (end-begin)//1000,
                              "from_ready_us", (end-ready)//1000, flush=True)
                        assert result.id == req and result.status == status and not any(result[2:])
                        assert worker.proc.wait(timeout=1) == 0 and not worker.binding
                        assert worker.proc.stdout.read() == b""
                        assert peer.recv(1) == b""
                        assert not Path(f"/proc/{worker.proc.pid}").exists()
        finally:
            server.kill()
