"""Paired exact value checks on changing private application models."""
import csv
import ctypes as c
import os
import random
import re
import secrets
import statistics
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

from adapters import Native, child, embedded, require, timed
from run import Fixture


def bind(scope, root, fixture, mode):
    os.environ["MD_AX_INCREMENTAL"] = mode
    driver = scope.enter_context(Native(root / "libmd_driver.dylib").bind(fixture))
    driver.lib.md_probe.argtypes = [c.c_void_p] + [c.c_char_p] * 3
    return driver


def check(cua, row, name, want):
    result = cua.call(row, "get_window_state", include_accessibility_tree=True,
                      include_screenshot=False, full_output=False)
    data = result["structuredContent"]
    require(all(data.get(k) == v for k, v in cua.target.items()), "identity")
    require(data["snapshot_id"] and not data["truncated"] and
            not any(b["type"] == "image" for b in result["content"]), "partial")
    fields = re.findall(r'AX(?:TextField|StaticText) = "(\d*)" \((Line\d+)\)', data["tree_markdown"])
    require(len(fields) == row["size"] or
            (row["sparse"] and data["total_element_count"] == row["size"] + 1), "count")
    return int([value for value, key in fields if key == name] == [want])


def run(root, cua, app, size, rounds, write, sparse=False):
    rng = random.Random(481)
    title = "Grid-" + secrets.token_hex(8)
    with ExitStack() as scope:
        home = scope.enter_context(tempfile.TemporaryDirectory(dir=root))
        command = [root / app, title, str(size), "sparse" if sparse else "dense"]
        f = Fixture(scope.enter_context(child(command, home)), title)
        if cua:
            scope.enter_context(cua.bind(f))
        drivers = {k: bind(scope, root, f, v) for k, v in (("default", "0"), ("index", "1"))}
        arms = [*drivers] + (["cua"] if cua else [])
        role = b"label" if app == "HOSTED" else b"textbox"
        name = f"Line{size - 1}"
        for pair in range(rounds + 1):
            seed = rng.randrange(1000, 99999)
            want = str(seed + size - 1)
            rng.shuffle(arms)
            for order, arm in enumerate(arms):
                # Force a distinct transition for every arm, including repeated seeds.
                f.ask(b"0")
                f.ask(str(seed).encode())
                row = dict(sparse=sparse, app=app, size=size, pair=pair, seed=seed, arm=arm, order=order)
                with timed(row, "total"):
                    with timed(row, "observe"):
                        if arm == "cua":
                            rc = check(cua, row, name, want)
                        else:
                            d = drivers[arm]
                            rc = d.lib.md_probe(d.handle, role, name.encode(), want.encode())
                    audit = f.ask(b"audit")
                    require(audit["last"] == want and audit["code"] == f"Batch{seed}" and
                            audit["deliveries"] == 0, "oracle")
                row["rc"] = rc
                write(row)


def report(rows):
    for app, size in sorted({(r["app"], r["size"]) for r in rows}):
        group = [r for r in rows if (r["app"], r["size"]) == (app, size)]
        for arm in ("default", "index", "cua"):
            data = [r for r in group if r["arm"] == arm]
            if not data:
                continue
            good = [r for r in data if int(r["rc"]) == 1 and int(r["pair"])]
            print(app, size, arm, len(good), "/", len(data)-1, "cold", data[0]["rc"],
                  round(float(data[0]["total"]), 3), "warm p50/p95 (total, observe)",
                  *[(round(statistics.median(v), 3), round(v[-1-len(v)//20], 3))
                    for key in ("total", "observe") if (v := sorted(float(r[key]) for r in good))])


def collect(root, driver, file, sizes, rounds, sparse=False):
    with open(file, "x") as out:
        writer = csv.DictWriter(out, "app size pair seed arm order rc total observe".split(),
                                extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for case in ("APPKIT", "HOSTED"):
            for count in sizes:
                run(root, driver, case, count, rounds, writer.writerow, sparse)
    with open(file) as stream:
        report(list(csv.DictReader(stream)))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        with open(sys.argv[1]) as stream:
            report(list(csv.DictReader(stream)))
    else:
        root = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve()
        os.chdir(root)
        rounds = int(sys.argv[2])
        for file, sizes in (("pairs.csv", (8, 192)), ("sparse.csv", (192,))):
            with embedded(root / "cua-driver", sys.argv[1], ".") as driver:
                collect(root, driver, file, sizes, rounds, file == "sparse.csv")
        collect(root, None, "large.csv", (512,), rounds)
