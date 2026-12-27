"""Interpret the diagnostic only. Unknowns never supply identity evidence."""
from collections import Counter, namedtuple

Mark = namedtuple("Mark", "id bits scope tree sample role state")

def mark(text):
    m = Mark(*map(int, text.split(":")))
    assert 0 <= m.id <= 4096 and 0 <= m.bits < 128 and m.scope in range(4)
    return m

def sets(lines):
    pairs = {}
    for line in lines:
        if line.startswith("OBS M "):
            _, _, seq, side, n, *rows = line.split()
            pair = pairs.setdefault(int(seq), {})
            assert side == ("B" if pair else "A") and side not in pair
            assert len(rows) == int(n) <= 3
            pair[side] = list(map(mark, rows))
    return pairs

def difference(pair):
    if "B" not in pair:
        return "incomplete", [], []
    a, b = ([m.id for m in pair[k]] for k in "AB")
    if 0 in a+b:
        return "unresolved", [], []
    minus, plus = Counter(a)-Counter(b), Counter(b)-Counter(a)
    if len(set(a)) < len(a) or len(set(b)) < len(b):
        kind = "duplicate"
    elif a == b:
        kind = "same"
    elif not minus and not plus:
        kind = "reordered"
    else:
        kind = "changed"
    return kind, list(minus.elements()), list(plus.elements())

def describe(m):
    if not m.id:
        return "unresolved"
    scope = ["unseen", "outside-web", "document", "web"][m.scope]
    labels = [name for bit, name in enumerate(
        ("target", "doc", "dialog", "page", "issued", "verified", "validating"))
        if (m.bits >> bit) & 1]
    states = [name for bit, name in [(12,"focused"),(16,"modal"),(27,"stale"),(6,"defunct")]
              if (m.state >> bit) & 1]
    return f"{m.id}/{scope}/T{m.tree}G{m.sample}/role{m.role}/" + ",".join(states+labels)

def relation(m, pair):
    if not m.id:
        return "?"
    return "".join(side for side, rows in pair.items() if any(x.id == m.id for x in rows)) or "-"

def review(lines, foreign=0):
    pairs = sets(lines)
    events = [line.split()[2:] for line in lines if line.startswith("OBS E ")]
    guards = [line.split()[2:] for line in lines if line.startswith("OBS G ")]
    changes = {}
    for line in lines:
        if line.startswith("OBS C "):
            _, _, num, op, idx, detail, source, child = line.split()
            assert op in ("add", "remove", "unknown", "empty", "add-prefix", "remove-prefix",
                          "add:system", "remove:system", "add/system", "remove/system",
                          "add-system", "remove-system", "insert", "delete", "Add", "Remove")
            i = int(num)
            assert i not in changes and i > 0 and events[i-1][3] == "ChildrenChanged"
            a, b = mark(source), mark(child)
            assert events[i-1][4] == "".join(str(a.bits >> k & 1) for k in (4,5,6))
            changes[i] = op, int(idx), int(detail), a, b
    assert len(changes) == sum(e[3] == "ChildrenChanged" for e in events)
    ends = [l for l in lines if l.startswith("OBS MEnd ")]
    if not ends:
        assert not (pairs or changes or guards)
        return
    assert len(ends) == 1
    paths, n, m, drops = map(int, ends[0].split()[2:])
    assert not drops and n == sum(map(len, pairs.values())) and m == len(changes)
    assert all(0 < i <= len(guards) for i in pairs)
    ids = [row.id for p in pairs.values() for side in p.values() for row in side]
    assert ids.count(0) == foreign and all(i <= paths for i in ids)
    print("paths", paths, "sets", n, "changes", m, Counter(difference(p)[0] for p in pairs.values()))
    for i, g in enumerate(guards, 1):
        pair = pairs.get(i, {})
        kind, minus, plus = difference(pair)
        if g[2] != "wait" and int(g[6]) == 1:
            assert kind == "same"
        if g[-1] == "confirm.count":
            assert len(pair["A"]) != len(pair["B"])
        if kind not in ("same", "incomplete") or (g[2] != "wait" and int(g[6]) < 0):
            print("G", i, g[-1], kind, "lost", minus, "gained", plus)
            for side, rows in pair.items():
                print(side, *map(describe, rows))
    for num, (op, idx, detail, source, child) in changes.items():
        seq = int(events[num-1][0])
        pair = pairs.get(seq, {})
        print("E", num, "G", seq, op, idx, detail, describe(source), relation(source,pair),
              describe(child), relation(child,pair))
