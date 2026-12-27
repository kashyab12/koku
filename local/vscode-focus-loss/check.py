"""Verify one complete run. Negative rows must fail for the declared reason."""
import json
from pathlib import Path
import sys


def verify(r, mode, count):
    target = "coast-archive.log"
    dirty = "● " + target
    success = mode in ("control", "once")
    keys = ["x", "Control+s"] if success else ["x"]
    assert r["profile"] == mode and r["seed"] == "ledger" and r["arm"] == "mako"
    assert r["observation"] == "candidate" and r["app"] == "vscode"
    assert r["target"] == target and r["original_bytes"] == 1935061 and r["sibling_bytes"] == 1935076
    assert r["disk"] == ["edited" if success else "clean", True]
    assert r["passed"] is success and r["calls"] == keys
    assert r["audits"] == (keys if success else [])
    assert r["omissions"] == count
    assert r["scans"] == [1] + [0]*count + ([1]*3 if success else [])
    slots = [walk["slot"] for walk in r["post_x"]]
    assert len(slots) == count + int(success)
    assert slots == sorted(set(slots)) and 1 <= slots[0] <= slots[-1] <= 3
    assert slots[-1] - len(slots) <= r.get("audit_errors", 0)
    for i, walk in enumerate(r["post_x"]):
        assert walk == dict(slot=slots[i], actual=1, omitted=i<count, title=dirty)
    assert r["verified"] == [[target, 22471]] + ([[dirty, 22472]]*2+[[target, 22472]] if success else [])
    assert r["page_bytes"] == [22471, 22472][:len(keys)]
    assert r["tree_match"] == [True]*len(keys)
    trace = [e for e in r["trace"] if e.startswith(("emit ", "send ", "outcome "))]
    assert len(trace) == 3*len(keys)
    for i, key in enumerate(keys):
        emit, sent, result = trace[i*3:i*3+3]
        assert emit.startswith("emit ") and emit.split()[2:] == [key]
        assert sent == "send 1" and result == "outcome 1"
    if success:
        assert r["titles"] == [dirty, target]
    else:
        assert r["failure"] == "edit mismatch"
        assert r["veto"] == ("dirty pin" if mode == "transfer" else "focus count")
    if mode == "transfer":
        assert r["controller"] == "Find sent"
        moved = r["moved"]
        assert moved["title"] == dirty and not moved["old_focused"]
        assert "find" in moved["name"].lower() and moved["old_page"]
    else:
        assert "controller" not in r


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    recovered = 0
    for filename, modes in zip(sys.argv[1:], [["control","once","exhaust","transfer"], ["once","once"]], strict=True):
        rows = Path(filename).read_text().splitlines()
        for line, mode in zip(rows, modes, strict=True):
            r = json.loads(line)
            if mode == "once" and r.get("failure") == "RUN stale, cause none, verified 0":
                assert r["profile"] == mode and r["calls"] == ["x"] and not r["omissions"]
                assert r["disk"] == ["clean", True] and not r["passed"]
                assert [e for e in r["trace"] if e.startswith(("send ", "emit ", "outcome "))] == ["send -3"]
                print(mode, "STALE before emission, excluded from recovery evidence")
                continue
            verify(r, mode, {"control":0, "once":1, "exhaust":3, "transfer":1}[mode])
            recovered += mode == "once"
            print(mode, "OK")
    assert recovered > 0
