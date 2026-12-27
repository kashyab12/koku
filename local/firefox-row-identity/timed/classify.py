BITS = dict(focused=12, modal=16, stale=27, defunct=6)
MASK = sum(1 << i for i in BITS.values())


def flags(words):
    if words is None:
        return None
    low, high = words
    assert all(0 <= w < 2**32 for w in words)
    return {k: bool(low & (1 << i)) for k, i in BITS.items()}


def change(old, new):
    if len(set(new)) != len(new) or len(set(old)) != len(old):
        return "duplicate"
    if len(old) == 2 and len(new) == 3 and set(old) < set(new):
        return "gain"
    if old == new:
        return "same"
    return "other"


def scope(chain, frame, doc):
    if not chain or chain[-1][0] != frame or any(n != 1 for _, _, n in chain[:-1]):
        return "unresolved"
    ids = [i for i, _, _ in chain]
    if len(set(ids)) != len(ids) or any(role is None for _, role, _ in chain):
        return "unresolved"
    if doc in ids:
        return "fixture" if chain[ids.index(doc)][1] == "document web" else "unresolved"
    return "other document" if any(r.startswith("document") for _, r, _ in chain) else "chrome"
