"""Check all three groups in recorded order using the original Firefox audits."""
from pathlib import Path
import sys
import json
import re
sys.path.insert(0, "local/desktop-matrix")
import check

if not __debug__:
    raise SystemExit(2)
here = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
plan = [item for item in check.PLAN if item[1] == "firefox"]
for group in "ABC":
    check.PLAN = [plan[i] for i in ([1,0,3,2] if group == "B" else range(4))]
    rows = list(map(json.loads, (here / (group+".jsonl")).read_text().splitlines()))
    check.summary(rows)
    log = (here / (group+".txt")).read_text()
    proofs = (here / (group+".proofs")).read_text().splitlines()
    assert len(proofs) == 4
    for row,proof in zip(rows,proofs):
        arm,seed = row["arm"],row["seed"]
        name,digest,state = proof.split(" ",2)
        assert name == f"{arm}-{seed}.png"
        assert re.fullmatch("[a-f0-9]{64}",digest)
        assert f"OBS proof {arm}:{seed} {digest}" in log
        assert state == str(["edited","intact","ymemo"] if row["passed"] else row["after_failure"])
        print(group,arm,seed,row["workflow_us"],row.get("failure","pass"))
    print(group, "pending samples",log.count("OBS pending "), "Enter dispatch checks",log.count("OBS enter "))
