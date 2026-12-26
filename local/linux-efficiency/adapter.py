# Appended to the existing adapter definitions before its socket loop.
from time import monotonic_ns

events = C.CDLL(None)
base_call = call


def preflight():
    # Only a scheduling hint. Neither a signal nor expiry authorizes a send.
    current = C.c_uint64()
    rc = lib.md_wait(handle, C.c_uint64(0), 0, C.byref(current))
    deadline = monotonic_ns() + 17_000_000
    waited = False
    while rc == 1 and events.layout_pending():
        left = deadline - monotonic_ns()
        if left <= 0:
            break
        waited = True
        rc = lib.md_wait(handle, current, (left + 999999) // 1000000, C.byref(current))
    if rc not in (1, -6):
        raise RuntimeError(rc)
    return "skip" if not waited else "expiry" if events.layout_pending() else "bounds"


def call(name, args):
    if name == "observe":
        hint = preflight() if args.get("pace") else "off"
        result = base_call(name, args)
        events.reset_events()
        return dict(result, hint=hint)
    reply = base_call(name, args)
    if name in ("press", "edit"):
        reply.update(bounds=events.bounds_count(), other=events.other_count())
    return reply
