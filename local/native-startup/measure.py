"""Run with run.sh. Only the private ledger child can supply a target."""
import csv
import hashlib
import os
import random
import secrets
import select
import socket
import stat
import subprocess
import tempfile
import time
from contextlib import ExitStack
from itertools import permutations
from pathlib import Path

from adapters import Cua, Native, child, require, timed
from engine.client import CLOSE, TREE, Worker, words
from parity import cua_nodes, meter, worker_nodes
from run import Fixture
from suite import answer, verify

PIN = "0.28.2+mako.34"
NIGHT = "0.86.1-nightly.20261225.51723782266"
FIELDS = """pair order arm seed status socket init ready bind first verified second
first_bytes second_bytes cleanup cpu_ms rss footprint peak_sum idle_ms idle_cpu_ms idle_footprint""".split()


def private(path):
    s = path.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and
            not s.st_mode & 0o077, "private directory")


def check_peer(path, pid):
    private(path.parent)
    s = path.lstat()
    require(stat.S_ISSOCK(s.st_mode) and s.st_uid == os.getuid(), "socket")
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(1)
        probe.connect(str(path))
        # Darwin SOL_LOCAL / LOCAL_PEERPID.
        require(probe.getsockopt(0, 2) == pid, "peer")


def ready(path, proc):
    end = time.monotonic() + 5
    while time.monotonic() < end and proc.poll() is None:
        try:
            check_peer(path, proc.pid)
            return
        except (FileNotFoundError, ConnectionRefusedError):
            require(not select.select([proc.stdout], [], [], .0005)[0], "daemon")
    raise RuntimeError("socket unavailable")


def launch(root, home, stack, fixture, row, paths):
    if row["arm"] == "worker":
        with timed(row, "ready"):
            w = stack.enter_context(Worker(root / "worker", root / "libmd_driver.dylib",
                                          stderr=subprocess.DEVNULL))
            # CLOSE is refused when unbound. This is a real round trip after dlopen.
            require(w.call(CLOSE).status == -1 and not w.binding, "worker readiness")
        with timed(row, "bind"):
            Native.check(w.bind(fixture.pid, fixture.title).status)
        return [w.proc], lambda r: worker_nodes(w.call(TREE, words(4 << 20)), r)

    binary, version = paths[row["arm"]]
    endpoint = home / "s"
    with timed(row, "ready"):
        with timed(row, "socket"):
            server = stack.enter_context(child(
                [binary, "serve", "--embedded", "--no-overlay", "--socket", endpoint], str(home)))
            ready(endpoint, server)
        with timed(row, "init"):
            proc = stack.enter_context(child(
                [binary, "mcp", "--embedded", "--socket", endpoint], str(home)))
            cua = Cua(proc, version)
            cua.rpc({}, "initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                           clientInfo=dict(name="fixture", version="1")))
            cua.rpc({}, "notifications/initialized", {})
    with timed(row, "bind"):
        stack.enter_context(cua.bind(fixture))

    def read(r):
        require(server.poll() is None and proc.poll() is None, "offline")
        options = {"full_output": False} if version == NIGHT else {}
        result = cua.call(r, "get_window_state", include_accessibility_tree=True,
                          include_screenshot=False, **options)
        if version == NIGHT:
            return cua_nodes(result, cua.target, False, r)
        d = result["structuredContent"]
        require(all(d.get(k) == v for k, v in cua.target.items()), "identity")
        require(all(b["type"] != "image" for b in result["content"]), "image")
        r["bytes"] = r["received_bytes"]
        return [(x.get("label"), x.get("value"), None) for x in d["elements"]]

    return [server, proc], read


def checked(f, read, seed, row, phase):
    detail = {}
    with timed(row, phase):
        actual = answer("ledger", read(detail))
        verify("ledger", actual, f.ask(b"audit"), seed)
    row[phase + "_bytes"] = detail["bytes"]


def trial(root, paths, f, usage, row):
    seed = row["seed"]
    f.ask(str(seed).encode())
    with tempfile.TemporaryDirectory(dir=root, prefix="h") as directory:
        home = Path(directory)
        private(home)
        require(len(os.fsencode(home / "s")) < 104, "socket length")
        os.environ.update(HOME=directory, TMPDIR=directory)
        stack = ExitStack()
        try:
            with timed(row, "verified"):
                procs, read = launch(root, home, stack, f, row, paths)
                checked(f, read, seed, row, "first")
            f.ask(str(seed + 1).encode())
            checked(f, read, seed + 1, row, "second")
            pids = [p.pid for p in procs]
            cpu, rss, footprint, peak, *_ = usage(pids)
            row.update(cpu_ms=cpu / 1e6, rss=rss, footprint=footprint, peak_sum=peak)
            if row["pair"] % 4 == 0:
                with timed(row, "idle_ms"):
                    require(not select.select([f.pipe.process.stdout], [], [], 1)[0], "idle")
                after = usage(pids)
                row.update(idle_cpu_ms=(after[0] - cpu) / 1e6, idle_footprint=after[2])
        finally:
            with timed(row, "cleanup"):
                stack.close()
        require(all(p.returncode in (0, -15) for p in procs), "cleanup")
        f.ask(b"audit")
        row["status"] = "ok"


def schedule():
    rng = random.Random(83)
    orders = list(permutations(("worker", "pin", "night"))) * 2
    rng.shuffle(orders)
    for pair, arms in enumerate(orders, 1):
        seed = rng.randrange(100000, 999999)
        for order, arm in enumerate(arms):
            yield dict(pair=pair, order=order, arm=arm, seed=seed, status="error")


def main():
    require(os.environ.get("PRIVATE_AX_BENCH") == "1", "opt in")
    root = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve(strict=True)
    private(root)
    paths = dict(pin=(root / "CuaDriverLocal.app/Contents/MacOS/cua-driver", PIN),
                 night=(root / "cua-driver", NIGHT))
    hashes = dict(pin=os.environ["PIN_SHA256"],
                  night="42e5c3366251e60f4a9f98f3a39db96de70e08b07695849ea269aacc9b891afb")
    os.environ.clear()
    os.environ.update(PATH="/usr/bin:/bin", HOME=str(root), TMPDIR=str(root))
    for arm, (binary, version) in paths.items():
        require(hashlib.sha256(binary.read_bytes()).hexdigest() == hashes[arm], "hash")
        subprocess.run(["codesign", "--verify", "--deep", "--strict",
                        binary.parents[2] if arm == "pin" else binary], check=True)
        with tempfile.TemporaryDirectory(dir=root) as home, child([binary, "--version"], home) as p:
            out, _ = p.communicate(timeout=5)
            require(p.returncode == 0 and out.strip() == f"cua-driver {version}".encode(), "version")
    usage = meter(root)
    title = "Bench-" + secrets.token_hex(8)
    with (root / "startup.csv").open("x") as out, tempfile.TemporaryDirectory(dir=root) as home, \
            child([root / "disabled", title], home) as app:
        writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
        writer.writeheader()
        fixture = Fixture(app, title)
        for row in schedule():
            try:
                trial(root, paths, fixture, usage, row)
            finally:
                writer.writerow(row)
                out.flush()


if __name__ == "__main__":
    main()
