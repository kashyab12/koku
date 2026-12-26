"""Opt-in read-only comparison for the synthetic ledger only."""
import csv
import ctypes as c
import json
import os
import random
import re
import secrets
import select
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import adapters
from adapters import Native, child, embedded, require, timed
from engine.client import PROBE, TREE, Worker, condition, words
from run import Fixture, largest

FIELDS = re.compile(r'AXTextField = "([^"\n]*)" \(([^)]+)\)')

ARMS = ("before", "after", "compact", "full")
COLUMNS = """run pair arm order seed status total observe decision oracle cpu_us fixture_us
rss footprint peak_sum disk_read disk_write bytes server_ax_walk visited complete rows tokens
disabled_seen executable_bytes allocated_bytes""".split()


def meter(root):
    sample = c.CDLL(str(root / "usage.dylib")).sample
    sample.argtypes = (c.c_int, c.POINTER(c.c_uint64))
    sample.restype = c.c_int

    def usage(pids):
        values = []
        for pid in pids:
            buf = (c.c_uint64 * 6)()
            require(sample(pid, buf) == 0, "usage")
            values.append(tuple(buf))
        return tuple(map(sum, zip(*values)))
    return usage


def worker_nodes(reply, row):
    Native.check(reply.status)
    require(reply.generation > 0 and reply.data, "generation")
    data = json.loads(reply.data)
    fields = [x for x in data if x["role"] == "textbox"]
    if row["arm"] == "after":
        for x in fields:
            enabled = x["name"] != "Line0"
            require(x.get("enabled") is enabled, "enabled")
            require(x.get("actions") == (["set"] if enabled else []), "actions")
    else:
        require(all(set(x) == {"role", "name", "value"} for x in fields), "worker_schema")
    row.update(bytes=len(reply.data) + 36, rows=len(fields), tokens=0, disabled_seen=int(row["arm"] == "after"))
    return [(x["name"], x["value"], None) for x in fields]


def cua_nodes(result, target, full, row):
    d = result["structuredContent"]
    require(all(d.get(k) == v for k, v in target.items()), "identity")
    require(all(b["type"] != "image" for b in result["content"]), "image")
    require(d["snapshot_id"] and not d["truncated"] and d["returned_element_count"] == d["total_element_count"] == 41, "partial")
    tree = d["tree_markdown"]
    line = [s for s in tree.splitlines() if "(Line0)" in s]
    require(len(line) == 1 and "enabled=false" in line[0], "disabled")
    row.update(complete=int(d["elements_complete"]), bytes=row["received_bytes"], visited=d.get("nodes_visited", ""),
               disabled_seen=1, tokens=0)
    if full:
        fields = [x for x in d["elements"] if x["role"] == "AXTextField"]
        require(all(x.get("enabled") is (x["label"] != "Line0") for x in fields),
                "enabled")
        require(all(x["frame"] and x["actions"] and "parent_index" in x for x in fields),
                "metadata")
        tokens = {x["element_token"] for x in fields}
        require(len(tokens) == 40 and all(tokens), "tokens")
        row["tokens"] = len(tokens)
        nodes = [(x["label"], x["value"], None) for x in fields]
    else:
        require("elements" not in d, "compact")
        nodes = [(k, v, None) for v, k in FIELDS.findall(tree)]
    row["rows"] = len(nodes)
    return nodes


@contextmanager
def reader(root, version, arm, fixture):
    if arm in ("before", "after"):
        lib = (root if arm == "after" else root / "base") / "libmd_driver.dylib"
        with Worker(root / "worker", lib) as w:
            Native.check(w.bind(fixture.pid, fixture.title).status)
            yield ([w.proc.pid], [root / "worker", lib],
                   lambda row: worker_nodes(w.call(TREE, words(4 << 20)), row))
    else:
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
            full = arm == "full"

            def read(row):
                result = cua.call(row, "get_window_state", include_accessibility_tree=True,
                                  include_screenshot=False, full_output=full)
                return cua_nodes(result, cua.target, full, row)
            yield pids, [root / "cua-driver"], read


def record(usage, f, driver, row):
    pids, files, read = driver
    row.update(executable_bytes=sum(p.stat().st_size for p in files),
               allocated_bytes=sum(p.stat().st_blocks * 512 for p in files))
    if row["pair"]:
        f.ask(str(row["seed"]).encode())
    before = usage(pids)
    app = usage([f.pid])[0]
    with timed(row, "total"):
        if row["pair"]:
            with timed(row, "observe"):
                nodes = read(row)
                require(row["rows"] == 40, "rows")
            with timed(row, "decision"):
                actual = largest(nodes)
            with timed(row, "oracle"):
                audit = f.ask(b"audit")
                seed = row["seed"]
                require(audit["code"] == f"Batch{seed}" and audit["deliveries"] == 0, "fixture")
                require(audit["largest"] == actual, "winner")
                expected = {f"Line{i}": str((seed + i * 197) % 10007) for i in range(40)}
                require({k: v for k, v, _ in nodes} == expected, "values")
        else:
            require(not select.select([f.pipe.process.stdout], [], [], 1)[0], "idle")
    after = usage(pids)
    row.update(cpu_us=(after[0] - before[0]) / 1000,
               fixture_us=(usage([f.pid])[0] - app) / 1000,
               rss=after[1], footprint=after[2], peak_sum=after[3],
               disk_read=after[4] - before[4], disk_write=after[5] - before[5])
    row["status"] = "ok"


def probes(root, usage):
    # A small private form isolates the cost of window validation without action discovery.
    with (root / "probes.csv").open("x") as out:
        writer = csv.DictWriter(out, "run pair arm order total cpu_us fixture_us".split(),
                                lineterminator="\n")
        writer.writeheader()
        for run in (47, 193):
            rng = random.Random(run)
            with ExitStack() as stack:
                home = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
                lab = stack.enter_context(child([root / "lab"], home))
                pipe = adapters.Lines(lab)
                initial = json.loads(pipe.exchange(None))
                require(not initial["active"] and initial["count"] == 0, "initial")
                drivers = {}
                for arm, folder in (("before", root / "base"), ("after", root)):
                    worker = stack.enter_context(Worker(root / "worker", folder / "libmd_driver.dylib"))
                    Native.check(worker.bind(lab.pid, "Driver fixture").status)
                    drivers[arm] = worker
                payload = condition("textbox", "Entry", "Empty")
                for pair in range(101):
                    for order, arm in enumerate(rng.sample(list(drivers), 2)):
                        worker = drivers[arm]
                        row = dict(run=run, pair=pair, arm=arm, order=order)
                        cpu = usage([worker.proc.pid])[0]
                        app = usage([lab.pid])[0]
                        with timed(row, "total"):
                            reply = worker.call(PROBE, payload)
                            Native.check(reply.status)
                            require(reply.generation > 0, "generation")
                        row.update(cpu_us=(usage([worker.proc.pid])[0] - cpu) / 1000,
                                   fixture_us=(usage([lab.pid])[0] - app) / 1000)
                        writer.writerow(row)
                require(json.loads(pipe.exchange(b"read")) == initial, "changed")


def main(version):
    rounds = 30
    root = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve(strict=True)
    # Keep embedded sockets and each temporary home inside private scratch.
    os.chdir(root)
    usage = meter(root)
    probes(root, usage)
    with (root / "reads.csv").open("x") as out:
        writer = csv.DictWriter(out, COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for run in (47, 193):
            rng = random.Random(run)
            with ExitStack() as stack:
                home = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
                title = "Bench-" + secrets.token_hex(8)
                f = Fixture(stack.enter_context(child([root / "disabled", title], home)), title)
                drivers = {a: stack.enter_context(reader(root, version, a, f)) for a in ARMS}
                for pair in [*range(1, rounds + 1), 0]:
                    seed = rng.randrange(100000, 999999)
                    for order, arm in enumerate(rng.sample(ARMS, len(ARMS))):
                        row = dict(run=run, pair=pair, order=order, seed=seed,
                                   arm=arm, status="error")
                        try:
                            record(usage, f, drivers[arm], row)
                        finally:
                            writer.writerow(row)
                            out.flush()


if __name__ == "__main__":
    main(sys.argv[1])
