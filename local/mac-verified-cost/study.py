"""One independently audited, four-field observation per arm. No writes."""
import csv
import os
import random
import re
import secrets
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import adapters
from adapters import Stop, child, embedded, require, timed
from checks import observe, verify
from engine.client import Worker
from parity import meter
from run import Fixture

ARMS = ("compact", "batch", "full", "tree", "probes")
COLUMNS = """session app size change pair seed arm order status wall_ms observe_ms startup_ms
cpu_ms fixture_ms rss footprint peak_bytes bytes fields groups complete server_ax_walk settle_ms""".split()


def read_cua(driver, full, role, expected, row):
    result = driver.call(row, "get_window_state", include_accessibility_tree=True,
                         include_screenshot=False, full_output=full)
    row["bytes"] = row["received_bytes"]
    d = result["structuredContent"]
    require(all(d.get(k) == v for k, v in driver.target.items()), "identity")
    require(not any(b["type"] == "image" for b in result["content"]), "image")
    require(d["snapshot_id"] and not d["truncated"] and
            d["returned_element_count"] == d["total_element_count"], "partial")
    require(("elements" in d) == full, "mode")
    kind = "AXTextField" if role == "textbox" else "AXStaticText"
    tree = d["tree_markdown"]
    fields = re.findall(kind + r' = "(\d+)" \((Order\d+Item\d+)\)', tree)
    row.update(fields=len(fields), groups=tree.count("AXGroup ("), complete=int(d["elements_complete"]))
    verify(((name, value) for value, name in fields), expected)


@contextmanager
def reader(root, version, arm, fixture):
    if arm in ("full", "compact"):
        pids = []

        @contextmanager
        def track(command, home):
            with child(command, home) as proc:
                if command[1] in ("serve", "mcp"):
                    pids.append(proc.pid)
                yield proc

        with patch.object(adapters, "child", track), embedded(
                root / "cua-driver", version, ".") as cua, cua.bind(fixture):
            require(len(pids) == 2, "processes")
            yield pids, lambda *args: read_cua(cua, arm == "full", *args)
    else:
        with patch.dict(os.environ, MD_AX_TREE_ACTIONS="0" if arm == "batch" else "1",
                        MD_AX_INCREMENTAL="0"):
            w = Worker(root / "worker", root / "libmd_driver.dylib")
        with w:
            require(w.bind(fixture.pid, fixture.title).status == 1, "bind")
            yield [w.proc.pid], lambda *args: observe(w, *args, separate=arm == "probes")


def record(usage, f, monitor, driver, row):
    pids, read = driver
    seed, size = row["seed"], row["size"]
    role = "textbox" if row["app"] == "APPKIT" else "label"
    values = [str(((100 if row["change"] == "sparse" and i < size - 1 else seed)
                   + 197 * i) % 10007) for i in range(size)]
    expected = {f"Order{i // 8}Item{i % 8}": values[i]
                for i in (0, size // 2, size - 2, size - 1)}
    f.ask(b"0")
    f.ask(str(seed).encode())
    if monitor is not None:
        with timed(row, "settle_ms"):
            generation = monitor.wait()
            require(generation.status == 1, "monitor")
            for _ in range(512):
                generation = monitor.wait(generation.generation, 16)
                if generation.status == -6:
                    break
                require(generation.status == 1, "monitor")
            else:
                raise Stop("busy")
    before = usage(pids)[0]
    start = usage([f.pid])[0]
    with timed(row, "wall_ms"):
        try:
            with timed(row, "observe_ms"):
                read(role, expected, row)
                if row["arm"] not in ("probes", "plan"):
                    require(row["fields"] == size and row["groups"] == size // 8, "coverage")
        except Stop as error:
            status = str(error)
        else:
            status = "verified"
        audit = f.ask(b"audit")
        require(audit["amounts"] == values and audit["deliveries"] == 0 and
                audit["code"] == f"Batch{seed}", "oracle")
    row["status"] = status
    after = usage(pids)
    row.update(cpu_ms=(after[0] - before) / 1e6, fixture_ms=(usage([f.pid])[0] - start) / 1e6,
               rss=after[1], footprint=after[2], peak_bytes=after[3])


def collect(version, sessions, rounds, name, settled,
            cases=((8, "dense"), (96, "dense"), (96, "sparse")), failures=()):
    root = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve()
    os.chdir(root)
    usage = meter(root)
    with open(name, "x") as stream:
        writer = csv.DictWriter(stream, COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for session in range(1, sessions + 1):
            rng = random.Random(583 + session)
            for app in ("APPKIT", "HOSTED"):
                for size, change in cases:
                    print(session, app, size, change, flush=True)
                    with ExitStack() as stack:
                        title = "Orders-" + secrets.token_hex(8)
                        home = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
                        f = Fixture(stack.enter_context(child([root / app, title, str(size), change], home)), title)
                        monitor = stack.enter_context(Worker(root / "worker", root / "libmd_driver.dylib"))
                        require(monitor.bind(f.pid, f.title).status == 1, "monitor")
                        drivers, startup = {}, {}
                        for arm in rng.sample(ARMS, len(ARMS)):
                            with timed(startup, arm):
                                drivers[arm] = stack.enter_context(reader(root, version, arm, f))
                        for pair in range(rounds + 1):
                            if pair in (0, 1):
                                order = rng.sample(ARMS, len(ARMS))
                            else:
                                order.reverse()
                            seed = rng.randrange(500, 9500)
                            for pos, arm in enumerate(order, 1):
                                row = dict(session=session, app=app, size=size, change=change, pair=pair,
                                           seed=seed, arm=arm, order=pos, status="unknown")
                                if not pair:
                                    row["startup_ms"] = startup[arm]
                                try:
                                    record(usage, f, monitor if settled else None, drivers[arm], row)
                                finally:
                                    writer.writerow(row)
                                    stream.flush()
                                if row["status"] not in ("verified", "md_-3", "changed", *failures):
                                    raise Stop(row["status"])


if __name__ == "__main__":
    collect(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5] == "settled")
