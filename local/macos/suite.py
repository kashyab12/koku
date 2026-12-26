"""Paired AX reads on private, never-key AppKit fixtures. No action path."""
import csv
import os
import random
import re
import secrets
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

from adapters import Native, WorkerReads, child, embedded, require, timed
from run import Fixture, form, largest

SAMPLES = "platform task run pair driver status total_us prepare_us".split()
DETAIL = "task run pair arm order seed status total observe tree generation rpc_inclusive json_encode json_decode received_bytes server_ax_walk server_preflight server_total decision oracle".split()
FIELDS = re.compile(r'AXTextField = "([^"\n]*)" \(([^)]+)\)')


def cua_read(cua, row, full):
    result = cua.call(row, "get_window_state", include_accessibility_tree=True,
                      include_screenshot=False, full_output=full)
    data = result["structuredContent"]
    require(all(data.get(k) == v for k, v in cua.target.items()), "identity")
    require(not any(b["type"] == "image" for b in result["content"]), "image")
    tree = data["tree_markdown"]
    if full:
        nodes = [(x.get("label"), x.get("value"), None) for x in data["elements"]]
    else:
        nodes = [(label, value, None) for value, label in FIELDS.findall(tree)]
    # Static labels appear only in the rendered tree on this release.
    nodes.extend((None, v, None) for v in re.findall(r'AXStaticText = "(Batch[0-9]+)"', tree))
    return nodes


def answer(task, nodes):
    if task == "ledger":
        return largest(nodes), {k: v for k, v, _ in nodes if k and k.startswith("Line")}
    fields = form(nodes)
    markers = [v for _, v, _ in nodes if isinstance(v, str) and v.startswith("Batch")]
    require(len(markers) == 1, "marker")
    return fields["Entry"][0], fields["Reserve"][0], markers[0]


def verify(task, actual, audit, seed):
    require(audit["code"] == f"Batch{seed}" and audit["deliveries"] == 0, "fixture")
    if task == "ledger":
        rows = {f"Line{i}": str((seed + i * 197) % 10007) for i in range(40)}
        require(actual == (audit["largest"], rows), "ledger")
    else:
        prefix = "🧭東京" if task == "unicode" else "Start"
        require(actual == (audit["Entry"], audit["Reserve"], audit["code"]) ==
                (prefix + str(seed), f"Other{seed}", f"Batch{seed}"), "form")


def measure(fixture, read, row):
    fixture.ask(str(row["seed"]).encode())
    try:
        with timed(row, "total"):
            with timed(row, "observe"):
                nodes = read(row)
            with timed(row, "decision"):
                actual = answer(row["task"], nodes)
            with timed(row, "oracle"):
                verify(row["task"], actual, fixture.ask(b"audit"), row["seed"])
        row["status"] = "ok"
    except Exception as exc:
        row["status"] = {"md_-1": "refused", "md_-3": "stale", "md_-4": "unsupported",
                         "stale_element": "stale"}.get(row.get("tool_code", str(exc)), "error")
        raise


def pairs(root, version, run, rounds, samples, detail):
    lib = root / "libmd_driver.dylib"
    with embedded(root / "cua-driver", version, root) as cua:
        for task, app in [("marker", "FORM"), ("unicode", "UNICODE"), ("ledger", "LEDGER")]:
            with ExitStack() as scope:
                home = scope.enter_context(tempfile.TemporaryDirectory(dir=root))
                title = "Bench-" + secrets.token_hex(8)
                fixture = Fixture(scope.enter_context(child([root / app, title], home)), title)
                scope.enter_context(cua.bind(fixture))

                def bind(driver):
                    return scope.enter_context(driver.bind(fixture)).observe

                reads = {
                    "worker": bind(WorkerReads(root / "worker", lib)),
                    "full": lambda r: cua_read(cua, r, True),
                    "direct": bind(Native(lib)),
                    "compact": lambda r: cua_read(cua, r, False),
                    "batch": bind(WorkerReads(root / "worker", root / "batch.dylib")),
                }
                rng = random.Random(f"{run}/{task}")
                for pair in range(1, rounds + 1):
                    seed = rng.randrange(100000, 999999)
                    arms = list(reads)
                    rng.shuffle(arms)
                    rows = {}
                    try:
                        for order, arm in enumerate(arms):
                            row = dict(task=task, run=run, pair=pair, arm=arm, order=order,
                                       seed=seed, status="error")
                            rows[arm] = row
                            measure(fixture, reads[arm], row)
                    finally:
                        for row in rows.values():
                            detail.writerow(row)
                        for arm, driver in [("worker", "mako"), ("full", "cua")]:
                            row = rows.get(arm, {})
                            us = round(row["total"] * 1000) if "total" in row else ""
                            samples.writerow(["macos", task, run, pair, driver,
                                              row.get("status", "error"), us, ""])


def main(version, rounds):
    root = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve(strict=True)
    require(rounds > 0, "rounds")
    with (root / "samples.csv").open("x") as s, (root / "detail.csv").open("x") as d:
        samples = csv.writer(s, lineterminator="\n")
        samples.writerow(SAMPLES)
        detail = csv.DictWriter(d, DETAIL, extrasaction="ignore", lineterminator="\n")
        detail.writeheader()
        for run in (47, 193):
            pairs(root, version, run, rounds, samples, detail)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
