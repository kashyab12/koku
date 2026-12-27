"""Check the archived trial order and original holdout postconditions."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("local/vscode-holdout").resolve()))
import receipts


def load(name):
    return [json.loads(line) for line in Path(__file__).with_name(name+".jsonl").read_text().splitlines()]


def check(row):
    assert row["arm"] == "mako" and row["seed"] == "ledger" and row["app"] == "vscode"
    assert row["original_bytes"] == 1935061 and row["sibling_bytes"] == 1935076
    assert row["page_bytes"] == [22471, 22472] and row["tree_match"] == [True, True]
    if row["observation"] == "candidate":
        assert "veto" not in row
        assert row["scans"] == [1]*(4 if row["passed"] else 3)
    # Preserve the original validator's event vocabulary. Retain all
    # additional diagnostic labels verbatim in the saved JSONL.
    trace = []
    for line in row["trace"]:
        if line.startswith("invalidated "):
            assert trace[-1] == "send 1" or trace[-1].startswith("event ")
        elif line.startswith("deny "):
            assert line == "deny guard -3"
        else:
            trace.append(line)
    normalized = dict(row, trace=trace)
    receipts.verify(normalized)
    return normalized


if __name__ == "__main__":
    receipts.normal(load("baseline"))
    rows = load("comparison")
    assert [r["observation"] for r in rows] == ["holdout", "candidate", "candidate", "holdout"]
    for r in rows:
        assert r["passed"] and "injection" not in r and "diagnostic" not in r
        assert not any(s.startswith("injected ") for s in r["trace"])
        check(r)
    rows = load("controls")
    for r in rows:
        assert r["observation"] == "candidate" and r["diagnostic"]
        pos, = [i for i,s in enumerate(r["trace"]) if s.startswith("injected ")]
        assert "deny guard -3" in r["trace"][pos:]
    print(receipts.injected([check(r) for r in rows]))
