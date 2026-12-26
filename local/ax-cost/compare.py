"""Paired, private ledger reads using local/mac-cpp's worker and CUA transports."""
import csv
import os
import random
import secrets
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import adapters
from adapters import child, embedded, require, timed
from parity import FIELDS, meter
from run import Fixture
from test import reader, tree

ARMS = ("base", "rich", "values", "compact", "full")
COLUMNS = "layout size run pair order arm seed total observe cpu_us fixture_us server_ax_walk complete".split()


def worker_read(worker, arm, row):
    data = tree(worker)
    fields = [x for x in data if x["role"] == "textbox"]
    require(sum(x["role"] == "group" for x in data) ==
            (8 if row["layout"] == "grouped" else 0), "groups")
    for x in fields:
        if arm == "values" and x["enabled"]:
            require("actions" not in x, "unexpected hints")
        else:
            require(x["actions"] == (["set"] if x["enabled"] else []), "hints")
    return [(x["name"], x["value"], x["enabled"]) for x in fields]


def upstream(cua, arm, row):
    full = arm == "full"
    response = cua.call(row, "get_window_state", include_accessibility_tree=True,
                        include_screenshot=False, full_output=full)
    d = response["structuredContent"]
    require(all(d.get(k) == v for k, v in cua.target.items()), "identity")
    require(all(b["type"] != "image" for b in response["content"]), "image")
    require(d["snapshot_id"] and not d["truncated"] and
            d["returned_element_count"] == d["total_element_count"] == row["size"] + 1, "partial")
    row["complete"] = int(d["elements_complete"])
    if full:
        fields = [x for x in d["elements"] if x["role"] == "AXTextField"]
        tokens = {x["element_token"] for x in fields}
        require(len(tokens) == row["size"] and all(tokens), "tokens")
        require(all(x["frame"] and x["actions"] and "parent_index" in x for x in fields), "metadata")
        return [(x["label"], x["value"], x["enabled"]) for x in fields]
    require("elements" not in d, "compact")
    return [(k, v, "enabled=false" not in line)
            for line in d["tree_markdown"].splitlines() for v, k in FIELDS.findall(line)]


def connect(stack, root, version, arm, f):
    if arm in ("base", "rich", "values"):
        w = reader(stack, root, arm, f.pid, f.title)
        return [w.proc.pid], lambda row: worker_read(w, arm, row)
    pids = []

    @contextmanager
    def track(command, home):
        with child(command, home) as p:
            if command[1] in ("serve", "mcp"):
                pids.append(p.pid)
            yield p

    with patch.object(adapters, "child", track):
        cua = stack.enter_context(embedded(root / "cua-driver", version, "."))
    stack.enter_context(cua.bind(f))
    require(len(pids) == 2, "processes")
    return pids, lambda row: upstream(cua, arm, row)


def measure(row, f, usage, pids, read):
    seed = row["seed"]
    f.ask(str(seed).encode())
    cpu = usage(pids)[0]
    app = usage([f.pid])[0]
    with timed(row, "total"):
        with timed(row, "observe"):
            fields = read(row)
        count = row["size"]
        require(len(fields) == count, "count")
        values = {k: (v, enabled) for k, v, enabled in fields}
        require(len(values) == count, "duplicate")
        winner = max(range(count), key=lambda i: int(values[f"Line{i}"][0]))
        audit = f.ask(b"audit")
        require(audit["code"] == f"Batch{seed}" and audit["deliveries"] == 0 and
                audit["largest"] == winner and len(audit["fields"]) == count, "audit")
        for i, (value, enabled) in enumerate(audit["fields"]):
            v, e = values[f"Line{i}"]
            require(v == value == str((seed + i * 197) % 10007) and
                    e is (enabled == "1") and e is (i != 0), "field")
    row.update(cpu_us=(usage(pids)[0] - cpu) / 1000,
               fixture_us=(usage([f.pid])[0] - app) / 1000)


def main(version, rounds=30):
    root = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve(strict=True)
    os.chdir(root)
    usage = meter(root)
    with open("reads.csv", "x") as out:
        writer = csv.DictWriter(out, COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for run in (47, 193):
            rng = random.Random(run)
            for layout, count in (("flat", 8), ("flat", 40), ("grouped", 40), ("grouped", 96)):
                with ExitStack() as stack:
                    home = stack.enter_context(tempfile.TemporaryDirectory(dir=root))
                    title = "Bench-" + secrets.token_hex(8)
                    cmd = [root / "ledger", title, str(count), layout]
                    f = Fixture(stack.enter_context(child(cmd, home)), title)
                    drivers = {a: connect(stack, root, version, a, f) for a in ARMS}
                    for pair in range(rounds + 1):
                        seed = rng.randrange(100000, 999999)
                        for order, arm in enumerate(rng.sample(ARMS, len(ARMS))):
                            row = dict(run=run, layout=layout, size=count, pair=pair, arm=arm,
                                       seed=seed, order=order)
                            measure(row, f, usage, *drivers[arm])
                            writer.writerow(row)
                    out.flush()
                    print(run, layout, count, "passed", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
