"""Verify trace attribution, registration, no input in probes and workflow audits."""
import hashlib
import json
from pathlib import Path
import re
import sys

assert __debug__
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
keys = ["End", "x", "Enter", "y", "Escape"]
import statistics
from collections import defaultdict
import importlib.util

spec = importlib.util.spec_from_file_location("matrix", "local/desktop-matrix/check.py")
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)
matrix.PLAN = [item for item in matrix.PLAN if item[1] == "firefox"]
for group, order in [
    ("discovery", "0:valid:4172 1:valid:4172 0:valid:8236 1:valid:8236 0:pid:4172 1:pid:4172 "
                  "1:valid:8236 0:valid:8236 1:valid:4172 0:valid:4172 1:title:8236 0:title:8236"),
    ("paired", "0:cua:4172 1:mako:4172 0:mako:4172 0:mako:8236 1:mako:8236 0:cua:8236"),
]:
    samples = defaultdict(list)
    rows = list(map(json.loads, (root / (group+".jsonl")).read_text().splitlines()))
    segments = (root / (group+".txt")).read_text().split("OBS fresh ")[1:]
    proofs = (root / (group+".proofs")).read_text().splitlines()
    print(group, "native cumulative us | bus, locate, registered events, root reply, top, X, Gecko | worker ms")
    for i, (row, segment, proof, item) in enumerate(zip(rows, segments, proofs, order.split(), strict=True)):
        probe = group != "paired"
        variant, mode, seed = item.split(":")
        assert row["batch"] == int(variant)
        arm = "mako" if probe else mode
        label = arm + ":" + seed
        assert segment.splitlines()[0] == label + " " + (mode if probe else "workflow")
        assert (row["app"], row["arm"], row["seed"]) == ("firefox", arm, seed)
        assert proof.startswith(f"{i}-{arm}-{seed}.png ")
        assert proof.split()[1] == re.search("OBS proof "+label+r" (\w+)", segment)[1]
        if (root / group).is_dir():
            assert hashlib.sha256((root / group / proof.split()[0]).read_bytes()).hexdigest() == proof.split()[1]
        attempts = [k for k, t in row["steps_us"] if k in keys]
        assert attempts == keys[:len(attempts)] and len(attempts) <= 5
        assert row["audits"] == attempts[:len(row["audits"])]
        if row.get("failure", "").startswith("RUN "):
            assert attempts[-1] == row["stage"] and len(attempts) == len(row["audits"]) + 1
            assert row["steps_us"][-1][0] == attempts[-1]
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
            assert not row["passed"] and row["stage"] == "bind" and not row["audits"] and not attempts and not row["tree_bytes"]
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
        preparations = re.findall(r"prepared batch=(\d) from=(-?\d+) to=(-?\d+)", segment)
        prep = preparations[0] if preparations else (variant, "-1", "-1")
        assert len(preparations) == int("x_target" in segment) and prep[0] == variant
        print(item, *map(last, ("bus ", "located ", "reply RegisterEvent",
                                "reply GetChildren" if mode != "pid" else "absent",
                                "after_top", "x_target", "gecko")),
              "prep", *prep[1:], budget)
        if mode in ("valid", "mako"):
            top = last("after_top")
            if b["raw"] == 1:
                assert top <= int(prep[1]) <= int(prep[2]) <= last("x_target")
                samples[variant].append((top / 1000, (last("x_target") - top)/1000,
                                         b["end_ms"], int(b["first"] == 1)))
    for variant, data in samples.items():
        print("variant", variant, "raw OK", len(data), "bind OK", sum(t[-1] for t in data),
              "median ms through top, X tail, end",
              *(round(statistics.median(v), 2) for v in list(zip(*data))[:3]))
    if group == "paired":
        for variant in (0,1):
            print("variant", variant, json.dumps(matrix.summary(
                [r for r in rows if r["arm"] == "cua" or r["batch"] == variant])))
