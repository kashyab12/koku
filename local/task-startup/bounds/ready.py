"""Read-only startup gate. There is no action retry path here."""
from time import monotonic_ns


class Layout:
    """Coalesce layout notifications before the first (speculative) read."""

    def __init__(self, atspi, glib):
        self.glib = glib
        self.timer = None
        self.events = 0
        self.listener = atspi.EventListener.new(self.changed)
        if not self.listener.register("object:bounds-changed"):
            raise RuntimeError("listener unavailable")

    def changed(self, *_):
        self.events += 1
        if self.timer:
            self.glib.source_remove(self.timer)
            self.timer = self.glib.timeout_add(32, self.loop.quit)

    def wait(self, trace):
        glib = self.glib
        self.loop = glib.MainLoop()
        self.timer = glib.timeout_add(32, self.loop.quit)
        limit = glib.timeout_add(4000, self.loop.quit)
        start = monotonic_ns()
        self.loop.run()
        trace["gate_us"] = (monotonic_ns() - start) // 1000
        trace["bounds"] = self.events
        if trace["gate_us"] >= 4_000_000:
            raise RuntimeError("layout")
        self.timer = None
        glib.source_remove(limit)
        self.listener.deregister("object:bounds-changed")


def observe(driver, trace, client, until, initial_gate):
    worker = driver.worker
    if initial_gate:
        initial_gate.wait(trace)
    for attempt in range(5):
        if attempt:
            until(driver.quiet, "layout")
        trace["reads"] = attempt + 1
        start = monotonic_ns()
        reply = worker.call(client.TREE, client.words(1048576), budget=5000)
        trace.setdefault("trees", []).append([reply.status, (monotonic_ns() - start) // 1000])
        if reply.status == -3:
            continue
        if reply.status != 1:
            raise RuntimeError("tree failed")
        event = worker.wait(reply.generation, budget=80)
        if event.status == -6:
            return reply
        if event.status != 1:
            raise RuntimeError("generation unavailable")
    raise RuntimeError("layout")
