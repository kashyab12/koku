"""Opt-in single-step plans for known GTK targets on the Linux v1 worker."""
from time import monotonic_ns

from client import PROBE, condition, step


def checked_step(worker, before, after, *, key=None, toggle=None, budget=5000, chooser=False):
    """Use RUN's fresh predicates instead of issuing a separate tree request.

    Only fixed selectors with independent effects are supported. Never use
    for coordinate actions, discovery, or a condition inferred from a tree.
    """
    if bool(key) == bool(toggle) or before == after:
        raise ValueError("need one key or toggle and a distinct effect")
    if chooser and not (
        (key == "Control+o" and before == condition("textbox", "", "")
         and after == condition("active-dialog", "Open File"))
        or (key == "Escape" and before == condition("button", "Cancel")
            and after == condition("dialog-closed", "Open File"))
    ):
        raise ValueError("unexpected chooser transition")
    end = monotonic_ns() + budget * 1_000_000

    def left():
        remaining = (end - monotonic_ns()) // 1_000_000
        if remaining <= 0:
            raise TimeoutError("plan expired")
        return remaining

    # WAIT(0) drains the current generation. RUN resolves the precondition
    # and negative postcondition and checks this generation before dispatch.
    for attempt in range(12):
        # Let the first scan expose GTK's lazy children immediately.
        # After staleness, drain allocation bursts before rescanning.
        # A quiet interval only permits a fresh plan.
        if (toggle and attempt == 3) or (chooser and attempt):
            gap = 25 if chooser else 20
            event = worker.wait()
            while event.status == 1 and event.generation:
                event = worker.wait(event.generation, budget=min(gap, left()))
            if event.status != -6:
                raise RuntimeError(f"burst wait {event.status}")
        # RUN repeats the live positive and negative probes and rejects
        # generation changes before sending. Avoid a duplicate PROBE for
        # these fixed foreground transitions. Never inherit a WAIT timeout
        # as the action generation.
        result = (worker.call(PROBE, before, budget=left())
                  if attempt and not chooser else worker.wait())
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
