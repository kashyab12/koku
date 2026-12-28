"""No file or expected-text argument to the cross-channel comparison."""
from hashlib import sha256


def check(test, reason):
    if not test:
        raise ValueError(reason)


def one(items, reason="missing"):
    result, = items
    check(result is not None, reason)
    return result


def fingerprint(parts):
    return [[len(p), sha256(p.encode("ascii")).hexdigest()] for p in parts]


def compare(before, first, second, after, active):
    check(before == after and first == second, "unstable")
    nodes = first["nodes"]
    paths = [n["id"] for n in nodes]
    check(0 < len(paths) <= 8 and len(set(paths)) == len(paths), "paths")
    check(0 < len(before) <= 2 and all(0 < len(p) <= 8192 for p in before), "model bounds")
    values = []
    for i, n in enumerate(nodes):
        check(n["from"] == paths[max(i-1, 0):i] and n["to"] == paths[i+1:i+2], "edges")
        check(n["focus"] == (active and i == 0), "focus")
        if i == 0:
            check(n["showing"] and n["index"] == 0 and n["caret"] == 0, "start")
        check(len(n["value"]) == n["count"] > 0, "range")
        values.append(n["value"])
    check("".join(values).encode("ascii") == "".join(before).encode("ascii"), "disagreement")
    # Only the model supplies logical boundaries. An accessibility node cannot
    # straddle one in these controls. Each first fragment starts at the caret.
    ends = []
    offset = 0
    for value in values:
        offset += len(value)
        ends.append(offset)
    offset = 0
    for p in before:
        offset += len(p)
        check(offset in ends, "crossing")
    return values
