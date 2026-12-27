"""Read-only scheduling on one bound worker. No dispatch or rebinding here."""
from time import monotonic_ns


def profile(worker, trace):
    """Measure generation bursts during launch and after the first save."""
    start = monotonic_ns()
    current = worker.wait()
    if current.status != 1:
        raise RuntimeError("generation unavailable")
    events = trace["events"] = []
    while True:
        left = 1250 - (monotonic_ns() - start) // 1_000_000
        if left <= 0:
            return
        nxt = worker.wait(current.generation, budget=left)
        if nxt.status == -6:
            return
        if nxt.status != 1 or nxt.generation <= current.generation:
            raise RuntimeError("generation unavailable")
        events.append([(monotonic_ns() - start) // 1000, nxt.generation - current.generation])
        current = nxt


def coalesce(worker, trace, phase, single=False):
    """Arm on a quiet boundary and observe the next burst, up to the schedule budget."""
    start = monotonic_ns()
    cur = worker.wait()
    if cur.status != 1:
        raise RuntimeError("generation unavailable")
    # A second delayed change can invalidate even the final save.
    # Only a new tree can supply an action generation.
    remaining = 2 if phase == (2, 1) and not single else 1
    quiet = phase == (1, 1)
    while True:
        left = 1100 - (monotonic_ns() - start) // 1_000_000
        if left <= 0:
            break
        nxt = worker.wait(cur.generation, budget=min(48, left) if quiet else left)
        if nxt.status == -6:
            if quiet:
                quiet = False
                continue
            break
        if nxt.status != 1 or nxt.generation <= cur.generation:
            raise RuntimeError("generation unavailable")
        if not quiet:
            trace["event_us"] = (monotonic_ns() - start) // 1000
            remaining -= 1
            if not remaining:
                break
            trace["first_burst_us"] = trace.pop("event_us")
            quiet = True
        cur = nxt
    trace["gate_us"] = (monotonic_ns() - start) // 1000


def observe(worker, client, trace, app, phase, single=False):
    if app == "pluma" and phase in ((1, 1), (2, 1)):
        coalesce(worker, trace, phase, single)
    for attempt in range(5):
        trace["reads"] = attempt + 1
        start = monotonic_ns()
        reply = worker.call(client.TREE, client.words(1048576), budget=5000)
        trace.setdefault("trees", []).append([reply.status, (monotonic_ns() - start) // 1000])
        if reply.status == 1:
            return reply
        if reply.status != -3:
            raise RuntimeError("tree failed")
    raise RuntimeError("layout")
