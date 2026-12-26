"""Paired, offscreen Mac fixture benchmark. Never targets an existing window."""
import argparse
import json
import os
import random
import re
import secrets
import tempfile
from contextlib import ExitStack
from pathlib import Path

from adapters import Lines, Native, Render, Stop, WorkerReads, child, embedded, require, timed

TASKS = {"read": "FORM", "fill": "FORM", "board": "BOARD",
         "route": "FORM", "chart": "PDF", "ledger": "LEDGER", "advance": "BOARD"}


class Fixture:
    def __init__(self, process, title):
        self.pid = process.pid
        self.title = title
        self.pipe = Lines(process)
        self.wid = self.ask(None)["window_id"]
        require(self.wid > 0, "window_id")

    def ask(self, cmd):
        state = json.loads(self.pipe.exchange(cmd))
        require(state["safe"] and state["window_id"] == getattr(self, "wid", state["window_id"]),
                "unsafe")
        return state


def classify(image):
    """Find the single green tile using only a small RGB thumbnail."""
    from PIL import Image
    thumb = image.resize((96, 60), Image.Resampling.BOX)
    votes = [0] * 6
    for i, (red, green, blue) in enumerate(thumb.get_flattened_data()):
        if green > max(red, blue) + 40:
            votes[i % 96 // 32 + (i // 2880) * 3] += 1
    first, second = sorted(votes, reverse=True)[:2]
    require(first > 150 and second < first / 3, "ambiguous_chart")
    return votes.index(first)


def form(nodes):
    fields = {}
    for name, value, token in nodes:
        if name in ("Entry", "Reserve"):
            require(name not in fields, "duplicate_field")
            fields[name] = (value, token)
    require(len(fields) == 2, "missing_field")
    return fields


def largest(nodes):
    values = {}
    for name, value, _ in nodes:
        if name and name.startswith("Line"):
            require(name not in values, "duplicate_row")
            values[name] = int(value)
    require(set(values) == {f"Line{i}" for i in range(40)}, "incomplete_ledger")
    return max(range(40), key=lambda i: values[f"Line{i}"])


def predict(nodes, task):
    fields = form(nodes)
    source = fields["Entry"][0]
    require(isinstance(source, str) and re.fullmatch(r"Start[0-9]+", source), "source")
    key = int(source[5:])
    require(fields["Reserve"][0] == f"Other{key}", "decoy")
    name = "Reserve" if task == "route" and key % 2 else "Entry"
    value = f"Done{key}" if task == "fill" else f"Group{key % 97}"
    return key, name, fields[name][1], value


def trial(driver, fixture, task, row):
    visual = task in ("board", "chart", "advance")
    write = task in ("fill", "route")
    with timed(row, "observe"):
        obs = driver.observe(row, visual)
    with timed(row, "decision"):
        if visual:
            row["dimensions"] = list(obs.size)
            choice = classify(obs)
        elif task == "ledger":
            choice = largest(obs)
        else:
            key, name, token, value = predict(obs, task)
    if task == "advance":
        row["attempted"] = True
        with timed(row, "execute"):
            fixture.ask(f"advance {choice}".encode())
        with timed(row, "verify"):
            choice = (choice + 1) % 6
            require(classify(driver.observe(row, True)) == choice, "wrong_transition")
    if write:
        with timed(row, "guard"):
            require(fixture.ask(b"audit")["code"] == f"Batch{key}", "changed_batch")
        row["attempted"] = True
        with timed(row, "execute"):
            driver.set(row, name, token, value)
        with timed(row, "verify"):
            fields = form(driver.observe(row))
            require(fields[name][0] == value, "readback")
    with timed(row, "oracle"):
        audit = fixture.ask(b"audit")
        row["fixture_safe"] = True
        if visual:
            require(choice == audit["tile"], "wrong_tile")
            require(audit["deliveries"] == int(task == "advance"), "delivery_count")
        elif task == "ledger":
            require(choice == audit["largest"], "wrong_line")
        else:
            require(audit["code"] == f"Batch{key}", "wrong_batch")
            expected = {"Entry": f"Start{key}", "Reserve": f"Other{key}"}
            if write:
                dest = "Entry" if task == "fill" or key % 2 == 0 else "Reserve"
                expected[dest] = f"Done{key}" if task == "fill" else f"Group{key % 97}"
            require(all(audit[k] == v for k, v in expected.items()), "model")


def run(args):
    scratch = Path(os.environ["MAKO_THREAD_SCRATCH_DIR"]).resolve(strict=True)
    run_id = secrets.token_hex(8)
    with ExitStack() as stack:
        require(args.rounds > 0 and len(set(args.tasks)) == len(args.tasks), "arguments")
        if set(args.tasks) & {"fill", "route"}:
            require(args.disposable, "writes_require_disposable_session")
        drivers = []
        if "advance" in args.tasks:
            require(args.render and not (args.old or args.current or args.md), "control_only")
        if args.render:
            require(set(args.tasks) <= {"board", "chart", "advance"}, "render_pixels_only")
            drivers.append(Render())
        for version, path in [("0.28.0", args.old), (args.current_version, args.current)]:
            if path:
                drivers.append(stack.enter_context(embedded(path.resolve(strict=True), version, scratch)))
        if args.worker:
            require(args.md and set(args.tasks) <= {"read", "ledger"}, "worker_requires_md_and_reads")
            drivers.append(WorkerReads(args.worker.resolve(strict=True), args.md.resolve(strict=True)))
        elif args.md:
            drivers.append(Native(args.md.resolve(strict=True)))
        require(drivers, "no_driver")
        for app in dict.fromkeys(TASKS[t] for t in args.tasks):
            with ExitStack() as scope:
                home = scope.enter_context(tempfile.TemporaryDirectory(dir=scratch))
                title = "Bench-" + secrets.token_hex(8)
                proc = scope.enter_context(child([scratch / app, title], home))
                fixture = Fixture(proc, title)
                for driver in drivers:
                    scope.enter_context(driver.bind(fixture))
                for task in args.tasks:
                    if TASKS[task] != app:
                        continue
                    rng = random.Random(f"{args.seed}/{task}")
                    for i in range(-1, args.rounds):
                        seed = rng.randrange(100000, 999999)
                        start = i % len(drivers)
                        for order, driver in enumerate(drivers[start:] + drivers[:start]):
                            row = dict(run=run_id, task=task, app=app, driver=driver.name, i=i, order=order,
                                       seed=seed, ok=False)
                            try:
                                fixture.ask(str(seed).encode())
                                with timed(row, "total"):
                                    trial(driver, fixture, task, row)
                                row["ok"] = True
                            except Exception as error:
                                row["error"] = str(error) if isinstance(error, Stop) else type(error).__name__
                                if row.get("attempted"):
                                    row["uncertain"] = True
                                    try:
                                        audit = fixture.ask(b"audit")
                                    except Exception:
                                        row["audit_unavailable"] = True
                                    else:
                                        row["fixture_safe"] = True
                                        if task == "advance":
                                            row["deliveries"] = audit["deliveries"]
                                        else:
                                            row["unchanged_at_audit"] = (
                                                audit["Entry"] == f"Start{seed}" and
                                                audit["Reserve"] == f"Other{seed}")
                                raise
                            finally:
                                print(json.dumps(row), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-version", default="0.86.0")
    for option in ("old", "current", "md", "worker"):
        parser.add_argument("--" + option, type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--disposable", action="store_true", help="exclusive test desktop only")
    parser.add_argument("--tasks", nargs="+", choices=TASKS, default=["read", "ledger"])
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--seed", type=int, default=47)
    run(parser.parse_args())
