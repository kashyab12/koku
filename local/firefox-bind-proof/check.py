"""Verify trace attribution, registration, no input in probes and workflow audits."""
import json
from pathlib import Path
import re
import sys

assert __debug__
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
keys = ["End", "x", "Enter", "y", "Escape"]
for group, order in [
    ("discovery", "valid:4172 valid:8236 pid:4172 title:4172 valid:8236 valid:4172"),
    ("extra", "valid:4172 " * 6),
    ("paired", "cua:4172 mako:4172 mako:8236 cua:8236"),
]:
    rows = list(map(json.loads, (root / (group+".jsonl")).read_text().splitlines()))
    segments = (root / (group+".txt")).read_text().split("OBS fresh ")[1:]
    proofs = (root / (group+".proofs")).read_text().splitlines()
    print(group, "native cumulative us | bus, locate, registered events, root reply, top, X, Gecko | worker ms")
    for i, (row, segment, proof, item) in enumerate(zip(rows, segments, proofs, order.split(), strict=True)):
        probe = group != "paired"
        mode, seed = item.split(":")
        arm = "mako" if probe else mode
        label = arm + ":" + seed
        assert segment.splitlines()[0] == label + " " + (mode if probe else "workflow")
        assert (row["app"], row["arm"], row["seed"]) == ("firefox", arm, seed)
        assert proof.startswith(f"{i}-{arm}-{seed}.png ")
        assert proof.split()[1] == re.search("OBS proof "+label+r" (\w+)", segment)[1]
        if probe:
            assert row["diagnostic"] and row["probe"] == mode
            assert not row["audits"] and not row["tree_bytes"] and "OBS approved" not in segment
            assert [k for k, t in row["steps_us"]] == ["startup", "launch", "initial", "bind"]
            assert row["after_failure"] == ["first", "intact", "closed"]
        elif row["passed"]:
            assert row["audits"] == keys and row["last"] == ["edited", "intact", "closed"]
            assert [k for k, t in row["steps_us"] if k in keys] == keys
        if arm == "cua":
            assert "OBS bind " not in segment
            continue
        pairs = [(int(t), msg) for t, msg in re.findall(r"^OBS bind (\d+) (.*)$", segment, re.M)]
        assert pairs and pairs == sorted(pairs, key=lambda pair: pair[0])
        [budget] = re.findall("^OBS budget (.*)$", segment, re.M)
        b = {k:int(v) for k,v in re.findall(r"(\w+)=(-?\d+)", budget)}
        assert b["limit"] == 1000 and 0 < b["left"] <= 1000
        if b["first"] != 1:
            assert not row["passed"] and row["stage"] == "bind" and not row["audits"]
        if mode in ("title", "pid"):
            assert b["raw"] != 1 and b["first"] != 1
            if mode == "pid":
                assert "match=0" in segment and "register Object" not in segment
            else:
                assert "title=0" in segment and "x_target" not in segment
        if b["raw"] == 1:
            assert "match=1" in segment and "title=1" in segment and "gecko 1" in segment
            assert segment.count("reply RegisterEvent 1") == 2
            assert all("received "+m+" 1\n" in segment for m in ("GetRole","GetState","Get"))
        def last(prefix):
            return next((t for t, msg in reversed(pairs) if msg.startswith(prefix)), "-")
        print(item, *map(last, ("bus ", "located ", "reply RegisterEvent", "reply GetChildren" if mode != "pid" else "absent",
                               "after_top", "x_target", "gecko")), budget)
