"""Read-only fixture diagnostics. No positive authorization for multi-node text."""
from hashlib import sha256


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return sha256(value.encode()).hexdigest()


def classify(first, second, expected):
    require(first == second, "unstable snapshot")
    nodes = first["nodes"]
    require(0 < len(nodes) <= 8, "fragment limit")
    require(first["before"] == first["after"], "stale generation")
    ids = [n["id"] for n in nodes]
    require(len(set(ids)) == len(ids), "repeated node")
    offset = 0
    for i, n in enumerate(nodes):
        require(n["focus"] == (i == 0), "focus")
        require(n["from"] == ids[max(i-1, 0):i] and n["to"] == ids[i+1:i+2], "flow")
        value = n["value"].encode()
        require(value and len(value) == n["count"], "ASCII fixture length")
        require(expected[offset:offset+len(value)] == value, "byte mismatch")
        offset += len(value)
    require(offset == len(expected), "missing tail")
    return "ambiguous paragraph boundary" if len(nodes) > 1 else "single node matches"
