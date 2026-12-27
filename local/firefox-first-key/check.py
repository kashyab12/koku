"""Run from driver root with an optional evidence folder."""
import ast
import json
from pathlib import Path
import re
import sys
sys.path.insert(0, "local/desktop-matrix")
import check

if not __debug__:
    raise SystemExit(2)
root = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
plan = [item for item in check.PLAN if item[1]=="firefox"]
for group in "AB":
    rows = list(map(json.loads,(root/f"{group}.jsonl").read_text().splitlines()))
    check.PLAN = plan if group == "A" else [plan[i] for i in (1,0,3,2)]
    summary = check.summary(rows)
    trace = (root/f"{group}.txt").read_text()
    refs = re.findall(r"^OBS proof (\w+):(\d+) (\w+)", trace, re.M)
    images = (root/f"{group}.proofs").read_text().splitlines()
    assert len(images) == len(refs) == len(rows)
    chunks = trace.split("OBS proof ")
    for row, ref, image, chunk in zip(rows, refs, images, chunks):
        arm, seed, digest = ref
        assert (arm,seed) == (row["arm"],row["seed"])
        filename, checksum, pixels = image.split(" ",2)
        assert filename == f"{arm}-{seed}.png" and checksum == digest
        assert ast.literal_eval(pixels) == (["edited","intact","ymemo"] if row["passed"] else row["after_failure"])
        print(group, arm, seed, row.get("failure","pass"), row.get("workflow_us"), "us")
        if arm == "cua":
            continue
        first = chunk.split("OBS approved x ")[0]
        if "End" in row["audits"]:
            assert "OBS approved End " in first and "OBS run verify " in first
            assert first.count("OBS final key=End ") == 1
        for line in first.splitlines():
            if line.startswith(("OBS run ", "OBS stop ", "OBS probe ", "OBS focus ", "OBS exit ", "OBS final ")):
                print(" ",line)
        rpc = [line for line in first.splitlines() if line.startswith("OBS rpc ")]
        if rpc:
            print(" ",len(rpc),"RPCs, slowest",max(rpc,key=lambda x:int(re.search(r" us=(\d+)",x)[1])))
            for line in rpc:
                if " ok:0 " not in line:
                    print(" ",line)
