"""Read-only startup gate. There is no action retry path here."""
from time import monotonic_ns


class Layout:
    """Wait for the two recent-document entries in the clean Pluma home."""

    signal = "object:property-change:accessible-name"

    def __init__(self, atspi, glib):
        self.glib = glib
        self.loop = glib.MainLoop()
        self.names = set()
        self.listener = atspi.EventListener.new(self.changed)
        if not self.listener.register(self.signal):
            raise RuntimeError("listener unavailable")

    def changed(self, event, *_):
        if event.source.get_role_name() == "menu item":
            self.names.add(event.source.get_name())
            if len(self.names) >= 2:
                self.loop.quit()

    def wait(self, trace):
        limit = self.glib.timeout_add(4000, self.loop.quit)
        start = monotonic_ns()
        self.loop.run()
        trace["gate_us"] = (monotonic_ns() - start) // 1000
        trace["menu_items"] = len(self.names)
        self.listener.deregister(self.signal)
        if len(self.names) < 2:
            raise RuntimeError("layout")
        self.glib.source_remove(limit)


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
