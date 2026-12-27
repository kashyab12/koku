"""Opt-in single-step plans for known GTK targets on the Linux v1 worker."""
from time import monotonic_ns

from client import PROBE, step


def checked_step(worker, before, after, *, key=None, toggle=None, budget=5000):
    """Use RUN's fresh predicates instead of issuing a separate tree request.

    Only fixed selectors with independent effects are supported. Never use
    for coordinate actions, discovery, or a condition inferred from a tree.
    """
    if bool(key) == bool(toggle) or before == after:
        raise ValueError("need one key or toggle and a distinct effect")
    end = monotonic_ns() + budget * 1_000_000

    def left():
        remaining = (end - monotonic_ns()) // 1_000_000
        if remaining <= 0:
            raise TimeoutError("plan expired")
        return remaining

    # WAIT(0) drains the current generation. RUN resolves the precondition
    # and negative postcondition and checks this generation before dispatch.
    for attempt in range(12):
        # A release can start a layout animation. When repeated toggle
        # plans have already gone stale, drain the burst through WAIT
        # rather than rebuilding a plan for every allocation. The end of
        # a frame interval only permits another fresh observation.
        if toggle and attempt == 3:
            event = worker.wait()
            while event.status == 1 and event.generation:
                event = worker.wait(event.generation, budget=min(20, left()))
            if event.status != -6:
                raise RuntimeError(f"burst wait {event.status}")
        result = worker.call(PROBE, before, budget=left()) if attempt else worker.wait()
        if result.status == -3:
            continue
        if result.status != 1 or not result.generation:
            raise RuntimeError(f"observation {result.status}")
        command = step(result.generation, 6 if key else 1, before, after,
                       value=key, role="togglebutton" if toggle else None, name=toggle)
        result = worker.run(command, budget=left())
        receipt = result.status, result.cause, result.verified
        if receipt == (1, 0, 1):
            return attempt
        # On Linux neither key() nor DoAction can report stale after
        # emission. A failed verification is UNKNOWN, including stale.
        if receipt != (-3, 0, 0):
            raise RuntimeError(f"receipt {receipt}")
    raise RuntimeError("no stable plan")
