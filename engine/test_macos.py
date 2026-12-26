"""Exercise the release worker against the offscreen AppKit fixture only."""
import json
from pathlib import Path
import select
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from client import Worker, condition, step


def read_fixture(app, command=None):
    if command:
        app.stdin.write(command + "\n")
        app.stdin.flush()
    if not select.select([app.stdout], [], [], 5)[0]:
        raise TimeoutError("fixture state unavailable")
    state = json.loads(app.stdout.readline())
    assert not state["active"]
    return state


def run(app, worker):
    state = read_fixture(app)
    assert state["count"] == 0 and state["value"] == "Empty"
    bound = worker.bind(app.pid, "Driver fixture")
    assert bound.status == 1, bound
    timings = {"press": [], "set": []}
    for i in range(21):
        for task in (("press", "set") if i % 2 else ("set", "press")):
            press = task == "press"
            field = "count" if press else "value"
            role, name = ("label", "Result") if press else ("textbox", "Entry")
            expected = state["count"] + 1 if press else f"Field {i}"
            before = condition(role, name, str(state[field]))
            after = condition(role, name, str(expected))
            start = perf_counter_ns()
            observation = worker.wait()
            assert observation.status == 1, observation
            request = step(observation.generation, 1 if press else 2, before, after,
                           role="button" if press else "textbox",
                           name="Advance" if press else "Entry",
                           value=None if press else expected)
            reply = worker.run(request, budget=3000)
            elapsed = (perf_counter_ns() - start) / 1e6
            state[field] = expected
            actual = read_fixture(app, "read")
            assert reply.status == 1 and reply.verified == 1, (task, i, reply, actual)
            assert actual == state, (actual, state)
            if i:
                timings[task].append(elapsed)
    for task, samples in timings.items():
        print(task, "n=20 p50 %.2f ms p95 %.2f ms" % (median(samples), sorted(samples)[18]))
    read_fixture(app, "duplicate")
    before = condition("label", "Result", str(state["count"]))
    after = condition("label", "Result", str(state["count"] + 1))
    reply = worker.run(step(worker.wait().generation, 1, before, after,
                            role="button", name="Advance"))
    assert reply.status in (-1, -3) and reply.verified == 0, reply
    assert read_fixture(app, "read") == state
    print("PASS independent model checks and no press on ambiguous control")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("This test requires assertions")
    out = Path(sys.argv[1]).resolve()
    with subprocess.Popen([out / "lab"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as app:
        try:
            with Worker(out / "worker", out / "libmd_driver.dylib") as worker:
                run(app, worker)
        finally:
            app.terminate()
